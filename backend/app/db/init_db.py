"""Creates and updates the database, then loads the questionnaire.

Run from the backend/ folder:  python -m app.db.init_db

Safe to run again: missing tables are created (Phase 3 adds matching_runs, roommate_groups and
roommate_group_members; Phase 4 adds rooms and room_assignments
and three columns on roommate_groups; Phase 5 adds roommate_agreements, agreement_participants,
agreement_versions and agreement_signatures; Phase 6 adds feedback_rounds, feedback_responses and
relocation_requests and creates the two feedback rounds, closed), the Phase 2 columns are added to an existing
`users` table (Stage 1 databases), and the questionnaire is inserted or updated.
Migrations with Alembic replace this script when the schema starts changing often.
"""

from sqlalchemy import inspect, text

import app.models  # noqa: F401  (registers the models on Base.metadata)
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.db.survey_seed import seed_survey
from app.services.feedback import seed_feedback_rounds
from app.models.matching import GroupStatus, RoommateGroup
from app.models.user import ROOM_TYPE_ENUM

# Columns added to `users` in Phase 2. IF NOT EXISTS makes each statement safe to repeat.
_USER_COLUMNS = [
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash VARCHAR(255)",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS room_preference room_type",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS room_preference_updated_at TIMESTAMP WITH TIME ZONE",
    # Gender rule (students share rooms only with the same gender).
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS gender VARCHAR(10)",
]


# Columns added to `roommate_groups` in Phase 4 (the room of an approved group, manual edits).
_GROUP_COLUMNS = [
    "ALTER TABLE roommate_groups ADD COLUMN IF NOT EXISTS room_id INTEGER REFERENCES rooms(id) ON DELETE SET NULL",
    "ALTER TABLE roommate_groups ADD COLUMN IF NOT EXISTS modified_at TIMESTAMP WITH TIME ZONE",
    "ALTER TABLE roommate_groups ADD COLUMN IF NOT EXISTS modified_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL",
    "CREATE INDEX IF NOT EXISTS ix_roommate_groups_room_id ON roommate_groups (room_id)",
    # Single rooms are given to one student without a roommate group.
    "ALTER TABLE room_assignments ALTER COLUMN group_id DROP NOT NULL",
]


def backfill_agreements(db) -> int:
    """Phase 5: gives every group approved before Phase 5 its Roommate Agreement. Safe to repeat."""
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    from app.services.agreement import sync_group

    groups = db.scalars(
        select(RoommateGroup)
        .where(RoommateGroup.status == GroupStatus.APPROVED)
        .options(selectinload(RoommateGroup.members))
    ).all()
    for group in groups:
        sync_group(db, group)
    db.commit()
    return len(groups)


def init_db() -> list[str]:
    """Creates missing tables, adds new columns, seeds the survey. Returns all table names."""
    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        ROOM_TYPE_ENUM.create(connection, checkfirst=True)
        for statement in _USER_COLUMNS + _GROUP_COLUMNS:
            connection.execute(text(statement))
    with SessionLocal() as db:
        seed_survey(db)
        backfill_agreements(db)
        seed_feedback_rounds(db)
    return sorted(inspect(engine).get_table_names())


if __name__ == "__main__":
    print("Tables in the database:", ", ".join(init_db()))
