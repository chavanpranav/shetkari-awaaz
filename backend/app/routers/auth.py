from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas import (
    AuthResponse,
    DemoStatusResponse,
    LoginRequest,
    RegisterRequest,
    UserOut,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token(user.id)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)


def ensure_demo_superuser(db: Session) -> User:
    email = settings.demo_superuser_email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            name=settings.demo_superuser_name.strip() or "Demo Superuser",
            email=email,
            password_hash=hash_password(settings.demo_superuser_password),
            is_superuser=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    elif not user.is_superuser:
        user.is_superuser = True
        db.commit()
        db.refresh(user)
    return user


@router.get("/demo-status", response_model=DemoStatusResponse)
def demo_status() -> DemoStatusResponse:
    if not settings.demo_superuser_enabled:
        return DemoStatusResponse(enabled=False, email=None)
    return DemoStatusResponse(
        enabled=True,
        email=settings.demo_superuser_email.strip().lower(),
    )


@router.post("/demo-login", response_model=AuthResponse)
def demo_login(db: Session = Depends(get_db)) -> AuthResponse:
    if not settings.demo_superuser_enabled:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demo superuser login is disabled.",
        )
    user = ensure_demo_superuser(db)
    token = create_access_token(user.id)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))
