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

    def post(self, content=None, name="Justificatif.png", mime="image/png", actor=None):
        headers = self.student if actor is None else actor
        return self.client.post(self.path, headers=headers | {"Content-Type": mime, "X-Filename": quote(name)},
                                content=self.png if content is None else content)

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
            result = self.post(data, name, mime)
            self.assertEqual(result.status_code, 201, result.text)
            init_db()
            path = self.path + "/" + result.json()["id"]
            for actor in (self.student, self.agent):
                row = self.client.get(self.path, headers=actor).json()["files"][0]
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
        uid = self.post().json()["id"]
        path = self.path + "/" + uid
        with connect() as db:
            db.execute("UPDATE auth_users SET role = 'Enseignant' WHERE id = %s", (self.colleague_id,))
        for actor, code in (({}, 401), (self.admin, 403), (self.other, 404), (self.colleague, 403)):
            self.assertEqual(self.post(actor=actor).status_code, code)
            for route in (self.path, path):
                self.assertEqual(self.client.get(route, headers=actor).status_code, code)
        self.assertEqual(self.post(actor=self.agent).status_code, 403)
        second = self.submit()["id"]
        for actor in (self.student, self.agent):
            response = self.client.get(f"/api/requests/{second}/attachments/{uid}", headers=actor)
            self.assertEqual(response.status_code, 404)
        with connect() as db:
            db.execute("DELETE FROM agent_request_permissions WHERE agent_id = %s", (self.agent_id,))
        for route in (self.path, path):
            self.assertEqual(self.client.get(route, headers=self.agent).status_code, 404)

    def test_rejects_disguised_and_malformed_files(self):
        for name in ("../f.png", "a\\b.png", ".png", "NUL.png", "test.exe.png", "a\r\nb.png",
                     "a\u202eb.png", "x" * 117 + ".png"):
            with self.subTest(name=name):
                self.assertEqual(self.post(name=name).status_code, 422)
        self.assertEqual(self.post(b"").status_code, 422)
        for content, name, mime in ((b"hello", "doc.txt", "text/plain"),
                                    (self.png, "f.png", "image/jpeg"),
                                    (sample("JPEG"), "f.png", "image/png"),
                                    (self.png + b"extra", "f.png", "image/png"),
                                    (b"%PDF-1.7\ninvalid\n%%EOF", "f.pdf", "application/pdf"),
                                    (self.png[:10] + self.png[-8:], "f.png", "image/png")):
            self.assertEqual(self.post(content, name, mime).status_code, 415)
        self.assertEqual(self.client.get(self.path, headers=self.student).json()["files"], [])

    def test_size_limit_even_without_content_length(self):
        oversized = b"x" * (MAX_BYTES + 1)
        self.assertEqual(self.post(oversized).status_code, 413)
        self.assertEqual(self.post(iter([oversized[:-1], oversized[-1:]])).status_code, 413)

    def test_closed_request_preserves_downloads(self):
        path = self.path + "/" + self.post().json()["id"]
        with connect() as db:
            db.execute("UPDATE campus_requests SET status = 'Complétée' WHERE id = %s", (self.request_id,))
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(self.client.get(path, headers=self.student).content, self.png)

    def test_unconfigured_retention_blocks_upload_only(self):
        path = self.path + "/" + self.post().json()["id"]
        for value in ("", "0", "-1", "invalide"):
            with patch.dict(os.environ, ATTACHMENT_RETENTION_DAYS=value):
                self.assertEqual(self.post().status_code, 503)
                self.assertIsNone(self.client.get(self.path, headers=self.student).json()["retention_days"])
                self.assertEqual(self.client.get(path, headers=self.agent).content, self.png)

    def test_expiry_blocks_access_before_physical_purge(self):
        uid = self.post().json()["id"]
        with connect() as db:
            db.execute("UPDATE request_attachments SET created_at=created_at-interval '8 days', "
                       "expires_at=expires_at-interval '8 days' WHERE id=%s", (uid,))
        for actor in (self.student, self.agent):
            self.assertEqual(self.client.get(self.path, headers=actor).json()["files"], [])
            self.assertEqual(self.client.get(self.path + "/" + uid, headers=actor).status_code, 404)
        self.assertEqual(purge_expired(), 1)
        self.assertEqual(purge_expired(), 0)
        with connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM request_attachments").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT action FROM attachment_events ORDER BY id").fetchall(),
                             [("upload",), ("purge",)])

    def test_quota_serializes_parallel_uploads(self):
        for _ in range(MAX_FILES - 1):
            self.assertEqual(self.post().status_code, 201)
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(lambda _: self.post().status_code, range(2))), [201, 409])

    def test_failed_journal_rolls_back_file(self):
        with patch("backend.routes.attachments.audit", side_effect=psycopg.OperationalError):
            self.assertEqual(self.post().status_code, 503)
        self.assertEqual(self.client.get(self.path, headers=self.student).json()["files"], [])
