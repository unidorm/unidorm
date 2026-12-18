# Phase 5 – Roommate Agreement: implementation report

Students of an approved roommate group review, customise and sign one shared Roommate Agreement. It is complete
only when every roommate has signed the same, latest version.

## 1. Workflow

1. Students submit the questionnaire (Phase 2); the matching proposes groups (Phase 3).
2. A housing manager approves a group (Phase 4 **Approve and assign room**, or the Phase 3 approve). In the same
   transaction the backend creates the agreement (version 1) from the students' answers. A group approved without a
   room gets a **Draft** that can be read and edited but not signed until a room is assigned.
3. Every member of the group opens the same agreement (Documents → Roommate agreement).
4. A student edits terms and presses **Save Changes**. Any real change creates a new version; the old text is kept.
   A save based on an outdated version is refused (409), so nobody overwrites a roommate's change unseen.
5. Each student ticks “I have read and agree to all terms of this Roommate Agreement.”, presses **Sign Agreement**
   and confirms the dialog. The signature is stored with the version number and the SHA-256 of that version's text.
6. Status: **Pending signatures** (nobody signed this version) → **Partially signed** → **Fully signed** (everyone
   signed this version; the agreement is locked). If anyone edits before that, the version goes up and earlier
   signatures stop counting; they stay in the history.
7. If the manager withdraws the approval (or the group's members change), the agreement is **Cancelled** and the
   students lose access; a newly approved group gets a new agreement. Signatures are never carried over.

## 2. How the first version is made (`backend/app/services/agreement_terms.py`)

Six sections: Sleep Schedule; Cleanliness and Responsibilities; Noise and Study Environment; Visitors; Shared Space
and Personal Boundaries; Conflict Resolution. Each term records its `origin` and the answers it came from (`basis`):

- `matched`: answers at most one step apart, the term follows them (e.g. quiet hours from the earliest bedtime to
  the latest wake-up time);
- `compromise`: answers differ, a neutral middle proposal marked **Discuss together**;
- `standard`: a usual dormitory term the questionnaire does not cover;
- missing answers never count as agreement: the term is neutral and marked for discussion.

Section compatibility comes from the Phase 3 algorithm (`matching_service.score_group` / `room_score`); nothing is
recalculated differently. Generated terms are proposals only; nothing counts until signed.

## 3. Database (created by `python -m app.db.init_db`, no manual migration)

| Table | Purpose and constraints |
|---|---|
| `roommate_agreements` | `group_id` FK → `roommate_groups`, `room_id` FK → `rooms`, `status` (enum `agreement_status`), `version` (≥ 1), `content` (JSONB), dates, `cancel_reason`. Partial unique index: one non-cancelled agreement per group |
| `agreement_participants` | (`agreement_id`, `user_id`) – the approved group's members who must sign |
| `agreement_versions` | the exact text and hash of every version; unique (`agreement_id`, `version`) |
| `agreement_signatures` | `agreement_id`, `student_id`, `agreement_version`, `content_hash`, `confirmed`, `signed_at`. Composite FK to participants (only members can sign), composite FK to versions (only existing versions), unique (agreement, student, version), `CHECK (confirmed)` |

`init_db` also creates agreements for groups approved before Phase 5 (`backfill_agreements`). Existing tables are
not changed.

## 4. Security

- Student endpoints take no student id: the signer/editor is always the signed-in user (`require_student`).
- Access needs membership of the **approved** group and of the agreement's participants (403 otherwise).
- Names, room and group come from the database, not from the editable content; extra fields in a request are ignored.
  Required terms cannot be removed or renamed; sections cannot change.
- Edits and signatures lock the agreement row (`SELECT … FOR UPDATE`); the database constraints above stop
  duplicates and outsiders even if the service had a bug.
- Housing managers read every agreement (the project has no per-manager ownership of groups) and cannot sign.

## 5. Files

Backend (new): `app/models/agreement.py`, `app/schemas/agreement.py`, `app/services/agreement.py`,
`app/services/agreement_terms.py`, `app/api/routers/agreement.py`, `tests/test_roommate_agreement.py`.
Backend (changed): `app/main.py`, `app/models/__init__.py`, `app/db/init_db.py`, `app/services/manager.py`
(approve / assign room create or update the agreement), `app/services/room_groups.py` (Phase 3 approve).

Frontend (new): `pages/student/AgreementPage.tsx`, `pages/manager/AgreementsPage.tsx`,
`pages/manager/AgreementDetailPage.tsx`, `components/agreement/*` (overview, document/editor, signing progress,
version history, labels), `components/manager/GroupAgreementCard.tsx`.
Frontend (changed): `types/api.ts`, `services/api.ts` (also fixes a Phase 4 type error that broke `npm run build`),
`config/routes.ts`, `config/navigation.ts`, `routes/index.tsx`, `pages/student/DocumentsPage.tsx`,
`pages/student/MatchingResultsPage.tsx`, `pages/student/StudentHomePage.tsx`, `pages/manager/RoomGroupPage.tsx`.

## 6. Tests

`tests/test_roommate_agreement.py` (17 tests, PostgreSQL) covers: generation on approval; Draft until a room is
assigned; terms from real answers and neutral terms for conflicting answers; both students see the same agreement;
edits saved, versioned, visible to both and after reload; stale/invalid edits refused; protected data unchangeable;
signing needs the checkbox; independent signatures, Partially → Fully signed, duplicate refused, lock; editing
invalidates earlier signatures and outdated versions cannot be signed; nobody signs for another student; outsiders
get 403; database constraints; withdrawing approval and membership changes; backfill; earlier phases still work.
All 89 backend tests pass; `npm run build` passes; the full student/manager flow was also run in Chrome.

## 7. Not included

- A manager cannot change the members of an already approved group directly (Phase 4 only edits proposed
  groups); the path is **Withdraw approval** → match again → approve. The agreement code also handles a membership
  change if one is added later.
- Re-opening a fully signed agreement for changes is done by withdrawing the approval; there is no separate
  “unlock” action. No PDF export or e-mail notifications.
