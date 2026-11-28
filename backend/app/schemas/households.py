from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field, StrictInt, field_validator, model_validator

from app.services.money import MAX_AMOUNT_PAISA
from app.services.summary import PKT_TZ

MIN_PROTO_DATE = date(2020, 1, 1)


def _clean_display_name(value: str, label: str, max_length: int) -> str:
    """Trim and validate a non-empty name within max_length."""
    cleaned = value.strip()
    if not cleaned or len(cleaned) > max_length:
        raise ValueError(f"{label} must be 1 to {max_length} characters.")
    return cleaned


def _validate_pkt_date_str(value: str) -> str:
    """Validate YYYY-MM-DD date within [2020-01-01, today in PKT]."""
    cleaned = value.strip()
    try:
        parsed = date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError("Date must be in YYYY-MM-DD format.") from exc
    today_pkt = datetime.now(PKT_TZ).date()
    if parsed < MIN_PROTO_DATE or parsed > today_pkt:
        raise ValueError(f"Date must be between {MIN_PROTO_DATE.isoformat()} and {today_pkt.isoformat()}.")
    return parsed.isoformat()


class CreateHouseholdRequest(BaseModel):
    """Validated input for creating a new household with 2-8 members."""

    name: str = Field(..., min_length=1, max_length=60)
    member_names: list[str] = Field(..., min_length=2, max_length=8)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """Trim household name and ensure it stays within 1-60 chars."""
        return _clean_display_name(value, "Household name", 60)

    @field_validator("member_names")
    @classmethod
    def validate_members(cls, values: list[str]) -> list[str]:
        """Trim member names, enforce 2-8 members, and reject duplicates."""
        if not (2 <= len(values) <= 8):
            raise ValueError("Provide between 2 and 8 member names.")
        cleaned_list: list[str] = []
        seen: set[str] = set()
        for raw in values:
            cleaned = _clean_display_name(raw, "Member name", 40)
            norm = cleaned.casefold()
            if norm in seen:
                raise ValueError(f"Duplicate member name: {cleaned}")
            seen.add(norm)
            cleaned_list.append(cleaned)
        return cleaned_list


class AddMemberRequest(BaseModel):
    """Validated input for adding a new household member."""

    display_name: str = Field(..., min_length=1, max_length=40)

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value: str) -> str:
        """Trim display name and ensure 1-40 characters."""
        return _clean_display_name(value, "Member name", 40)


class UpdateMemberRequest(BaseModel):
    """Validated input for renaming or archiving/restoring a member."""

    display_name: str | None = Field(default=None, min_length=1, max_length=40)
    archived: bool | None = None

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value: str | None) -> str | None:
        """Trim optional display name when supplied."""
        if value is None:
            return None
        return _clean_display_name(value, "Member name", 40)

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "UpdateMemberRequest":
        """Reject empty member patch payloads."""
        if self.display_name is None and self.archived is None:
            raise ValueError("Provide display_name or archived.")
        return self


class ExpenseWriteRequest(BaseModel):
    """Validated full-replacement expense fields for create and edit."""

    title: str = Field(..., min_length=1, max_length=100)
    payer_id: str = Field(..., min_length=1, max_length=32)
    amount_paisa: StrictInt = Field(..., ge=1, le=MAX_AMOUNT_PAISA)
    expense_date: str
    participant_ids: list[str] = Field(..., min_length=1, max_length=8)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        """Trim expense title and enforce 1-100 characters."""
        return _clean_display_name(value, "Expense title", 100)

    @field_validator("payer_id")
    @classmethod
    def validate_payer_id(cls, value: str) -> str:
        """Ensure payer_id is non-empty."""
        return _clean_display_name(value, "Payer", 32)

    @field_validator("expense_date")
    @classmethod
    def validate_expense_date(cls, value: str) -> str:
        """Validate expense date against PKT bounds."""
        return _validate_pkt_date_str(value)

    @field_validator("participant_ids")
    @classmethod
    def validate_participants(cls, values: list[str]) -> list[str]:
        """Require non-empty unique participant IDs."""
        if not values:
            raise ValueError("Select at least one participant.")
        cleaned: list[str] = []
        seen: set[str] = set()
        for raw in values:
            pid = raw.strip()
            if not pid:
                raise ValueError("Participant ID cannot be blank.")
            if pid in seen:
                raise ValueError("Duplicate participant IDs are not allowed.")
            seen.add(pid)
            cleaned.append(pid)
        return cleaned


class RepaymentCreateRequest(BaseModel):
    """Validated input for recording a repayment between two distinct household members."""

    sender_id: str = Field(..., min_length=1, max_length=32)
    recipient_id: str = Field(..., min_length=1, max_length=32)
    amount_paisa: StrictInt = Field(..., ge=1, le=MAX_AMOUNT_PAISA)
    payment_date: str

    @field_validator("sender_id")
    @classmethod
    def validate_sender_id(cls, value: str) -> str:
        """Ensure sender_id is non-empty."""
        return _clean_display_name(value, "Sender", 32)

    @field_validator("recipient_id")
    @classmethod
    def validate_recipient_id(cls, value: str) -> str:
        """Ensure recipient_id is non-empty."""
        return _clean_display_name(value, "Recipient", 32)

    @field_validator("payment_date")
    @classmethod
    def validate_payment_date(cls, value: str) -> str:
        """Validate payment date against PKT bounds."""
        return _validate_pkt_date_str(value)

    @model_validator(mode="after")
    def require_distinct_members(self) -> "RepaymentCreateRequest":
        """Reject repayments where sender and recipient are the same member."""
        if self.sender_id == self.recipient_id:
            raise ValueError("Sender and recipient must be different members.")
        return self


class MemberOut(BaseModel):
    """Public member summary returned inside a household snapshot."""

    id: str
    display_name: str
    join_order: int
    archived_at: datetime | None = None


class ExpenseShareOut(BaseModel):
    """Per-participant share in integer paisa."""

    member_id: str
    share_paisa: int


class ExpenseOut(BaseModel):
    """Active expense returned inside a household snapshot."""

    id: str
    payer_id: str
    title: str
    amount_paisa: int
    expense_date: str
    shares: list[ExpenseShareOut]
    created_at: datetime
    updated_at: datetime


class RepaymentOut(BaseModel):
    """Active repayment returned inside a household snapshot."""

    id: str
    sender_id: str
    recipient_id: str
    amount_paisa: int
    payment_date: str
    created_at: datetime


class TransferOut(BaseModel):
    """Suggested transfer entry ordered by sender join_order."""

    sender_id: str
    recipient_id: str
    amount_paisa: int


class HouseholdSnapshotResponse(BaseModel):
    """Complete household snapshot built by build_snapshot()."""

    household_id: str
    name: str
    is_sample: bool = False
    members: list[MemberOut]
    expenses: list[ExpenseOut]
    repayments: list[RepaymentOut]
    balances: dict[str, int]
    member_breakdowns: dict[str, Any]
    suggested_transfers: list[TransferOut]
    total_expenses_paisa: int
    total_repayments_paisa: int
    whatsapp_summary: str
    snapshot_pkt: str
    created_at: datetime
    updated_at: datetime
    server_time_utc: datetime


class CreateHouseholdResponse(HouseholdSnapshotResponse):
    """Creation response returning the raw capability token once."""

    token: str


class RepaymentCreateResponse(HouseholdSnapshotResponse):
    """Repayment creation response including non-blocking warning metadata."""

    warnings: list[str] = Field(default_factory=list)
