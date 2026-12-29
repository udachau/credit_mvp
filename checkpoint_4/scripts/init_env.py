import argparse
import os
import re
from pathlib import Path
from secrets import token_hex
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
ROLE_KEYS = {"MIGRATOR_DB_USER", "MIGRATOR_DB_PASSWORD", "APP_DB_USER", "APP_DB_PASSWORD"}
SECRETS = {
    "POSTGRES_PASSWORD",
    "JWT_SECRET_KEY",
    "ADMIN_PASSWORD",
    "ANALYST_PASSWORD",
    "MIGRATOR_DB_PASSWORD",
    "APP_DB_PASSWORD",
}


def initialize(directory: Path, *, upgrade: bool = False) -> None:
    path = directory / ".env"
    template = (directory / ".env.example").read_text(encoding="utf-8")
    original = path.read_bytes() if upgrade and path.exists() else None
    known = set()
    if original is not None:
        known = set(
            re.findall(
                r"(?m)^[ \t]*(?:export[ \t]+)?(\w+)[ \t]*=",
                original.decode("utf-8-sig"),
            )
        )
    entries = []
    for line in template.splitlines():
        key = line.partition("=")[0]
        if original is not None and (key not in ROLE_KEYS or key in known):
            continue
        entries.append(f"{key}={token_hex(32)}" if key in SECRETS else line)
    if not entries:
        return
    addition = ("\n".join(entries) + "\n").encode()
    if original is None:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(addition)
        return
    with NamedTemporaryFile(dir=directory, delete=False) as temp:
        temp.write(original + (b"" if original.endswith(b"\n") else b"\n") + addition)
    try:
        if path.read_bytes() != original:
            raise RuntimeError(".env изменился во время обновления")
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--upgrade", action="store_true")
    try:
        initialize(ROOT, upgrade=parser.parse_args().upgrade)
    except FileExistsError:
        raise SystemExit(".env уже существует") from None
