from collections.abc import Callable

from sqlalchemy.orm import Session


_seeders: list[Callable[[Session, int], None]] = []


def register_workspace_seeder(seeder: Callable[[Session, int], None]) -> None:
    _seeders.append(seeder)


def seed_workspace(db: Session, workspace_id: int) -> None:
    for seeder in _seeders:
        seeder(db, workspace_id)
