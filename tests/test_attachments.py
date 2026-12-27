import os
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from unittest.mock import patch
from urllib.parse import quote

import pikepdf
import psycopg
from PIL import Image

from backend.attachments import MAX_BYTES, MAX_FILES, purge_expired
from backend.database import connect
from backend.manage_auth import init_db
from campus_case import CampusCase


def sample(fmt):
    output = BytesIO()
    if fmt == "PDF":
        with pikepdf.Pdf.new() as pdf:
            pdf.add_blank_page()
            pdf.save(output)
    else:
        Image.new("RGB", (16, 16)).save(output, format=fmt)
    return output.getvalue()


class AttachmentTests(CampusCase):
    def setUp(self):
        super().setUp()
        config = patch.dict(os.environ, ATTACHMENT_RETENTION_DAYS="7")
        config.start()
        self.addCleanup(config.stop)
        self.request_id = self.submit()["id"]
        self.path = f"/api/requests/{self.request_id}/attachments"
        self.png = sample("PNG")

    def submitted_file(self, data=None, name="Reçu.png", mime="image/png"):
        result = self.submit_files([(name, self.png if data is None else data, mime)])
        self.assertEqual(result.status_code, 201, result.text)
        path = f"/api/requests/{result.json()['id']}/attachments"
        uid = self.client.get(path, headers=self.student).json()["files"][0]["id"]
        return path, uid

    def submit_files(self, files, actor=None, **values):
        fields = {"type_code": self.code, "description": "Demande avec pièces",
                  "file_count": str(len(files)), **values}
        return self.client.post("/api/requests/with-attachments",
                                headers=self.student if actor is None else actor,
                                data=fields, files=[("files", file) for file in files])

    def counts(self):
        with connect() as db:
            return db.execute(
                """SELECT (SELECT count(*) FROM campus_requests), (SELECT count(*) FROM request_history),
                          (SELECT count(*) FROM notifications), (SELECT count(*) FROM request_attachments),
                          (SELECT count(*) FROM attachment_events)"""
            ).fetchone()

    def test_submit_complete_request_with_files(self):
        pdf = sample("PDF")
        response = self.submit_files([("Reçu.png", self.png, "image/png"),
                                      ("Attestation.pdf", pdf, "application/pdf")])
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(self.counts(), (2, 2, 2, 2, 2))
        item = response.json()
        path = f"requests/{item['id']}/attachments"
        files = self.call("GET", path, self.agent)["files"]
        self.assertCountEqual([f["filename"] for f in files], ["Reçu.png", "Attestation.pdf"])
        self.call("GET", path, self.other, 404)
        self.assertIn(item["reference"], self.call("GET", "notifications", self.agent)[0]["message"])

    def test_invalid_batch_creates_nothing(self):
        valid = ("Reçu.png", self.png, "image/png")
        before = self.counts()
        for bad, status in [(("Faux.pdf", b"incorrect", "application/pdf"), 415),
                            (("../x.png", self.png, "image/png"), 422),
                            (("Grand.png", bytes(MAX_BYTES + 1), "image/png"), 413)]:
            self.assertEqual(self.submit_files([valid, bad]).status_code, status)
        self.assertEqual(self.submit_files([valid] * (MAX_FILES + 1)).status_code, 422)
        self.assertEqual(self.submit_files([valid], file_count="2").status_code, 422)
        self.assertEqual(self.submit_files([valid], description=" ").status_code, 422)
        self.assertEqual(self.submit_files([valid], type_code="inconnu").status_code, 422)
        self.assertEqual(self.counts(), before)

    def test_batch_access_and_disabled_retention(self):
        files = [("Reçu.png", self.png, "image/png")]
        for actor, status in (({}, 401), (self.agent, 403), (self.admin, 403)):
            self.assertEqual(self.submit_files(files, actor).status_code, status)
        with patch.dict(os.environ, ATTACHMENT_RETENTION_DAYS=""):
            self.assertIsNone(self.call("GET", "requests/attachments/policy", self.student)["retention_days"])
            self.assertEqual(self.submit_files(files).status_code, 503)
            self.assertEqual(self.submit()["status"], "Soumise")

    def test_second_file_failure_rolls_back_submission_and_notification(self):
        before = self.counts()
        with patch("backend.routes.attachments.audit", side_effect=[None, psycopg.OperationalError]):
            response = self.submit_files([("A.png", self.png, "image/png"), ("B.png", self.png, "image/png")])
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.counts(), before)

    def test_persistence_download_and_journal(self):
        for fmt, mime in (("PDF", "application/pdf"), ("PNG", "image/png"), ("JPEG", "image/jpeg")):
            data = sample(fmt)
            name = "Reçu été." + fmt.lower()
            base, uid = self.submitted_file(data, name, mime)
            init_db()
            path = base + "/" + uid
            for actor in (self.student, self.agent):
                row = self.client.get(base, headers=actor).json()["files"][0]
                self.assertEqual(row["filename"], name)
                self.assertEqual(row["size"], len(data))
                self.assertNotIn("content", row)
                response = self.client.get(path, headers=actor)
                self.assertEqual(response.content, data)
                self.assertEqual(response.headers["content-type"], mime)
                self.assertIn(quote(name), response.headers["content-disposition"])
                self.assertIn("no-store", response.headers["cache-control"])
                self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        with connect() as db:
            logs = db.execute("SELECT actor_id, action FROM attachment_events ORDER BY id").fetchall()
            self.assertEqual(logs, [(self.student_id, "upload"), (self.student_id, "download"),
                                    (self.agent_id, "download")] * 3)

    def test_request_scope_and_revocation(self):
        base, uid = self.submitted_file()
        path = base + "/" + uid
        with connect() as db:
            db.execute("UPDATE auth_users SET role = 'Enseignant' WHERE id = %s", (self.colleague_id,))
        for actor, code in (({}, 401), (self.admin, 403), (self.other, 404), (self.colleague, 403)):
            for route in (base, path):
                self.assertEqual(self.client.get(route, headers=actor).status_code, code)
        second = self.submit()["id"]
        for actor in (self.student, self.agent):
            response = self.client.get(f"/api/requests/{second}/attachments/{uid}", headers=actor)
            self.assertEqual(response.status_code, 404)
        with connect() as db:
            db.execute("DELETE FROM agent_request_permissions WHERE agent_id = %s", (self.agent_id,))
        for route in (base, path):
            self.assertEqual(self.client.get(route, headers=self.agent).status_code, 404)

    def test_rejects_disguised_and_malformed_files(self):
        before = self.counts()
        for name in ("../f.png", "a\\b.png", ".png", "NUL.png", "test.exe.png", "a\r\nb.png",
                     "a\u202eb.png", "x" * 117 + ".png"):
            with self.subTest(name=name):
                self.assertEqual(self.submit_files([(name, self.png, "image/png")]).status_code, 422)
        self.assertEqual(self.submit_files([("vide.png", b"", "image/png")]).status_code, 422)
        for content, name, mime in ((b"hello", "doc.txt", "text/plain"),
                                    (self.png, "f.png", "image/jpeg"),
                                    (sample("JPEG"), "f.png", "image/png"),
                                    (self.png + b"extra", "f.png", "image/png"),
                                    (b"%PDF-1.7\ninvalid\n%%EOF", "f.pdf", "application/pdf"),
                                    (self.png[:10] + self.png[-8:], "f.png", "image/png")):
            self.assertEqual(self.submit_files([(name, content, mime)]).status_code, 415)
        self.assertEqual(self.counts(), before)

    def test_size_limit_even_without_content_length(self):
        boundary = "upload"
        prefix = b'--upload\r\nContent-Disposition: form-data; name="files"; filename="test.png"\r\nContent-Type: image/png\r\n\r\n'
        body = iter([prefix] + [b"x" * 1024 * 1024] * 26)
        response = self.client.post("/api/requests/with-attachments", content=body,
                                    headers=self.student | {"Content-Type": "multipart/form-data; boundary=" + boundary})
        self.assertEqual(response.status_code, 413)

    def test_submitted_files_are_immutable_in_every_status(self):
        base, uid = self.submitted_file()
        for status in ("Soumise", "En cours", "En attente de précision", "Complétée", "Rejetée"):
            with self.subTest(status=status), connect() as db:
                db.execute("UPDATE campus_requests SET status = %s", (status,))
                db.commit()
                for path in (self.path, base):
                    self.assertEqual(self.client.post(path, headers=self.student, content=self.png).status_code, 405)
                for method in ("PUT", "DELETE"):
                    response = self.client.request(method, base + "/" + uid, headers=self.student)
                    self.assertEqual(response.status_code, 405)
                self.assertEqual(self.client.get(self.path, headers=self.student).json()["files"], [])
                for actor in (self.student, self.agent):
                    self.assertEqual(self.client.get(base + "/" + uid, headers=actor).content, self.png)

    def test_unconfigured_retention_blocks_upload_only(self):
        base, uid = self.submitted_file()
        path = base + "/" + uid
        for value in ("", "0", "-1", "invalide"):
            with patch.dict(os.environ, ATTACHMENT_RETENTION_DAYS=value):
                self.assertEqual(self.submit_files([("A.png", self.png, "image/png")]).status_code, 503)
                self.assertIsNone(self.call("GET", "requests/attachments/policy", self.student)["retention_days"])
                self.assertEqual(self.client.get(path, headers=self.agent).content, self.png)

    def test_expiry_blocks_access_before_physical_purge(self):
        base, uid = self.submitted_file()
        with connect() as db:
            db.execute("UPDATE request_attachments SET created_at=created_at-interval '8 days', "
                       "expires_at=expires_at-interval '8 days' WHERE id=%s", (uid,))
        for actor in (self.student, self.agent):
            self.assertEqual(self.client.get(base, headers=actor).json()["files"], [])
            self.assertEqual(self.client.get(base + "/" + uid, headers=actor).status_code, 404)
        self.assertEqual(purge_expired(), 1)
        self.assertEqual(purge_expired(), 0)
        with connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM request_attachments").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT action FROM attachment_events ORDER BY id").fetchall(),
                             [("upload",), ("purge",)])

    def test_simultaneous_late_uploads_are_rejected(self):
        before = self.counts()
        with ThreadPoolExecutor(2) as pool:
            results = pool.map(lambda _: self.client.post(self.path, headers=self.student, content=self.png), range(2))
            self.assertEqual([response.status_code for response in results], [405, 405])
        self.assertEqual(self.counts(), before)

    def test_failed_journal_rolls_back_file(self):
        before = self.counts()
        with patch("backend.routes.attachments.audit", side_effect=psycopg.OperationalError):
            self.assertEqual(self.submit_files([("A.png", self.png, "image/png")]).status_code, 503)
        self.assertEqual(self.counts(), before)
