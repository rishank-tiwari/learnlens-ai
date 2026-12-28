"""Idempotent initial ADMIN provisioning script.

Reads credentials strictly from environment variables (never hardcoded, never printed):
  INITIAL_ADMIN_EMAIL
  INITIAL_ADMIN_PASSWORD
  INITIAL_ADMIN_NAME (optional)

Usage (PowerShell):
  $env:INITIAL_ADMIN_EMAIL="admin@school.example"
  $env:INITIAL_ADMIN_PASSWORD="..."
  .\.venv\Scripts\python.exe scripts\bootstrap_admin.py
"""

from __future__ import annotations

import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal
from app.services.auth_service import provision_admin_account


def main() -> int:
    email = (os.environ.get("INITIAL_ADMIN_EMAIL") or "").strip()
    password = os.environ.get("INITIAL_ADMIN_PASSWORD") or ""
    full_name = (os.environ.get("INITIAL_ADMIN_NAME") or "LearnLens Administrator").strip()

    if not email or not password:
        print("ERROR: INITIAL_ADMIN_EMAIL and INITIAL_ADMIN_PASSWORD must be set.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        admin, created = provision_admin_account(
            db,
            full_name=full_name,
            email=email,
            password=password,
        )
        state = "CREATED" if created else "ALREADY_EXISTS"
        print(f"{state}: admin account id={admin.id} email={admin.email} role={admin.role}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
