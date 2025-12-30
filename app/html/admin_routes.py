from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates

from ..api.auth import get_current_admin_from_cookie

router = APIRouter()
templates = Jinja2Templates(directory="app/html")


@router.get("/login")
async def view_login(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@router.get("/admin")
async def view_admin_index(
    request: Request,
    username: Annotated[str, Depends(get_current_admin_from_cookie)],
):
    return templates.TemplateResponse(
        "admin_index.html", {"request": request, "username": username}
    )


@router.get("/admin/users")
async def view_admin_users(
    request: Request,
    username: Annotated[str, Depends(get_current_admin_from_cookie)],
):
    return templates.TemplateResponse(
        "admin_users.html", {"request": request, "username": username}
    )


@router.get("/admin/check-in")
async def view_admin_checkin(
    request: Request,
    username: Annotated[str, Depends(get_current_admin_from_cookie)],
):
    return templates.TemplateResponse(
        "admin_checkin.html", {"request": request, "username": username}
    )
