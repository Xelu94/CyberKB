import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Agentes-CyberKB" / "Editor" / "Agente-BBDD"))

from database import Base
from models import (
    CVE,
    Command,
    EntityRelation,
    GraphEntity,
    MitreTechnique,
    Note,
    Tool,
    User,
    Workspace,
)
from agente_bbdd import Agrupacion, _procesar


class AgentWorkspaceIsolationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
        )

        with self.session_factory() as db:
            owner_one = User(username="agent_owner_one", password_hash="unused")
            owner_two = User(username="agent_owner_two", password_hash="unused")
            db.add_all([owner_one, owner_two])
            db.flush()
            workspace_one = Workspace(
                name="Agent workspace one",
                type="personal",
                owner_id=owner_one.id,
            )
            workspace_two = Workspace(
                name="Agent workspace two",
                type="personal",
                owner_id=owner_two.id,
            )
            db.add_all([workspace_one, workspace_two])
            db.commit()
            self.workspace_ids = (workspace_one.id, workspace_two.id)

    def tearDown(self):
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    @staticmethod
    def grouping():
        return Agrupacion(
            id_resumen="same-summary-id",
            titulo="Same title",
            resumen="Same content",
            source="test",
            archivo_original="same-file.txt",
            tools=[{"name": "Same tool", "description": "Workspace-specific"}],
            commands=[
                {
                    "command": "same command",
                    "description": "Workspace-specific",
                    "tool_name": "Same tool",
                    "os": "linux",
                    "flags": ["-v"],
                }
            ],
            cves=[
                {
                    "cve_id": "CVE-2025-12345",
                    "title": "Same CVE",
                    "description": "Workspace-specific",
                }
            ],
            mitre=[
                {
                    "technique_id": "T1059",
                    "technique_name": "Command and Scripting Interpreter",
                    "tactic": "Execution",
                    "context_snippet": "Workspace-specific",
                }
            ],
            entities=[
                {"name": "Same actor", "type": "person"},
                {"name": "Same target", "type": "technology"},
            ],
            relations=[["Same actor", "Same target"]],
        )

    def test_ingestion_upserts_and_relationships_stay_within_workspace(self):
        with (
            patch("agente_bbdd.SessionLocal", self.session_factory),
            patch("agente_bbdd._entregar_obsi", return_value=True),
        ):
            for workspace_id in self.workspace_ids:
                result = _procesar(self.grouping(), workspace_id)
                self.assertTrue(result["guardado"])
                self.assertEqual(result["entidades"], 2)
                self.assertEqual(result["relaciones"], 1)

        with self.session_factory() as db:
            for workspace_id in self.workspace_ids:
                note = db.query(Note).filter_by(
                    workspace_id=workspace_id,
                    title="Same title",
                ).one()
                self.assertEqual(len(note.commands), 1)
                self.assertEqual(len(note.cves), 1)
                self.assertEqual(len(note.mitre_techniques), 1)
                self.assertEqual(len(note.tools), 1)
                self.assertEqual(
                    db.query(Tool).filter_by(
                        workspace_id=workspace_id,
                        name="Same tool",
                    ).count(),
                    1,
                )
                self.assertEqual(
                    db.query(Command).filter_by(
                        workspace_id=workspace_id,
                        command="same command",
                    ).count(),
                    1,
                )
                self.assertEqual(
                    db.query(CVE).filter_by(
                        workspace_id=workspace_id,
                        cve_id="CVE-2025-12345",
                    ).count(),
                    1,
                )
                self.assertEqual(
                    db.query(MitreTechnique).filter_by(
                        workspace_id=workspace_id,
                        technique_id="T1059",
                    ).count(),
                    1,
                )
                self.assertEqual(
                    db.query(GraphEntity).filter_by(workspace_id=workspace_id).count(),
                    2,
                )
                self.assertEqual(
                    db.query(EntityRelation).filter_by(workspace_id=workspace_id).count(),
                    1,
                )
