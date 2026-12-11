"""Tests that do not require Django; execute real migration SQL with sqlite3."""
import ast
from pathlib import Path
import sqlite3
import unittest
from decimal import Decimal
from rentals.ride_rules import km_between, fare_for, approximate_route, validate_trip, valid_point, ACTIVE, OWNER_TRANSITIONS, CUSTOMER_TRANSITIONS

class Rules(unittest.TestCase):
    def test_zero_distance(self): self.assertAlmostEqual(km_between((18.52,73.85),(18.52,73.85)),0)
    def test_known_distance(self): self.assertAlmostEqual(km_between((0,0),(0,1)),111.195,places=2)
    def test_fares(self):
        self.assertEqual(fare_for('car',10,20),Decimal('220.00')); self.assertEqual(fare_for('bike',10,20),Decimal('120.00')); self.assertEqual(fare_for('scooter',10,20),Decimal('108.00'))
    def test_invalid_coords(self):
        self.assertFalse(valid_point(100,0)); self.assertFalse(valid_point(0,181)); self.assertFalse(valid_point(float('nan'),0))
    def test_trip_limits(self):
        for a,b in [((0,0),(0,0)),((0,0),(0,5)),((100,0),(0,0))]:
            with self.assertRaises(ValueError): validate_trip(a,b)
    def test_fallback_label(self):
        route=approximate_route((18.52,73.85),(18.53,73.87)); self.assertEqual(route['source'],'approx'); self.assertGreater(route['km'],0); self.assertGreater(route['minutes'],0); self.assertEqual(len(route['geometry']),2)
    def test_lifecycle(self):
        self.assertIn('arrived',OWNER_TRANSITIONS['accepted']); self.assertNotIn('completed',OWNER_TRANSITIONS['accepted']); self.assertNotIn('in_progress',CUSTOMER_TRANSITIONS); self.assertNotIn('completed',ACTIVE)

class SQLiteGuards(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:'); self.addCleanup(self.db.close)
        self.db.executescript('''CREATE TABLE rentals_vehicle(id INTEGER PRIMARY KEY, owner_id INTEGER, is_active INTEGER, kind TEXT); CREATE TABLE rentals_booking(id INTEGER PRIMARY KEY,vehicle_id INTEGER,status TEXT); CREATE TABLE rentals_ridefleet(id INTEGER PRIMARY KEY,vehicle_id INTEGER UNIQUE,online INTEGER); CREATE TABLE rentals_ride(id INTEGER PRIMARY KEY,vehicle_id INTEGER,driver_id INTEGER,customer_id INTEGER,status TEXT); INSERT INTO rentals_vehicle VALUES(1,10,1,'car'),(2,20,1,'car');''')
        # Run exact standalone trigger functions from migration, not a rewritten copy.
        src=Path(__file__).resolve().parents[1]/'rentals/migrations/0005_ride_hailing.py'
        tree=ast.parse(src.read_text()); nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('install_guards','remove_guards') or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='ACTIVE' for t in n.targets)]
        scope={}; exec(compile(ast.Module(body=nodes,type_ignores=[]),str(src),'exec'),scope); scope['install_guards'](None,self.db); self.remove_guards=scope['remove_guards']
    def enroll(self): self.db.execute('INSERT INTO rentals_ridefleet VALUES(1,1,1)')
    def ride(self): self.db.execute("INSERT INTO rentals_ride VALUES(1,1,10,30,'requested')")
    def test_daily_blocks_ride(self):
        self.db.execute("INSERT INTO rentals_booking VALUES(1,1,'confirmed')")
        with self.assertRaises(sqlite3.IntegrityError): self.enroll()
    def test_ride_blocks_daily(self):
        self.enroll()
        with self.assertRaises(sqlite3.IntegrityError): self.db.execute("INSERT INTO rentals_booking VALUES(1,1,'pending')")
    def test_booking_update_blocked(self):
        self.db.execute("INSERT INTO rentals_booking VALUES(1,1,'cancelled')"); self.enroll()
        with self.assertRaises(sqlite3.IntegrityError): self.db.execute("UPDATE rentals_booking SET status='confirmed'")
    def test_busy_removal_and_archive(self):
        self.enroll(); self.ride()
        with self.assertRaises(sqlite3.IntegrityError): self.db.execute('DELETE FROM rentals_ridefleet')
        with self.assertRaises(sqlite3.IntegrityError): self.db.execute('UPDATE rentals_vehicle SET is_active=0 WHERE id=1')
        self.db.execute("UPDATE rentals_ride SET status='completed'"); self.db.execute('DELETE FROM rentals_ridefleet'); self.db.execute("INSERT INTO rentals_booking VALUES(1,1,'pending')")
    def test_assignment_validation(self):
        with self.assertRaises(sqlite3.IntegrityError): self.ride()
        self.enroll()
        with self.assertRaises(sqlite3.IntegrityError): self.db.execute("INSERT INTO rentals_ride VALUES(1,1,20,30,'requested')")
        self.db.execute('UPDATE rentals_ridefleet SET online=0')
        with self.assertRaises(sqlite3.IntegrityError): self.ride()
        self.db.execute('UPDATE rentals_ridefleet SET online=1'); self.ride()
    def test_reverse_migration(self):
        self.remove_guards(None,self.db); self.assertEqual(self.db.execute("SELECT count(*) FROM sqlite_master WHERE type='trigger'").fetchone()[0],0)

if __name__=='__main__': unittest.main()
