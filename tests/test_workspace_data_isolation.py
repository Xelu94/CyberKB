import sys
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.middleware.sessions import SessionMiddleware

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Agentes-CyberKB" / "Editor" / "Escritor"))

from database import Base, get_db
from layers.routers.audits import router as audits_router
from layers.routers.auth import router as auth_router
from layers.routers.chat import router as chat_router
from layers.routers.commands import router as commands_router
from layers.routers.cves import router as cves_router
from layers.routers.graph import router as graph_router
from layers.routers.mitre import router as mitre_router
from layers.routers.notes import router as notes_router
from layers.routers.osint import router as osint_router
from layers.routers.tools import router as tools_router
from layers.routers.workspaces import router as workspaces_router
from models import (
    AuditProgress,
    Command,
    CVE,
    EntityRelation,
    GraphEntity,
    MitreTechnique,
    Note,
    OsintResult,
    Tool,
    Workspace,
    WorkspaceMember,
    entity_note_map,
    tool_note,
)


class WorkspaceDataIsolationTests(unittest.TestCase):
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

        app = FastAPI()
        app.add_middleware(SessionMiddleware, secret_key="workspace-data-test-secret")
        app.include_router(auth_router, prefix="/api/auth")
        for router in (
            notes_router,
            commands_router,
            tools_router,
            cves_router,
            graph_router,
            mitre_router,
            audits_router,
            chat_router,
            osint_router,
            workspaces_router,
        ):
            app.include_router(router)

        def override_get_db():
            with self.session_factory() as db:
                yield db

        app.dependency_overrides[get_db] = override_get_db
        self.app = app
        self.clients = []

    def tearDown(self):
        for client in self.clients:
            client.close()
        self.app.dependency_overrides.clear()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def make_client(self):
        client = TestClient(self.app, raise_server_exceptions=False)
        self.clients.append(client)
        return client

    def register(self, client, username):
        response = client.post(
            "/api/auth/register",
            json={"username": username, "password": "valid-test-password"},
        )
        self.assertEqual(response.status_code, 201, response.text)
        user_id = response.json()["id"]
        with self.session_factory() as db:
            workspace = db.query(Workspace).filter_by(
                owner_id=user_id,
                type="personal",
            ).one()
            return user_id, workspace.id

    @staticmethod
    def note_payload(title, **extra):
        return {
            "title": title,
            "content": f"content for {title}",
            "category": "test",
            **extra,
        }

    def test_crud_search_export_and_bulk_delete_are_workspace_scoped(self):
        alice = self.make_client()
        _, alice_workspace = self.register(alice, "data_alice")
        bob = self.make_client()
        _, bob_workspace = self.register(bob, "data_bob")

        alice_note = alice.post(
            "/api/notes",
            params={"workspace_id": alice_workspace},
            json=self.note_payload("alice secret", workspace_id=bob_workspace),
        )
        bob_note = bob.post(
            "/api/notes",
            params={"workspace_id": bob_workspace},
            json=self.note_payload("bob secret"),
        )
        self.assertEqual(alice_note.status_code, 201, alice_note.text)
        self.assertEqual(bob_note.status_code, 201, bob_note.text)
        alice_note_id = alice_note.json()["id"]
        bob_note_id = bob_note.json()["id"]

        with self.session_factory() as db:
            self.assertEqual(db.get(Note, alice_note_id).workspace_id, alice_workspace)

        self.assertEqual(
            [row["title"] for row in alice.get(
                "/api/notes",
                params={"workspace_id": alice_workspace},
            ).json()],
            ["alice secret"],
        )
        self.assertEqual(
            alice.get(
                f"/api/notes/{bob_note_id}",
                params={"workspace_id": alice_workspace},
            ).status_code,
            404,
        )
        self.assertEqual(
            alice.get(
                "/api/notes",
                params={"workspace_id": bob_workspace},
            ).status_code,
            404,
        )
        self.assertEqual(
            alice.put(
                f"/api/notes/{bob_note_id}",
                params={"workspace_id": alice_workspace},
                json=self.note_payload("tampered"),
            ).status_code,
            404,
        )
        self.assertEqual(
            alice.delete(
                f"/api/notes/{bob_note_id}",
                params={"workspace_id": alice_workspace},
            ).status_code,
            404,
        )

        searched = alice.get(
            "/api/search",
            params={"q": "secret", "workspace_id": alice_workspace},
        ).json()
        self.assertEqual([row["title"] for row in searched["notes"]], ["alice secret"])
        exported = alice.get(
            "/api/export",
            params={"workspace_id": alice_workspace},
        ).json()
        self.assertEqual([row["title"] for row in exported["notes"]], ["alice secret"])

        self.assertEqual(
            alice.post(
                "/api/commands",
                params={"workspace_id": alice_workspace},
                json={
                    "command": "same command",
                    "tool_name": "same tool",
                    "category": "same",
                    "workspace_id": bob_workspace,
                },
            ).status_code,
            201,
        )
        self.assertEqual(
            bob.post(
                "/api/commands",
                params={"workspace_id": bob_workspace},
                json={
                    "command": "same command",
                    "tool_name": "same tool",
                    "category": "same",
                },
            ).status_code,
            201,
        )
        alice_commands = alice.get(
            "/api/commands",
            params={"workspace_id": alice_workspace},
        ).json()
        self.assertEqual([row["command"] for row in alice_commands], ["same command"])

        alice_tool = alice.post(
            "/api/tools",
            params={"workspace_id": alice_workspace},
            json={"name": "same tool"},
        )
        bob_tool = bob.post(
            "/api/tools",
            params={"workspace_id": bob_workspace},
            json={"name": "same tool"},
        )
        self.assertEqual(alice_tool.status_code, 201, alice_tool.text)
        self.assertEqual(bob_tool.status_code, 201, bob_tool.text)
        self.assertNotEqual(alice_tool.json()["id"], bob_tool.json()["id"])
        alice_tool_detail = alice.get(
            f"/api/tools/{alice_tool.json()['id']}",
            params={"workspace_id": alice_workspace},
        )
        self.assertEqual(alice_tool_detail.status_code, 200, alice_tool_detail.text)
        self.assertEqual(
            [row["command"] for row in alice_tool_detail.json()["commands"]],
            ["same command"],
        )

        alice_cve = alice.post(
            "/api/cves",
            params={"workspace_id": alice_workspace},
            json={"cve_id": "CVE-2024-12345", "workspace_id": bob_workspace},
        )
        bob_cve = bob.post(
            "/api/cves",
            params={"workspace_id": bob_workspace},
            json={"cve_id": "CVE-2024-12345"},
        )
        self.assertEqual(alice_cve.status_code, 200, alice_cve.text)
        self.assertEqual(bob_cve.status_code, 200, bob_cve.text)
        self.assertNotEqual(alice_cve.json()["id"], bob_cve.json()["id"])
        self.assertEqual(
            alice.delete(
                f"/api/cves/{bob_cve.json()['id']}",
                params={"workspace_id": alice_workspace},
            ).status_code,
            404,
        )

        with self.session_factory() as db:
            db.add_all(
                [
                    MitreTechnique(
                        workspace_id=alice_workspace,
                        technique_id="T1059",
                        technique_name="Alice technique",
                    ),
                    MitreTechnique(
                        workspace_id=bob_workspace,
                        technique_id="T1059",
                        technique_name="Bob technique",
                    ),
                ]
            )
            db.commit()
        self.assertEqual(
            alice.delete(
                "/api/mitre/technique/T1059",
                params={"workspace_id": alice_workspace},
            ).status_code,
            204,
        )
        self.assertEqual(
            [row["technique_name"] for rows in bob.get(
                "/api/mitre",
                params={"workspace_id": bob_workspace},
            ).json()["tactics"].values() for row in rows],
            ["Bob technique"],
        )
        self.assertEqual(
            len(alice.get(
                "/api/cves",
                params={"workspace_id": alice_workspace},
            ).json()),
            1,
        )

        with self.session_factory() as db:
            db.add_all(
                [
                    AuditProgress(
                        workspace_id=alice_workspace,
                        audit_type="web",
                        item_id="one",
                        done=True,
                    ),
                    AuditProgress(
                        workspace_id=bob_workspace,
                        audit_type="web",
                        item_id="one",
                        done=False,
                    ),
                    OsintResult(
                        workspace_id=alice_workspace,
                        query="alice query",
                        query_type="whois",
                        result='{"owner":"alice"}',
                    ),
                    OsintResult(
                        workspace_id=bob_workspace,
                        query="bob query",
                        query_type="whois",
                        result='{"owner":"bob"}',
                    ),
                ]
            )
            db.commit()

        self.assertEqual(
            alice.get(
                "/api/audit/web/progress",
                params={"workspace_id": alice_workspace},
            ).json(),
            {"one": {"done": True, "notes": None}},
        )
        self.assertEqual(
            alice.delete(
                "/api/audit/web/reset",
                params={"workspace_id": alice_workspace},
            ).status_code,
            200,
        )
        with self.session_factory() as db:
            self.assertEqual(
                db.query(AuditProgress).filter_by(workspace_id=alice_workspace).count(),
                0,
            )
            self.assertEqual(
                db.query(AuditProgress).filter_by(workspace_id=bob_workspace).count(),
                1,
            )
        alice_history = alice.get(
            "/api/osint/history",
            params={"workspace_id": alice_workspace},
        ).json()
        self.assertEqual([row["query"] for row in alice_history], ["alice query"])
        alice_result_id = alice_history[0]["id"]
        self.assertEqual(
            alice.get(
                f"/api/osint/history/{alice_result_id}",
                params={"workspace_id": bob_workspace},
            ).status_code,
            404,
        )

        cleared = alice.delete(
            "/api/osint/history",
            params={"workspace_id": alice_workspace},
        )
        self.assertEqual(cleared.status_code, 200)
        with self.session_factory() as db:
            self.assertEqual(
                db.query(OsintResult).filter_by(workspace_id=alice_workspace).count(),
                0,
            )
            self.assertEqual(
                db.query(OsintResult).filter_by(workspace_id=bob_workspace).count(),
                1,
            )

        self.assertEqual(
            alice.delete(
                "/api/notes/all",
                params={"workspace_id": alice_workspace},
            ).status_code,
            204,
        )
        with self.session_factory() as db:
            self.assertIsNone(db.get(Note, alice_note_id))
            self.assertIsNotNone(db.get(Note, bob_note_id))
            self.assertEqual(db.query(Command).filter_by(workspace_id=alice_workspace).count(), 0)
            self.assertEqual(db.query(Command).filter_by(workspace_id=bob_workspace).count(), 1)

    def test_graph_joins_and_composite_relationships_cannot_cross_workspaces(self):
        alice = self.make_client()
        _, alice_workspace = self.register(alice, "graph_alice")
        bob = self.make_client()
        _, bob_workspace = self.register(bob, "graph_bob")

        alice_note = alice.post(
            "/api/notes",
            params={"workspace_id": alice_workspace},
            json=self.note_payload("alice graph note"),
        ).json()
        bob_note = bob.post(
            "/api/notes",
            params={"workspace_id": bob_workspace},
            json=self.note_payload("bob graph note"),
        ).json()
        alice_tool = alice.post(
            "/api/tools",
            params={"workspace_id": alice_workspace},
            json={"name": "alice graph tool"},
        ).json()

        with self.session_factory() as db:
            alice_entity = GraphEntity(
                workspace_id=alice_workspace,
                name="Alice entity",
                entity_type="person",
            )
            alice_entity_two = GraphEntity(
                workspace_id=alice_workspace,
                name="Alice entity two",
                entity_type="technology",
            )
            bob_entity = GraphEntity(
                workspace_id=bob_workspace,
                name="Bob entity",
                entity_type="person",
            )
            db.add_all([alice_entity, alice_entity_two, bob_entity])
            db.flush()
            db.execute(
                entity_note_map.insert().values(
                    workspace_id=alice_workspace,
                    entity_id=alice_entity.id,
                    note_id=alice_note["id"],
                )
            )
            db.execute(
                entity_note_map.insert().values(
                    workspace_id=bob_workspace,
                    entity_id=bob_entity.id,
                    note_id=bob_note["id"],
                )
            )
            db.add(
                EntityRelation(
                    workspace_id=alice_workspace,
                    entity_a_id=alice_entity.id,
                    entity_b_id=alice_entity_two.id,
                )
            )
            db.commit()

            with self.assertRaises(IntegrityError):
                db.add(
                    EntityRelation(
                        workspace_id=alice_workspace,
                        entity_a_id=alice_entity.id,
                        entity_b_id=bob_entity.id,
                    )
                )
                db.flush()
            db.rollback()

        with self.session_factory() as db:
            db.execute(
                tool_note.insert().values(
                    workspace_id=alice_workspace,
                    tool_id=alice_tool["id"],
                    note_id=alice_note["id"],
                )
            )
            db.commit()

        graph = alice.get(
            "/api/graph",
            params={"workspace_id": alice_workspace},
        ).json()
        self.assertEqual({node["name"] for node in graph["nodes"]}, {"Alice entity", "Alice entity two"})
        self.assertEqual(len(graph["edges"]), 1)
        self.assertEqual(
            alice.get(
                f"/api/notes/{alice_note['id']}",
                params={"workspace_id": alice_workspace},
            ).json()["tools"][0]["name"],
            "alice graph tool",
        )

        with self.session_factory() as db:
            self.assertEqual(db.query(WorkspaceMember).filter_by(
                workspace_id=alice_workspace,
            ).one().role, "owner")
            self.assertEqual(db.query(MitreTechnique).filter_by(
                workspace_id=alice_workspace,
            ).count(), 0)

    def test_guest_has_same_data_permissions_in_a_shared_workspace(self):
        owner = self.make_client()
        owner_id, _ = self.register(owner, "shared_owner")
        guest = self.make_client()
        guest_id, _ = self.register(guest, "shared_guest")

        with self.session_factory() as db:
            workspace = Workspace(
                name="Shared data",
                type="group",
                owner_id=owner_id,
            )
            db.add(workspace)
            db.flush()
            workspace_id = workspace.id
            db.add_all(
                [
                    WorkspaceMember(
                        workspace_id=workspace_id,
                        user_id=owner_id,
                        role="owner",
                    ),
                    WorkspaceMember(
                        workspace_id=workspace_id,
                        user_id=guest_id,
                        role="guest",
                    ),
                ]
            )
            db.commit()

        created = guest.post(
            "/api/notes",
            params={"workspace_id": workspace_id},
            json=self.note_payload("guest-created"),
        )
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(
            owner.get(
                f"/api/notes/{created.json()['id']}",
                params={"workspace_id": workspace_id},
            ).status_code,
            200,
        )
        self.assertEqual(
            guest.put(
                f"/api/notes/{created.json()['id']}",
                params={"workspace_id": workspace_id},
                json=self.note_payload("guest-updated"),
            ).status_code,
            200,
        )

    def test_multiple_users_and_groups_only_see_and_change_member_workspace_data(self):
        juan = self.make_client()
        juan_id, juan_personal = self.register(juan, "juan_multi")
        pedro = self.make_client()
        pedro_id, pedro_personal = self.register(pedro, "pedro_multi")
        maria = self.make_client()
        maria_id, maria_personal = self.register(maria, "maria_multi")
        carlos = self.make_client()
        _, carlos_personal = self.register(carlos, "carlos_multi")

        def create_group(client, name):
            response = client.post("/workspaces", json={"name": name})
            self.assertEqual(response.status_code, 201, response.text)
            return response.json()["id"]

        juan_group_one = create_group(juan, "Juan group one")
        juan_group_two = create_group(juan, "Juan group two")
        maria_group = create_group(maria, "Maria group")

        def add_guest(client, workspace_id, username):
            response = client.post(
                f"/workspaces/{workspace_id}/members",
                json={"username": username},
            )
            self.assertEqual(response.status_code, 201, response.text)

        add_guest(juan, juan_group_one, "pedro_multi")
        add_guest(juan, juan_group_two, "maria_multi")
        add_guest(maria, maria_group, "pedro_multi")

        workspaces = {
            "juan": {item["id"]: item for item in juan.get("/workspaces").json()},
            "pedro": {item["id"]: item for item in pedro.get("/workspaces").json()},
            "maria": {item["id"]: item for item in maria.get("/workspaces").json()},
            "carlos": {item["id"]: item for item in carlos.get("/workspaces").json()},
        }
        self.assertEqual(
            {workspace_id: item["role"] for workspace_id, item in workspaces["pedro"].items()},
            {
                pedro_personal: "owner",
                juan_group_one: "guest",
                maria_group: "guest",
            },
        )
        self.assertNotIn(juan_group_two, workspaces["pedro"])
        self.assertEqual(
            {workspace_id: item["role"] for workspace_id, item in workspaces["maria"].items()},
            {
                maria_personal: "owner",
                maria_group: "owner",
                juan_group_two: "guest",
            },
        )
        self.assertEqual(set(workspaces["carlos"]), {carlos_personal})

        personal_workspaces = {
            "juan": juan_personal,
            "pedro": pedro_personal,
            "maria": maria_personal,
            "carlos": carlos_personal,
        }
        clients = {"juan": juan, "pedro": pedro, "maria": maria, "carlos": carlos}
        personal_note_ids = {}
        for username, workspace_id in personal_workspaces.items():
            response = clients[username].post(
                "/api/notes",
                params={"workspace_id": workspace_id},
                json=self.note_payload(f"{username} private note"),
            )
            self.assertEqual(response.status_code, 201, response.text)
            personal_note_ids[username] = response.json()["id"]

        guest_note = pedro.post(
            "/api/notes",
            params={"workspace_id": juan_group_one},
            json=self.note_payload("Pedro shared note"),
        )
        self.assertEqual(guest_note.status_code, 201, guest_note.text)
        guest_note_id = guest_note.json()["id"]
        self.assertEqual(
            juan.get(
                f"/api/notes/{guest_note_id}",
                params={"workspace_id": juan_group_one},
            ).status_code,
            200,
        )
        self.assertEqual(
            pedro.get(
                "/api/notes",
                params={"workspace_id": juan_group_one},
            ).json()[0]["title"],
            "Pedro shared note",
        )
        self.assertEqual(
            maria.get(
                "/api/notes",
                params={"workspace_id": juan_group_one},
            ).status_code,
            404,
        )
        updated = juan.put(
            f"/api/notes/{guest_note_id}",
            params={"workspace_id": juan_group_one},
            json=self.note_payload("Juan updated shared note"),
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["title"], "Juan updated shared note")
        self.assertEqual(
            pedro.get(
                f"/api/notes/{guest_note_id}",
                params={"workspace_id": juan_group_one},
            ).json()["title"],
            "Juan updated shared note",
        )

        for workspace_id in (juan_personal, juan_group_one):
            tool = juan.post(
                "/api/tools",
                params={"workspace_id": workspace_id},
                json={"name": "Same name in different workspaces"},
            )
            cve = juan.post(
                "/api/cves",
                params={"workspace_id": workspace_id},
                json={"cve_id": "CVE-2025-67890"},
            )
            self.assertEqual(tool.status_code, 201, tool.text)
            self.assertEqual(cve.status_code, 200, cve.text)
        with self.session_factory() as db:
            self.assertEqual(
                db.query(Tool).filter(
                    Tool.workspace_id.in_([juan_personal, juan_group_one]),
                    Tool.name == "Same name in different workspaces",
                ).count(),
                2,
            )
            self.assertEqual(
                db.query(CVE).filter(
                    CVE.workspace_id.in_([juan_personal, juan_group_one]),
                    CVE.cve_id == "CVE-2025-67890",
                ).count(),
                2,
            )
        self.assertEqual(
            pedro.delete(
                f"/api/notes/{guest_note_id}",
                params={"workspace_id": juan_group_one},
            ).status_code,
            204,
        )

        visible_ids = {
            "juan": juan_personal,
            "pedro": juan_group_one,
            "maria": maria_personal,
            "carlos": carlos_personal,
        }
        for username, visible_workspace_id in visible_ids.items():
            note_list = clients[username].get(
                "/api/notes",
                params={"workspace_id": visible_workspace_id},
            )
            self.assertEqual(note_list.status_code, 200, note_list.text)
            self.assertEqual(
                {note["title"] for note in note_list.json()},
                {"juan private note"} if username == "juan" else
                {"maria private note"} if username == "maria" else
                {f"{username} private note"} if username == "carlos" else
                set(),
            )

        self.assertEqual(
            pedro.get(
                f"/api/notes/{personal_note_ids['juan']}",
                params={"workspace_id": juan_personal},
            ).status_code,
            404,
        )
        self.assertEqual(
            pedro.get(
                "/api/notes",
                params={"workspace_id": juan_group_two},
            ).status_code,
            404,
        )
        shared_search = pedro.get(
            "/api/search",
            params={"q": "shared", "workspace_id": juan_group_one},
        )
        self.assertEqual(shared_search.status_code, 200, shared_search.text)
        self.assertEqual(shared_search.json()["notes"], [])

        with self.session_factory() as db:
            for username, workspace_id in personal_workspaces.items():
                note = db.query(Note).filter_by(
                    workspace_id=workspace_id,
                    title=f"{username} private note",
                ).one()
                self.assertEqual(note.workspace_id, workspace_id)
            self.assertEqual(
                db.query(Note).filter_by(id=guest_note_id).count(),
                0,
            )

    def test_audit_progress_and_workspace_member_options_are_workspace_scoped(self):
        owner = self.make_client()
        _, personal_workspace = self.register(owner, "audit_owner")
        guest = self.make_client()
        self.register(guest, "audit_guest")

        group_response = owner.post("/workspaces", json={"name": "Audit group"})
        self.assertEqual(group_response.status_code, 201, group_response.text)
        group_workspace = group_response.json()["id"]

        users_response = owner.get(f"/workspaces/{group_workspace}/users")
        self.assertEqual(users_response.status_code, 200, users_response.text)
        users = {candidate["username"]: candidate for candidate in users_response.json()}
        self.assertTrue(users["audit_owner"]["is_member"])
        self.assertFalse(users["audit_guest"]["is_member"])

        add_guest = owner.post(
            f"/workspaces/{group_workspace}/members",
            json={"username": "audit_guest"},
        )
        self.assertEqual(add_guest.status_code, 201, add_guest.text)
        users = {
            candidate["username"]: candidate
            for candidate in owner.get(f"/workspaces/{group_workspace}/users").json()
        }
        self.assertTrue(users["audit_guest"]["is_member"])
        self.assertEqual(
            guest.get(f"/workspaces/{group_workspace}/users").status_code,
            403,
        )
        self.assertEqual(
            owner.post(
                f"/workspaces/{group_workspace}/members",
                json={"username": "audit_guest"},
            ).status_code,
            409,
        )

        item_path = "/api/audit/web-app/item/w1"
        self.assertEqual(
            owner.post(
                item_path,
                params={"workspace_id": personal_workspace},
                json={"done": True, "notes": "Personal check"},
            ).status_code,
            200,
        )
        self.assertEqual(
            owner.post(
                item_path,
                params={"workspace_id": group_workspace},
                json={"done": False, "notes": "Group check"},
            ).status_code,
            200,
        )

        personal_progress = owner.get(
            "/api/audit/web-app/progress",
            params={"workspace_id": personal_workspace},
        )
        group_progress = owner.get(
            "/api/audit/web-app/progress",
            params={"workspace_id": group_workspace},
        )
        guest_progress = guest.get(
            "/api/audit/web-app/progress",
            params={"workspace_id": group_workspace},
        )
        self.assertEqual(personal_progress.json()["w1"], {"done": True, "notes": "Personal check"})
        self.assertEqual(group_progress.json()["w1"], {"done": False, "notes": "Group check"})
        self.assertEqual(guest_progress.json(), group_progress.json())


if __name__ == "__main__":
    unittest.main()
