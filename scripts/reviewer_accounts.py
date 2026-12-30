"""Make and manage merchant desk reviewer accounts, on the server. The API has no sign-up.

    python scripts/reviewer_accounts.py add asha "Asha Rao"     # asks for the password twice
    python scripts/reviewer_accounts.py password asha            # new password; signs every session out
    python scripts/reviewer_accounts.py disable asha             # signs every session out, for good

Uses REVIEWBOUND_DATABASE_URL and the server's Test Mode scope settings. The password is read without
showing it and is never printed or written anywhere but its scrypt hash.
"""

from __future__ import annotations

from getpass import getpass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.config import TestModeSettings  # noqa: E402
from api.services.reviewer_auth import MIN_PASSWORD, ReviewerAuthService  # noqa: E402


def _password() -> str:
    first = getpass(f"Password ({MIN_PASSWORD} characters or more): ")
    if first != getpass("Same password again: "):
        raise SystemExit("the two passwords differ")
    return first


def main(words: list[str]) -> int:
    if len(words) < 2 or words[0] not in ("add", "password", "disable") or (words[0] == "add" and len(words) != 3):
        print(__doc__)
        return 2
    service = ReviewerAuthService(None, TestModeSettings.from_environment())
    try:
        if words[0] == "add":
            made = service.create(words[1], words[2], _password())
            print(f"added {made.username}")
        elif words[0] == "password":
            service.set_password(words[1], _password())
            print(f"password changed for {words[1]}; every session signed out")
        else:
            service.disable(words[1])
            print(f"disabled {words[1]}; every session signed out")
    except ValueError as error:
        print(f"refused: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
