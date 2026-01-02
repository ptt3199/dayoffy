import hashlib
from datetime import datetime, timedelta, timezone
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from pydantic import BaseModel

from ..core import settings

router = APIRouter()

# Use auto_error=False so we can fall back to cookies for browser access
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


class Token(BaseModel):
    access_token: str
    token_type: str


def verify_password(plain_password, hashed_password):
    # Retrieve hash from config (environment)
    # Simple SHA256 of plain password
    calculated_hash = hashlib.sha256(plain_password.encode()).hexdigest()
    return calculated_hash == hashed_password


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


async def get_current_admin(
    request: Request, token: Optional[str] = Depends(oauth2_scheme)
):
    """
    Validate admin via Authorization Header (Docs/API) or Cookie (Browser).
    """
    credentials_exception = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # If OAuth2 scheme found a token in header, use it.
    # Otherwise check cookie.
    if not token:
        cookie_token = request.cookies.get("access_token")
        if cookie_token:
            # Handle "Bearer <token>" or just "<token>" in cookie
            if cookie_token.startswith("Bearer "):
                token = cookie_token.split(" ")[1]
            else:
                token = cookie_token

    if not token:
        raise credentials_exception

    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        username: str = payload.get("sub")
        if username is None or username != settings.ADMIN_USERNAME:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    return username


# Helper for Cookie-based Auth in HTML views
async def get_current_admin_from_cookie(request: Request):
    token = request.cookies.get("access_token")
    if not token:
        # Redirect to login? Or raise 401?
        # For dependency injection in Views, usually we want to return user or raise.
        # If we raise HTTPException(401), FastAPI returns JSON. We want redirect.
        # So we handle this in the route or use a custom exception handler.
        # But simple way: return None, and view logic redirects.
        # Or raise a custom exception we catch.
        raise HTTPException(status_code=302, headers={"Location": "/login"})

    # Strip "Bearer " if present (usually cookies just have the token)
    if token.startswith("Bearer "):
        token = token.split(" ")[1]

    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        username: str = payload.get("sub")
        if username != settings.ADMIN_USERNAME:
            raise HTTPException(status_code=302, headers={"Location": "/login"})
        return username
    except JWTError:
        raise HTTPException(status_code=302, headers={"Location": "/login"})


@router.post("/auth/login")
async def login(
    response: Response,
    username: Annotated[str, Form()],
    password: Annotated[str, Form()],
):
    if not settings.ADMIN_PASSWORD_HASH:
        raise HTTPException(status_code=500, detail="Admin password not configured")

    if username != settings.ADMIN_USERNAME or not verify_password(
        password, settings.ADMIN_PASSWORD_HASH
    ):
        # Return HTML error or JSON depending on Accept?
        # For simplicity, let's assume this is called by the HTML Form.
        # We can return HTML if the request accepts HTML.
        # But usually HTMX or Form POST.
        # Let's return a 401 with a simple error message for now.
        raise HTTPException(status_code=400, detail="Incorrect username or password")

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": username}, expires_delta=access_token_expires
    )

    # Set Cookie for Browser access
    response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )

    # Return HTMX redirect header if using HTMX, or standard redirect
    # If using HTMX: schema is HX-Redirect
    response.headers["HX-Redirect"] = "/admin"
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/logout")
async def logout(response: Response):
    response.delete_cookie("access_token")
    response.headers["HX-Redirect"] = "/login"
    return RedirectResponse(url="/login")
