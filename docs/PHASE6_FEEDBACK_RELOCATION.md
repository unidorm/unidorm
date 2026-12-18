# Phase 6: Feedback surveys and relocation requests

Both features are for students who **live in a room** (have a room assignment after a manager's approval).
Students use them on the **My room** page; the Housing Office on **Feedback surveys** and **Relocation requests**.

## Feedback surveys

- Two rounds, created by `init_db`: *First feedback survey* (2 weeks after move-in) and *Second feedback survey*
  (end of semester). Both start **closed**; the manager opens and closes each round.
- While a round is open, each placed student answers it **once**: five 1–5 ratings (overall, roommates,
  cleanliness, quiet, matching) and an optional comment.
- The manager sees the number of answers out of all students in rooms, the average of each question and the
  comments. Results are **anonymous**: no names or rooms are shown. `user_id` is stored only so the database can
  refuse a second answer (unique `round_id, user_id`).

## Relocation requests

- A placed student chooses a reason (conflict with roommates, noise, cleanliness, different schedules,
  health or accessibility, room condition, other), describes it (10+ characters) and may add a preferred room.
- At most **one pending request** per student (partial unique index). The student can cancel it while pending.
- The manager approves or rejects; a rejection needs a comment. The student sees the decision and the comment.
- **Approving does not move anybody.** The move is done with the existing tools on the room group page
  (Change group, withdraw approval, approve into a room), so every placement stays an explicit manager action.
  The request keeps the room and group the student had when asking, and the list also shows the room now.

## Tables

`feedback_rounds`, `feedback_responses` (check constraints 1–5 on every rating), `relocation_requests`
(check constraints on status and reason). `python -m app.db.init_db` creates them in an existing database without
touching existing data; it is run on every start in production.

## Tests

`backend/tests/test_feedback_relocation.py`: 10 database tests (placement required, closed rounds, one answer per
round, anonymous averages, rating validation, roles, one pending request, cancel, approve/reject, isolation between
students).
