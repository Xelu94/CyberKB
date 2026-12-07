import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.middleware.sessions import SessionMiddleware

from database import Base, get_db
from layers.routers.auth import router as auth_router
from layers.routers.workspaces import router as workspaces_router
from models import Note, User, Workspace, WorkspaceMember


class AuthWorkspaceTests(unittest.TestCase):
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
        app.add_middleware(SessionMiddleware, secret_key="workspace-test-secret")
        app.include_router(auth_router, prefix="/api/auth")
        app.include_router(workspaces_router)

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
        return response.json()["id"]

    def create_group(self, owner_id, name, guest_ids=()):
        with self.session_factory() as db:
            workspace = Workspace(name=name, type="group", owner_id=owner_id)
            db.add(workspace)
            db.flush()
            db.add(WorkspaceMember(
                workspace_id=workspace.id,
                user_id=owner_id,
                role="owner",
            ))
            for guest_id in guest_ids:
                db.add(WorkspaceMember(
                    workspace_id=workspace.id,
                    user_id=guest_id,
                    role="guest",
                ))
            db.commit()
            return workspace.id

    def add_note(self, workspace_id, title):
        with self.session_factory() as db:
            db.add(Note(
                workspace_id=workspace_id,
                title=title,
                content="test content",
            ))
            db.commit()

    def test_register_creates_personal_workspace_and_login_still_works(self):
        client = self.make_client()
        user_id = self.register(client, "account_owner")

        with self.session_factory() as db:
            workspace = db.query(Workspace).filter_by(
                owner_id=user_id,
                type="personal",
            ).one()
            member = db.get(WorkspaceMember, (workspace.id, user_id))
            self.assertIsNotNone(member)
            self.assertEqual(member.role, "owner")

        client.post("/api/auth/logout")
        self.assertEqual(client.get("/api/auth/me").status_code, 401)
        response = client.post(
            "/api/auth/login",
            json={"username": "ACCOUNT_OWNER", "password": "valid-test-password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(client.get("/api/auth/me").json()["id"], user_id)
        self.assertEqual(
            client.post(
                "/api/auth/login",
                json={"username": "account_owner", "password": "wrong-password"},
            ).status_code,
            401,
        )

    def test_failed_personal_workspace_creation_rolls_back_user(self):
        with self.engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TRIGGER reject_workspace_insert "
                "BEFORE INSERT ON workspaces "
                "BEGIN SELECT RAISE(ABORT, 'test failure'); END"
            )

        response = self.make_client().post(
            "/api/auth/register",
            json={"username": "rollback_user", "password": "valid-test-password"},
        )
        self.assertEqual(response.status_code, 500)

        with self.session_factory() as db:
            self.assertEqual(
                db.query(User).filter_by(username="rollback_user").count(),
                0,
            )
            self.assertEqual(
                db.query(Workspace).filter_by(name="rollback_user (personal)").count(),
                0,
            )

        with self.engine.begin() as connection:
            connection.exec_driver_sql("DROP TRIGGER reject_workspace_insert")

    def test_owner_deletion_removes_personal_workspace_and_multiple_groups(self):
        client = self.make_client()
        owner_id = self.register(client, "multi_group_owner")
        with self.session_factory() as db:
            personal = db.query(Workspace).filter_by(
                owner_id=owner_id,
                type="personal",
            ).one()
            personal_id = personal.id

        group_ids = [
            self.create_group(owner_id, "owner-group-one"),
            self.create_group(owner_id, "owner-group-two"),
        ]
        all_workspace_ids = [personal_id, *group_ids]
        for workspace_id in all_workspace_ids:
            self.add_note(workspace_id, f"note-{workspace_id}")

        response = client.request(
            "DELETE",
            "/api/auth/me",
            json={"password": "valid-test-password"},
        )
        self.assertEqual(response.status_code, 204, response.text)
        self.assertEqual(client.get("/api/auth/me").status_code, 401)

        with self.session_factory() as db:
            self.assertIsNone(db.get(User, owner_id))
            self.assertEqual(
                db.scalar(
                    select(func.count())
                    .select_from(Workspace)
                    .where(Workspace.id.in_(all_workspace_ids))
                ),
                0,
            )
            self.assertEqual(
                db.scalar(
                    select(func.count())
                    .select_from(Note)
                    .where(Note.workspace_id.in_(all_workspace_ids))
                ),
                0,
            )

    def test_guest_deletion_preserves_groups_owned_by_other_users(self):
        owner_one = self.register(self.make_client(), "first_owner")
        owner_two = self.register(self.make_client(), "second_owner")
        guest_client = self.make_client()
        guest_id = self.register(guest_client, "shared_guest")

        group_one = self.create_group(owner_one, "first-owner-group", [guest_id])
        group_two = self.create_group(owner_two, "second-owner-group", [guest_id])
        self.add_note(group_one, "first-owner-note")
        self.add_note(group_two, "second-owner-note")
        with self.session_factory() as db:
            guest_personal_id = db.query(Workspace).filter_by(
                owner_id=guest_id,
                type="personal",
            ).one().id

        response = guest_client.request(
            "DELETE",
            "/api/auth/me",
            json={"password": "valid-test-password"},
        )
        self.assertEqual(response.status_code, 204, response.text)

        with self.session_factory() as db:
            self.assertIsNone(db.get(User, guest_id))
            self.assertIsNone(db.get(Workspace, guest_personal_id))
            for group_id in (group_one, group_two):
                self.assertIsNotNone(db.get(Workspace, group_id))
                self.assertIsNone(db.get(WorkspaceMember, (group_id, guest_id)))
                self.assertEqual(
                    db.query(Note).filter_by(workspace_id=group_id).count(),
                    1,
                )
            self.assertIsNotNone(db.get(User, owner_one))
            self.assertIsNotNone(db.get(User, owner_two))

    def test_workspace_creation_lists_only_memberships_and_adds_guests(self):
        owner_client = self.make_client()
        owner_id = self.register(owner_client, "workspace_owner")
        guest_client = self.make_client()
        guest_id = self.register(guest_client, "workspace_guest")
        unrelated_client = self.make_client()
        self.register(unrelated_client, "unrelated_user")

        rejected = owner_client.post(
            "/workspaces",
            json={
                "name": "Shared workspace",
                "type": "personal",
                "owner_id": guest_id,
            },
        )
        self.assertEqual(rejected.status_code, 422, rejected.text)

        created = owner_client.post(
            "/workspaces",
            json={"name": "Shared workspace", "max_members": 2},
        )
        self.assertEqual(created.status_code, 201, created.text)
        workspace_id = created.json()["id"]
        self.assertEqual(created.json()["type"], "group")
        self.assertEqual(created.json()["role"], "owner")

        added = owner_client.post(
            f"/workspaces/{workspace_id}/members",
            json={"username": "WORKSPACE_GUEST"},
        )
        self.assertEqual(added.status_code, 201, added.text)
        self.assertEqual(added.json()["user_id"], guest_id)
        self.assertEqual(added.json()["role"], "guest")

        owner_workspaces = owner_client.get("/workspaces").json()
        self.assertEqual(
            {(item["type"], item["role"]) for item in owner_workspaces},
            {("personal", "owner"), ("group", "owner")},
        )
        guest_workspaces = guest_client.get("/workspaces").json()
        self.assertEqual(
            {(item["type"], item["role"]) for item in guest_workspaces},
            {("personal", "owner"), ("group", "guest")},
        )
        self.assertEqual(
            [item["type"] for item in unrelated_client.get("/workspaces").json()],
            ["personal"],
        )

        members = owner_client.get(f"/workspaces/{workspace_id}/members")
        self.assertEqual(members.status_code, 200, members.text)
        self.assertEqual(
            {(item["user_id"], item["role"]) for item in members.json()["members"]},
            {(owner_id, "owner"), (guest_id, "guest")},
        )

    def test_workspace_admin_permissions_member_limit_and_deletion(self):
        owner_client = self.make_client()
        owner_id = self.register(owner_client, "admin_owner")
        guest_client = self.make_client()
        guest_id = self.register(guest_client, "admin_guest")
        additional_client = self.make_client()
        self.register(additional_client, "additional_guest")

        with self.session_factory() as db:
            inactive = User(
                username="inactive_guest",
                password_hash="not-used",
                is_active=False,
            )
            db.add(inactive)
            db.commit()

        created = owner_client.post(
            "/workspaces",
            json={"name": "Limited group", "max_members": 2},
        )
        self.assertEqual(created.status_code, 201, created.text)
        workspace_id = created.json()["id"]
        self.add_note(workspace_id, "group data")
        self.assertEqual(
            owner_client.post(
                f"/workspaces/{workspace_id}/members",
                json={"username": "admin_guest"},
            ).status_code,
            201,
        )

        self.assertEqual(
            owner_client.post(
                f"/workspaces/{workspace_id}/members",
                json={"username": "additional_guest"},
            ).status_code,
            409,
        )
        self.assertEqual(
            owner_client.post(
                f"/workspaces/{workspace_id}/members",
                json={"username": "inactive_guest"},
            ).status_code,
            404,
        )
        self.assertEqual(
            owner_client.post(
                f"/workspaces/{workspace_id}/members",
                json={"username": "missing_user"},
            ).status_code,
            404,
        )
        self.assertEqual(
            owner_client.post(
                f"/workspaces/{workspace_id}/members",
                json={"username": "admin_guest", "role": "owner"},
            ).status_code,
            422,
        )

        self.assertEqual(
            guest_client.get(f"/workspaces/{workspace_id}/members").status_code,
            403,
        )
        self.assertEqual(
            guest_client.post(
                f"/workspaces/{workspace_id}/members",
                json={"username": "additional_guest"},
            ).status_code,
            403,
        )
        self.assertEqual(
            guest_client.delete(
                f"/workspaces/{workspace_id}/members/{guest_id}"
            ).status_code,
            403,
        )
        self.assertEqual(
            guest_client.delete(f"/workspaces/{workspace_id}").status_code,
            403,
        )
        self.assertEqual(
            owner_client.delete(
                f"/workspaces/{workspace_id}/members/{owner_id}"
            ).status_code,
            409,
        )
        self.assertEqual(
            owner_client.delete(
                f"/workspaces/{workspace_id}/members/{guest_id}"
            ).status_code,
            204,
        )
        self.assertEqual(
            owner_client.delete(f"/workspaces/{workspace_id}").status_code,
            204,
        )

        with self.session_factory() as db:
            self.assertIsNone(db.get(Workspace, workspace_id))
            self.assertEqual(
                db.query(Note).filter_by(workspace_id=workspace_id).count(),
                0,
            )

            personal_workspace = db.query(Workspace).filter_by(
                owner_id=owner_id,
                type="personal",
            ).one()
            personal_id = personal_workspace.id

        self.assertEqual(
            owner_client.delete(f"/workspaces/{personal_id}").status_code,
            409,
        )
        with self.session_factory() as db:
            self.assertIsNotNone(db.get(Workspace, personal_id))


if __name__ == "__main__":
    unittest.main()
