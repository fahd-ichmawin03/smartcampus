import argparse
from getpass import getpass
from pathlib import Path

import psycopg

from .auth import Role, hash_password, normalize_email
from .database import DatabaseNotConfigured, connect


def init_db():
    schema = Path(__file__).with_name("auth_schema.sql").read_text(encoding="utf-8")
    with connect() as db:
        db.execute("SELECT pg_advisory_xact_lock(6214431355159042701)")
        db.execute(schema)
        for migration in sorted(Path(__file__).with_name("migrations").glob("*.sql")):
            db.execute(migration.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-db")
    create_user = commands.add_parser("create-user")
    create_user.add_argument("email")
    create_user.add_argument("--role", choices=[role.value for role in Role], default=Role.STUDENT.value)
    args = parser.parse_args()
    try:
        if args.command == "init-db":
            init_db()
            return
        password = getpass("Mot de passe : ")
        if not 12 <= len(password) <= 1024 or password != getpass("Confirmez le mot de passe : "):
            parser.error("Saisissez deux mots de passe identiques de 12 à 1024 caractères.")
        # Exclude the password from any command-line validation errors.
        email = normalize_email(args.email)
        if not 1 <= len(email) <= 254 or "@" not in email or "\x00" in email:
            parser.error("Adresse e-mail invalide.")
        with connect() as db:
            db.execute(
                "INSERT INTO auth_users (email, password_hash, role) VALUES (%s, %s, %s)",
                (email, hash_password(password), args.role),
            )
    except psycopg.errors.UniqueViolation:
        parser.exit(1, "Un compte existe déjà pour cet e-mail.\n")
    except (DatabaseNotConfigured, psycopg.Error):
        parser.exit(1, "Opération PostgreSQL impossible. Vérifiez la configuration et le schéma.\n")


if __name__ == "__main__":
    main()
