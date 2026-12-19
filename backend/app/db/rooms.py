"""Shows the room list and changes empty rooms (terminal only, not on the website).

Run from the backend/ folder, with DATABASE_URL pointing at the database:
    python -m app.db.rooms --list                     # every room, who is in it, and how many rooms each type needs
    python -m app.db.rooms --set-capacity 12 2        # room id 12 becomes a 2-person room
    python -m app.db.rooms --delete 13 [--delete 14]  # remove empty rooms

To add rooms: python -m app.db.rooms_seed --building "Jastar City, Block A" --floor 2 --numbers 207-212 --capacity 2

A room is changed or removed only when nobody lives in it and no approved group is placed there,
so rooms of already approved pairs and groups always stay as they are.
"""

import argparse
import math
import sys
from collections import Counter

from sqlalchemy import func, select

import app.models  # noqa: F401
from app.db.session import SessionLocal
from app.models.matching import RoommateGroup
from app.models.room import Room, RoomAssignment
from app.models.user import RoomType, User, UserRole

TYPE_BY_CAPACITY = {room_type.capacity: room_type.value for room_type in RoomType}


def _occupancy(db) -> dict[int, int]:
    return dict(db.execute(select(RoomAssignment.room_id, func.count()).group_by(RoomAssignment.room_id)).all())


def _groups_by_room(db) -> Counter:
    rows = db.execute(select(RoommateGroup.room_id).where(RoommateGroup.room_id.is_not(None))).scalars()
    return Counter(rows)


def list_rooms() -> None:
    with SessionLocal() as db:
        rooms = db.scalars(select(Room).order_by(Room.building, Room.number)).all()
        occupied = _occupancy(db)
        groups = _groups_by_room(db)
        students = db.execute(
            select(User.room_preference, User.gender).where(User.role == UserRole.STUDENT, User.room_preference.is_not(None))
        ).all()

    print(f"{len(rooms)} rooms")
    for room in rooms:
        used = occupied.get(room.id, 0)
        state = "EMPTY" if used == 0 and not groups.get(room.id) else f"{used}/{room.capacity} taken (locked)"
        print(f"{room.id:>4}  {room.building:<25} {room.number:<6} {TYPE_BY_CAPACITY[room.capacity]:<7} {state}")

    have = Counter(room.capacity for room in rooms)
    want = Counter((preference, gender or "?") for preference, gender in students)
    print("\nRooms by type: have / needed for the students who chose that type (rooms are single-gender)")
    for room_type in RoomType:
        per_gender = {g: n for (t, g), n in want.items() if t == room_type}
        needed = sum(math.ceil(n / room_type.capacity) for n in per_gender.values())
        detail = ", ".join(f"{n} {g}" for g, n in sorted(per_gender.items())) or "no students"
        print(f"  {room_type.value:<7} have {have.get(room_type.capacity, 0):>3}   need {needed:>3}   ({detail})")


def _empty_room(db, room_id: int) -> Room | None:
    room = db.scalar(select(Room).where(Room.id == room_id).with_for_update())
    if room is None:
        print(f"Not found: no room with id {room_id}. See python -m app.db.rooms --list", file=sys.stderr)
        return None
    if _occupancy(db).get(room.id, 0) or _groups_by_room(db).get(room.id):
        print(f"Not changed: room {room.number} ({room.building}) is used by students or an approved group.", file=sys.stderr)
        return None
    return room


def set_capacity(room_id: int, capacity: int) -> int:
    with SessionLocal() as db:
        room = _empty_room(db, room_id)
        if room is None:
            return 1
        old = room.capacity
        room.capacity = capacity
        db.commit()
        print(f"Room {room.number} ({room.building}): {TYPE_BY_CAPACITY[old]} -> {TYPE_BY_CAPACITY[capacity]}")
    return 0


def delete(room_ids: list[int]) -> int:
    failed = 0
    for room_id in room_ids:
        with SessionLocal() as db:
            room = _empty_room(db, room_id)
            if room is None:
                failed += 1
                continue
            label = f"{room.number} ({room.building})"
            db.delete(room)
            db.commit()
        print(f"Deleted room {label}.")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="Show all rooms and how many of each type are needed.")
    parser.add_argument("--set-capacity", nargs=2, type=int, metavar=("ROOM_ID", "PLACES"), help="e.g. --set-capacity 12 2")
    parser.add_argument("--delete", action="append", type=int, default=[], metavar="ROOM_ID", help="Empty room to remove.")
    args = parser.parse_args()
    if args.set_capacity:
        room_id, places = args.set_capacity
        if places not in TYPE_BY_CAPACITY:
            parser.error("PLACES must be 1, 2, 3 or 4")
        return set_capacity(room_id, places)
    if args.delete:
        return delete(args.delete)
    list_rooms()
    return 0


if __name__ == "__main__":
    sys.exit(main())
