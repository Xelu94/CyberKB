from fastapi import APIRouter, Depends, HTTPException, Request
from pwdlib import PasswordHash
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from layers.auth import get_current_user
from layers.workspace_seeds import seed_workspace
from models import User, Workspace, WorkspaceMember

from pydantic import BaseModel, Field, field_validator
import re

from pwdlib.exceptions import UnknownHashError

router = APIRouter()
password_hasher = PasswordHash.recommended()

class RegisterIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def username_format(cls, v: str) -> str:
        v = v.strip()
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", v):
            raise ValueError(
                "El nombre de usuario solo puede contener letras, números, puntos, guiones y guiones bajos"
            )
        return v

class LoginIn(BaseModel):
    username: str = Field(..., min_length=1, max_length=32)
    password: str = Field(..., min_length=1, max_length=128)

class DeleteAccountIn(BaseModel):
    password: str = Field(..., min_length=1, max_length=128)


@router.post("/register", status_code=201)
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db)):
    username = data.username.strip().casefold()
    user = User(
        username=username,
        password_hash=password_hasher.hash(data.password),
    )
    db.add(user)

    try:
        db.flush()
        workspace = Workspace(
            name=f"{username} (personal)",
            type="personal",
            owner_id=user.id,
        )
        db.add(workspace)
        db.flush()
        db.add(
            WorkspaceMember(
                workspace_id=workspace.id,
                user_id=user.id,
                role="owner",
            )
        )
        seed_workspace(db, workspace.id)
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()

        if getattr(exc.orig, "sqlite_errorname", None) == "SQLITE_CONSTRAINT_UNIQUE":
            raise HTTPException(
                status_code=409,
                detail="Ese usuario ya existe",
            ) from exc

        raise

    request.session.clear()
    request.session["user_id"] = user.id
    return {"id": user.id, "username": user.username}


@router.post("/login")
def login(data: LoginIn, request: Request, db: Session = Depends(get_db)):
    username = data.username.strip().casefold()
    user = db.query(User).filter(User.username == username).first()

    password_valid = False

    if user is not None and user.is_active:
        try:
            password_valid = password_hasher.verify(
                data.password,
                user.password_hash,
            )
        except UnknownHashError:
            password_valid = False

    if not password_valid:
        raise HTTPException(
            status_code=401,
            detail="Usuario o contraseña incorrectos",
        )

    request.session.clear()
    request.session["user_id"] = user.id
    return {"id": user.id, "username": user.username}


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "username": user.username}


@router.delete("/me", status_code=204)
def delete_account(
    data: DeleteAccountIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        password_valid = password_hasher.verify(data.password, user.password_hash)
    except UnknownHashError:
        password_valid = False

    if not password_valid:
        raise HTTPException(status_code=401, detail="Contraseña incorrecta")

    db.delete(user)
    db.commit()
    request.session.clear()