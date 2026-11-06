"""Offline Python API contracts. Real DB guards are tested in verify_demo_mysql.py."""

from contextlib import nullcontext
from datetime import date, datetime
from decimal import Decimal
import unittest
from unittest.mock import MagicMock, patch

from mysql.connector import DatabaseError, OperationalError

from app.demo_movies import CommitUnconfirmed, DemoConflict, DemoMovies, ID_BASE, INT64_MAX, NotOwned


class DemoMovieTests(unittest.TestCase):
    def setUp(self):
        self.connection = MagicMock()
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        self.connect = MagicMock(side_effect=lambda: nullcontext(self.connection))
        self.repo = DemoMovies(self.connect)
        self.enterContext(patch("app.demo_movies.randbits", return_value=42))
        self.identity = ID_BASE + 42

    def test_invalid_values_never_open_a_transaction(self):
        for fields in ({}, {"title": " "}, {"title": "x"*501}, {"movie_id": self.identity},
                       {"title": "x", "budget": 0}, {"title": "x", "budget": INT64_MAX + 1},
                       {"title": "x", "budget": True}, {"title": "x", "release_date": "1900-02-29"},
                       {"title": "x", "release_date": date(999, 12, 1)},
                       {"title": "x", "release_date": datetime.now()},
                       *({"title": "x", "vote_average": bad} for bad in
                         (True, 0.1, Decimal("NaN"), Decimal("Infinity"), "10.001", Decimal("0.0001")))):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.repo.create(fields)
        for operation in (lambda: self.repo.read(True), lambda: self.repo.delete(INT64_MAX+1, 1),
                          lambda: self.repo.update(self.identity, 1, {"app_owned": True}),
                          lambda: self.repo.delete(self.identity, False)):
            with self.assertRaises(ValueError):
                operation()
        self.connect.assert_not_called()

    def test_create_binds_native_types_in_one_transaction(self):
        title = "None - today's 'demo'"
        movie_id = self.repo.create({"title": title, "release_date": "2000-02-29",
                                     "budget": INT64_MAX, "vote_average": Decimal("0.001")})
        self.assertEqual(movie_id, self.identity)
        self.assertEqual(self.cursor.execute.call_args.args[1], (
            "create", movie_id, None, "title,release_date,budget,vote_average",
            title, date(2000, 2, 29), INT64_MAX, Decimal("0.001")))
        self.connection.start_transaction.assert_called_once_with(readonly=False)
        self.connection.commit.assert_called_once()

    def test_read_returns_driver_values_from_readonly_transaction(self):
        row = {"movie_id": self.identity, "release_date": date(2000, 2, 29), "vote_average": Decimal("0.125")}
        self.cursor.fetchone.return_value = row
        self.assertEqual(self.repo.read(self.identity), row)
        self.connection.start_transaction.assert_called_once_with(readonly=True)
        self.assertEqual(self.cursor.execute.call_args.args[1], (self.identity,))

    def test_partial_update_distinguishes_omitted_fields_and_explicit_null(self):
        self.assertEqual(self.repo.update(self.identity, 1, {"budget": None, "vote_average": 0}), 2)
        self.assertEqual(self.cursor.execute.call_args.args[1], (
            "update", self.identity, 1, "budget,vote_average", None, None, None, Decimal("0.000")))

    def test_delete_passes_expected_revision(self):
        self.assertEqual(self.repo.delete(self.identity, 5), 6)
        self.assertEqual(self.cursor.execute.call_args.args[1], (
            "delete", self.identity, 5, "", None, None, None, None))

    def test_procedure_denials_are_rolled_back_without_exposing_driver_details(self):
        for errno, kind in ((31001, NotOwned), (31002, DemoConflict), (1062, DemoConflict),
                            (1451, DemoConflict), (3819, DemoConflict)):
            with self.subTest(errno=errno):
                self.connection.rollback.reset_mock()
                self.cursor.execute.side_effect = DatabaseError("internal detail", errno=errno)
                with self.assertRaises(kind) as caught:
                    self.repo.delete(self.identity, 1)
                self.assertNotIn("internal", str(caught.exception))
                self.connection.rollback.assert_called_once()
                self.connection.commit.assert_not_called()

    def test_lock_failure_rolls_back_without_replaying(self):
        self.cursor.execute.side_effect = OperationalError(errno=1205)
        with self.assertRaises(OperationalError):
            self.repo.update(self.identity, 1, {"title": "Retry later"})
        self.connection.rollback.assert_called_once()
        self.connect.assert_called_once()

    def test_lost_commit_reply_exposes_id_without_replaying(self):
        self.connection.commit.side_effect = OperationalError("lost reply")
        with self.assertRaises(CommitUnconfirmed) as caught:
            self.repo.create({"title": "Committed"})
        self.assertEqual(caught.exception.movie_id, self.identity)
        self.connect.assert_called_once()
