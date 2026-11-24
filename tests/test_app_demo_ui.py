"""Flask boundary tests; the native form workflow is in verify_demo_ui.py."""

import unittest
from unittest.mock import MagicMock, Mock

from mysql.connector import Error as SQLError
from pymongo.errors import ConnectionFailure

from app import create_app
from app.demo_movies import CommitUnconfirmed, ID_BASE
from app.demo_ui import _restricted


class DemoUITests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "SECRET_KEY": "only-for-unit-tests"})
        self.http = self.app.test_client()
        self.movies, self.sync = Mock(), Mock()
        self.app.extensions["demo_services"] = (self.movies, self.sync)
        self.base = "/demo-movies"
        self.path = f"{self.base}/{ID_BASE}"
        self.row = dict(movie_id=ID_BASE, title="Demo", valid_owner=True, is_deleted=False,
                        revision=2, synced_revision=1, budget=None, release_date=None, vote_average=None)
        self.sync.state.return_value = self.row
        self.sync.list_states.return_value = []

    def enable(self):
        self.app.config["DEMO_WRITES_ENABLED"] = True
        self.http.get(self.base)
        with self.http.session_transaction() as session:
            return session["demo_csrf"]

    def test_disabled_direct_get_and_post_routes_never_open_database(self):
        for mode in (False, "true"):
            self.app.config["DEMO_WRITES_ENABLED"] = mode
            for path in (self.base, self.base + "/new", self.path, self.path + "/delete", self.path + "/edit"):
                self.assertIn(b"Awaiting database deployment approval", self.http.get(path).data)
            for path in (self.base + "/new", self.path + "/delete", self.path + "/edit", self.path + "/reconcile"):
                self.assertEqual(403, self.http.post(path).status_code)
        self.assertFalse(self.movies.mock_calls or self.sync.mock_calls)

    def test_flag_alone_cannot_activate_demo(self):
        del self.app.extensions["demo_services"]
        self.app.config["DEMO_WRITES_ENABLED"] = True
        self.assertEqual(403, self.http.post(self.base + "/new").status_code)
        self.assertNotIn(b"<form", self.http.get(self.base).data)

    def test_reject_remote_peer_host_and_forwarding(self):
        self.enable()
        for args in ({"environ_overrides": {"REMOTE_ADDR": "192.0.2.12"}},
                     {"headers": {"Host": "external.example"}}, {"headers": {"X-Forwarded-For": "127.0.0.1"}},
                     {"headers": {"Forwarded": "for=127.0.0.1"}}):
            self.assertEqual(403, self.http.get(self.path, **args).status_code)
        self.sync.state.assert_not_called()

    def test_csrf_and_create_ticket_are_session_bound(self):
        csrf = self.enable()
        self.movies.allocate_id.return_value = ID_BASE
        from flask import template_rendered
        contexts = []
        def capture(sender, template, context, **extra):
            contexts.append(context)
        with template_rendered.connected_to(capture, self.app):
            self.http.get(self.base + "/new")
        ticket = contexts[-1]["reservation"]
        other = self.app.test_client()
        other.get(self.base)
        with other.session_transaction() as session:
            other_token = session["demo_csrf"]
        for token, reservation in ((csrf, ticket), (other_token, ticket), (other_token, ticket + "!tamper")):
            self.assertEqual(403, other.post(self.base + "/new", data={"csrf": token, "reservation": reservation}).status_code)
        self.movies.create.assert_not_called()
        self.sync.imports.find_one.assert_not_called()

    def test_get_cannot_retry_and_post_needs_csrf_even_for_delete(self):
        self.enable()
        self.assertEqual(405, self.http.get(self.path + "/reconcile").status_code)
        self.assertEqual(403, self.http.post(self.path + "/delete", data={"confirm": "delete"}).status_code)
        self.sync.state.assert_not_called()
        self.movies.delete.assert_not_called()

    def test_sync_steps_retry_visibility_and_full_demo_id(self):
        self.enable()
        self.row.update(movie_id=ID_BASE + 7)
        path = f"{self.base}/{ID_BASE + 7}"
        pending = self.http.get(path).get_data(as_text=True)
        # The title leads; the full demo ID sits under it, and there is no "Demo #" label.
        self.assertIn(f'<span class="demo-full-id movie-id"><span class="visually-hidden">Demo ID </span>{ID_BASE + 7}</span>', pending)
        self.assertNotIn("Demo #", pending)
        for text in ("Saved in MySQL", "Projected to MongoDB", "Acknowledged",
                     "Waiting for revision 2", "Last acknowledged revision 1", "Retry synchronisation"):
            self.assertIn(text, pending)
        self.assertNotIn("is-final", pending)
        self.row["synced_revision"] = 2
        self.sync.visible_profile.return_value = {"revision": 2, "title": "Demo", "release_date": None,
                                                  "financials": {"budget": None}, "ratings": {"vote_average": None}}
        synced = self.http.get(path).get_data(as_text=True)
        self.assertIn("Profile revision 2 verified", synced)
        self.assertIn("is-final", synced)
        self.assertNotIn("Retry synchronisation", synced)
        self.sync.visible_profile.return_value = None
        attention = self.http.get(path).get_data(as_text=True)
        self.assertIn("Needs verification", attention)
        self.assertIn("Retry synchronisation", attention)
        token = self.enable()
        self.sync.sync_one.return_value = {"status": "applied"}
        self.assertEqual(303, self.http.post(path + "/reconcile", data={"csrf": token}).status_code)
        self.sync.sync_one.assert_called_once_with(ID_BASE + 7)

    def test_only_verified_profiles_can_be_displayed(self):
        self.enable()
        self.assertIn(b"Pending synchronisation", self.http.get(self.path).data)
        self.sync.visible_profile.assert_not_called()
        self.row["synced_revision"] = self.row["revision"]
        self.sync.visible_profile.return_value = None
        self.assertIn(b"profile needs verification", self.http.get(self.path).data)
        self.sync.visible_profile.side_effect = ConnectionFailure("private connection details")
        response = self.http.get(self.path)
        self.assertIn(b"currently unavailable", response.data)
        self.assertIn(b"Retry synchronisation", response.data)
        self.assertNotIn(b"private connection details", response.data)
        self.row["is_deleted"] = True
        self.sync.visible_profile.reset_mock()
        self.http.get(self.path)
        self.sync.visible_profile.assert_not_called()

    def test_invalid_form_keeps_original_revision(self):
        token = self.enable()
        for action, fields in (("edit", {"title": "Title", "budget": "-1"}), ("delete", {})):
            response = self.http.post(self.path + "/" + action, data=dict(fields, csrf=token, revision="1"))
            self.assertEqual(400, response.status_code)
            self.assertIn(b'name="revision" value="1"', response.data)
        self.assertFalse(self.movies.mock_calls)

    def test_unconfirmed_commit_offers_readback_and_never_replays_write(self):
        token = self.enable()
        self.movies.update.side_effect = CommitUnconfirmed(ID_BASE)
        response = self.http.post(self.path + "/edit", data=dict(csrf=token, revision="2", title="Changed"))
        self.assertEqual(503, response.status_code)
        self.assertIn(b"Reload movie", response.data)
        self.movies.update.assert_called_once()
        self.sync.sync_one.assert_not_called()

    def test_database_errors_are_sanitised(self):
        self.enable()
        self.sync.state.side_effect = SQLError("sensitive driver detail")
        response = self.http.get(self.path)
        self.assertEqual(503, response.status_code)
        self.assertNotIn(b"sensitive driver detail", response.data)

    def test_only_dedicated_sql_account_and_schema_are_accepted(self):
        cn = MagicMock()
        factory = MagicMock()
        factory.return_value.__enter__.return_value = cn
        cur = cn.cursor.return_value.__enter__.return_value
        for identity in (("movie_app@localhost", "demo_crud_verify"),
                         ("movie_demo_writer@localhost", "movie_industry_db")):
            cur.fetchone.return_value = identity
            with self.assertRaises(SQLError), _restricted(factory, "movie_demo_writer")():
                self.fail("wrong connection reached application code")
