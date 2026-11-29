from datetime import datetime, timezone
import logging
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError

from app.db.firestore_client import (
    ConflictError,
    ExpenseNotFoundError,
    HouseholdNotFoundError,
    MemberNotFoundError,
    RepaymentNotFoundError,
    ValidationError,
    add_expense_tx,
    add_member_tx,
    add_repayment_tx,
    create_household_doc,
    create_sample_household_doc,
    delete_expense_tx,
    delete_household_tx,
    get_household_doc,
    update_expense_tx,
    update_member_tx,
    void_repayment_tx,
)
from app.schemas.households import (
    AddMemberRequest,
    CreateHouseholdRequest,
    CreateHouseholdResponse,
    ExpenseWriteRequest,
    HouseholdSnapshotResponse,
    RepaymentCreateRequest,
    RepaymentCreateResponse,
    UpdateMemberRequest,
)
from app.security.rate_limit import enforce_creation_rate_limit
from app.services.snapshot import build_snapshot

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/households", tags=["households"])

_UNAVAILABLE_DETAIL = "Household unavailable."


def _require_bearer_token(authorization: str | None = Header(default=None)) -> str:
    """Extract bearer token or fail with neutral 404 to prevent household enumeration."""
    if not authorization:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_UNAVAILABLE_DETAIL)
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_UNAVAILABLE_DETAIL)
    return token.strip()


def _to_snapshot(doc: dict[str, Any]) -> HouseholdSnapshotResponse:
    """Build a HouseholdSnapshotResponse from build_snapshot()."""
    snap = build_snapshot(doc, datetime.now(timezone.utc))
    return HouseholdSnapshotResponse(**snap)


def _handle_db_call(fn, *args):
    """Execute a Firestore operation and map domain/infra errors to safe HTTP responses."""
    try:
        return fn(*args)
    except (
        HouseholdNotFoundError,
        MemberNotFoundError,
        ExpenseNotFoundError,
        RepaymentNotFoundError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=_UNAVAILABLE_DETAIL,
        ) from exc
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    except ConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except (GoogleAPIError, GoogleAuthError, OSError) as exc:
        logger.warning("Firestore unavailable: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database temporarily unavailable. Please try again.",
        ) from exc


@router.post(
    "",
    response_model=CreateHouseholdResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_creation_rate_limit)],
)
def create_household(payload: CreateHouseholdRequest) -> CreateHouseholdResponse:
    """Create a household document in Firestore and return its raw token once."""
    doc, raw_token = _handle_db_call(create_household_doc, payload.name, payload.member_names)
    snapshot = _to_snapshot(doc)
    return CreateHouseholdResponse(**snapshot.model_dump(), token=raw_token)


@router.post(
    "/sample",
    response_model=CreateHouseholdResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_creation_rate_limit)],
)
def create_sample_household() -> CreateHouseholdResponse:
    """Create a fresh disposable sample household seeded with the worked Ali/Bilal/Hina data."""
    doc, raw_token = _handle_db_call(create_sample_household_doc)
    snapshot = _to_snapshot(doc)
    return CreateHouseholdResponse(**snapshot.model_dump(), token=raw_token)


@router.get("/{household_id}", response_model=HouseholdSnapshotResponse)
def get_household(
    household_id: str,
    raw_token: str = Depends(_require_bearer_token),
) -> HouseholdSnapshotResponse:
    """Return the computed household snapshot after constant-time token verification."""
    doc = _handle_db_call(get_household_doc, household_id, raw_token)
    return _to_snapshot(doc)


@router.delete("/{household_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_household(
    household_id: str,
    raw_token: str = Depends(_require_bearer_token),
) -> Response:
    """Transactionally delete the household document after bearer token verification."""
    _handle_db_call(delete_household_tx, household_id, raw_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{household_id}/members",
    response_model=HouseholdSnapshotResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_member(
    household_id: str,
    payload: AddMemberRequest,
    raw_token: str = Depends(_require_bearer_token),
) -> HouseholdSnapshotResponse:
    """Transactionally add a member up to the 8-member lifetime cap."""
    doc = _handle_db_call(add_member_tx, household_id, raw_token, payload.display_name)
    return _to_snapshot(doc)


@router.patch("/{household_id}/members/{member_id}", response_model=HouseholdSnapshotResponse)
def update_member(
    household_id: str,
    member_id: str,
    payload: UpdateMemberRequest,
    raw_token: str = Depends(_require_bearer_token),
) -> HouseholdSnapshotResponse:
    """Transactionally rename or archive/restore a member in the same household."""
    doc = _handle_db_call(
        update_member_tx,
        household_id,
        raw_token,
        member_id,
        payload.display_name,
        payload.archived,
    )
    return _to_snapshot(doc)


@router.post(
    "/{household_id}/expenses",
    response_model=HouseholdSnapshotResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_expense(
    household_id: str,
    payload: ExpenseWriteRequest,
    raw_token: str = Depends(_require_bearer_token),
) -> HouseholdSnapshotResponse:
    """Transactionally create an expense with computed integer-paisa shares."""
    doc = _handle_db_call(
        add_expense_tx,
        household_id,
        raw_token,
        payload.title,
        payload.payer_id,
        payload.amount_paisa,
        payload.expense_date,
        payload.participant_ids,
    )
    return _to_snapshot(doc)


@router.patch(
    "/{household_id}/expenses/{expense_id}",
    response_model=HouseholdSnapshotResponse,
)
def update_expense(
    household_id: str,
    expense_id: str,
    payload: ExpenseWriteRequest,
    raw_token: str = Depends(_require_bearer_token),
) -> HouseholdSnapshotResponse:
    """Transactionally update an expense and recompute shares."""
    doc = _handle_db_call(
        update_expense_tx,
        household_id,
        raw_token,
        expense_id,
        payload.title,
        payload.payer_id,
        payload.amount_paisa,
        payload.expense_date,
        payload.participant_ids,
    )
    return _to_snapshot(doc)


@router.delete(
    "/{household_id}/expenses/{expense_id}",
    response_model=HouseholdSnapshotResponse,
)
def delete_expense(
    household_id: str,
    expense_id: str,
    raw_token: str = Depends(_require_bearer_token),
) -> HouseholdSnapshotResponse:
    """Transactionally soft-delete an expense."""
    doc = _handle_db_call(delete_expense_tx, household_id, raw_token, expense_id)
    return _to_snapshot(doc)


@router.post(
    "/{household_id}/repayments",
    response_model=RepaymentCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_repayment(
    household_id: str,
    payload: RepaymentCreateRequest,
    raw_token: str = Depends(_require_bearer_token),
) -> RepaymentCreateResponse:
    """Transactionally record a repayment between two distinct household members."""
    doc, warnings = _handle_db_call(
        add_repayment_tx,
        household_id,
        raw_token,
        payload.sender_id,
        payload.recipient_id,
        payload.amount_paisa,
        payload.payment_date,
    )
    snapshot = _to_snapshot(doc)
    return RepaymentCreateResponse(**snapshot.model_dump(), warnings=warnings)


@router.post(
    "/{household_id}/repayments/{repayment_id}/void",
    response_model=HouseholdSnapshotResponse,
)
def void_repayment(
    household_id: str,
    repayment_id: str,
    raw_token: str = Depends(_require_bearer_token),
) -> HouseholdSnapshotResponse:
    """Transactionally void a repayment while retaining its record."""
    doc = _handle_db_call(void_repayment_tx, household_id, raw_token, repayment_id)
    return _to_snapshot(doc)
