"""Pydantic schemas for authentication, user profiles, and mandatory /api/eval/token."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.constants import normalize_allergens, normalize_city, normalize_diet


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    city: str = Field(default="Bengaluru", max_length=80)
    address: str = Field(default="", max_length=400)
    diet: str = Field(default="nonveg")
    allergens: List[str] = Field(default_factory=list)
    default_budget: float = Field(default=500.0, gt=0, le=50000)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        return normalize_diet(v)

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, v: List[str]) -> List[str]:
        return normalize_allergens(v)

    @field_validator("city")
    @classmethod
    def validate_city(cls, v: str) -> str:
        return normalize_city(v)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    city: Optional[str] = Field(default=None, max_length=80)
    address: Optional[str] = Field(default=None, max_length=400)
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    diet: Optional[str] = None
    allergens: Optional[List[str]] = None
    default_budget: Optional[float] = Field(default=None, gt=0, le=50000)
    preferred_language: Optional[str] = Field(default=None, max_length=20)
    voice_enabled: Optional[bool] = None

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: Optional[str]) -> Optional[str]:
        return normalize_diet(v) if v is not None else None

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        return normalize_allergens(v) if v is not None else None

    @field_validator("city")
    @classmethod
    def validate_city(cls, v: Optional[str]) -> Optional[str]:
        return normalize_city(v) if v is not None else None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    email: str
    city: str
    address: str
    lat: float
    lng: float
    diet: str
    allergens: List[str]
    default_budget: float
    is_eval_user: bool
    preferred_language: str
    voice_enabled: bool
    created_at: datetime
    updated_at: datetime


class AuthResponse(BaseModel):
    token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserResponse


class EvalTokenRequest(BaseModel):
    """Mandatory POST /api/eval/token contract."""

    diet: str = Field(default="nonveg")
    allergens: List[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru", max_length=80)
    budget: float = Field(default=500.0, gt=0, le=50000)
    address: Optional[str] = Field(default=None, max_length=400)
    name: Optional[str] = Field(default=None, max_length=120)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        return normalize_diet(v)

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, v: List[str]) -> List[str]:
        return normalize_allergens(v)

    @field_validator("city")
    @classmethod
    def validate_city(cls, v: str) -> str:
        return normalize_city(v)


class EvalTokenResponse(BaseModel):
    token: str


class CreateApiTokenRequest(BaseModel):
    label: str = Field(default="MCP Client Token", min_length=2, max_length=80)
    ttl_hours: int = Field(default=720, ge=1, le=2160)


class ApiTokenSummary(BaseModel):
    id: str
    label: str
    token_prefix: str
    expires_at: datetime
    last_used_at: Optional[datetime] = None
    created_at: datetime


class ApiTokenCreatedResponse(BaseModel):
    token: str
    token_info: ApiTokenSummary
