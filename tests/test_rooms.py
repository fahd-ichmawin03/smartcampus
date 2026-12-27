from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier

from backend.database import connect
from backend.routes.agenda import CAMPUS
from campus_case import CampusCase


class RoomTests(CampusCase):
    def setUp(self):
        super().setUp()
        with connect() as db:
            db.execute("TRUNCATE rooms CASCADE")
        room = {"name": "Atelier", "capacity": 8, "equipment": "Projecteur", "accessibility": "Plain-pied"}
        self.call("POST", "rooms", self.student, 403, room)
        self.room = self.call("POST", "rooms", self.admin, 201, room)["id"]
        with connect() as db:
            db.execute("INSERT INTO room_agents VALUES (%s,%s)", (self.room, self.agent_id))
        self.day = (datetime.now(CAMPUS) + timedelta(days=7)).date().isoformat()
        self.slot = {"starts_at": self.day + "T10:00", "ends_at": self.day + "T11:00"}
        self.body = {**self.slot, "room_id": self.room, "attendees": 8}
        self.calendar = "rooms/bookings?day=" + self.day

    def test_lifecycle_permissions_and_audit(self):
        for count in [0, 9]:
            self.call("POST", "rooms/bookings", self.student, 422, {**self.body, "attendees": count})
        booking = self.call("POST", "rooms/bookings", self.student, 201, self.body)
        path = "rooms/bookings/" + str(booking["id"])
        for outsider in [self.other, self.colleague, self.admin]:
            self.assertEqual(self.call("GET", self.calendar, outsider), [])
            self.call("POST", path + "/cancel", outsider, 404)
        self.call("POST", path + "/confirm", self.student, 403)
        self.call("POST", path + "/confirm", self.agent)
        self.call("POST", path + "/confirm", self.agent, 409)
        self.call("POST", path + "/cancel", self.student)
        self.call("POST", path + "/confirm", self.agent, 409)
        history = self.call("GET", self.calendar, self.student)[0]["history"]
        self.assertEqual([row["status"] for row in history], ["Demandée", "Confirmée", "Annulée"])
        for actor in [self.agent, self.student]:
            self.assertEqual(len(self.call("GET", "notifications", actor)), 3)
        self.assertEqual(self.call("GET", "notifications", self.other), [])
        self.call("POST", "rooms/bookings", self.other, 201, self.body)

    def test_simultaneous_overlaps_and_adjacent_slots(self):
        barrier = Barrier(2)

        def submit(actor):
            barrier.wait(timeout=5)
            return self.client.post("/api/rooms/bookings", headers=actor, json=self.body).status_code

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(submit, [self.student, self.other])), [201, 409])
        data = self.call("POST", "rooms/availability", self.colleague, data=self.slot)
        self.assertFalse(data[0]["available"])
        self.assertNotIn("owner_id", data[0])
        self.assertEqual(len(self.call("GET", self.calendar, self.agent)), 1)
        self.assertEqual(len(self.call("GET", "notifications", self.agent)), 1)
        self.call("POST", "rooms/bookings", self.student, 201,
                  {**self.body, "starts_at": self.slot["ends_at"], "ends_at": self.day + "T12:00"})
