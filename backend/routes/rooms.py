from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from psycopg.errors import ExclusionViolation, UniqueViolation
from pydantic import Field, NaiveDatetime, model_validator

from ..auth import Role
from ..campus import Form, Session, transaction
from .agenda import CAMPUS

router = APIRouter(prefix="/api/rooms", tags=["Salles"])
Count = Annotated[int, Field(strict=True, ge=1, le=2147483647)]
RoomText = Annotated[str, Field(max_length=200, pattern=r"^[^\x00-\x1f\x7f]+$")]


class Room(Form):
    name: RoomText
    capacity: Count
    equipment: RoomText
    accessibility: RoomText


class Slot(Form):
    starts_at: NaiveDatetime
    ends_at: NaiveDatetime

    @model_validator(mode="after")
    def check_slot(self):
        for value in (self.starts_at, self.ends_at):
            if not 1 < value.year < 9999 or value.second or value.microsecond or (
                value.replace(tzinfo=CAMPUS, fold=0).utcoffset() != value.replace(tzinfo=CAMPUS, fold=1).utcoffset()
            ):
                raise ValueError("Horaire local non valide.")
        if self.ends_at <= self.starts_at:
            raise ValueError("La fin doit suivre le début.")
        return self

    def interval(self):
        return self.starts_at.replace(tzinfo=CAMPUS), self.ends_at.replace(tzinfo=CAMPUS)


class Booking(Slot):
    room_id: Count
    attendees: Count


@router.get("")
def catalogue(token: Session):
    with transaction(token) as (db, _):
        return db.execute("SELECT * FROM rooms ORDER BY name").fetchall()


@router.post("", status_code=201)
def add_room(form: Room, token: Session):
    with transaction(token, Role.ADMIN) as (db, _):
        try:
            return db.execute(
                """INSERT INTO rooms(name, capacity, equipment, accessibility)
                   VALUES (%(name)s,%(capacity)s,%(equipment)s,%(accessibility)s) RETURNING id""",
                form.model_dump(),
            ).fetchone()
        except UniqueViolation:
            raise HTTPException(409, "Cette salle existe déjà.") from None


@router.post("/availability")
def availability(slot: Slot, token: Session):
    start, end = slot.interval()
    with transaction(token) as (db, _):
        return db.execute(
            """SELECT r.*, NOT EXISTS(SELECT FROM room_bookings b WHERE b.room_id = r.id
               AND b.status <> 'Annulée' AND b.starts_at < %s AND b.ends_at > %s) AS available
               FROM rooms r ORDER BY r.name""", (end, start),
        ).fetchall()


def record(db, booking, actor):
    db.execute("INSERT INTO room_booking_history(booking_id, actor_id, status) VALUES (%s,%s,%s)",
               (booking["id"], actor, booking["status"]))
    message = f"Réservation n°{booking['id']} · {booking['status']}"
    db.execute(
        """INSERT INTO notifications(recipient_id, message)
           SELECT %s::bigint, %s UNION SELECT p.agent_id, %s FROM room_agents p
           JOIN auth_users u ON u.id = p.agent_id WHERE p.room_id = %s AND u.role = %s AND u.is_active""",
        (booking["owner_id"], message, message, booking["room_id"], Role.STAFF),
    )


@router.post("/bookings", status_code=201)
def request_booking(form: Booking, token: Session):
    with transaction(token) as (db, user):
        room = db.execute("SELECT capacity FROM rooms WHERE id = %s FOR NO KEY UPDATE", (form.room_id,)).fetchone()
        if not room:
            raise HTTPException(404, "Salle introuvable.")
        if form.attendees > room["capacity"]:
            raise HTTPException(422, "La capacité de la salle est dépassée.")
        start, end = form.interval()
        if start <= datetime.now(CAMPUS):
            raise HTTPException(422, "Choisissez un créneau à venir.")
        try:
            booking = db.execute(
                """INSERT INTO room_bookings(room_id,owner_id,attendees,starts_at,ends_at)
                   VALUES (%s,%s,%s,%s,%s) RETURNING *""",
                (form.room_id, user["id"], form.attendees, start, end),
            ).fetchone()
        except ExclusionViolation:
            raise HTTPException(409, "Ce créneau est déjà occupé.") from None
        record(db, booking, user["id"])
        return booking


AGENT = """(%(staff)s AND EXISTS (SELECT FROM room_agents p
           WHERE p.room_id = b.room_id AND p.agent_id = %(uid)s))"""


@router.get("/bookings")
def calendar(day: date, token: Session):
    if not 1 < day.year < 9999:
        raise HTTPException(422, "Date non valide.")
    start = datetime.combine(day, time.min, CAMPUS)
    with transaction(token) as (db, user):
        return db.execute(
            f"""SELECT b.id,r.name,b.starts_at,b.ends_at,b.status,b.attendees,{AGENT} AS can_confirm,
                (SELECT json_agg(json_build_object('status',h.status,'at',h.changed_at) ORDER BY h.id)
                 FROM room_booking_history h WHERE h.booking_id=b.id) AS history
                FROM room_bookings b JOIN rooms r ON r.id=b.room_id
                WHERE (b.owner_id=%(uid)s OR {AGENT}) AND b.starts_at < %(end)s AND b.ends_at > %(start)s
                ORDER BY b.starts_at,r.name,b.id""",
            {"uid": user["id"], "staff": user["role"] == Role.STAFF, "start": start, "end": start + timedelta(days=1)},
        ).fetchall()


@router.post("/bookings/{booking_id}/{action}")
def transition(booking_id: int, action: Literal["confirm", "cancel"], token: Session):
    with transaction(token) as (db, user):
        booking = db.execute(
            f"""SELECT b.*, {AGENT} AS agent FROM room_bookings b
                WHERE b.id=%(id)s AND (b.owner_id=%(uid)s OR {AGENT}) FOR UPDATE OF b""",
            {"id": booking_id, "uid": user["id"], "staff": user["role"] == Role.STAFF},
        ).fetchone()
        if not booking:
            raise HTTPException(404, "Réservation introuvable.")
        if action == "confirm" and not booking["agent"]:
            raise HTTPException(403, "Confirmation réservée aux agents habilités.")
        if booking["status"] == "Annulée" or (action == "confirm" and booking["status"] != "Demandée"):
            raise HTTPException(409, "La réservation a déjà changé de statut.")
        booking["status"] = "Confirmée" if action == "confirm" else "Annulée"
        db.execute("UPDATE room_bookings SET status=%s WHERE id=%s", (booking["status"], booking_id))
        record(db, booking, user["id"])
        return {"status": booking["status"]}
