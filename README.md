# UniDorm

University dormitory roommate matching web application (KBTU, Jastar City), based on the Figma prototype *Roommate Matching – Sprint 2 Prototype*.

Students answer a 15-question habits survey. A rule-based score compares them with possible roommates in five areas (Sleep 25%, Noise 20%, Cleanliness 20%, Visitors 20%, Study 15%). The housing manager reviews the results and makes the final decision. The system only recommends.

> **Status: Phase 5 – Roommate Agreement.** When a housing manager approves a roommate group, the students get a
> Roommate Agreement proposed from their questionnaire answers (six sections). They review and edit it together,
> every saved change makes a new version, and each student signs for themselves after ticking the confirmation box.
> The agreement is **Fully signed** only when every roommate signed the same, latest version; it is then locked.
> The housing manager follows the signing progress and can withdraw an approval, which cancels the agreement.
> Details: [docs/PHASE5_ROOMMATE_AGREEMENT.md](docs/PHASE5_ROOMMATE_AGREEMENT.md).
>
> **Phase 4 – Housing Manager Portal.** The housing manager has a dashboard with live statistics, a rooms
> list and room details, a students list with search and filters, the compatibility results of every recommended
> group by category, red flags built from the students' real answers, and can change a proposed group (scores are
> recalculated by the Phase 3 algorithm before saving) and approve it into a room. The algorithm recommends; only
> an explicit approval by a housing manager places students in a room.
>
> **Phase 3 – Matching System.** Students register, choose a room type and submit the 15-question habits questionnaire (Phase 2). A housing manager runs the matching: the backend scores every pair across five categories, builds rooms of 2–4 students with RoomScore = 0.6 × average pair + 0.4 × weakest pair, and the manager approves or rejects each proposed group. Students then see their roommates, the scores and both questionnaires side by side. Giving approved groups a room number is the next stage. How the scoring works: [docs/MATCHING_ALGORITHM.md](docs/MATCHING_ALGORITHM.md).

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS v4, React Router; fonts Unbounded + Nunito (bundled via @fontsource) |
| Backend | Python, FastAPI, SQLAlchemy 2.x |
| Database | PostgreSQL (driver: psycopg 3) |
| Tools | Git, GitHub, REST API, `.env` files |

## Requirements

- Node.js 20.19+ (or 22+) and npm
- Python 3.11+
- PostgreSQL (running locally)

## Installation

### 1. Database

Create a database and a user (run in `psql` as a superuser):

```sql
CREATE USER unidorm_user WITH PASSWORD 'choose-a-password';
CREATE DATABASE unidorm OWNER unidorm_user;
```

### 2. Backend

```bash
cd backend
python -m venv .venv
# Windows (PowerShell): .venv\Scripts\Activate.ps1
# macOS / Linux:        source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # Windows: copy .env.example .env
# edit .env and put your real password into DATABASE_URL
```

Create or update the tables and load the questionnaire (safe to run again; it also upgrades a Stage 1 database):

```bash
python -m app.db.init_db
# prints: Tables in the database: agreement_participants, agreement_signatures, agreement_versions, auth_sessions, matching_runs, room_assignments, roommate_group_members,
#         roommate_groups, rooms, survey_answer_options, survey_answers, survey_categories, survey_options, survey_questions,
#         survey_responses, users
```

Housing managers cannot register on the website. Create one in the terminal (you are asked for the password):

```bash
python -m app.db.create_manager --email manager@kbtu.kz --name "Aigerim Nurlanova"
```

Add dormitory rooms (Phase 4). Either on the **Rooms** page of the manager portal (**Add room**), or load a
layout in the terminal (safe to run again; existing rooms are skipped):

```bash
python -m app.db.rooms_seed                                   # sample Jastar City layout, 16 rooms
python -m app.db.rooms_seed --building "Block C" --floor 3 --numbers 301-310 --capacity 2
```

Optional, for local testing and the defence only: 16 demo students with submitted questionnaires
(emails `...@demo.unidorm.kz`, password `demo2026`). Remove them again with `--remove`.

```bash
python -m app.db.demo_students
python -m app.db.demo_students --remove
```

Wrong or duplicate student accounts are deleted from the terminal only (there is no delete button on the website):

```bash
python -m app.db.students --list                   # all students: id, email, name, status
python -m app.db.students --delete name@kbtu.kz    # asks to confirm; refused while in an approved group
python -m app.db.students --rename name@kbtu.kz "Aliya Serikova"   # fix a name, e.g. a missing last name
```

The 15 questions come from the Week 3 F1 deliverable and live in `backend/app/db/survey_seed.py`.
To change a question or add a category, edit that file and run `init_db` again; the frontend reads the structure from the API.

### 3. Frontend

```bash
cd frontend
npm install
```

## Running

Backend (from `backend/`, with the virtual environment active):

```bash
uvicorn app.main:app --reload --port 8000
```

- Liveness: <http://localhost:8000/api/health> → `{"status":"ok"}`
- Database check: <http://localhost:8000/api/health/db> → `{"status":"ok","database":"connected"}`
- Portal info: <http://localhost:8000/api/portal/announcements?audience=student> and <http://localhost:8000/api/portal/key-dates>
- Interactive docs: <http://localhost:8000/docs>

Frontend (from `frontend/`):

```bash
npm run dev
```

Open <http://localhost:5173>. You are sent to `/login`; use **Create an account** to register a student.
The sidebar footer shows whether the API is online. In development Vite proxies `/api` to port 8000.

Student flow: register → dashboard → room type (`/student/accommodation`) → questionnaire
(`/student/roommate-matching/survey`, one section at a time) → review and submit
(`/student/roommate-matching/review`) → dashboard shows "Submitted".

Matching flow (Phase 3): sign in as the manager → **Room groups** → **Run matching** → open a group
(**Details**: room score, every pair, answers side by side) → **Approve** or **Reject**. **Compare selected**
scores any 2–4 students. After approval the student sees **Meet my roommates** on the dashboard
(`/student/roommate-matching/results`). Each role only gets its own portal.

Housing Manager flow (Phase 4): **Dashboard** → **Room groups** (run matching, review proposals) → open a group
(compatibility by category, red flags, every pair) → **Change group** (add / remove students, the new scores and
red flags are shown before saving; the group stays proposed) → **Approve and assign room** (choose a room of the
same type with enough free places, confirm). **Rooms** shows occupancy and, per room, the proposed groups that fit.
**Students** lists everyone with their group and room. **Compatibility** shows all groups and red flags.

Roommate Agreement flow (Phase 5): after the manager approves a group, each student opens **Documents → Roommate
agreement** (`/student/documents/roommate-agreement`, also linked from the dashboard and the matching results) →
**Edit terms** (change any term, add or remove own rules; unsaved changes are highlighted) → **Save Changes**
(new version; earlier signatures stop counting) → tick "I have read and agree…" → **Sign Agreement** → confirm.
When everyone has signed the same version it shows **Fully signed** and is locked. The manager sees all agreements
under **Agreements** and the agreement of each group on its page (with **Withdraw approval**).

| Student portal | Housing manager portal |
|---|---|
| `/student/home` | `/manager/dashboard` |
| `/student/accommodation` | `/manager/rooms` (room groups; + `/groups/:id`, `/groups/:id/edit`, `/compare`) |
| `/student/roommate-matching` (+ `/survey`, `/review`, `/results`) | `/manager/dorm-rooms` (+ `/:roomId`) |
| `/student/documents` (+ `/roommate-agreement`) | `/manager/students`, `/manager/compatibility` |
| | `/manager/agreements` (+ `/:agreementId`) |
| `/student/payments` (LATER) | `/manager/feedback`, `/manager/relocations` (LATER) |
| `/student/help` | |

Each portal needs a signed-in user with that role and loads its data from the API. Only the pages marked LATER (feedback surveys, relocations) and Documents still show sample text from `frontend/src/data/`.

### API (Phase 2 and 3)

| Method | Path | What it does |
|---|---|---|
| POST | `/api/auth/register` | Create a student account, returns a token (201) |
| POST | `/api/auth/login` | Sign in, returns a token |
| POST | `/api/auth/logout` | End the current session (204) |
| GET | `/api/auth/me` | The signed-in user |
| GET | `/api/student/dashboard` | User, room preference, questionnaire status |
| GET / PUT | `/api/student/room-preference` | Read / save the room type (`single`, `double`, `triple`, `quad`) |
| GET | `/api/survey` | Categories, questions and options |
| GET | `/api/survey/response` | The student's saved answers |
| PUT | `/api/survey/response/answers` | Save some answers (autosave) |
| POST | `/api/survey/response/submit` | Check all required answers and lock the questionnaire |
| GET | `/api/student/matching` | The student's approved room, room score and each roommate in detail |
| GET | `/api/matching/overview` | Manager: students ready to match, proposed groups, approved rooms |
| POST | `/api/matching/runs` | Manager: run the matching and propose room groups (201) |
| POST | `/api/matching/compare` | Manager: score 2–4 chosen students, `{"user_ids": [..]}` |
| GET | `/api/matching/groups/{id}` | Manager: one group with every pair and both students' answers |
| POST | `/api/matching/groups/{id}/approve` | Manager: confirm a proposed group |
| POST | `/api/matching/groups/{id}/reject` | Manager: turn a group down; its students are matched again next run |

Phase 4 (housing manager only, 403 for students):

| Method | Path | What it does |
|---|---|---|
| GET | `/api/manager/dashboard` | Rooms, students, occupied rooms, free places, pending / approved groups |
| GET / POST | `/api/manager/rooms` | All rooms with occupancy and status / add a room (409 if the number exists in that building) |
| GET | `/api/manager/rooms/{id}` | Room, occupants, the approved group in it, proposed groups that fit |
| GET | `/api/manager/students?q=&status=&room_id=&room_type=` | Students with room type, questionnaire, group and room |
| POST | `/api/manager/groups` | Make a proposed group by hand from 2-4 students without a group (room type from group size) |
| PUT | `/api/manager/students/{id}/room-type` | Change a student's room type before they are in a group or room |
| GET | `/api/manager/groups?status=` | Proposed and approved groups with category scores and red flag counts |
| GET | `/api/manager/groups/{id}` | One group: categories, every pair, red flags |
| GET | `/api/manager/groups/{id}/room-options` | Every room, and whether this group fits into it |
| GET | `/api/manager/red-flags?status=&severity=` | Red flags of all active groups |
| POST | `/api/manager/groups/preview` | Scores a possible composition `{"user_ids": [..], "group_id": n}`; saves nothing |
| PUT | `/api/manager/groups/{id}/members` | Changes a proposed group's members; it stays proposed |
| POST | `/api/manager/groups/{id}/approve` | `{"room_id": n}`: approves and places the students in the room (one transaction) |
| POST | `/api/manager/groups/{id}/assign-room` | `{"room_id": n}`: gives a room to a group approved without one |

Phase 5 (roommate agreement):

| Method | Path | What it does |
|---|---|---|
| GET | `/api/student/agreement` | The signed-in student's agreement (`state`: `available`, `not_matched`, `single_room`) |
| GET | `/api/student/agreement/status` | Signing status of the current version: who signed, `all_signed` |
| PUT | `/api/student/agreement` | `{"version": n, "sections": [...]}`: save edited terms; a change makes version n+1 (409 if n is outdated) |
| POST | `/api/student/agreement/sign` | `{"version": n, "confirmed": true}`: sign version n as the signed-in student |
| GET | `/api/student/agreements/{id}` | One agreement, only for the students of its approved group (403 otherwise) |
| GET | `/api/manager/agreements?status=` | Manager: active agreements (or one status) with signing progress |
| GET | `/api/manager/agreements/{id}` | Manager: one agreement, read-only |
| GET / POST | `/api/manager/groups/{id}/agreement` | Manager: a group's agreement and cancelled ones / create it for an approved group |
| POST | `/api/manager/groups/{id}/revoke` | Manager: withdraw an approval; the students leave the room, the agreement is cancelled |
| GET | `/api/student/feedback` | Phase 6: the two feedback rounds, the 5 questions and the student's own answers |
| POST | `/api/student/feedback/{round}` | `{"ratings": {"overall": 1-5, ...}, "comment": "..."}`: answer an open round once (placed students only) |
| GET / POST | `/api/student/relocations` | The student's relocation requests / `{"reason", "details", "preferred"}`: ask to move (one pending at a time) |
| POST | `/api/student/relocations/{id}/cancel` | Cancel the student's own pending request |
| GET | `/api/manager/feedback` | Manager: each round with answer count, averages and anonymous comments |
| POST | `/api/manager/feedback/{round}/open` / `close` | Manager: open or close a round |
| GET | `/api/manager/relocations?status=` | Manager: relocation requests with student, room when asked and room now |
| POST | `/api/manager/relocations/{id}/decision` | `{"decision": "approved" or "rejected", "comment"}` (comment required to reject) |

Red flags are the Phase 3 scoring rules that score below 60% for a pair (high severity below 30%), shown with both
students' answers to the questions of that rule (`backend/app/services/red_flags.py`). A student can only have one
room: `room_assignments.user_id` is unique, and approval locks the group, the room and the students.

All but register and login need `Authorization: Bearer <token>`. `/api/matching/*` needs a housing manager (403 for students), and student endpoints never take another student's id. Passwords are hashed with scrypt; only a SHA-256 of each session token is stored, and sessions expire after `SESSION_DAYS` (default 7).

Production build check: `npm run build` (from `frontend/`). Type check only: `npm run typecheck`.

Backend tests (from `backend/`):

```bash
pip install -r requirements-dev.txt
pytest          # matching algorithm unit tests + API tests without a database; database tests are skipped
```

The database tests (Phase 2: auth, room type, questionnaire; Phase 3: matching API, roles, approve/reject,
isolation between students) need an empty PostgreSQL
database of their own; they create and drop all tables in it:

```sql
CREATE DATABASE unidorm_test OWNER unidorm_user;
```

```bash
# macOS / Linux
TEST_DATABASE_URL=postgresql+psycopg://unidorm_user:PASSWORD@localhost:5432/unidorm_test pytest
# Windows (PowerShell)
$env:TEST_DATABASE_URL="postgresql+psycopg://unidorm_user:PASSWORD@localhost:5432/unidorm_test"; pytest
```

## Documentation

- [docs/PROJECT_ARCHITECTURE.md](docs/PROJECT_ARCHITECTURE.md)
- [docs/DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md)
- [docs/PHASE5_ROOMMATE_AGREEMENT.md](docs/PHASE5_ROOMMATE_AGREEMENT.md): agreement workflow, versioning and signatures
- [docs/MATCHING_ALGORITHM.md](docs/MATCHING_ALGORITHM.md): the scoring rules, formulas and examples
- [docs/PHASE6_FEEDBACK_RELOCATION.md](docs/PHASE6_FEEDBACK_RELOCATION.md): feedback surveys and relocation requests
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md): the live site on Render + Neon, environment variables, analytics

## Security

Never commit `.env` files. Only `.env.example` templates are tracked.
