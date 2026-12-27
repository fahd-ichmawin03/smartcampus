from backend.database import connect
from backend.manage_auth import init_db
from campus_case import CampusCase


class CourseTests(CampusCase):
    resource = {"title": "TD 1", "body": "Préparer les exercices.", "url": "https://example.org/td"}
    group = {"course": "Algorithmique", "name": "Groupe A"}

    def setUp(self):
        super().setUp()
        self.teacher, self.teacher_id = self.other, self.other_id
        with connect() as db:
            db.execute("TRUNCATE course_groups CASCADE")
            db.execute("UPDATE auth_users SET role = 'Enseignant' WHERE id = %s", (self.teacher_id,))
        self.a = self.call("POST", "admin/groups", self.admin, 201, self.group)["id"]
        self.b = self.call("POST", "admin/groups", self.admin, 201, self.group | {"name": "Groupe B"})["id"]
        self.path = f"groups/{self.a}/resources"
        self.member(self.teacher_id)
        self.member(self.student_id)

    def member(self, uid, method="PUT", status=204):
        self.call(method, f"admin/groups/{self.a}/members/{uid}", self.admin, status)

    def test_publication_and_migration(self):
        self.call("POST", self.path, self.teacher, 201, self.resource)
        init_db()
        for actor in (self.teacher, self.student):
            groups = self.call("GET", "groups", actor)
            self.assertEqual(groups, [dict(self.group, id=self.a, resource_count=1)])
            item, = self.call("GET", self.path, actor)
            self.assertEqual(item["url"], self.resource["url"])
            self.assertEqual(item["body"], self.resource["body"])
        dashboard = self.call("GET", "dashboard", self.teacher)
        self.assertEqual(dashboard["groups"], groups)
        self.assertEqual(dashboard["requests"], [])
        self.assertNotIn("accounts", dashboard)

    def test_forbidden_groups_and_role_boundaries(self):
        self.call("GET", "groups", {}, 401)
        for actor in (self.teacher, self.student, self.agent):
            self.call("GET", "admin/groups", actor, 403)
            self.call("PUT", f"admin/groups/{self.b}/members/{self.teacher_id}", actor, 403)
        for actor in (self.admin, self.agent):
            self.call("GET", "groups", actor, 403)
            self.call("GET", self.path, actor, 403)
        for actor in (self.admin, self.agent, self.student):
            self.call("POST", self.path, actor, 403, self.resource)
        for group in (self.b, self.b + 100):
            path = f"groups/{group}/resources"
            for actor in (self.teacher, self.student):
                self.call("GET", path, actor, 403)
            self.call("POST", path, self.teacher, 403, self.resource)
        self.call("GET", "admin/accounts", self.teacher, 403)
        self.call("GET", "announcements?mine=true", self.teacher, 403)

    def test_revocation_applies_to_author_and_reader(self):
        self.call("POST", self.path, self.teacher, 201, self.resource)
        for actor, uid in ((self.teacher, self.teacher_id), (self.student, self.student_id)):
            self.member(uid, "DELETE")
            self.assertEqual(self.call("GET", "groups", actor), [])
            self.call("GET", self.path, actor, 403)
        self.call("POST", self.path, self.teacher, 403, self.resource)
        self.assertEqual(self.call("GET", "dashboard", self.teacher)["groups"], [])

    def test_role_change_and_deactivation_clear_membership(self):
        for uid, role, active in ((self.teacher_id, "Étudiant", True), (self.student_id, "Étudiant", False)):
            self.call("PUT", f"admin/accounts/{uid}", self.admin, 204, {"role": role, "is_active": active})
        self.call("GET", self.path, self.teacher, 401)
        self.call("GET", self.path, self.student, 401)
        self.member(self.student_id, status=422)
        self.assertEqual(self.call("GET", "admin/groups", self.admin)[0]["members"], [])

    def test_assignment_and_resource_validation(self):
        self.member(self.teacher_id)
        self.member(self.admin_id, status=422)
        self.member(self.agent_id, status=422)
        self.call("POST", "admin/groups", self.admin, 409, self.group | {"name": " groupe a "})
        for change in ({"url": "http://example.org"}, {"url": "https://user@example.org"},
                       {"url": "javascript:void(0)"}, {"body": " "}, {"group_id": self.b}):
            self.call("POST", self.path, self.teacher, 422, self.resource | change)
        self.assertEqual(self.call("GET", self.path, self.teacher), [])

    def test_teacher_announcement_and_calendar_audience(self):
        category = self.call("POST", "announcements/categories", self.agent, 201, {"label": "Cours"})
        post = self.call("POST", "announcements", self.agent, 201, {
            "title": "Conseil", "body": "Réunion", "category_id": category["id"], "audience": ["Enseignant"],
        })
        self.call("POST", f"announcements/{post['id']}/publish", self.agent, 200, {"version": 1})
        self.assertEqual(len(self.call("GET", "announcements", self.teacher)), 1)
        self.assertEqual(self.call("GET", "announcements", self.student), [])
        self.assertEqual(self.call("GET", "dashboard", self.teacher)["unread_count"], 1)
        event = dict(title="Réunion", location="Salle A", kind="Événement", audience="Enseignant",
                     starts_at="2026-01-12T09:00", ends_at="2026-01-12T10:30")
        self.call("POST", "agenda", self.teacher, 403, event)
        self.call("POST", "agenda", self.admin, 201, event)
        period = "agenda?start=2026-01-01&end=2026-02-01"
        self.assertEqual(len(self.call("GET", period, self.teacher)["events"]), 1)
        self.assertEqual(self.call("GET", period, self.student)["events"], [])
