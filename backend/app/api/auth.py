"""Authentication, profile management, API tokens, and mandatory POST /api/eval/token."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_auth, get_current_user
from app.core.database import get_db
from app.models.user import AuthToken, User
from app.schemas.auth import (
    ApiTokenCreatedResponse,
    ApiTokenSummary,
    AuthResponse,
    CreateApiTokenRequest,
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserResponse,
)
from app.services.auth_service import (
    AuthError,
    create_eval_user_and_token,
    issue_token,
    list_user_tokens,
    login_user,
    register_user,
    revoke_token,
    revoke_user_token_by_id,
    update_profile,
)

auth_router = APIRouter(prefix="/api/auth", tags=["Auth & Profile"])
eval_router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


@auth_router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    try:
        user, raw_token, token_row = register_user(db, payload)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return AuthResponse(
        token=raw_token,
        expires_at=token_row.expires_at,
        user=UserResponse.model_validate(user),
    )


@auth_router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    try:
        user, raw_token, token_row = login_user(db, payload.email, payload.password)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return AuthResponse(
        token=raw_token,
        expires_at=token_row.expires_at,
        user=UserResponse.model_validate(user),
    )


@auth_router.post("/logout", status_code=status.HTTP_200_OK)
def logout(
    auth: tuple[User, AuthToken] = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict:
    _user, token_row = auth
    revoke_token(db, token_row)
    return {"ok": True, "message": "Logged out successfully."}


@auth_router.get("/me", response_model=UserResponse)
def get_me(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(user)


@auth_router.put("/profile", response_model=UserResponse)
@auth_router.patch("/profile", response_model=UserResponse)
def patch_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    updated = update_profile(db, user, payload)
    return UserResponse.model_validate(updated)


@auth_router.get("/tokens", response_model=list[ApiTokenSummary])
def get_tokens(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ApiTokenSummary]:
    rows = list_user_tokens(db, user)
    return [
        ApiTokenSummary(
            id=r.id,
            label=r.label,
            token_prefix=r.token_prefix,
            expires_at=r.expires_at,
            last_used_at=r.last_used_at,
            created_at=r.created_at,
        )
        for r in rows
    ]


@auth_router.post("/tokens", response_model=ApiTokenCreatedResponse, status_code=status.HTTP_201_CREATED)
def create_mcp_token(
    payload: CreateApiTokenRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiTokenCreatedResponse:
    raw_token, row = issue_token(
        db,
        user,
        label=payload.label,
        prefix="tgm",
        ttl_hours=payload.ttl_hours,
    )
    return ApiTokenCreatedResponse(
        token=raw_token,
        token_info=ApiTokenSummary(
            id=row.id,
            label=row.label,
            token_prefix=row.token_prefix,
            expires_at=row.expires_at,
            last_used_at=row.last_used_at,
            created_at=row.created_at,
        ),
    )


@auth_router.delete("/tokens/{token_id}", status_code=status.HTTP_200_OK)
def delete_mcp_token(
    token_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    ok = revoke_user_token_by_id(db, user, token_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Token not found.")
    return {"ok": True, "message": "Token revoked."}


@eval_router.post("/token", response_model=EvalTokenResponse, status_code=status.HTTP_200_OK)
def issue_eval_token(
    payload: EvalTokenRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> EvalTokenResponse:
    """Mandatory evaluation endpoint.

    Creates a fresh isolated user with the requested profile and returns
    {"token": "..."} usable immediately as the Bearer token for /mcp and REST APIs.
    """
    _user, raw_token = create_eval_user_and_token(db, payload)
    response.headers["Cache-Control"] = "no-store"
    return EvalTokenResponse(token=raw_token)
