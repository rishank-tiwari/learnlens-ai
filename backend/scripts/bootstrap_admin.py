"""Idempotent initial ADMIN provisioning & auditable role-promotion script.

Reads inputs strictly from CLI flags / environment variables (never hardcoded, never printed):
  Create new admin:
    INITIAL_ADMIN_EMAIL=... INITIAL_ADMIN_PASSWORD=... python scripts/bootstrap_admin.py

  Safely promote an existing verified account to ADMIN (revokes active sessions):
    python scripts/bootstrap_admin.py --promote-existing --email user@school.edu
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import sys

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.security import normalize_email
from app.db.session import SessionLocal
from app.models.user import ROLE_ADMIN, User
from app.services.auth_service import provision_admin_account, revoke_all_user_sessions


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision or promote a LearnLens AI ADMIN account.")
    parser.add_argument("--promote-existing", action="store_true", help="Promote an existing active account to ADMIN.")
    parser.add_argument("--email", default=None, help="Target email for --promote-existing.")
    args = parser.parse_args()

    if args.promote_existing:
        email = normalize_email(args.email or os.environ.get("INITIAL_ADMIN_EMAIL") or "")
        if not email:
            print("ERROR: --email or INITIAL_ADMIN_EMAIL is required for --promote-existing.", file=sys.stderr)
            return 1
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == email))
            if not user:
                print(f"ERROR: Account '{email}' not found.", file=sys.stderr)
                return 2
            if not user.is_active:
                print(f"ERROR: Account '{email}' is inactive; refusing promotion.", file=sys.stderr)
                return 2
            if user.role == ROLE_ADMIN:
                print(f"ALREADY_ADMIN: id={user.id} email={user.email} role={user.role}")
                return 0
            old_role = user.role
            user.role = ROLE_ADMIN
            user.updated_at = datetime.now(timezone.utc)
            db.commit()
            revoked = revoke_all_user_sessions(db, user.id)
            print(
                f"PROMOTED: id={user.id} email={user.email} "
                f"role={old_role}->{user.role} sessions_revoked={revoked} "
                f"at={user.updated_at.isoformat()}"
            )
        return 0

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
