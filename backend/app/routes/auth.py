from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.auth import get_current_auth, get_current_user
from app.auth.dependencies import AuthContext
from app.database import get_db
from app.config import settings
from app.schemas import AuthResponse, AuthUserResponse, LoginRequest, RegisterRequest
from app.services.auth_service import login_user, logout_user, register_user, user_response

router = APIRouter(prefix="/auth", tags=["authentication"])
AUTH_COOKIE = "misoal_access_token"


def _check_browser_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin.rstrip("/") != settings.frontend_origin.rstrip("/"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-origin authentication request rejected")


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=AUTH_COOKIE,
        value=token,
        max_age=settings.access_token_minutes * 60,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="strict",
        path="/",
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)) -> AuthResponse:
    _check_browser_origin(request)
    result, token = register_user(payload, db)
    _set_auth_cookie(response, token)
    return result


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)) -> AuthResponse:
    _check_browser_origin(request)
    result, token = login_user(payload, db)
    _set_auth_cookie(response, token)
    return result


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, context: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)) -> None:
    _check_browser_origin(request)
    logout_user(context.token_id, db)
    response.delete_cookie(key=AUTH_COOKIE, path="/", httponly=True, secure=settings.auth_cookie_secure, samesite="strict")


@router.get("/me", response_model=AuthUserResponse)
def me(user=Depends(get_current_user)) -> AuthUserResponse:
    return user_response(user)
