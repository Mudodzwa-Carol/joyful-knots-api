"""Run once to create your admin login:  python create_admin.py"""
import getpass
import os

import psycopg
from dotenv import load_dotenv

from app.auth import password_hash

load_dotenv()

email = input("Admin email: ").strip().lower()
password = getpass.getpass("Password (min 12 characters, hidden as you type): ")
if len(password) < 12:
    raise SystemExit("Password too short.")

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    conn.execute(
        "INSERT INTO admins (email, password_hash) VALUES (%s, %s)",
        (email, password_hash.hash(password)),
    )
print(f"Admin {email} created.")
