from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator


def _clean_display_name(value: str, label: str, max_length: int) -> str:
    """Trim and validate a non-empty name within max_length."""
    cleaned = value.strip()
    if not cleaned or len(cleaned) > max_length:
        raise ValueError(f"{label} must be 1 to {max_length} characters.")
    return cleaned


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


class MemberOut(BaseModel):
    """Public member summary returned inside a household snapshot."""

    id: str
    display_name: str
    join_order: int
    archived_at: datetime | None = None


class HouseholdSnapshotResponse(BaseModel):
    """Household and member snapshot returned on authenticated read or mutation."""

    household_id: str
    name: str
    is_sample: bool = False
    members: list[MemberOut]
    created_at: datetime
    updated_at: datetime
    server_time: datetime


class CreateHouseholdResponse(HouseholdSnapshotResponse):
    """Creation response returning the raw capability token once."""

    token: str
