from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime

from ..auth import Role
from ..campus import Session, transaction

router = APIRouter(prefix="/api/search", tags=["Recherche"])
Scope = Literal["requests", "processing", "announcements", "my-announcements"]
REQUEST_STATES = ("Soumise", "En cours", "En attente de précision", "Complétée", "Rejetée")
ANNOUNCEMENT_STATES = ("Brouillon", "Publiée", "Archivée")

# Only these fixed projections participate in the shared search. Never expose the
# full request description in the list, even when the query matches that field.
REQUESTS = """
    SELECT r.id, r.reference, t.label, r.status, r.version, r.created_at,
           t.code AS category_id, t.label AS category, r.created_at AS moment,
           CASE WHEN %(agent)s THEN u.email END AS student,
           concat_ws(' ', r.reference, t.label, r.description,
                     CASE WHEN %(agent)s THEN u.email END) AS search_text
    FROM campus_requests r JOIN request_types t ON t.code = r.type_code
    JOIN auth_users u ON u.id = r.student_id
    WHERE (NOT %(agent)s AND r.student_id = %(uid)s)
       OR (%(agent)s AND EXISTS (
           SELECT 1 FROM agent_request_permissions p
           WHERE p.agent_id = %(uid)s AND p.request_type_code = r.type_code
       ))
"""

ANNOUNCEMENTS = """
    SELECT a.id, a.title, a.body, a.status, a.version, a.published_at, a.created_at,
           a.category_id, c.label AS category, coalesce(a.published_at, a.created_at) AS moment,
           CASE WHEN %(mine)s THEN a.audience END AS audience,
           concat_ws(' ', a.title, a.body, c.label) AS search_text
    FROM announcements a JOIN announcement_categories c ON c.id = a.category_id
    WHERE CASE WHEN %(mine)s THEN a.author_id = %(uid)s
               ELSE a.status = 'Publiée' AND %(role)s = ANY(a.audience) END
"""


def search_sql(source, sort):
    direction = "DESC" if sort == "recent" else "ASC"
    return f"""
        WITH visible AS ({source}), scoped AS (
            SELECT *, (moment AT TIME ZONE 'Africa/Casablanca')::date AS day
            FROM visible WHERE moment IS NULL OR moment <= %(snapshot)s
        ), filtered AS (
            SELECT * FROM scoped
            WHERE (%(item_id)s::bigint IS NULL OR id = %(item_id)s)
              AND (%(status)s = '' OR status = %(status)s)
              AND (%(category)s = '' OR category_id::text = %(category)s)
              AND (%(start)s::date IS NULL OR day >= %(start)s)
              AND (%(end)s::date IS NULL OR day <= %(end)s)
              AND strpos(translate(lower(search_text), 'àâäçéèêëîïôöùûüÿ', 'aaaceeeeiioouuuy'),
                         translate(lower(%(q)s), 'àâäçéèêëîïôöùûüÿ', 'aaaceeeeiioouuuy')) > 0
        ), totals AS (
            SELECT count(*) AS total, greatest(1, ceil(count(*)::numeric / %(size)s)::int) AS pages
            FROM filtered
        ), bounds AS (
            SELECT *, least(pages, %(page)s) AS page FROM totals
        )
        SELECT total, pages, page,
            ARRAY(SELECT to_jsonb(c) FROM (
                SELECT DISTINCT category_id::text AS id, category AS label FROM scoped ORDER BY label, id
            ) c) AS categories,
            ARRAY(SELECT to_jsonb(f) - 'search_text' - 'moment' - 'day'
                  FROM filtered f
                  ORDER BY moment {direction} NULLS LAST, id {direction}
                  LIMIT %(size)s OFFSET (bounds.page - 1) * %(size)s) AS items
        FROM bounds
    """


@router.get("/{scope}")
def search(scope: Scope, token: Session, q: str = Query("", max_length=160),
           status: str = Query("", max_length=40), category: str = Query("", max_length=255),
           item_id: int | None = Query(None, gt=0, le=9223372036854775807),
           start: date | None = None, end: date | None = None,
           sort: Literal["recent", "oldest"] = "recent", page: int = Query(1, ge=1, le=2147483647),
           size: int = Query(5, ge=1, le=50), snapshot: AwareDatetime | None = None):
    agent = scope == "processing"
    mine = scope == "my-announcements"
    requests = scope == "requests" or agent
    allowed = REQUEST_STATES if requests else ANNOUNCEMENT_STATES
    if (start and end and start > end) or (status and status not in allowed):
        raise HTTPException(422, "Vérifiez le statut et les dates de la recherche.")
    if any("\x00" in value for value in (q, category)):
        raise HTTPException(422, "Recherche invalide.")

    required = Role.STAFF if agent or mine else Role.STUDENT if requests else None
    with transaction(token, required) as (db, user):
        if agent:
            permissions = db.execute(
                "SELECT request_type_code FROM agent_request_permissions WHERE agent_id = %s FOR SHARE",
                (user["id"],),
            ).fetchall()
            if not permissions or (category and category not in {p["request_type_code"] for p in permissions}):
                raise HTTPException(403, "Vous n’avez pas d’habilitation pour ces demandes.")

        # Re-evaluate all rights on every page, but keep newer additions out of the current result set.
        cutoff = db.execute("SELECT least(%s::timestamptz, now()) AS cutoff", (snapshot,)).fetchone()["cutoff"]
        result = db.execute(search_sql(REQUESTS if requests else ANNOUNCEMENTS, sort), {
            "item_id": item_id, "uid": user["id"], "role": user["role"], "agent": agent, "mine": mine,
            "q": q.strip(), "status": status, "category": category, "start": start, "end": end,
            "size": size, "page": page, "snapshot": cutoff,
        }).fetchone()
        return {**result, "snapshot": cutoff, "size": size}
