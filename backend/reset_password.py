"""Gives an account a new password: python backend/reset_password.py you@example.com"""

import secrets
import sys

from auth import hash_password
from config import settings
from database import connect


def reset_password(email: str) -> str:
    password = secrets.token_urlsafe(9)
    with connect() as conn:
        user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if not user:
            emails = [row["email"] for row in conn.execute("SELECT email FROM users")]
            raise SystemExit(f"No account with this email. There are: {', '.join(emails)}")
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(password), user["id"])
        )
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
    return password


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    if not settings.database_path.exists():
        raise SystemExit(f"There is no database in {settings.data_dir}")
    print("New password:", reset_password(sys.argv[1]))
