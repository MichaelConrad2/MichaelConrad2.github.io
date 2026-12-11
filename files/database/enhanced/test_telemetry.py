import sqlite3
import tempfile
import unittest
from pathlib import Path
from telemetry import Store, parse, SIMULATED

class TelemetryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/'test.db'
        self.store = Store(self.path)
    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()
    def test_simulation(self):
        for line in SIMULATED:
            self.store.ingest('sim-pi',line)
        r = self.store.report('sim-pi')
        self.assertEqual(r['summary']['samples'],5)
        self.assertEqual(len(r['events']),5)
    def test_invalid(self):
        for line in ['heat,nan,72','cool,70,91','bad,70,72','heat,inf,72','heat,200,72',"heat,1;DROP TABLE Devices,72",'x'*129]:
            self.assertFalse(self.store.ingest('pi',line))
        self.assertEqual(self.store.report('pi')['summary']['samples'],0)
        self.assertEqual(len(self.store.report('pi')['events']),7)
    def test_duplicate_device(self):
        for _ in range(2): self.store.ingest('pi','off,72,72')
        self.assertEqual(self.store.db.execute('SELECT count(*) FROM Devices').fetchone()[0],1)
    def test_persistence(self):
        self.store.ingest('pi','heat,70,72')
        other = Store(self.path)
        try: self.assertEqual(other.report('pi')['summary']['samples'],1)
        finally: other.close()
    def test_range_and_isolation(self):
        self.store.ingest('pi','heat,70,72')
        self.store.ingest('other','cool,75,72')
        self.assertEqual(self.store.report('pi')['summary']['samples'],1)
        self.assertEqual(self.store.report('pi','9998','9999')['summary']['samples'],0)
        t = self.store.report('pi')['recent_readings'][0]['received_at']
        self.assertEqual(self.store.report('pi',t,'9999')['summary']['samples'],1)
        self.assertEqual(self.store.report('pi','',t)['summary']['samples'],0)
    def test_rollback(self):
        self.store.ingest('pi','off,72,72')
        self.store.db.execute("CREATE TRIGGER fail_event BEFORE INSERT ON Events BEGIN SELECT RAISE(ABORT,'test failure'); END")
        with self.assertRaises(sqlite3.IntegrityError): self.store.ingest('pi','heat,70,72')
        self.assertEqual(self.store.report('pi')['summary']['samples'],1)
    def test_foreign_key(self):
        with self.assertRaises(sqlite3.IntegrityError), self.store.db:
            self.store.db.execute("INSERT INTO Readings(device_id,received_at,temperature,setpoint,state) VALUES ('missing','now',70,72,'heat')")
    def test_device_validation(self):
        with self.assertRaises(ValueError): self.store.ingest("pi';DROP TABLE Devices",'off,72,72')
    def test_index(self):
        plan = self.store.db.execute('EXPLAIN QUERY PLAN SELECT * FROM Readings WHERE device_id=? AND received_at>=? AND received_at<?',('pi','','9999')).fetchall()
        self.assertIn('readings_device_time',str([tuple(r) for r in plan]))

if __name__ == '__main__': unittest.main()
