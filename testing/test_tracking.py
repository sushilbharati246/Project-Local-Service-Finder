"""US 8.2 Part 1. Test provider tracking storage."""
import re
import sqlite3
import unittest
from contextlib import contextmanager
from datetime import datetime
from unittest.mock import patch

import pymysql

from app.models.tracking import TrackingModel

NOW = datetime(2030, 1, 15, 8, 0, 0)


class SqliteDb:
    """Runs the real statements in SQLite (checks the logic, not MySQL syntax)."""

    def __init__(self):
        self.con = sqlite3.connect(':memory:', isolation_level=None)
        self.con.row_factory = sqlite3.Row
        self.con.executescript('''
            CREATE TABLE booking_tracking (booking_id INTEGER PRIMARY KEY, status TEXT NOT NULL,
                started_at TEXT NOT NULL, ended_at TEXT, provider_lat REAL, provider_lng REAL,
                location_updated_at TEXT);
            CREATE TABLE booking_destinations (booking_id INTEGER PRIMARY KEY, latitude REAL NOT NULL,
                longitude REAL NOT NULL, updated_at TEXT NOT NULL);''')

    @staticmethod
    def _sql(sql):
        return re.sub(r' FOR UPDATE( OF \w+)?', '', sql.replace('%s', '?'))

    def query(self, sql, args=(), one=False):
        rows = [dict(r) for r in self.con.execute(self._sql(sql), args).fetchall()]
        return (rows[0] if rows else None) if one else rows

    def execute(self, sql, args=()):
        try:
            return self.con.execute(self._sql(sql), args).lastrowid
        except sqlite3.IntegrityError as error:
            raise pymysql.err.IntegrityError(1062, str(error))

    @contextmanager
    def transaction(self):
        self.con.execute('BEGIN')
        try:
            yield
            self.con.execute('COMMIT')
        except BaseException:
            self.con.execute('ROLLBACK')
            raise


class ParseTests(unittest.TestCase):
    def test_accepts_numbers_and_strings(self):
        self.assertEqual(TrackingModel.parse_coordinates('27.7172', ' 85.3240 '), (27.7172, 85.324))
        self.assertEqual(TrackingModel.parse_coordinates(-90, 180), (-90.0, 180.0))

    def test_rounds_to_six_places(self):
        self.assertEqual(TrackingModel.parse_coordinates(27.12345678, 85.1), (27.123457, 85.1))

    def test_rejects_bad_values(self):
        for lat, lng in ((91, 0), (-90.1, 0), (0, 180.5), (0, -181), ('abc', 0), (0, ''),
                         (None, 0), (0, None), (True, 0), (float('nan'), 0), (0, float('inf')), ([], 0)):
            with self.subTest(lat=lat, lng=lng):
                with self.assertRaises(ValueError):
                    TrackingModel.parse_coordinates(lat, lng)


class TrackingFlowTests(unittest.TestCase):
    def setUp(self):
        self.db = SqliteDb()
        self.addCleanup(self.db.con.close)
        patcher = patch('app.models.base_model.get_db', return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.model = TrackingModel()

    def test_nothing_before_start(self):
        self.assertIsNone(self.model.get(1))
        self.assertIsNone(self.model.snapshot(1))
        self.assertIsNone(self.model.destination(1))

    def test_begin_opens_one_session(self):
        self.assertTrue(self.model.begin(1, NOW))
        self.assertFalse(self.model.begin(1, NOW))
        snap = self.model.snapshot(1)
        self.assertEqual((snap['status'], snap['started_at'], snap['latitude']),
                         ('travelling', '2030-01-15 08:00:00', None))

    def test_begin_reports_false_when_a_parallel_request_wins(self):
        with patch.object(self.db, 'query', return_value=None):      # lock check sees no row
            self.assertTrue(self.model.begin(1, NOW))
            self.assertFalse(self.model.begin(1, NOW))                # insert hits the primary key

    def test_location_saved_while_travelling(self):
        self.model.begin(1, NOW)
        self.assertTrue(self.model.record_location(1, '27.7', '85.3', NOW))
        self.assertTrue(self.model.record_location(1, 27.71, 85.31, datetime(2030, 1, 15, 8, 0, 5)))
        snap = self.model.snapshot(1)
        self.assertEqual((snap['latitude'], snap['longitude'], snap['updated_at']),
                         (27.71, 85.31, '2030-01-15 08:00:05'))

    def test_location_needs_a_session_and_valid_numbers(self):
        self.assertFalse(self.model.record_location(1, 27.7, 85.3, NOW))
        self.model.begin(1, NOW)
        with self.assertRaises(ValueError):
            self.model.record_location(1, 100, 85.3, NOW)
        self.assertIsNone(self.model.snapshot(1)['latitude'])

    def test_arrive_ends_tracking_and_clears_position(self):
        self.model.begin(1, NOW)
        self.model.record_location(1, 27.7, 85.3, NOW)
        self.assertTrue(self.model.arrive(1, datetime(2030, 1, 15, 8, 20)))
        snap = self.model.snapshot(1)
        self.assertEqual((snap['status'], snap['latitude'], snap['longitude'], snap['updated_at'],
                          snap['ended_at']), ('arrived', None, None, None, '2030-01-15 08:20:00'))
        row = self.model.get(1)
        self.assertIsNone(row['provider_lat'])                         # really removed from the database
        self.assertFalse(self.model.record_location(1, 27.8, 85.4, NOW))
        self.assertFalse(self.model.arrive(1, NOW))
        self.assertFalse(self.model.stop(1, NOW))
        self.assertFalse(self.model.begin(1, NOW))

    def test_stop_ends_tracking(self):
        self.model.begin(1, NOW)
        self.assertTrue(self.model.stop(1, NOW))
        self.assertEqual(self.model.snapshot(1)['status'], 'stopped')
        self.assertFalse(self.model.arrive(1, NOW))

    def test_finish_without_session_is_false(self):
        self.assertFalse(self.model.arrive(9, NOW))
        self.assertFalse(self.model.stop(9, NOW))

    def test_destination_saved_and_replaced(self):
        self.model.set_destination(1, '27.7172', '85.3240', NOW)
        self.assertEqual(self.model.destination(1), {'latitude': 27.7172, 'longitude': 85.324})
        self.model.set_destination(1, 28, 84, NOW)
        self.assertEqual(self.model.destination(1), {'latitude': 28.0, 'longitude': 84.0})
        self.assertEqual(len(self.db.query('SELECT * FROM booking_destinations')), 1)
        with self.assertRaises(ValueError):
            self.model.set_destination(1, 'x', 84, NOW)
        self.assertEqual(self.model.destination(1)['latitude'], 28.0)

    def test_snapshot_includes_destination(self):
        self.model.begin(1, NOW)
        self.model.set_destination(1, 27.7, 85.3, NOW)
        self.assertEqual(self.model.snapshot(1)['destination'], {'latitude': 27.7, 'longitude': 85.3})

    def test_sessions_are_separate_per_booking(self):
        self.model.begin(1, NOW)
        self.model.begin(2, NOW)
        self.model.record_location(1, 27.7, 85.3, NOW)
        self.model.arrive(2, NOW)
        self.assertEqual(self.model.snapshot(1)['status'], 'travelling')
        self.assertEqual(self.model.snapshot(2)['status'], 'arrived')
        self.assertIsNone(self.model.snapshot(2)['latitude'])

    def test_snapshot_is_json_safe_with_mysql_types(self):
        from decimal import Decimal
        row = {'booking_id': 1, 'status': 'travelling', 'started_at': NOW, 'ended_at': None,
               'provider_lat': Decimal('27.700000'), 'provider_lng': Decimal('85.300000'),
               'location_updated_at': NOW}
        import json
        with patch.object(self.model, 'get', return_value=row), patch.object(self.model, 'destination', return_value=None):
            text = json.dumps(self.model.snapshot(1))
        self.assertIn('"latitude": 27.7', text)
        self.assertIn('2030-01-15 08:00:00', text)


class SqlSafetyTests(unittest.TestCase):
    def test_statements_use_placeholders_only(self):
        import inspect, re
        source = inspect.getsource(TrackingModel)
        self.assertNotRegex(source, r"execute\(\s*f['\"]|query\(\s*f['\"]|%\s*\(")
        self.assertNotIn('.format(', source)


if __name__ == '__main__':
    unittest.main()
