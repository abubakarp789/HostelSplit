from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class CreateHouseholdRequest(BaseModel):
    """Validated input for creating a new household with 2-8 members."""

    name: str = Field(..., min_length=1, max_length=60)
    member_names: list[str] = Field(..., min_length=2, max_length=8)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """Trim household name and ensure it stays within 1-60 chars."""
        cleaned = value.strip()
        if not cleaned or len(cleaned) > 60:
            raise ValueError("Household name must be 1 to 60 characters.")
        return cleaned

    @field_validator("member_names")
    @classmethod
    def validate_members(cls, values: list[str]) -> list[str]:
        """Trim member names, enforce 2-8 members, and reject duplicates."""
        if not (2 <= len(values) <= 8):
            raise ValueError("Provide between 2 and 8 member names.")
        cleaned_list: list[str] = []
        seen: set[str] = set()
        for raw in values:
            cleaned = raw.strip()
            if not cleaned or len(cleaned) > 40:
                raise ValueError("Each member name must be 1 to 40 characters.")
            norm = cleaned.casefold()
            if norm in seen:
                raise ValueError(f"Duplicate member name: {cleaned}")
            seen.add(norm)
            cleaned_list.append(cleaned)
        return cleaned_list


class MemberOut(BaseModel):
    """Public member summary returned inside a household snapshot."""

    id: str
    display_name: str
    join_order: int
    archived_at: datetime | None = None


class CreateHouseholdResponse(BaseModel):
    """Creation response returning the raw capability token once."""

    household_id: str
    token: str
    name: str
    is_sample: bool = False
    members: list[MemberOut]
    created_at: datetime
