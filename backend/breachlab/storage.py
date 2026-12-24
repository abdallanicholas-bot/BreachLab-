import sqlite3
from uuid import uuid4
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path

actor = ContextVar("actor", default="Local analyst")
MIGRATIONS = Path(__file__).with_name("migrations")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


@contextmanager
def database(path: Path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.create_function("current_actor", 0, actor.get)
    try:
        db.execute("PRAGMA foreign_keys = ON")
        with db:
            yield db
    finally:
        db.close()


def initialize(path: Path) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.touch(mode=0o600, exist_ok=True)
    scripts = sorted(MIGRATIONS.glob("*.sql"))
    with database(path) as db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version > len(scripts):
            raise RuntimeError("The workspace was created by a newer BreachLab version.")
        if version and version < len(scripts):
            folder = path.parent / "before-upgrade"
            folder.mkdir(mode=0o700, exist_ok=True)
            target = folder / f"schema-{version}-{uuid4().hex}.sqlite3"
            target.touch(mode=0o600, exist_ok=False)
            with database(target) as copy:
                db.backup(copy)
                if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("Backup verification failed. Upgrade cancelled.")
        for number, script in enumerate(scripts[version:], start=version + 1):
            if not script.name.startswith(f"{number:03}_"):
                raise RuntimeError("Unexpected migration sequence")
            sql = script.read_text(encoding="utf-8")
            db.executescript(f"BEGIN IMMEDIATE;\n{sql}\nPRAGMA user_version = {number};\nCOMMIT;")


def audit(db: sqlite3.Connection, action: str, target: str) -> None:
    db.execute(
        "INSERT INTO audit(created_at, action, target, actor) VALUES (?, ?, ?, current_actor())",
        (now(), action, target),
    )
