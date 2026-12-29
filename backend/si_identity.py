"""Résolution d’un sujet APRÈS vérification par le futur client OIDC.

Aucun appel réseau, aucune route, aucune création de session.
"""
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class VerifiedSubject:
    issuer: str
    subject: str


class Verifier(Protocol):
    def verify(self, code: str) -> VerifiedSubject: ...


def resolve(code: str, verifier: Verifier, issuer: str, mapping):
    subject = verifier.verify(code)
    if not issuer.startswith("https://") or subject.issuer != issuer or not subject.subject:
        raise ValueError("Source non reconnue")
    return mapping.get((issuer, subject.subject))
