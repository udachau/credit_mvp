import os
from pathlib import Path

import pytest

from app.core.config import ROOT
from scripts.init_env import SECRETS, initialize


def test_generate_env(tmp_path: Path) -> None:
    template = (ROOT / ".env.example").read_bytes()
    (tmp_path / ".env.example").write_bytes(template)
    initialize(tmp_path)
    path = tmp_path / ".env"
    fields = dict(s.split("=", 1) for s in path.read_text().splitlines())
    assert fields["POSTGRES_HOST"] == "db"
    assert len({fields[key] for key in SECRETS}) == len(SECRETS)
    assert all(len(bytes.fromhex(fields[key])) == 32 for key in SECRETS)
    if os.name == "posix":
        assert path.stat().st_mode & 0o077 == 0


def test_keep_existing_env(tmp_path: Path) -> None:
    (tmp_path / ".env.example").write_text("ADMIN_PASSWORD=\n")
    path = tmp_path / ".env"
    path.write_text("APP_ENV=test\n")
    with pytest.raises(FileExistsError):
        initialize(tmp_path)
    assert path.read_text() == "APP_ENV=test\n"


def test_upgrade_env(tmp_path: Path) -> None:
    (tmp_path / ".env.example").write_bytes((ROOT / ".env.example").read_bytes())
    path = tmp_path / ".env"
    old = b"POSTGRES_USER=credit_risk\r\nPOSTGRES_PASSWORD=original\r\nAPP_DB_USER=existing"
    path.write_bytes(old)
    initialize(tmp_path, upgrade=True)
    new = path.read_bytes()
    assert new.startswith(old + b"\n")
    assert new.count(b"APP_DB_USER=") == 1
    fields = dict(s.split("=", 1) for s in path.read_text().splitlines())
    assert fields["MIGRATOR_DB_USER"] == "credit_risk_migrator"
    passwords = [fields[f"{role}_DB_PASSWORD"] for role in ("MIGRATOR", "APP")]
    assert len(set(passwords)) == 2
    assert all(len(bytes.fromhex(password)) == 32 for password in passwords)
    initialize(tmp_path, upgrade=True)
    assert path.read_bytes() == new
