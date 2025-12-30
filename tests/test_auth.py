import hashlib
from datetime import timedelta
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException, Response

from app.api.auth import (
    create_access_token,
    get_current_admin_from_cookie,
    login,
    verify_password,
)
from app.core.config import settings


def test_verify_password():
    # Setup
    password = "password123"
    hashed = hashlib.sha256(password.encode()).hexdigest()

    # Verify
    assert verify_password(password, hashed)
    assert not verify_password("wrongpassword", hashed)


def test_create_access_token():
    token = create_access_token({"sub": "admin"}, expires_delta=timedelta(minutes=1))
    assert isinstance(token, str)
    assert len(token) > 10


@pytest.mark.asyncio
async def test_login_success():
    # Mock settings
    settings.ADMIN_USERNAME = "admin"
    settings.ADMIN_PASSWORD_HASH = hashlib.sha256("password123".encode()).hexdigest()

    response = Response()
    result = await login(response, "admin", "password123")

    assert "access_token" in result
    assert "token_type" in result
    # Check Cookie set (we can't check response object directly easily in unit test without client,
    # but we can check if set_cookie was called if we mock Response, or trust the logic.
    # Here we used real Response object, so checking headers is possible if we inspect it?
    # Actually response.headers is available.
    # Fastapi Response set_cookie adds to internal structures.
    # Let's rely on result content.


@pytest.mark.asyncio
async def test_login_failure():
    settings.ADMIN_USERNAME = "admin"
    settings.ADMIN_PASSWORD_HASH = hashlib.sha256("password123".encode()).hexdigest()

    response = Response()

    with pytest.raises(HTTPException) as excinfo:
        await login(response, "admin", "wrongpassword")
    assert excinfo.value.status_code == 400


@pytest.mark.asyncio
async def test_get_current_admin_from_cookie_valid():
    # Create valid token
    token = create_access_token({"sub": "admin"})

    # Mock Request
    mock_request = MagicMock()
    mock_request.cookies.get.return_value = token

    user = await get_current_admin_from_cookie(mock_request)
    assert user == "admin"


@pytest.mark.asyncio
async def test_get_current_admin_from_cookie_invalid():
    # Invalid token
    token = "invalidtoken"

    mock_request = MagicMock()
    mock_request.cookies.get.return_value = token

    with pytest.raises(HTTPException) as excinfo:
        await get_current_admin_from_cookie(mock_request)
    # Expect redirect or 401? Code says 302 redirect
    assert excinfo.value.status_code == 302
