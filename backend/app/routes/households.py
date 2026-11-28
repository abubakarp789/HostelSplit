import logging

from fastapi import APIRouter, HTTPException, status
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError

from app.db.firestore_client import create_household_doc
from app.schemas.households import (
    CreateHouseholdRequest,
    CreateHouseholdResponse,
    MemberOut,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/households", tags=["households"])


@router.post("", response_model=CreateHouseholdResponse, status_code=status.HTTP_201_CREATED)
def create_household(payload: CreateHouseholdRequest) -> CreateHouseholdResponse:
    """Create a household document in Firestore and return its raw token once."""
    try:
        doc, raw_token = create_household_doc(payload.name, payload.member_names)
    except (GoogleAPIError, GoogleAuthError, OSError) as exc:
        logger.warning("Firestore unavailable on household create: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database temporarily unavailable. Please try again.",
        ) from exc

    return CreateHouseholdResponse(
        household_id=doc["id"],
        token=raw_token,
        name=doc["name"],
        is_sample=doc["is_sample"],
        members=[
            MemberOut(
                id=m["id"],
                display_name=m["display_name"],
                join_order=m["join_order"],
                archived_at=m["archived_at"],
            )
            for m in doc["members"]
        ],
        created_at=doc["created_at"],
    )
