import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from models import User
from providers.db_provider import get_session, reset_engine
from services.agile_service import build_burndown


class AgileWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        reset_engine()
        from app import create_app

        app = create_app(f"sqlite:///{(Path(self.tmp.name) / 'agile.db').as_posix()}", start_scheduler=False)
        self.client = app.test_client()
        res = self.client.post("/api/auth/register", json={
            "email": "lead@edu.in", "password": "password123", "role": "candidate"})
        self.headers = {"Authorization": f"Bearer {res.get_json()['access_token']}"}
        self.user_id = res.get_json()["user"]["id"]
        self._set_role("admin")

    def tearDown(self):
        reset_engine()
        self.tmp.cleanup()

    def _set_role(self, role):
        with get_session() as session:
            session.get(User, self.user_id).role = role

    def call(self, method, path, body=None, expect=None):
        res = self.client.open(f"/api/agile{path}", method=method, json=body or {}, headers=self.headers)
        if expect:
            self.assertEqual(res.status_code, expect, res.get_data(as_text=True))
        return res.get_json()

    def sprint(self, name="Sprint 1", days=10):
        today = date.today()
        ws = self.call("POST", "/sprints", {
            "name": name, "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=days)).isoformat()}, 201)
        return max(s["id"] for s in ws["sprints"])

    def item(self, **fields):
        ws = self.call("POST", "/items", {"title": "Story", **fields}, 201)
        return max(i["id"] for i in ws["items"])

    def test_only_admin_and_faculty_can_open_the_workspace(self):
        for role, status in (("candidate", 403), ("company", 403), ("faculty", 200), ("admin", 200)):
            self._set_role(role)
            self.call("GET", "/workspace", expect=status)
        self.assertEqual(self.client.get("/api/agile/workspace").status_code, 401)

    def test_sprint_lifecycle(self):
        first = self.sprint()
        later = self.sprint("Sprint 2", 20)
        self.call("POST", f"/sprints/{first}/start", expect=400)  # empty
        a = self.item(points=5, sprint_id=first)
        b = self.item(sprint_id=first)
        self.call("POST", f"/sprints/{first}/start", expect=400)  # b has no estimate
        self.call("PATCH", f"/items/{b}", {"points": 3}, 200)
        self.call("PATCH", f"/items/{a}", {"status": "done"}, 409)  # not started
        ws = self.call("POST", f"/sprints/{first}/start", expect=200)
        self.assertEqual(ws["sprints"][0]["committed_points"], 8)

        self.item(points=2, sprint_id=later)
        self.call("POST", f"/sprints/{later}/start", expect=409)  # one active at a time
        self.call("PATCH", f"/items/{b}", {"points": None}, 400)

        ws = self.call("PATCH", f"/items/{a}", {"status": "done"}, 200)
        self.assertEqual(ws["sprints"][0]["burndown"][1]["remaining"], 3)

        ws = self.call("POST", f"/sprints/{first}/complete", {"move_unfinished_to": later}, 200)
        done = next(s for s in ws["sprints"] if s["id"] == first)
        self.assertEqual((done["status"], done["completed_points"]), ("completed", 5))
        self.assertEqual(done["burndown"][1]["remaining"], 3)
        items = {i["id"]: i for i in ws["items"]}
        self.assertEqual((items[a]["sprint_id"], items[b]["sprint_id"]), (first, later))
        self.call("PATCH", f"/items/{a}", {"points": 8}, 409)
        self.call("DELETE", f"/items/{a}", expect=409)

    def test_deleting_a_planned_sprint_returns_its_items_to_the_backlog(self):
        sprint = self.sprint()
        item = self.item(points=1, sprint_id=sprint)
        ws = self.call("DELETE", f"/sprints/{sprint}", expect=200)
        self.assertEqual([(i["id"], i["sprint_id"]) for i in ws["items"]], [(item, None)])

    def test_reorder_and_import(self):
        ws = self.call("POST", "/items/import-project-backlog", expect=201)
        ids = [i["id"] for i in ws["items"]]
        self.assertTrue(all(i["points"] is None for i in ws["items"]))
        self.call("POST", "/items/import-project-backlog", expect=409)
        swapped = [ids[2], ids[0]]
        ws = self.call("PUT", "/items/order", {"ordered_ids": swapped}, 200)
        self.assertEqual([i["id"] for i in ws["items"]][:3], [ids[2], ids[1], ids[0]])
        self.call("PUT", "/items/order", {"ordered_ids": [ids[0], 9999]}, 409)

    def test_validation(self):
        self.call("POST", "/items", {"title": "   "}, 422)
        item = self.item()
        self.call("PATCH", f"/items/{item}", {"title": " "}, 422)
        self.call("PATCH", f"/items/{item}", {"points": 4}, 422)
        day = date.today().isoformat()
        self.call("POST", "/sprints", {"name": "x", "start_date": day, "end_date": day}, 422)

    def test_standup_updates_the_same_day_and_retro_action_becomes_work(self):
        member = self.call("POST", "/members", {"name": "Asha"}, 201)["members"][0]["id"]
        self.call("POST", "/members", {"name": "asha"}, 409)
        self.call("PUT", "/standups", {"member_id": member, "today": "x"}, 409)
        sprint = self.sprint()
        self.item(points=1, sprint_id=sprint, assignee_id=member)
        self.call("POST", f"/sprints/{sprint}/start", expect=200)
        self.call("PUT", "/standups", {"member_id": member, "today": "Board"}, 200)
        ws = self.call("PUT", "/standups", {"member_id": member, "today": "Charts", "blockers": "CI"}, 200)
        self.assertEqual([(s["today"], s["blockers"]) for s in ws["standups"]], [("Charts", "CI")])

        ws = self.call("POST", "/retro", {"sprint_id": sprint, "category": "action", "text": "Add CI"}, 201)
        note = ws["retro"][0]["id"]
        self.assertEqual(self.call("POST", f"/retro/{note}/vote", expect=200)["retro"][0]["votes"], 1)
        ws = self.call("POST", f"/retro/{note}/to-backlog", expect=201)
        self.assertEqual(ws["items"][-1]["title"], "Add CI")
        self.call("POST", f"/retro/{note}/to-backlog", expect=409)

        ws = self.call("DELETE", f"/members/{member}", expect=200)
        self.assertEqual((ws["standups"], ws["items"][0]["assignee_id"]), ([], None))

    def test_burndown_tracks_added_scope_and_leaves_the_future_blank(self):
        start = date(2026, 1, 5)
        noon = lambda d: datetime(2026, 1, d, 12)
        sprint = SimpleNamespace(start_date=start, end_date=date(2026, 1, 8), committed_points=8)
        items = [
            SimpleNamespace(points=5, added_to_sprint_at=noon(5), completed_at=noon(6)),
            SimpleNamespace(points=3, added_to_sprint_at=noon(5), completed_at=None),
            SimpleNamespace(points=2, added_to_sprint_at=noon(7), completed_at=None),
        ]
        series = build_burndown(sprint, items, date(2026, 1, 7))
        self.assertEqual([p["remaining"] for p in series], [8, 8, 3, 5, None])
        self.assertEqual([p["ideal"] for p in series], [8.0, 6.0, 4.0, 2.0, 0.0])


if __name__ == "__main__":
    unittest.main()
