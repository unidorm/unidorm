"""Phase 5: Roommate Agreement workflow.

- An agreement is created when a housing manager approves a roommate group (Phase 3 approve, Phase 4
  approve-into-room) and follows the group from then on (`sync_group`): a room assigned later is copied
  in, and if the group loses its approval or its members change, the agreement is cancelled (kept for
  the record) and the current approved group gets a new one.
- Only the students of the approved group (the agreement's participants) can read, edit and sign it.
  The student is always the signed-in user; no student id is ever taken from the request.
- Every saved change makes a new version. A signature belongs to one version; signatures of older
  versions are kept for the audit trail but never count for a newer version.
- The agreement is Fully Signed only when every participant signed the current version. It is then
  locked against editing.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.agreement import (
    AgreementParticipant,
    AgreementSignature,
    AgreementStatus,
    AgreementVersion,
    RoommateAgreement,
)
from app.models.matching import GroupStatus, RoommateGroup, RoommateGroupMember
from app.models.room import RoomAssignment
from app.models.survey import SurveyCategory
from app.models.user import RoomType, User, UserRole
from app.schemas.agreement import (
    MAX_CUSTOM_TERMS_PER_SECTION,
    AgreementOut,
    AgreementSectionOut,
    AgreementUpdateIn,
    GroupAgreementOut,
    ManagerAgreementOut,
    ParticipantOut,
    SignatureOut,
    SignIn,
    SigningStatusOut,
    StudentAgreementOut,
    VersionOut,
)
from app.schemas.manager import RoomRefOut
from app.services import agreement_terms
from app.services import matching_service as ms

UTC = timezone.utc
TITLE = "Roommate Agreement"


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _not_found(detail: str = "This roommate agreement does not exist.") -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def _forbidden(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def _invalid(detail: str) -> HTTPException:
    return HTTPException(status_code=422, detail=detail)


def content_hash(content: dict[str, Any]) -> str:
    """sha256 of the canonical JSON, stored with each version and each signature."""
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


_LOAD = (
    selectinload(RoommateAgreement.participants).selectinload(AgreementParticipant.user),
    selectinload(RoommateAgreement.versions).selectinload(AgreementVersion.created_by),
    selectinload(RoommateAgreement.signatures).selectinload(AgreementSignature.student),
    selectinload(RoommateAgreement.room),
    selectinload(RoommateAgreement.updated_by),
    selectinload(RoommateAgreement.group).selectinload(RoommateGroup.members),
)


# --- Status --------------------------------------------------------------------------------------


def _valid_signatures(agreement: RoommateAgreement) -> dict[int, AgreementSignature]:
    """Signatures that count: made by a participant on the current version."""
    required = {p.user_id for p in agreement.participants}
    return {
        s.student_id: s
        for s in agreement.signatures
        if s.agreement_version == agreement.version and s.student_id in required
    }


def refresh_status(agreement: RoommateAgreement) -> None:
    """Works the status out from the room and the signatures of the current version."""
    if agreement.status == AgreementStatus.CANCELLED:
        return
    required = {p.user_id for p in agreement.participants}
    signed = _valid_signatures(agreement)
    if required and set(signed) == required:
        agreement.status = AgreementStatus.FULLY_SIGNED
        if agreement.fully_signed_at is None:
            agreement.fully_signed_at = max(s.signed_at or datetime.now(UTC) for s in signed.values())
        return
    agreement.fully_signed_at = None
    if agreement.room_id is None:
        agreement.status = AgreementStatus.DRAFT
    elif signed:
        agreement.status = AgreementStatus.PARTIALLY_SIGNED
    else:
        agreement.status = AgreementStatus.PENDING_SIGNATURES


def _cancel(agreement: RoommateAgreement, reason: str) -> None:
    agreement.status = AgreementStatus.CANCELLED
    agreement.cancelled_at = datetime.now(UTC)
    agreement.cancel_reason = reason[:300]
    agreement.fully_signed_at = None


# --- Creating and keeping agreements in step with the group ------------------------------------


def _generate(db: Session, member_ids: list[int]) -> dict[str, Any]:
    names = dict(db.execute(select(User.id, User.full_name).where(User.id.in_(member_ids))).all())
    profiles = ms.load_profiles(db, member_ids, submitted_only=False)
    titles = dict(db.execute(select(SurveyCategory.id, SurveyCategory.title)).all())
    return agreement_terms.build_content(member_ids, names, profiles, ms.load_questionnaire(db), titles)


def _active_for_group(db: Session, group_id: int, lock: bool = False) -> RoommateAgreement | None:
    query = select(RoommateAgreement).where(
        RoommateAgreement.group_id == group_id, RoommateAgreement.status != AgreementStatus.CANCELLED
    )
    if lock:
        query = query.with_for_update(of=RoommateAgreement).execution_options(populate_existing=True)
    return db.scalar(query.options(*_LOAD))


def _create(db: Session, group: RoommateGroup, actor: User | None) -> RoommateAgreement:
    member_ids = sorted(member.user_id for member in group.members)
    content = _generate(db, member_ids)
    agreement = RoommateAgreement(
        group_id=group.id,
        room_id=group.room_id,
        status=AgreementStatus.DRAFT,
        version=1,
        content=content,
        updated_by_id=actor.id if actor else None,
        participants=[AgreementParticipant(user_id=user_id) for user_id in member_ids],
        versions=[
            AgreementVersion(
                version=1,
                content=content,
                content_hash=content_hash(content),
                created_by_id=actor.id if actor else None,
                change_summary="Created from the roommates' questionnaire answers after the group was approved.",
            )
        ],
        signatures=[],
    )
    refresh_status(agreement)
    db.add(agreement)
    return agreement


def sync_group(db: Session, group: RoommateGroup, actor: User | None = None) -> RoommateAgreement | None:
    """Makes the group's agreement match the group. Does not commit.

    - group not approved: its active agreement (if any) is cancelled;
    - members differ from the agreement's participants: the old agreement is cancelled and a new one made;
    - approved without an agreement: one is created;
    - room changed: the agreement shows the group's room (Draft until there is one).
    """
    active = _active_for_group(db, group.id)
    if group.status != GroupStatus.APPROVED:
        if active is not None:
            _cancel(active, "The housing manager withdrew the approval of this roommate group.")
        db.flush()
        return None
    members = {member.user_id for member in group.members}
    if active is not None and {p.user_id for p in active.participants} != members:
        _cancel(active, "The members of this roommate group changed; a new agreement was created for the new group.")
        db.flush()  # free the "one active agreement per group" slot before creating the new one
        active = None
    if active is None:
        active = _create(db, group, actor)
    elif active.room_id != group.room_id:
        active.room_id = group.room_id
        refresh_status(active)
    db.flush()
    return active


def _approved_group_of(db: Session, user: User) -> RoommateGroup | None:
    return db.scalar(
        select(RoommateGroup)
        .join(RoommateGroupMember)
        .where(RoommateGroupMember.user_id == user.id, RoommateGroup.status == GroupStatus.APPROVED)
        .options(selectinload(RoommateGroup.members))
    )


def _ensure_for_group(db: Session, group: RoommateGroup) -> RoommateAgreement:
    """Creates or updates the agreement of an approved group and commits (used when a student opens it).

    This covers groups approved before Phase 5. Two roommates opening it at once cannot create two
    agreements: the partial unique index refuses the second one, which then reads the first.
    """
    agreement = _active_for_group(db, group.id)
    needs_sync = (
        agreement is None
        or agreement.room_id != group.room_id
        or {p.user_id for p in agreement.participants} != {m.user_id for m in group.members}
    )
    if needs_sync:
        try:
            sync_group(db, group)
            db.commit()
        except IntegrityError:
            db.rollback()
        db.expire_all()
        agreement = _active_for_group(db, group.id)
    if agreement is None:
        raise _conflict("The roommate agreement could not be prepared. Please try again.")
    return agreement


# --- Responses -----------------------------------------------------------------------------------


def _room_ref(agreement: RoommateAgreement) -> RoomRefOut | None:
    room = agreement.room
    return RoomRefOut(id=room.id, building=room.building, number=room.number, floor=room.floor) if room else None


def _signing(agreement: RoommateAgreement, viewer: User | None) -> SigningStatusOut:
    valid = _valid_signatures(agreement)
    participants = []
    for participant in agreement.participants:
        signature = valid.get(participant.user_id)
        older = [
            s.agreement_version
            for s in agreement.signatures
            if s.student_id == participant.user_id and s.agreement_version < agreement.version
        ]
        participants.append(
            ParticipantOut(
                id=participant.user_id,
                full_name=participant.user.full_name,
                is_you=viewer is not None and viewer.id == participant.user_id,
                signed=signature is not None,
                signed_at=signature.signed_at if signature else None,
                signed_older_version=max(older) if older and signature is None else None,
            )
        )
    required = len(agreement.participants)
    return SigningStatusOut(
        agreement_id=agreement.id,
        status=agreement.status,
        version=agreement.version,
        required=required,
        signed=len(valid),
        all_signed=required > 0 and len(valid) == required,
        can_sign=agreement.status in (AgreementStatus.PENDING_SIGNATURES, AgreementStatus.PARTIALLY_SIGNED),
        participants=participants,
        fully_signed_at=agreement.fully_signed_at,
    )


def agreement_out(agreement: RoommateAgreement, viewer: User | None) -> AgreementOut:
    group = agreement.group
    signing = _signing(agreement, viewer)
    is_student = viewer is not None and viewer.role == UserRole.STUDENT
    you_signed = is_student and any(p.is_you and p.signed for p in signing.participants)
    current = next((v for v in agreement.versions if v.version == agreement.version), None)
    return AgreementOut(
        id=agreement.id,
        title=TITLE,
        group_id=agreement.group_id,
        room_type=group.room_type,
        group_approved_at=group.decided_at,
        room=_room_ref(agreement),
        status=agreement.status,
        version=agreement.version,
        created_at=agreement.created_at,
        updated_at=agreement.updated_at,
        updated_by=agreement.updated_by.full_name if agreement.updated_by else None,
        fully_signed_at=agreement.fully_signed_at,
        cancelled_at=agreement.cancelled_at,
        cancel_reason=agreement.cancel_reason,
        content_hash=current.content_hash if current else content_hash(agreement.content),
        compatibility_score=group.room_score,
        compatibility_level=group.compatibility_level if group.compatibility_level in ("High", "Medium", "Low") else None,
        sections=[AgreementSectionOut(**section) for section in agreement.content.get("sections", [])],
        signing=signing,
        can_edit=is_student
        and agreement.status
        in (AgreementStatus.DRAFT, AgreementStatus.PENDING_SIGNATURES, AgreementStatus.PARTIALLY_SIGNED),
        you_signed=you_signed,
        versions=[
            VersionOut(
                version=v.version,
                created_at=v.created_at,
                created_by=v.created_by.full_name if v.created_by else None,
                change_summary=v.change_summary,
                content_hash=v.content_hash,
            )
            for v in reversed(agreement.versions)
        ],
        signatures=[
            SignatureOut(
                student_id=s.student_id,
                full_name=s.student.full_name,
                agreement_version=s.agreement_version,
                signed_at=s.signed_at,
                content_hash=s.content_hash,
                current=s.agreement_version == agreement.version,
            )
            for s in sorted(agreement.signatures, key=lambda s: (s.signed_at, s.id))
        ],
    )


def _reload(db: Session, agreement_id: int) -> RoommateAgreement:
    db.expire_all()
    agreement = db.scalar(select(RoommateAgreement).where(RoommateAgreement.id == agreement_id).options(*_LOAD))
    if agreement is None:
        raise _not_found()
    return agreement


# --- Student side --------------------------------------------------------------------------------


def _student_agreement(db: Session, user: User, lock: bool = False) -> RoommateAgreement:
    """The active agreement of the signed-in student's approved group. Locked when `lock`."""
    group = _approved_group_of(db, user)
    if group is None:
        raise _forbidden("Only students of an approved roommate group have a roommate agreement.")
    agreement = _ensure_for_group(db, group)
    if lock:
        agreement = _active_for_group(db, group.id, lock=True)
        if agreement is None:
            raise _conflict("This agreement was just closed by the Housing Office. Reload the page.")
    if user.id not in {p.user_id for p in agreement.participants}:
        raise _forbidden("You are not one of the students who must sign this agreement.")
    return agreement


def for_student(db: Session, user: User) -> StudentAgreementOut:
    group = _approved_group_of(db, user)
    if group is None:
        state = "single_room" if user.room_preference == RoomType.SINGLE else "not_matched"
        return StudentAgreementOut(state=state)
    agreement = _ensure_for_group(db, group)
    return StudentAgreementOut(state="available", agreement=agreement_out(agreement, user))


def by_id_for_student(db: Session, user: User, agreement_id: int) -> AgreementOut:
    agreement = db.scalar(select(RoommateAgreement).where(RoommateAgreement.id == agreement_id).options(*_LOAD))
    if agreement is None:
        raise _not_found()
    group = _approved_group_of(db, user)
    is_participant = user.id in {p.user_id for p in agreement.participants}
    if not is_participant or group is None or group.id != agreement.group_id:
        raise _forbidden("You can only open the roommate agreement of your own approved roommate group.")
    if agreement.status == AgreementStatus.CANCELLED:
        raise _not_found("This agreement was cancelled. Open your current roommate agreement instead.")
    return agreement_out(agreement, user)


def signing_status_for_student(db: Session, user: User) -> SigningStatusOut:
    return _signing(_student_agreement(db, user), user)


def _editable(agreement: RoommateAgreement) -> None:
    if agreement.status == AgreementStatus.CANCELLED:
        raise _conflict("This agreement was cancelled by the Housing Office and can no longer be changed.")
    if agreement.status == AgreementStatus.FULLY_SIGNED:
        raise _conflict("Everyone has signed this agreement, so it is locked. Contact the Housing Office to change it.")


def _apply_changes(
    old: dict[str, Any], data: AgreementUpdateIn, editor: User
) -> tuple[dict[str, Any], list[str]]:
    """Builds the new content from the student's edit. Returns (content, list of changes)."""
    old_sections = {section["id"]: section for section in old["sections"]}
    incoming = {}
    for section in data.sections:
        if section.id in incoming:
            raise _invalid(f"Section '{section.id}' was sent twice.")
        incoming[section.id] = section
    if set(incoming) != set(old_sections):
        raise _invalid("The agreement sections cannot be added, removed or renamed.")

    now = datetime.now(UTC).isoformat()
    changes: list[str] = []
    new_sections = []
    for old_section in old["sections"]:
        old_terms = {term["id"]: term for term in old_section["terms"]}
        sent = incoming[old_section["id"]].terms
        seen: set[str] = set()
        new_terms: list[dict[str, Any]] = []
        for term in sent:
            if term.id is None:  # a new custom rule
                new_terms.append(
                    {
                        "id": f"custom-{uuid.uuid4().hex[:10]}",
                        "label": term.label,
                        "text": term.text,
                        "origin": "custom",
                        "needs_discussion": False,
                        "basis": [],
                        "custom": True,
                        "edited_by": editor.full_name,
                        "edited_at": now,
                    }
                )
                changes.append(f"added “{term.label}”")
                continue
            if term.id in seen:
                raise _invalid(f"The term '{term.id}' was sent twice.")
            seen.add(term.id)
            existing = old_terms.get(term.id)
            if existing is None:
                raise _invalid(f"The term '{term.id}' is not part of the '{old_section['id']}' section.")
            if not existing.get("custom") and term.label != existing["label"]:
                raise _invalid(f"The topic “{existing['label']}” cannot be renamed; change its text instead.")
            updated = dict(existing)
            if term.text != existing["text"] or term.label != existing["label"]:
                updated.update(label=term.label, text=term.text, edited_by=editor.full_name, edited_at=now)
                if not existing.get("custom"):
                    updated["origin"] = "edited"
                changes.append(f"changed “{term.label}”")
            new_terms.append(updated)
        for term_id, existing in old_terms.items():
            if term_id in seen:
                continue
            if not existing.get("custom"):
                raise _invalid(f"The term “{existing['label']}” is required and cannot be removed; you can change its text.")
            changes.append(f"removed “{existing['label']}”")
        if sum(1 for term in new_terms if term.get("custom")) > MAX_CUSTOM_TERMS_PER_SECTION:
            raise _invalid(f"A section can have at most {MAX_CUSTOM_TERMS_PER_SECTION} custom rules.")
        old_order = [term["id"] for term in old_section["terms"]]
        new_order = [term["id"] for term in new_terms]
        if not changes and new_order != old_order and set(new_order) == set(old_order):
            changes.append(f"reordered “{old_section['title']}”")
        new_sections.append({**old_section, "terms": new_terms})
    return {**old, "sections": new_sections}, changes


def update_for_student(db: Session, user: User, data: AgreementUpdateIn) -> AgreementOut:
    agreement = _student_agreement(db, user, lock=True)
    _editable(agreement)
    if data.version != agreement.version:
        raise _conflict(
            f"Your roommate saved changes in the meantime (now version {agreement.version}). "
            "Reload the agreement to see the latest text before editing."
        )
    content, changes = _apply_changes(agreement.content, data, user)
    if not changes:
        db.rollback()
        return agreement_out(_reload(db, agreement.id), user)

    agreement.version += 1
    agreement.content = content
    agreement.updated_by_id = user.id
    agreement.updated_at = datetime.now(UTC)
    summary = f"{user.full_name} " + "; ".join(changes)
    agreement.versions.append(
        AgreementVersion(
            version=agreement.version,
            content=content,
            content_hash=content_hash(content),
            created_by_id=user.id,
            change_summary=summary[:500],
        )
    )
    # Signatures of the previous version stay in the history but no longer count (see _valid_signatures).
    refresh_status(agreement)
    db.commit()
    return agreement_out(_reload(db, agreement.id), user)


def sign_for_student(db: Session, user: User, data: SignIn) -> AgreementOut:
    """Signs the current version as the signed-in student (never on behalf of anyone else)."""
    # 1-2. Authenticated student (dependency) in the approved group, and a participant of its agreement.
    agreement = _student_agreement(db, user, lock=True)
    # 3. The agreement is still active and open for signing.
    if agreement.status == AgreementStatus.CANCELLED:
        raise _conflict("This agreement was cancelled by the Housing Office and can no longer be signed.")
    already = any(s.student_id == user.id and s.agreement_version == agreement.version for s in agreement.signatures)
    if already:
        raise _conflict(f"You have already signed version {agreement.version} of this agreement.")
    if agreement.status == AgreementStatus.FULLY_SIGNED:
        raise _conflict("This agreement is already fully signed.")
    if agreement.status == AgreementStatus.DRAFT:
        raise _conflict("The agreement can be signed once the Housing Office has assigned your room.")
    # 4. The student signs exactly the version stored in the database.
    if data.version != agreement.version:
        raise _conflict(
            f"You are signing version {data.version}, but the agreement was changed and is now version "
            f"{agreement.version}. Reload and read the latest version before signing."
        )
    # 5. Explicit confirmation.
    if not data.confirmed:
        raise _invalid("Tick “I have read and agree to all terms of this Roommate Agreement” before signing.")
    # 6. Save the signature with the hash of the exact text that was signed.
    current = next(v for v in agreement.versions if v.version == agreement.version)
    agreement.signatures.append(
        AgreementSignature(
            student_id=user.id,
            agreement_version=agreement.version,
            content_hash=current.content_hash,
            confirmed=True,
            signed_at=datetime.now(UTC),
        )
    )
    # 7-8. Fully Signed only when every participant signed this version.
    refresh_status(agreement)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict(f"You have already signed version {data.version} of this agreement.") from None
    return agreement_out(_reload(db, agreement.id), user)


# --- Housing manager side ------------------------------------------------------------------------


def _summary(agreement: RoommateAgreement) -> ManagerAgreementOut:
    return ManagerAgreementOut(
        id=agreement.id,
        group_id=agreement.group_id,
        room=_room_ref(agreement),
        status=agreement.status,
        version=agreement.version,
        required=len(agreement.participants),
        signed=len(_valid_signatures(agreement)),
        members=[p.user.full_name for p in agreement.participants],
        created_at=agreement.created_at,
        updated_at=agreement.updated_at,
        fully_signed_at=agreement.fully_signed_at,
        cancelled_at=agreement.cancelled_at,
        cancel_reason=agreement.cancel_reason,
    )


def list_for_manager(db: Session, status_filter: AgreementStatus | None) -> list[ManagerAgreementOut]:
    query = select(RoommateAgreement).options(*_LOAD).order_by(RoommateAgreement.updated_at.desc(), RoommateAgreement.id)
    if status_filter is not None:
        query = query.where(RoommateAgreement.status == status_filter)
    else:
        query = query.where(RoommateAgreement.status != AgreementStatus.CANCELLED)
    return [_summary(agreement) for agreement in db.scalars(query)]


def detail_for_manager(db: Session, agreement_id: int, manager: User) -> AgreementOut:
    agreement = db.scalar(select(RoommateAgreement).where(RoommateAgreement.id == agreement_id).options(*_LOAD))
    if agreement is None:
        raise _not_found()
    return agreement_out(agreement, manager)


def _group(db: Session, group_id: int, lock: bool = False) -> RoommateGroup:
    query = select(RoommateGroup).where(RoommateGroup.id == group_id).options(selectinload(RoommateGroup.members))
    if lock:
        query = query.with_for_update(of=RoommateGroup)
    group = db.scalar(query)
    if group is None:
        raise _not_found("This room group does not exist.")
    return group


def for_group(db: Session, group_id: int, manager: User) -> GroupAgreementOut:
    group = _group(db, group_id)
    active = _active_for_group(db, group.id)
    history = db.scalars(
        select(RoommateAgreement)
        .where(RoommateAgreement.group_id == group.id, RoommateAgreement.status == AgreementStatus.CANCELLED)
        .options(*_LOAD)
        .order_by(RoommateAgreement.id.desc())
    )
    return GroupAgreementOut(
        group_id=group.id,
        group_status=group.status.value,
        agreement=agreement_out(active, manager) if active else None,
        history=[_summary(agreement) for agreement in history],
    )


def create_for_group(db: Session, group_id: int, manager: User) -> GroupAgreementOut:
    """Creates the agreement of an approved group (for groups approved before Phase 5). Idempotent."""
    group = _group(db, group_id, lock=True)
    if group.status != GroupStatus.APPROVED:
        raise _conflict("A roommate agreement is only created for an approved roommate group.")
    try:
        sync_group(db, group, manager)
        db.commit()
    except IntegrityError:
        db.rollback()
    db.expire_all()
    return for_group(db, group_id, manager)


def revoke_group(db: Session, group_id: int, manager: User) -> GroupAgreementOut:
    """Withdraws the approval of a group: its students leave the room and its agreement is cancelled.

    The students go back to the pool and are matched again in the next run; a newly approved group gets
    a new agreement. Old signatures stay in the cancelled agreement's history.
    """
    group = _group(db, group_id, lock=True)
    if group.status != GroupStatus.APPROVED:
        raise _conflict("Only an approved group can have its approval withdrawn.")
    for assignment in db.scalars(select(RoomAssignment).where(RoomAssignment.group_id == group.id)):
        db.delete(assignment)
    group.status = GroupStatus.REJECTED
    group.decided_at = datetime.now(UTC)
    group.decided_by_id = manager.id
    db.flush()  # before the locking read below, which refreshes the loaded group from the database
    active = _active_for_group(db, group.id, lock=True)
    if active is not None:
        _cancel(active, "The housing manager withdrew the approval of this roommate group.")
    db.commit()
    db.expire_all()
    return for_group(db, group_id, manager)
