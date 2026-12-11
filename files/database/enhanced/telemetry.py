"""Host-side SQLite telemetry collector; no GPIO dependencies."""
import argparse
import json
import logging
import math
import re
import sqlite3
from datetime import datetime, timezone

SCHEMA = '''
CREATE TABLE IF NOT EXISTS Devices (
 device_id TEXT PRIMARY KEY NOT NULL CHECK(length(device_id) BETWEEN 1 AND 64)
);
CREATE TABLE IF NOT EXISTS Readings (
 reading_id INTEGER PRIMARY KEY,
 device_id TEXT NOT NULL REFERENCES Devices(device_id),
 received_at TEXT NOT NULL,
 temperature REAL NOT NULL CHECK(temperature BETWEEN -40 AND 185),
 setpoint REAL NOT NULL CHECK(setpoint BETWEEN 50 AND 90),
 state TEXT NOT NULL CHECK(state IN ('off','heat','cool'))
);
CREATE TABLE IF NOT EXISTS Events (
 event_id INTEGER PRIMARY KEY,
 device_id TEXT NOT NULL REFERENCES Devices(device_id),
 received_at TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('state_change','fault','rejected')),
 detail TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS readings_device_time ON Readings(device_id, received_at);
CREATE INDEX IF NOT EXISTS events_device_time ON Events(device_id, received_at);
'''

def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')

def parse(line):
    if len(line) > 128:
        raise ValueError('message too long')
    fields = line.strip().split(',')
    if len(fields) == 2 and fields[0] == 'fault' and re.fullmatch(r'[A-Za-z0-9_-]{1,40}', fields[1]):
        return ('fault', fields[1])
    if len(fields) != 3 or fields[0] not in ('off', 'heat', 'cool'):
        raise ValueError('invalid message format or state')
    state, temp, target = fields
    temp, target = float(temp), float(target)
    if not math.isfinite(temp) or not -40 <= temp <= 185:
        raise ValueError('temperature outside sensor range')
    if not math.isfinite(target) or not 50 <= target <= 90:
        raise ValueError('setpoint outside permitted range')
    return state, temp, target

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys = ON')
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def ingest(self, device, line):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', device):
            raise ValueError('invalid device identifier')
        now = timestamp()
        try:
            record = parse(line)
        except ValueError as exc:
            record = ('rejected', str(exc))
        with self.db:
            self.db.execute('INSERT INTO Devices VALUES (?) ON CONFLICT(device_id) DO NOTHING', (device,))
            if record[0] in ('fault', 'rejected'):
                self.event(device, now, *record)
                return record[0] == 'fault'
            state, temp, target = record
            previous = self.db.execute('SELECT state FROM Readings WHERE device_id=? ORDER BY reading_id DESC LIMIT 1', (device,)).fetchone()
            self.db.execute('INSERT INTO Readings(device_id,received_at,temperature,setpoint,state) VALUES (?,?,?,?,?)', (device, now, temp, target, state))
            if previous and previous['state'] != state:
                self.event(device, now, 'state_change', previous['state'] + ' -> ' + state)
        return True

    def event(self, device, now, kind, detail):
        self.db.execute('INSERT INTO Events(device_id,received_at,kind,detail) VALUES (?,?,?,?)', (device, now, kind, detail))

    def report(self, device, start='', end='9999'):
        params = (device, start, end)
        where = ' WHERE device_id=? AND received_at>=? AND received_at<?'
        summary = self.db.execute('SELECT count(*) AS samples, min(temperature) AS minimum, max(temperature) AS maximum, avg(temperature) AS average FROM Readings'+where, params).fetchone()
        return {'device': device, 'summary': dict(summary), 'recent_readings': [dict(r) for r in self.db.execute('SELECT * FROM Readings'+where+' ORDER BY received_at DESC, reading_id DESC LIMIT 20', params)], 'events': [dict(r) for r in self.db.execute('SELECT * FROM Events'+where+' ORDER BY received_at DESC, event_id DESC LIMIT 20', params)]}

SIMULATED = ['off,72,72','heat,70,72','heat,71,72','cool,75,72','fault,sensor_error','heat,nan,72','off,72,72']

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db', default='thermostat.sqlite3')
    p.add_argument('--device', required=True)
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('simulate')
    serial_cmd = sub.add_parser('serial')
    serial_cmd.add_argument('--port', required=True)
    report = sub.add_parser('report')
    report.add_argument('--start', default='')
    report.add_argument('--end', default='9999')
    args = p.parse_args()
    store = Store(args.db)
    try:
        if args.command == 'report':
            print(json.dumps(store.report(args.device,args.start,args.end), indent=2))
        elif args.command == 'simulate':
            if not args.device.startswith('sim-'):
                p.error('simulation device must start with sim-')
            for line in SIMULATED:
                store.ingest(args.device,line)
        else:
            if args.device.startswith('sim-'):
                p.error('use a non-simulated device identifier')
            import serial
            with serial.Serial(args.port,115200,timeout=1) as port:
                buffer = bytearray()
                overflow = False
                while True:
                    chunk = port.read(1)
                    if not chunk:
                        continue
                    if chunk == b'\n':
                        line = 'invalid oversized frame' if overflow else buffer.decode('ascii', errors='replace')
                        if not store.ingest(args.device,line):
                            logging.warning('Rejected telemetry frame')
                        buffer.clear()
                        overflow = False
                    elif len(buffer) < 128:
                        buffer.extend(chunk)
                    else:
                        overflow = True
    except KeyboardInterrupt:
        pass
    finally:
        store.close()

if __name__ == '__main__':
    main()
