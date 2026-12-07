from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    PrimaryKeyConstraint,
    String,
    Table,
    Text,
    UniqueConstraint,
    and_,
    text,
)
from sqlalchemy.orm import foreign, relationship

from database import Base


entity_note_map = Table(
    "entity_note_map",
    Base.metadata,
    Column(
        "workspace_id",
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("entity_id", Integer, nullable=False),
    Column("note_id", Integer, nullable=False),
    PrimaryKeyConstraint("workspace_id", "entity_id", "note_id"),
    ForeignKeyConstraint(
        ["workspace_id", "entity_id"],
        ["graph_entities.workspace_id", "graph_entities.id"],
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["workspace_id", "note_id"],
        ["notes.workspace_id", "notes.id"],
        ondelete="CASCADE",
    ),
)

tool_note = Table(
    "tool_notes",
    Base.metadata,
    Column(
        "workspace_id",
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("tool_id", Integer, nullable=False),
    Column("note_id", Integer, nullable=False),
    PrimaryKeyConstraint("workspace_id", "tool_id", "note_id"),
    ForeignKeyConstraint(
        ["workspace_id", "tool_id"],
        ["tools.workspace_id", "tools.id"],
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["workspace_id", "note_id"],
        ["notes.workspace_id", "notes.id"],
        ondelete="CASCADE",
    ),
)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), nullable=False, unique=True)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    owned_workspaces = relationship(
        "Workspace",
        back_populates="owner",
        cascade="all, delete-orphan",
        passive_deletes=True,
        foreign_keys="Workspace.owner_id",
    )
    workspace_memberships = relationship(
        "WorkspaceMember",
        back_populates="user",
        passive_deletes="all",
    )


class Workspace(Base):
    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint("type IN ('personal', 'group')", name="ck_workspaces_type"),
        CheckConstraint(
            "max_members IS NULL OR max_members > 0",
            name="ck_workspaces_max_members_positive",
        ),
        Index(
            "uq_workspaces_personal_owner",
            "owner_id",
            unique=True,
            sqlite_where=text("type = 'personal'"),
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    type = Column(String(20), nullable=False)
    owner_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    max_members = Column(Integer, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    owner = relationship(
        "User",
        back_populates="owned_workspaces",
        foreign_keys=[owner_id],
    )
    members = relationship(
        "WorkspaceMember",
        back_populates="workspace",
        passive_deletes="all",
    )


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"
    __table_args__ = (
        CheckConstraint("role IN ('owner', 'guest')", name="ck_workspace_members_role"),
        Index(
            "uq_workspace_members_owner",
            "workspace_id",
            unique=True,
            sqlite_where=text("role = 'owner'"),
        ),
    )

    workspace_id = Column(
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    role = Column(String(20), nullable=False)

    workspace = relationship("Workspace", back_populates="members")
    user = relationship("User", back_populates="workspace_memberships")


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (UniqueConstraint("workspace_id", "id"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace = relationship("Workspace")
    title = Column(String(500), nullable=False)
    content = Column(Text, nullable=False)
    category = Column(String(100), nullable=False, default="teoria")
    subcategory = Column(String(100), nullable=True)
    summary = Column(Text, nullable=True)
    tags = Column(Text, nullable=True)
    source_file = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    commands = relationship(
        "Command",
        back_populates="note",
        cascade="all, delete-orphan",
        passive_deletes=True,
        primaryjoin=lambda: and_(
            Note.id == foreign(Command.note_id),
            Note.workspace_id == Command.workspace_id,
        ),
        foreign_keys=lambda: [Command.note_id],
    )
    cves = relationship(
        "CVE",
        back_populates="note",
        cascade="all, delete-orphan",
        passive_deletes=True,
        primaryjoin=lambda: and_(
            Note.id == foreign(CVE.note_id),
            Note.workspace_id == CVE.workspace_id,
        ),
        foreign_keys=lambda: [CVE.note_id],
    )
    tools = relationship(
        "Tool",
        secondary=tool_note,
        back_populates="tools",
        primaryjoin=lambda: and_(
            Note.id == foreign(tool_note.c.note_id),
            Note.workspace_id == foreign(tool_note.c.workspace_id),
        ),
        secondaryjoin=lambda: and_(
            Tool.id == foreign(tool_note.c.tool_id),
            Tool.workspace_id == foreign(tool_note.c.workspace_id),
        ),
    )
    mitre_techniques = relationship(
        "MitreTechnique",
        back_populates="note",
        cascade="all, delete-orphan",
        passive_deletes=True,
        primaryjoin=lambda: and_(
            Note.id == foreign(MitreTechnique.note_id),
            Note.workspace_id == MitreTechnique.workspace_id,
        ),
        foreign_keys=lambda: [MitreTechnique.note_id],
    )


class Command(Base):
    __tablename__ = "commands"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "note_id"],
            ["notes.workspace_id", "notes.id"],
            ondelete="CASCADE",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace = relationship("Workspace")
    command = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    tool_name = Column(String(200), nullable=True)
    os = Column(String(20), nullable=True, default="linux")
    flags = Column(Text, nullable=True)
    examples = Column(Text, nullable=True)
    tags = Column(Text, nullable=True)
    category = Column(String(100), nullable=True)
    note_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    note = relationship(
        "Note",
        back_populates="commands",
        passive_deletes=True,
        primaryjoin=lambda: and_(
            Note.id == foreign(Command.note_id),
            Note.workspace_id == Command.workspace_id,
        ),
        foreign_keys=lambda: [Command.note_id],
    )


class Tool(Base):
    __tablename__ = "tools"
    __table_args__ = (
        UniqueConstraint("workspace_id", "name"),
        UniqueConstraint("workspace_id", "id"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace = relationship("Workspace")
    name = Column(String(200), nullable=False)
    url = Column(String(500), nullable=True)
    description = Column(Text, nullable=True)
    category = Column(String(100), nullable=True)
    tool_type = Column(String(20), nullable=True, default="software")
    use_cases = Column(Text, nullable=True)
    tags = Column(Text, nullable=True)
    requires_api = Column(Boolean, default=False)
    api_info = Column(Text, nullable=True)
    mention_count = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    tools = relationship(
        "Note",
        secondary=tool_note,
        back_populates="tools",
        primaryjoin=lambda: and_(
            Tool.id == foreign(tool_note.c.tool_id),
            Tool.workspace_id == foreign(tool_note.c.workspace_id),
        ),
        secondaryjoin=lambda: and_(
            Note.id == foreign(tool_note.c.note_id),
            Note.workspace_id == foreign(tool_note.c.workspace_id),
        ),
    )


class CVE(Base):
    __tablename__ = "cves"
    __table_args__ = (
        UniqueConstraint("workspace_id", "cve_id"),
        ForeignKeyConstraint(
            ["workspace_id", "note_id"],
            ["notes.workspace_id", "notes.id"],
            ondelete="CASCADE",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace = relationship("Workspace")
    cve_id = Column(String(50), nullable=False)
    title = Column(String(500), nullable=True)
    description = Column(Text, nullable=True)
    severity = Column(String(20), nullable=True)
    cvss = Column(Float, nullable=True)
    affected = Column(Text, nullable=True)
    note_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    note = relationship(
        "Note",
        back_populates="cves",
        passive_deletes=True,
        primaryjoin=lambda: and_(
            Note.id == foreign(CVE.note_id),
            Note.workspace_id == CVE.workspace_id,
        ),
        foreign_keys=lambda: [CVE.note_id],
    )


class GraphEntity(Base):
    """A named cybersecurity entity extracted from notes."""

    __tablename__ = "graph_entities"
    __table_args__ = (
        UniqueConstraint("workspace_id", "name"),
        UniqueConstraint("workspace_id", "id"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace = relationship("Workspace")
    name = Column(String(200), nullable=False)
    entity_type = Column(String(50), nullable=False)
    description = Column(Text, nullable=True)
    frequency = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)


class EntityRelation(Base):
    """Co-occurrence relation between two graph entities in one workspace."""

    __tablename__ = "entity_relations"
    __table_args__ = (
        UniqueConstraint("workspace_id", "entity_a_id", "entity_b_id"),
        ForeignKeyConstraint(
            ["workspace_id", "entity_a_id"],
            ["graph_entities.workspace_id", "graph_entities.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "entity_b_id"],
            ["graph_entities.workspace_id", "graph_entities.id"],
            ondelete="CASCADE",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace = relationship("Workspace")
    entity_a_id = Column(Integer, nullable=False)
    entity_b_id = Column(Integer, nullable=False)
    weight = Column(Integer, default=1)


class OsintResult(Base):
    __tablename__ = "osint_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace = relationship("Workspace")
    query = Column(String(500), nullable=False)
    query_type = Column(String(50), nullable=False)
    result = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class MitreTechnique(Base):
    """MITRE ATT&CK technique extracted from a note."""

    __tablename__ = "mitre_techniques"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "note_id"],
            ["notes.workspace_id", "notes.id"],
            ondelete="CASCADE",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace = relationship("Workspace")
    note_id = Column(Integer, nullable=True)
    technique_id = Column(String(20), nullable=False)
    technique_name = Column(String(300), nullable=True)
    tactic = Column(String(100), nullable=True)
    context_snippet = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    note = relationship(
        "Note",
        back_populates="mitre_techniques",
        passive_deletes=True,
        primaryjoin=lambda: and_(
            Note.id == foreign(MitreTechnique.note_id),
            Note.workspace_id == MitreTechnique.workspace_id,
        ),
        foreign_keys=lambda: [MitreTechnique.note_id],
    )


class AuditProgress(Base):
    __tablename__ = "audit_progress"
    __table_args__ = (UniqueConstraint("workspace_id", "audit_type", "item_id"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace = relationship("Workspace")
    audit_type = Column(String(50), nullable=False)
    item_id = Column(String(50), nullable=False)
    done = Column(Boolean, default=False)
    notes = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
