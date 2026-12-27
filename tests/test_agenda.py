from datetime import datetime, timezone

from icalendar import Calendar

from backend.database import connect
from backend.manage_auth import init_db
from backend.seed_agenda import SAMPLES, seed
from campus_case import CampusCase


class AgendaTests(CampusCase):
    period = "start=2026-01-01&end=2026-02-01"
    entry = dict(title="Mathématiques", location="Amphi A", kind="Cours", audience="Campus",
                 starts_at="2026-01-12T09:00", ends_at="2026-01-12T10:30")

    def create(self, **changes):
        return self.call("POST", "agenda", self.admin, 201, self.entry | changes)

    def events(self, actor, extra=""):
        result = self.call("GET", "agenda?" + self.period + extra, actor)
        self.assertTrue(result["demo"])
        self.assertEqual(result["timezone"], "Africa/Casablanca")
        return result["events"]

    def export(self, actor, extra=""):
        response = self.client.get("/api/agenda/export.ics?" + self.period + extra, headers=actor)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertIn("text/calendar", response.headers["content-type"])
        return Calendar.from_ical(response.content).walk("VEVENT")

    def test_session_empty_and_bounds(self):
        for route in ("agenda?", "agenda/export.ics?"):
            self.call("GET", route + self.period, {}, 401)
            self.call("GET", route + "start=2026-01-01&end=2027-01-01", self.student, 422)
        self.assertEqual(self.events(self.student), [])
        self.assertEqual(self.export(self.admin), [])
        self.call("GET", "agenda?start=2026-01-01&end=2026-01-01", self.admin, 422)
        self.call("GET", "agenda?" + self.period + "&kind=Autre", self.student, 422)

    def test_private_hidden_from_other_admin_and_ics(self):
        with connect() as db:
            db.execute("UPDATE auth_users SET role = 'Administrateur' WHERE id = %s", (self.other_id,))
        private = self.create(audience="Privé")
        for actor in (self.agent, self.student, self.other):
            self.assertEqual(self.events(actor), [])
            self.assertEqual(self.export(actor, "&audience=Privé"), [])
        self.assertEqual(self.events(self.admin)[0]["id"], private["id"])
        self.assertEqual(str(self.export(self.admin)[0]["class"]), "PRIVATE")
        self.call("PUT", "agenda/" + private["id"], self.other, 404, self.entry | {"version": 1})

    def test_write_permissions_and_stale_update(self):
        entry = self.create()
        path = "agenda/" + entry["id"]
        edited = self.entry | {"version": 1, "title": "Reprogrammé", "audience": "Privé"}
        for actor in (self.agent, self.student):
            self.call("POST", "agenda", actor, 403, self.entry)
            self.call("PUT", path, actor, 403, edited)
            self.assertFalse(self.events(actor)[0]["editable"])
        self.assertTrue(self.events(self.admin)[0]["editable"])
        self.assertEqual(self.call("PUT", path, self.admin, 200, edited)["version"], 2)
        self.call("PUT", path, self.admin, 409, edited)
        self.assertEqual(self.events(self.student), [])
        self.assertEqual(self.export(self.student), [])
        self.assertEqual(self.events(self.admin)[0]["title"], "Reprogrammé")

    def test_audience_and_combined_filters_match_export(self):
        self.create(title="Visite", kind="Événement")
        exam = self.create(audience="Étudiant", kind="Examen", title="Statistiques")
        self.create(audience="Agent administratif", title="Accueil")
        self.assertEqual(len(self.events(self.student)), 2)
        self.assertEqual(len(self.events(self.agent)), 2)
        self.assertEqual(len(self.events(self.admin)), 3)
        filters = "&kind=Examen&audience=Étudiant&q=AMPHI"
        self.assertEqual([e["id"] for e in self.events(self.student, filters)], [exam["id"]])
        self.assertEqual(len(self.export(self.student, filters)), 1)
        self.assertEqual(self.export(self.agent, filters), [])
        self.assertEqual(self.events(self.student, "&q=accueil"), [])
        self.assertEqual(self.events(self.student, "&q=STAT")[0]["id"], exam["id"])

    def test_audience_follows_current_role_even_for_former_admin(self):
        for audience in ("Campus", "Étudiant", "Agent administratif", "Administrateur", "Privé"):
            self.create(audience=audience)
        with connect() as db:
            db.execute("UPDATE auth_users SET role = 'Étudiant' WHERE id = %s", (self.admin_id,))
        for actor, role in ((self.student, "Étudiant"), (self.admin, "Étudiant"),
                            (self.agent, "Agent administratif")):
            with self.subTest(role=role):
                self.assertCountEqual([e["audience"] for e in self.events(actor)], ["Campus", role])
                self.assertEqual(len(self.export(actor)), 2)
                for hidden in ("Agent administratif", "Administrateur", "Privé", "Étudiant"):
                    if hidden != role:
                        self.assertEqual(self.events(actor, "&audience=" + hidden), [])
                        self.assertEqual(self.export(actor, "&audience=" + hidden), [])

    def test_overlap_half_open_and_ics_utc(self):
        self.create(starts_at="2025-12-31T23:00", ends_at="2026-01-01T00:00")
        self.create(starts_at="2026-02-01T00:00", ends_at="2026-02-01T01:00")
        self.create(starts_at="2025-12-31T22:00", ends_at="2026-01-01T03:00")
        title = "Atelier, bilan ; " + "é" * 80
        entry = self.create(title=title)
        self.assertEqual(len(self.events(self.agent)), 2)
        event = self.export(self.student)[1]
        self.assertEqual(str(event["uid"]), entry["id"] + "@smartcampus")
        self.assertEqual(str(event["summary"]), "[Démo] Cours · " + title)
        self.assertEqual(event.decoded("dtstart"), datetime(2026, 1, 12, 8, tzinfo=timezone.utc))
        self.assertEqual(event.decoded("dtend"), datetime(2026, 1, 12, 9, 30, tzinfo=timezone.utc))

    def test_invalid_time_and_payload(self):
        for changes in ({"ends_at": self.entry["starts_at"]}, {"starts_at": "2026-01-12T12:00"},
                        {"starts_at": "2026-01-12T09:00Z"}, {"title": " "}, {"audience": "Tout"},
                        {"title": "Cours\r\nEND:VEVENT"}, {"creator_id": self.agent_id},
                        {"starts_at": "2026-02-15T02:30", "ends_at": "2026-02-15T04:30"},
                        {"starts_at": "2026-03-22T02:30", "ends_at": "2026-03-22T04:30"}):
            with self.subTest(changes=changes):
                self.call("POST", "agenda", self.admin, 422, self.entry | changes)
        self.assertEqual(self.events(self.admin), [])

    def test_optional_demo_is_repeatable(self):
        with self.assertRaises(ValueError):
            seed("student@example.org")
        seed("admin@example.org")
        init_db()
        seed("admin@example.org")
        with connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM agenda_events").fetchone()[0], len(SAMPLES))
