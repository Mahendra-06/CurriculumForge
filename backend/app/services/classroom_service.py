import secrets

from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from app.models import Classroom, User


def migrate_classrooms_multi_owner(engine: Engine) -> None:
    """Drop legacy UNIQUE(owner_id) on SQLite classrooms table if present so users can create multiple classrooms."""
    if not str(engine.url).startswith("sqlite"):
        return
    with engine.begin() as conn:
        ddl = conn.execute(
            text("SELECT sql FROM sqlite_master WHERE type='table' AND name='classrooms'")
        ).scalar()
        need_table_rebuild = False
        if ddl:
            if "UNIQUE (owner_id)" in ddl or "UNIQUE(owner_id)" in ddl:
                need_table_rebuild = True
            else:
                indexes = conn.execute(text("PRAGMA index_list('classrooms')")).fetchall()
                for idx in indexes:
                    if idx[2] == 1:
                        cols = conn.execute(text(f"PRAGMA index_info('{idx[1]}')")).fetchall()
                        if len(cols) == 1 and cols[0][2] == "owner_id":
                            need_table_rebuild = True
                            break

        if need_table_rebuild:
            conn.execute(text("PRAGMA foreign_keys=OFF"))
            conn.execute(
                text(
                    """
                    CREATE TABLE classrooms_new (
                        id VARCHAR(36) NOT NULL PRIMARY KEY,
                        owner_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        name VARCHAR(255) NOT NULL,
                        description TEXT NOT NULL,
                        invite_token VARCHAR(128) NOT NULL UNIQUE,
                        created_at DATETIME NOT NULL
                    )
                    """
                )
            )
            conn.execute(
                text(
                    "INSERT INTO classrooms_new (id, owner_id, name, description, invite_token, created_at) "
                    "SELECT id, owner_id, name, description, invite_token, created_at FROM classrooms"
                )
            )
            conn.execute(text("DROP TABLE classrooms"))
            conn.execute(text("ALTER TABLE classrooms_new RENAME TO classrooms"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_classrooms_owner_id ON classrooms (owner_id)"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_classrooms_invite_token ON classrooms (invite_token)"))
            conn.execute(text("PRAGMA foreign_keys=ON"))

        cols = [row[1] for row in conn.execute(text("PRAGMA table_info('classroom_students')")).fetchall()]
        if cols and "password_hash" not in cols:
            conn.execute(text("ALTER TABLE classroom_students ADD COLUMN password_hash VARCHAR(255) NOT NULL DEFAULT ''"))


def ensure_user_classroom(db: Session, user_id: str) -> Classroom | None:
    """Create a default Classroom for the educator if they do not have one yet."""
    existing = db.scalar(select(Classroom).where(Classroom.owner_id == user_id))
    if existing is not None:
        return existing
    user = db.get(User, user_id)
    if user is None:
        return None
    classroom = Classroom(
        owner_id=user.id,
        name=f"{user.name}'s Classroom",
        description="Shared learning space for your generated courses, files, and invited students.",
        invite_token=secrets.token_urlsafe(18),
    )
    db.add(classroom)
    db.flush()
    return classroom
