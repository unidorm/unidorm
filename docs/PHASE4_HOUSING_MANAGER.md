# Phase 4 – Housing Manager Portal: implementation report

The algorithm recommends. The Housing Manager decides. Nothing in Phase 4 approves a group or places a student
in a room unless a housing manager presses **Approve and assign room** (or **Assign room**) and confirms.

## 1. Features

| Feature | State |
|---|---|
| Dashboard with rooms, students, occupied rooms, available places, pending and approved groups (all from the API) | Done |
| Rooms table (number, building, type, capacity, assigned, free, status), filters, **Add room** | Done |
| Room details: capacity, occupants, approved group with compatibility and red flags, fitting proposed groups, approve into the room | Done |
| Students page: name, email, room type, questionnaire, group members, group status, compatibility, room; search and filters by status, room type and room (server-side) | Done |
| Compatibility page: overall + sleep, noise, cleanliness, visitors, study for every group, High / Medium / Low colours | Done |
| Red flags: category, explanation, severity, both students' answers; per group and for all groups | Done |
| Approve group: choose a room, confirmation dialog, saved in one transaction, occupancy updated, duplicates prevented | Done |
| Change group: add / remove students, capacity and duplicate checks, recalculated scores and red flags shown before saving, confirmation, group stays proposed | Done |
| Give a room to groups approved in Phase 3 (before rooms existed) | Done |
| Students see their room number on the results page | Done |
| Creating a brand-new group by hand (not starting from a proposal) | Not done: change an existing proposal instead |
| Undoing an approval / moving a placed student | Not done (relocations stay LATER, as in the roadmap) |

How category levels for a group are made: the Phase 3 RoomScore rule (0.6 × average of the pairs + 0.4 × weakest
pair) applied to the pairs' category scores. No new scoring exists; red flags are Phase 3 rules scoring below 60%
for a pair (high below 30%, or an unanswered question → medium).

## 2. Database changes

`python -m app.db.init_db` (safe to repeat, upgrades a Phase 3 database in place; Alembic is still not used):

- new table `rooms` (building, number, floor, capacity 1–4; unique building + number)
- new table `room_assignments` (room, student, group, who and when); `user_id` is **unique**, so a student can never
  be in two rooms, even under concurrent requests
- `roommate_groups`: new nullable columns `room_id`, `modified_at`, `modified_by_id`

Approval and room assignment lock the group, the room and the students (`SELECT … FOR UPDATE`) and run in one
transaction, then re-check capacity, room type, other approved groups and existing placements.

## 3. Files

Backend, new: `app/models/room.py`, `app/schemas/manager.py`, `app/services/manager.py`,
`app/services/red_flags.py`, `app/api/routers/manager.py`, `app/db/rooms_seed.py`, `tests/test_manager_portal.py`.
Backend, changed: `app/main.py`, `app/models/__init__.py`, `app/models/matching.py`, `app/db/init_db.py`,
`app/schemas/matching.py`, `app/services/room_groups.py` (student sees the room), `app/services/auth.py`
(fix: missing `timedelta` import broke registration and sign-in).

Frontend, new: `components/manager/` (`ApproveDialog`, `GroupCategories`, `RedFlagList`, `labels`),
`components/ui/Dialog.tsx`, `components/ui/Select.tsx`, `pages/manager/RoomListPage.tsx`, `RoomDetailPage.tsx`,
`StudentsPage.tsx`, `CompatibilityPage.tsx`, `GroupEditPage.tsx`.
Frontend, changed: `pages/manager/DashboardPage.tsx`, `RoomsPage.tsx`, `RoomGroupPage.tsx`,
`pages/student/MatchingResultsPage.tsx`, `pages/shared/NotFoundPage.tsx`, `routes/index.tsx`,
`routes/RequireRole.tsx` (managers land on the dashboard), `config/routes.ts`, `config/navigation.ts`,
`services/api.ts`, `types/api.ts`, `components/ui/Icon.tsx`, `components/ui/index.ts`.

## 4. Running

```bash
cd backend && python -m app.db.init_db && python -m app.db.rooms_seed && uvicorn app.main:app --reload --port 8000
cd frontend && npm install && npm run dev        # http://localhost:5173
```

## 5. Tests

- `pytest` with `TEST_DATABASE_URL`: 72 passed (12 new Phase 4 tests: access control, dashboard counts, room
  rules, red flags vs real answers and vs Phase 3 compare, approve / occupancy / duplicates, room type and capacity,
  change group + persistence, approved groups cannot change, DB-level one room per student). Without a database:
  40 passed, 32 skipped.
- `npm run build` (type check + production build): passes.
- Browser run against PostgreSQL with the demo students, after upgrading a Phase 3 database: manager signs in →
  dashboard → rooms → room → approve into room → students search → compatibility → change a group, save, refresh
  (still proposed, changes kept) → assign a room to a Phase 3 approved group → a student opening `/manager/...`
  is sent back to `/student/home` and sees the room number on the results page.

## 6. Known limits

- Running matching again replaces all open proposals, including ones changed by hand (the page warns first).
- A student in another proposed group cannot be added directly; reject or change that group first.

## Single rooms

Students who ask for a single room skip the questionnaire and matching. The housing manager places them on the
**Students** page: filter *Single room*, **Assign room**, choose a free single room (capacity 1). This creates a room
assignment without a roommate group (`room_assignments.group_id` is empty), and there is no Roommate Agreement.
**Remove** takes the room away again, for example after an approved relocation request. Endpoints:
`GET /api/manager/students/{id}/single-room-options`, `POST` / `DELETE /api/manager/students/{id}/single-room`.

## Pilot tools (audit fixes)

Found while walking through the whole pilot, from registration to the room:

- **Create group** (Room groups → Compare students): students the algorithm left without a group can be put together by hand (2–4 students, same gender). The room type follows the group size. The group is only *proposed*: the manager still approves it and picks a room. Approve it before running matching again, because a new run replaces proposed groups.
- **Deleting a wrong account** (terminal only, not on the website): `python -m app.db.students --list`, then `python -m app.db.students --delete name@kbtu.kz`. All the student's answers go too; a proposed group with that student is removed. Refused while the student is in an approved group.
- **Room type** (Students): changes a student's room type while they are not in a group or a room.
- **Documents page**: the application row shows the real step or the room; the dormitory rules open in a dialog (short version in `frontend/src/data/student.ts`).
- **Register page**: separate First name and Last name fields, and a line about which data is kept and why. **Help page**: put the team's contact in `housingContact` in `frontend/src/data/student.ts`.
- **Announcements and key dates** (`backend/app/services/portal.py`) describe the pilot instead of sample dates.
