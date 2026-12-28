from unittest import TestCase
from unittest.mock import Mock
from backend.si_identity import resolve, VerifiedSubject


class IdentityTests(TestCase):
    def test_bound_subject(self):
        issuer = "https://identity.example.invalid"
        verifier = Mock()
        verifier.verify.return_value = VerifiedSubject(issuer, "student")
        self.assertEqual(resolve("code", verifier, issuer, {(issuer, "student"): 4}), 4)
        self.assertIsNone(resolve("code", verifier, issuer, {}))
        with self.assertRaises(ValueError):
            resolve("code", verifier, issuer + "/other", {})
        verifier.verify.side_effect = ValueError("Rejected")
        with self.assertRaises(ValueError):
            resolve("code", verifier, issuer, {})
