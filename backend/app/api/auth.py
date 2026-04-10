# backend/app/api/auth.py
"""Authentication endpoints — login, register, me."""
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password, verify_token

settings = get_settings()

router = APIRouter(prefix="/auth", tags=["auth"])


# ── Schemas ──────────────────────────────────────────────────────────────────

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: str | None = None


class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str
    full_name: str | None = None


class UserResponse(BaseModel):
    id: str
    username: str
    email: str
    full_name: str | None = None
    role: str = "standard"
    is_active: bool = True


class LoginRequest(BaseModel):
    username: str
    password: str


# ── In-memory user store (dev) ────────────────────────────────────────────────
# Replace with real DB queries using app.models.user.User

_users_db: dict[str, dict] = {
    "admin": {
        "id": "00000000-0000-0000-0000-000000000001",
        "username": "admin",
        "email": "admin@example.com",
        "hashed_password": "$2b$12$ztMXzeITo2MPpdAs1nqdxe3Yg144goJLJJAXNQRrXmAoxGsQhCE1C",
        "full_name": "Admin User",
        "role": "super_admin",
        "is_active": True,
    },
}


def get_user_by_username(username: str) -> dict | None:
    return _users_db.get(username)


def get_user_by_id(user_id: str) -> dict | None:
    for u in _users_db.values():
        if u["id"] == user_id:
            return u
    return None


def authenticate_user(username: str, password: str) -> dict | None:
    user = get_user_by_username(username)
    if not user:
        return None
    if not verify_password(password, user["hashed_password"]):
        return None
    return user


# ── OAuth2 scheme ─────────────────────────────────────────────────────────────

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/login")


def create_user_token(user: dict) -> str:
    return create_access_token(
        data={"sub": user["id"], "username": user["username"]},
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """OAuth2 password login — returns JWT access token."""
    user = authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_user_token(user)
    return Token(access_token=access_token)


@router.post("/login/json", response_model=Token)
async def login_json(request: LoginRequest):
    """JSON body login (alternative to OAuth2 form)."""
    user = authenticate_user(request.username, request.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )
    access_token = create_user_token(user)
    return Token(access_token=access_token)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(request: UserCreate):
    """Register a new user."""
    if request.username in _users_db:
        raise HTTPException(status_code=400, detail="Username already registered")
    user_id = str(uuid.uuid4())
    new_user = {
        "id": user_id,
        "username": request.username,
        "email": request.email,
        "hashed_password": hash_password(request.password),
        "full_name": request.full_name,
        "role": "standard",
        "is_active": True,
    }
    _users_db[request.username] = new_user
    return UserResponse(
        id=new_user["id"],
        username=new_user["username"],
        email=new_user["email"],
        full_name=new_user["full_name"],
        role=new_user["role"],
        is_active=new_user["is_active"],
    )


@router.get("/me", response_model=UserResponse)
async def get_me(token: str = Depends(oauth2_scheme)):
    """Get the currently authenticated user."""
    try:
        payload = verify_token(token)
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        user = get_user_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return UserResponse(
            id=user["id"],
            username=user["username"],
            email=user["email"],
            full_name=user["full_name"],
            role=user["role"],
            is_active=user["is_active"],
        )
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
