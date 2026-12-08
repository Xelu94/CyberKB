import re

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import and_, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from layers.auth import get_current_user
from layers.workspace_auth import require_workspace_owner
from layers.workspace_seeds import seed_workspace
from models import User, Workspace, WorkspaceMember


router = APIRouter(tags=["workspaces"])


class WorkspaceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    max_members: int | None = Field(default=None, gt=0)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("El nombre del grupo es obligatorio")
        return value


class WorkspaceMemberCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=3, max_length=32)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        value = value.strip()
        if not value or not re.fullmatch(r"[a-zA-Z0-9_.-]+", value):
            raise ValueError("Nombre de usuario inválido")
        return value.casefold()


def _workspace_dict(workspace: Workspace, role: str) -> dict:
    return {
        "id": workspace.id,
        "name": workspace.name,
        "type": workspace.type,
        "role": role,
        "max_members": workspace.max_members,
        "created_at": workspace.created_at.isoformat() if workspace.created_at else None,
    }


def _require_group(workspace: Workspace) -> None:
    if workspace.type != "group":
        raise HTTPException(
            status_code=409,
            detail="Esta operación solo está disponible para grupos",
        )


@router.get("/workspaces")
def list_workspaces(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Workspace, WorkspaceMember.role)
        .join(
            WorkspaceMember,
            WorkspaceMember.workspace_id == Workspace.id,
        )
        .filter(WorkspaceMember.user_id == user.id)
        .order_by(Workspace.id)
        .all()
    )
    return [_workspace_dict(workspace, role) for workspace, role in rows]


@router.post("/workspaces", status_code=status.HTTP_201_CREATED)
def create_workspace(
    data: WorkspaceCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace = Workspace(
        name=data.name,
        type="group",
        owner_id=user.id,
        max_members=data.max_members,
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
    db.refresh(workspace)
    return _workspace_dict(workspace, "owner")


@router.get("/workspaces/{workspace_id}/members")
def list_workspace_members(
    workspace_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace = require_workspace_owner(db, user, workspace_id)
    _require_group(workspace)

    rows = (
        db.query(WorkspaceMember, User)
        .join(User, User.id == WorkspaceMember.user_id)
        .filter(WorkspaceMember.workspace_id == workspace.id)
        .order_by(WorkspaceMember.role.desc(), User.username)
        .all()
    )
    return {
        "workspace_id": workspace.id,
        "members": [
            {
                "user_id": member.user_id,
                "username": member_user.username,
                "role": member.role,
            }
            for member, member_user in rows
        ],
    }


@router.get("/workspaces/{workspace_id}/users")
def list_workspace_users(
    workspace_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace = require_workspace_owner(db, user, workspace_id)
    _require_group(workspace)

    rows = (
        db.query(User.id, User.username, WorkspaceMember.user_id)
        .outerjoin(
            WorkspaceMember,
            and_(
                WorkspaceMember.workspace_id == workspace.id,
                WorkspaceMember.user_id == User.id,
            ),
        )
        .filter(User.is_active.is_(True))
        .order_by(User.username)
        .all()
    )
    return [
        {
            "user_id": user_id,
            "username": username,
            "is_member": member_id is not None,
        }
        for user_id, username, member_id in rows
    ]


@router.post("/workspaces/{workspace_id}/members", status_code=status.HTTP_201_CREATED)
def add_workspace_member(
    workspace_id: int,
    data: WorkspaceMemberCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace = require_workspace_owner(db, user, workspace_id)
    _require_group(workspace)

    invited_user = (
        db.query(User)
        .filter(User.username == data.username, User.is_active.is_(True))
        .first()
    )
    if invited_user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado o inactivo")

    if db.get(WorkspaceMember, (workspace.id, invited_user.id)) is not None:
        raise HTTPException(status_code=409, detail="El usuario ya pertenece al grupo")

    member_count = (
        db.query(func.count(WorkspaceMember.user_id))
        .filter(WorkspaceMember.workspace_id == workspace.id)
        .scalar()
    ) or 0
    if workspace.max_members is not None and member_count >= workspace.max_members:
        raise HTTPException(status_code=409, detail="El grupo alcanzó su límite de miembros")

    membership = WorkspaceMember(
        workspace_id=workspace.id,
        user_id=invited_user.id,
        role="guest",
    )
    db.add(membership)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlite_errorname", None) in {
            "SQLITE_CONSTRAINT_PRIMARYKEY",
            "SQLITE_CONSTRAINT_UNIQUE",
        }:
            raise HTTPException(
                status_code=409,
                detail="El usuario ya pertenece al grupo",
            ) from exc
        raise

    return {
        "workspace_id": workspace.id,
        "user_id": invited_user.id,
        "username": invited_user.username,
        "role": membership.role,
        "member_count": member_count + 1,
    }


@router.delete("/workspaces/{workspace_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_workspace_member(
    workspace_id: int,
    user_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace = require_workspace_owner(db, user, workspace_id)
    _require_group(workspace)

    membership = db.get(WorkspaceMember, (workspace.id, user_id))
    if membership is None:
        raise HTTPException(status_code=404, detail="Miembro no encontrado")
    if user_id == user.id or user_id == workspace.owner_id or membership.role == "owner":
        raise HTTPException(status_code=409, detail="El propietario no se puede eliminar del grupo")
    if membership.role != "guest":
        raise HTTPException(status_code=409, detail="Rol de miembro inválido")

    db.delete(membership)
    db.commit()


@router.delete("/workspaces/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workspace(
    workspace_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace = require_workspace_owner(db, user, workspace_id)
    _require_group(workspace)

    db.delete(workspace)
    db.commit()
