from pydantic import BaseModel, ConfigDict

from src.models.user import UserRole


class TokenResponse(BaseModel):
    """Response schema for successful authentication."""

    access_token: str
    token_type: str = "bearer"


class CurrentUserResponse(BaseModel):
    """Public information about the authenticated user."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: UserRole
    is_active: bool