"""Import SI de démonstration. Aucune authentification ni attribution de privilèges."""
from hashlib import sha256
from pathlib import Path
import secrets
from typing import Literal, Protocol

from pydantic import Field, ValidationError, model_validator
from psycopg.types.json import Jsonb
from fastapi import HTTPException
import psycopg

from .auth import hash_password
from .campus import Form
from .routes.agenda import Entry


class Record(Form):
    key: str = Field(pattern=r"^[A-Z][A-Z0-9-]{1,31}$")


class Person(Record):
    email: str = Field(pattern=r"^[a-z0-9.-]{1,64}@example\.invalid$")
    role: Literal["Étudiant", "Enseignant"]


class Group(Record):
    course: str = Field(max_length=120)
    name: str = Field(max_length=80)
    members: list[str] = Field(min_length=1, max_length=100)


class Event(Entry, Record):
    audience: Literal["Étudiant", "Enseignant"]


class Batch(Form):
    version: Literal["1"]
    people: list[Person] = Field(max_length=100)
    groups: list[Group] = Field(max_length=50)
    events: list[Event] = Field(max_length=50)

    @model_validator(mode="after")
    def unique(self):
        for items in (self.people, self.groups, self.events):
            if len({item.key for item in items}) != len(items):
                raise ValueError("duplicate")
        if len(set(p.email for p in self.people)) != len(self.people):
            raise ValueError("duplicate")
        people = {p.key for p in self.people}
        for g in self.groups:
            if len(set(g.members)) != len(g.members) or not set(g.members) <= people:
                raise ValueError("membership")
        return self


class Source(Protocol):
    def fetch(self) -> Batch: ...


class Demo:
    def fetch(self):
        return Batch.model_validate_json(Path(__file__).with_name("si_demo.json").read_bytes())


class Conflict(Exception):
    pass


def link(db, kind, key):
    return db.execute("SELECT local_id,revision FROM si_links WHERE kind=%s AND external_id=%s",
                      (kind, key)).fetchone()


def remember(db, kind, key, local_id):
    db.execute("INSERT INTO si_links(kind,external_id,local_id) VALUES(%s,%s,%s)",
               (kind, key, str(local_id)))


def reconcile(db, batch, actor):
    created = updated = unchanged = 0
    users = {}
    for p in batch.people:
        ref = link(db, "person", p.key)
        if ref:
            user = db.execute("SELECT id,email,role FROM auth_users WHERE id=%s FOR SHARE",
                              (int(ref["local_id"]),)).fetchone()
            if not user or user["role"] != p.role or user["email"] != p.email:
                raise Conflict
            unchanged += 1
        else:
            user = db.execute("""INSERT INTO auth_users(email,role,password_hash,is_active)
                VALUES(%s,%s,%s,false) RETURNING id""",
                              (p.email, p.role, hash_password(secrets.token_urlsafe(32)))).fetchone()
            remember(db, "person", p.key, user["id"])
            created += 1
        users[p.key] = (user["id"], p.role)

    for group in batch.groups:
        ref = link(db, "group", group.key)
        if not ref:
            gid = db.execute("INSERT INTO course_groups(course,name) VALUES(%s,%s) RETURNING id",
                             (group.course, group.name)).fetchone()["id"]
            remember(db, "group", group.key, gid)
            created += 1
        else:
            gid = int(ref["local_id"])
            existing = db.execute("SELECT course,name FROM course_groups WHERE id=%s FOR UPDATE",
                                  (gid,)).fetchone()
            if not existing or existing["course"] != group.course:
                raise Conflict
            if existing["name"] != group.name:
                db.execute("UPDATE course_groups SET name=%s WHERE id=%s", (group.name, gid))
                updated += 1
            else:
                unchanged += 1
        for member in group.members:
            uid, role = users[member]
            inserted = db.execute("""INSERT INTO course_members(group_id,user_id,role)
                VALUES(%s,%s,%s) ON CONFLICT DO NOTHING""", (gid, uid, role)).rowcount
            created += inserted
            unchanged += 1 - inserted

    for event in batch.events:
        ref = link(db, "event", event.key)
        fields = ("title", "kind", "location", "audience", "starts_at", "ends_at")
        values = event.values()
        if not ref:
            eid = db.execute("""INSERT INTO agenda_events(creator_id,title,kind,location,audience,starts_at,ends_at)
                VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING id""", (actor, *values)).fetchone()["id"]
            remember(db, "event", event.key, eid)
            created += 1
        else:
            row = db.execute("SELECT * FROM agenda_events WHERE id=%s FOR UPDATE", (ref["local_id"],)).fetchone()
            if not row or row["version"] != ref["revision"]:
                raise Conflict
            if tuple(row[k] for k in fields) == values:
                unchanged += 1
                continue
            db.execute("""UPDATE agenda_events SET (title,kind,location,audience,starts_at,ends_at) =
                (%s,%s,%s,%s,%s,%s),version=version+1,updated_at=now() WHERE id=%s""",
                       (*values, row["id"]))
            db.execute("UPDATE si_links SET revision=revision+1 WHERE kind='event' AND external_id=%s",
                       (event.key,))
            updated += 1
    return dict(created=created, updated=updated, unchanged=unchanged, rejected=0)


def run(db, actor, source: Source, preview=None):
    db.execute("SELECT pg_advisory_xact_lock(441501)")
    prior = None
    if preview:
        prior = db.execute("""UPDATE si_runs SET consumed=true WHERE id=%s AND actor=%s
            AND mode='preview' AND NOT consumed AND stamp>now()-interval '5 minutes'
            RETURNING report,fingerprint""", (preview, actor)).fetchone()
        if not prior or prior["report"]["rejected"]:
            raise HTTPException(409, "Nouvel aperçu requis.")
    fingerprint = ""
    try:
        batch = source.fetch()
        fingerprint = sha256(batch.model_dump_json().encode()).hexdigest()
        if prior and prior["fingerprint"] != fingerprint:
            raise Conflict
        # SAVEPOINT : l’aperçu annule toutes les écritures métier, même sur erreur.
        with db.transaction(force_rollback=not preview):
            report = reconcile(db, batch, actor)
            if prior and prior["report"] != report:
                raise Conflict
    except (ValidationError, OSError, Conflict, psycopg.IntegrityError, HTTPException):
        report = dict(created=0, updated=0, unchanged=0, rejected=1,
                      error="Lot refusé : source invalide, conflit ou aperçu obsolète.")
    entry = db.execute("""INSERT INTO si_runs(actor,mode,report,fingerprint)
        VALUES(%s,%s,%s,%s) RETURNING id,stamp,mode,report""",
                       (actor, "apply" if preview else "preview", Jsonb(report), fingerprint)).fetchone()
    return entry
