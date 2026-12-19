"""Adds dormitory rooms so the Housing Office can place approved groups.

    python -m app.db.rooms_seed                       # the default Jastar City layout below
    python -m app.db.rooms_seed --building "Block C" --floor 3 --numbers 301-310 --capacity 2

Existing rooms (same building and number) are left as they are, so it is safe to run again.
Rooms can also be added one by one on the Rooms page of the Housing Manager Portal.
"""

import argparse

from sqlalchemy import select

import app.models  # noqa: F401
from app.db.session import SessionLocal
from app.models.room import Room

# building, floor, room numbers, capacity
DEFAULT_LAYOUT: list[tuple[str, int, range, int]] = [
    ("Jastar City, Block A", 2, range(201, 207), 2),
    ("Jastar City, Block A", 3, range(301, 306), 3),
    ("Jastar City, Block B", 2, range(201, 202), 4),
    ("Jastar City, Block B", 2, range(202, 205), 2),
    ("Jastar City, Block B", 3, range(301, 306), 1),
]


def add_rooms(layout: list[tuple[str, int, range, int]]) -> int:
    added = 0
    with SessionLocal() as db:
        existing = set(db.execute(select(Room.building, Room.number)).all())
        for building, floor, numbers, capacity in layout:
            for number in numbers:
                if (building, str(number)) in existing:
                    continue
                db.add(Room(building=building, number=str(number), floor=floor, capacity=capacity))
                added += 1
        db.commit()
    return added


def _numbers(text: str) -> range:
    first, _, last = text.partition("-")
    return range(int(first), int(last or first) + 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--building")
    parser.add_argument("--floor", type=int)
    parser.add_argument("--numbers", help="e.g. 301-310")
    parser.add_argument("--capacity", type=int, choices=[1, 2, 3, 4])
    args = parser.parse_args()
    if args.building:
        if not (args.numbers and args.capacity):
            parser.error("--building needs --numbers and --capacity")
        layout = [(args.building, args.floor, _numbers(args.numbers), args.capacity)]
    else:
        layout = DEFAULT_LAYOUT
    print(f"Rooms added: {add_rooms(layout)}")
