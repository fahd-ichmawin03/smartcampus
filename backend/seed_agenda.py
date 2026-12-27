"""Optional fixtures for an isolated SmartCampus demonstration database."""
import argparse
from datetime import datetime, timedelta
from uuid import NAMESPACE_URL, uuid5

from .auth import Role, normalize_email
from .database import connect
from .routes.agenda import CAMPUS

# Day of the week (Monday = 0), hour, duration in minutes, type, title, venue, audience.
SAMPLES = [
    (0, 9, 90, "Cours", "Bases de données", "Salle B12", "Étudiant"),
    (1, 14, 120, "Examen", "Algorithmique", "Amphi A", "Étudiant"),
    (2, 10, 60, "Événement", "Forum des associations", "Parvis", "Campus"),
    (3, 8, 90, "Cours", "Réseaux", "Labo 2", "Étudiant"),
    (3, 15, 60, "Événement", "Accueil des étudiants", "Hall central", "Agent administratif"),
    (4, 11, 60, "Événement", "Atelier orientation", "Bibliothèque", "Campus"),
    (5, 10, 30, "Événement", "Préparation du planning", "Bureau 4", "Privé"),
    (6, 16, 60, "Événement", "Visite du campus", "Entrée principale", "Campus"),
]


def seed(email):
    today = datetime.now(CAMPUS).date()
    monday = today - timedelta(days=today.weekday())
    with connect() as db:
        owner = db.execute("SELECT id FROM auth_users WHERE email = %s AND role = %s AND is_active FOR SHARE",
                           (normalize_email(email), Role.ADMIN.value)).fetchone()
        if not owner:
            raise ValueError("Indiquez un administrateur actif de la base de démonstration.")
        for day, hour, minutes, kind, title, location, audience in SAMPLES:
            start = datetime.combine(monday + timedelta(days=day), datetime.min.time(), CAMPUS).replace(hour=hour)
            uid = uuid5(NAMESPACE_URL, f"smartcampus-demo/{monday}/{title}")
            db.execute(
                """INSERT INTO agenda_events(id, creator_id, title, kind, location, audience, starts_at, ends_at)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING""",
                (uid, owner[0], title, kind, location, audience, start, start + timedelta(minutes=minutes)),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("admin_email")
    args = parser.parse_args()
    try:
        seed(args.admin_email)
    except ValueError as error:
        parser.error(str(error))
