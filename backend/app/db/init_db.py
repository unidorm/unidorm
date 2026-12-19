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


# The rooms the Housing Office uses in the pilot: places per room -> number of rooms.
ROOM_LAYOUT = {1: 2, 2: 8, 3: 4, 4: 2}


def fit_room_layout(db) -> list[str]:
    """Brings the room list to ROOM_LAYOUT by changing the type of empty rooms (one-time, safe to repeat).

    A room where someone lives or that an approved group holds is never changed. Rooms of a type with
    too many rooms are changed into a type with too few, highest room number first. Once the layout is
    reached it is remembered, so rooms added later on the Rooms page are left alone.
    """
    from collections import Counter

    from sqlalchemy import select

    from app.models.room import Room, RoomAssignment

    if db.execute(text("SELECT 1 FROM app_steps WHERE name = 'room_layout_2026_12_19'")).first():
        return []
    rooms = db.scalars(select(Room)).all()
    if not rooms:
        return []  # a new database: python -m app.db.rooms_seed creates this layout
    used = set(db.scalars(select(RoomAssignment.room_id))) | set(
        db.scalars(select(RoommateGroup.room_id).where(RoommateGroup.room_id.is_not(None)))
    )
    have = Counter(room.capacity for room in rooms)
    changes = []
    for capacity, wanted in ROOM_LAYOUT.items():
        while have[capacity] < wanted:
            spare = sorted(
                (r for r in rooms if r.id not in used and have[r.capacity] > ROOM_LAYOUT.get(r.capacity, 0)),
                key=lambda r: (r.building, int(r.number) if r.number.isdigit() else 0),
                reverse=True,
            )
            if not spare:
                break
            room = spare[0]
            changes.append(f"{room.building} {room.number}: {room.capacity} -> {capacity} places")
            have[room.capacity] -= 1
            have[capacity] += 1
            room.capacity = capacity
    if all(have[c] == n for c, n in ROOM_LAYOUT.items()):
        db.execute(text("INSERT INTO app_steps (name) VALUES ('room_layout_2026_12_19')"))
    db.commit()
    return changes


def init_db() -> list[str]:
    """Creates missing tables, adds new columns, seeds the survey. Returns all table names."""
    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        ROOM_TYPE_ENUM.create(connection, checkfirst=True)
        for statement in _USER_COLUMNS + _GROUP_COLUMNS:
            connection.execute(text(statement))
        # One-time data changes that must not run again once done.
        connection.execute(
            text("CREATE TABLE IF NOT EXISTS app_steps (name VARCHAR(100) PRIMARY KEY, done_at TIMESTAMPTZ DEFAULT now())")
        )
    with SessionLocal() as db:
        seed_survey(db)
        backfill_agreements(db)
        seed_feedback_rounds(db)
        for change in fit_room_layout(db):
            print("Room changed:", change)
    return sorted(inspect(engine).get_table_names())


if __name__ == "__main__":
    print("Tables in the database:", ", ".join(init_db()))
