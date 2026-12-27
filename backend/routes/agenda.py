from datetime import date, datetime, time, timezone
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from icalendar import Calendar, Event
from pydantic import Field, NaiveDatetime, model_validator

from ..auth import Role
from ..campus import Form, Session, Version, transaction

router = APIRouter(prefix="/api/agenda", tags=["Agenda de démonstration"])
CAMPUS = ZoneInfo("Africa/Casablanca")
Kind = Literal["Cours", "Examen", "Événement"]
Audience = Literal["Campus", "Étudiant", "Enseignant", "Agent administratif", "Administrateur", "Privé"]


SingleLine = Annotated[str, Field(max_length=160, pattern=r"^[^\x00-\x1f\x7f]+$")]


class Entry(Form):
    title: SingleLine
    location: SingleLine
    kind: Kind
    audience: Audience
    starts_at: NaiveDatetime
    ends_at: NaiveDatetime

    @model_validator(mode="after")
    def check_interval(self):
        for local in (self.starts_at, self.ends_at):
            if not 1 < local.year < 9999 or local.second or local.microsecond:
                raise ValueError("Date ou précision non valide")
            # A change in offset across folds signals a repeated or skipped local time.
            if local.replace(tzinfo=CAMPUS, fold=0).utcoffset() != local.replace(tzinfo=CAMPUS, fold=1).utcoffset():
                raise HTTPException(422, "Heure inexistante ou ambiguë à Casablanca. Choisissez un autre horaire.")
        if self.ends_at <= self.starts_at:
            raise HTTPException(422, "La fin doit être postérieure au début.")
        return self

    def values(self):
        return (self.title, self.kind, self.location, self.audience,
                self.starts_at.replace(tzinfo=CAMPUS), self.ends_at.replace(tzinfo=CAMPUS))


class Revision(Entry):
    version: Version


def visible_events(token: Session, start: date, end: date, kind: Kind | None = None,
                   audience: Audience | None = None, q: str = Query("", max_length=160)):
    if not 0 < (end - start).days <= 62 or start.year == 1 or end.year == 9999:
        raise HTTPException(422, "Sélectionnez une période de 1 à 62 jours.")
    with transaction(token) as (db, user):
        rows = db.execute(
            """SELECT id, title, kind, location, audience, starts_at, ends_at, version, updated_at,
                      creator_id = %(uid)s AND %(admin)s AS editable
               FROM agenda_events
               WHERE starts_at < %(end)s AND ends_at > %(start)s
                 AND (audience = 'Campus' OR audience = %(role)s OR (%(admin)s AND creator_id = %(uid)s))
                 AND kind = coalesce(%(kind)s, kind)
                 AND audience = coalesce(%(audience)s, audience)
               ORDER BY starts_at, ends_at, id""",
            {"uid": user["id"], "role": user["role"], "admin": user["role"] == Role.ADMIN,
             "start": datetime.combine(start, time.min, CAMPUS), "end": datetime.combine(end, time.min, CAMPUS),
             "kind": kind, "audience": audience},
        ).fetchall()
    term = q.strip().casefold()
    return [row for row in rows if term in row["title"].casefold() or term in row["location"].casefold()]


@router.get("")
def agenda(events=Depends(visible_events)):
    for event in events:
        event.pop("updated_at")
        for key in ("starts_at", "ends_at"):
            event[key] = event[key].astimezone(CAMPUS)
    return {"demo": True, "timezone": CAMPUS.key, "events": events}


@router.get("/export.ics")
def export(events=Depends(visible_events)):
    calendar = Calendar()
    calendar.add("prodid", "-//SmartCampus//Agenda de démonstration//FR")
    calendar.add("version", "2.0")
    for item in events:
        event = Event()
        event.add("uid", f"{item['id']}@smartcampus")
        event.add("sequence", item["version"] - 1)
        event.add("dtstamp", item["updated_at"].astimezone(timezone.utc))
        event.add("dtstart", item["starts_at"].astimezone(timezone.utc))
        event.add("dtend", item["ends_at"].astimezone(timezone.utc))
        event.add("summary", f"[Démo] {item['kind']} · {item['title']}")
        event.add("location", item["location"])
        if item["audience"] == "Privé":
            event.add("class", "PRIVATE")
        calendar.add_component(event)
    return Response(calendar.to_ical(), media_type="text/calendar", headers={
        "Content-Disposition": 'attachment; filename="smartcampus-demo.ics"',
        "Cache-Control": "no-store",
    })


@router.post("", status_code=201)
def create(form: Entry, token: Session):
    with transaction(token, Role.ADMIN) as (db, user):
        return db.execute(
            """INSERT INTO agenda_events(title, kind, location, audience, starts_at, ends_at, creator_id)
               VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id, version""",
            (*form.values(), user["id"]),
        ).fetchone()


@router.put("/{event_id}")
def update(event_id: UUID, form: Revision, token: Session):
    with transaction(token, Role.ADMIN) as (db, user):
        current = db.execute(
            "SELECT version FROM agenda_events WHERE id = %s AND creator_id = %s FOR UPDATE",
            (event_id, user["id"]),
        ).fetchone()
        if not current:
            raise HTTPException(404, "Événement introuvable.")
        if current["version"] != form.version:
            raise HTTPException(409, "Événement déjà modifié. Fermez le formulaire et actualisez l’agenda.")
        return db.execute(
            """UPDATE agenda_events SET title = %s, kind = %s, location = %s, audience = %s,
                      starts_at = %s, ends_at = %s, version = version + 1, updated_at = clock_timestamp()
               WHERE id = %s RETURNING id, version""",
            (*form.values(), event_id),
        ).fetchone()
