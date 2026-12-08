from fastapi import Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from layers.auth import get_current_user
from models import User, Workspace, WorkspaceMember


def is_workspace_member(db: Session, user: User, workspace_id: int) -> bool:
    return db.get(WorkspaceMember, (workspace_id, user.id)) is not None


def is_workspace_owner(db: Session, user: User, workspace_id: int) -> bool:
    workspace = db.get(Workspace, workspace_id)
    membership = db.get(WorkspaceMember, (workspace_id, user.id))
    return (
        workspace is not None
        and membership is not None
        and workspace.owner_id == user.id
        and membership.role == "owner"
    )


def require_workspace_member(
    db: Session,
    user: User,
    workspace_id: int,
) -> WorkspaceMember:
    membership = db.get(WorkspaceMember, (workspace_id, user.id))
    if membership is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return membership


def require_workspace_owner(
    db: Session,
    user: User,
    workspace_id: int,
) -> Workspace:
    workspace = db.get(Workspace, workspace_id)
    if workspace is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    membership = require_workspace_member(db, user, workspace_id)
    if workspace.owner_id != user.id or membership.role != "owner":
        raise HTTPException(status_code=403, detail="Solo el propietario puede administrar el grupo")

    return workspace


def get_current_workspace_id(
    workspace_id: int = Query(..., gt=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> int:
    require_workspace_member(db, user, workspace_id)
    return workspace_id
