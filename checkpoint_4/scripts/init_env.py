import os
from pathlib import Path
from secrets import token_hex

ROOT = Path(__file__).resolve().parents[1]
SECRETS = {"POSTGRES_PASSWORD", "JWT_SECRET_KEY", "ADMIN_PASSWORD", "ANALYST_PASSWORD"}


def initialize(directory: Path) -> None:
    template = (directory / ".env.example").read_text(encoding="utf-8")
    entries = []
    for line in template.splitlines():
        key = line.partition("=")[0]
        entries.append(f"{key}={token_hex(32)}" if key in SECRETS else line)
    path = directory / ".env"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write("\n".join(entries) + "\n")


if __name__ == "__main__":
    try:
        initialize(ROOT)
    except FileExistsError:
        raise SystemExit(".env уже существует") from None
