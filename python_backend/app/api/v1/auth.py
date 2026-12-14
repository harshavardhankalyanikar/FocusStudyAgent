from fastapi import APIRouter, Depends, HTTPException, status, Body
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.auth import (
    UserRegisterRequest,
    UserLoginRequest,
    ChangePasswordRequest,
    TokenResponse,
    UserOut
)
from app.authentication.auth_service import (
    register_owner,
    authenticate_user,
    create_user_tokens,
    rotate_refresh_token,
    revoke_all_user_tokens,
    change_password
)
from app.authorization.rbac import get_current_actor, CurrentActor

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    """Initial owner setup or user registration."""
    try:
        user = register_owner(db, payload.username, payload.email, payload.password)
        return user
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.post("/login", response_model=TokenResponse)
def login(payload: UserLoginRequest, db: Session = Depends(get_db)):
    """Authenticate with username and password, returning short-lived access and refresh tokens."""
    try:
        user, role = authenticate_user(db, payload.username, payload.password)
        tokens = create_user_tokens(db, user, role)
        return tokens
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

@router.post("/refresh", response_model=TokenResponse)
def refresh_token_endpoint(
    refresh_token: str = Body(..., embed=True),
    db: Session = Depends(get_db)
):
    """
    Refresh access token using refresh token rotation.
    Detects token reuse attacks and revokes the family if compromised.
    """
    try:
        new_tokens = rotate_refresh_token(db, refresh_token)
        return new_tokens
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

@router.post("/logout")
def logout(
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """Log out by invalidating all active refresh tokens for the current user."""
    revoke_all_user_tokens(db, actor.user_id)
    return {"success": True, "message": "Successfully logged out. All session tokens invalidated."}

@router.post("/change-password")
def change_pwd(
    payload: ChangePasswordRequest,
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """Change account password and revoke all existing sessions."""
    try:
        change_password(db, actor.user_id, payload.old_password, payload.new_password)
        return {"success": True, "message": "Password changed successfully. Please log in again with your new credentials."}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
