"""Checks executable with Python alone (no Django install needed)."""
import ast, sqlite3, unittest
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from rentals.rules import rental_days, rental_total, overlaps, TRANSITIONS
ROOT=Path(__file__).resolve().parents[1]
class RuleTests(unittest.TestCase):
    def setUp(self): self.today=date(2026,1,1)
    def test_same_day(self): self.assertEqual(rental_days(self.today,self.today,self.today),1)
    def test_inclusive(self): self.assertEqual(rental_days(self.today,self.today+timedelta(days=2),self.today),3)
    def test_reverse(self):
        with self.assertRaises(ValueError): rental_days(self.today+timedelta(days=1),self.today,self.today)
    def test_past(self):
        with self.assertRaises(ValueError): rental_days(self.today-timedelta(days=1),self.today,self.today)
    def test_maximum(self):
        with self.assertRaises(ValueError): rental_days(self.today,self.today+timedelta(days=90),self.today)
    def test_price(self): self.assertEqual(rental_total('1200.50',3),Decimal('3601.50'))
    def test_overlapping(self): self.assertTrue(overlaps(self.today,self.today+timedelta(days=1),self.today+timedelta(days=1),self.today+timedelta(days=2)))
    def test_adjacent(self): self.assertFalse(overlaps(self.today,self.today,self.today+timedelta(days=1),self.today+timedelta(days=1)))
    def test_transitions(self): self.assertNotIn('confirmed',TRANSITIONS['cancelled'])
class TriggerTests(unittest.TestCase):
    def setUp(self):
        # Execute the exact trigger generator from the migration without importing Django.
        tree=ast.parse((ROOT/'rentals/migrations/0002_booking_overlap.py').read_text())
        namespace={}; exec(compile(ast.Module(body=[node for node in tree.body if isinstance(node,ast.FunctionDef)],type_ignores=[]),'<migration>','exec'),namespace)
        self.db=sqlite3.connect(':memory:'); self.addCleanup(self.db.close)
        self.db.execute('CREATE TABLE rentals_booking(id INTEGER PRIMARY KEY, vehicle_id INTEGER,start_date TEXT,end_date TEXT,status TEXT)')
        for op in ('INSERT','UPDATE'): self.db.executescript(namespace['trigger_sql'](op))
        self.insert(1,1,'2026-01-02','2026-01-04','pending')
    def insert(self,*row): self.db.execute('INSERT INTO rentals_booking VALUES(?,?,?,?,?)',row)
    def test_block_overlap(self):
        with self.assertRaises(sqlite3.IntegrityError): self.insert(2,1,'2026-01-04','2026-01-05','confirmed')
    def test_allow_other_vehicle(self): self.insert(2,2,'2026-01-02','2026-01-04','pending')
    def test_allow_adjacent(self): self.insert(2,1,'2026-01-05','2026-01-06','pending')
    def test_release(self):
        self.db.execute("UPDATE rentals_booking SET status='cancelled' WHERE id=1"); self.insert(2,1,'2026-01-02','2026-01-04','confirmed')
    def test_block_update(self):
        self.insert(2,1,'2026-01-02','2026-01-04','cancelled')
        with self.assertRaises(sqlite3.IntegrityError): self.db.execute("UPDATE rentals_booking SET status='confirmed' WHERE id=2")
    def test_update_self(self): self.db.execute("UPDATE rentals_booking SET status='confirmed' WHERE id=1")
if __name__=='__main__': unittest.main()
