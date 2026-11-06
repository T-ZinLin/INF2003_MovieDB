"""Fast boundary and concurrent-delivery tests; both real engines have a separate runner."""

from datetime import date
from decimal import Decimal
import unittest
from unittest.mock import Mock

from bson import Decimal128, Int64
from pymongo.errors import DuplicateKeyError

from app.demo_movies import ID_BASE
from app.demo_sync import DemoSync, SyncConflict, _project


class DemoSyncTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(movie_id=ID_BASE, revision=1, valid_owner=1, is_deleted=0,
                        title="Example", release_date=date(2000, 2, 29), budget=2**53+1,
                        vote_average=Decimal("0.125"))
        self.collection = Mock()
        self.collection.find_one.return_value = None
        _project(self.collection, self.row)
        self.doc = self.collection.insert_one.call_args.args[0]
        self.collection.reset_mock()

    def test_competing_create_rereads_unique_id_and_skips_duplicate(self):
        self.collection.find_one.side_effect = [None, self.doc]
        self.collection.insert_one.side_effect = DuplicateKeyError("concurrent insert")
        self.assertEqual(_project(self.collection, self.row), "already applied")
        self.collection.update_one.assert_not_called()

    def test_malformed_owner_or_identity_is_never_adopted(self):
        for change in ({"app_owned":1}, {"revision":1}, {"is_deleted":0}, {"_id":int(ID_BASE)}):
            with self.subTest(change=change), self.assertRaises(SyncConflict):
                self.collection.find_one.return_value = dict(self.doc, **change)
                _project(self.collection, self.row)
        self.collection.update_one.assert_not_called()

    def test_equal_revision_requires_exact_types_values_and_presence(self):
        for change in ({"financials":{"budget":float(2**53+1)}}, {"release_date":None},
                       {"ratings":{}}, {"ratings":{"vote_average":Decimal128("0.126")}}):
            self.collection.find_one.return_value = dict(self.doc, **change)
            with self.subTest(change=change), self.assertRaises(SyncConflict):
                _project(self.collection, self.row)
        self.collection.update_one.assert_not_called()

    def test_tombstone_fences_even_an_unexpected_higher_active_revision(self):
        self.collection.find_one.return_value = dict(self.doc, revision=Int64(2), is_deleted=True)
        with self.assertRaises(SyncConflict):
            _project(self.collection, dict(self.row, revision=3))
        self.collection.update_one.assert_not_called()

    def test_compare_and_set_race_rechecks_winning_tombstone(self):
        self.collection.find_one.side_effect = [self.doc, dict(self.doc, revision=Int64(3), is_deleted=True)]
        self.collection.update_one.return_value.matched_count = 0
        with self.assertRaisesRegex(SyncConflict, "ahead"):
            _project(self.collection, dict(self.row, revision=2))
        self.assertEqual(self.collection.update_one.call_args.args[0],
                         {"_id":Int64(ID_BASE), "revision":Int64(1), "app_owned":True, "is_deleted":False})

    def test_boundaries_validated_before_opening_sql_connection(self):
        connect = Mock()
        sync = DemoSync(connect, Mock())
        for limit, after in ((0,0),(101,0),(True,0),(1,-1),(1,2**63)):
            with self.assertRaises(ValueError):
                sync.reconcile(limit=limit, after_id=after)
        with self.assertRaises(ValueError):
            sync.sync_one("7")
        connect.assert_not_called()
