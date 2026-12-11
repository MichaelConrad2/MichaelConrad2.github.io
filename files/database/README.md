# CS 499 Milestone Four — Databases
Michael Conrad | CS 350 Raspberry Pi Smart Thermostat

## Architecture
Original thermostat -> UART state,temperature,setpoint -> host collector -> SQLite -> JSON report.
The original source is unchanged. enhanced/ preserves the Milestone Three thermostat and controller; telemetry.py is the new host-side extension. The earlier Milestone Two adapter is a separate design branch, not merged into the Milestone Three hardware script.

## Run (Python 3.9+)
From the enhanced directory:

    python -m unittest discover -v
    python telemetry.py --db demo.sqlite3 --device sim-pi simulate
    python telemetry.py --db demo.sqlite3 --device sim-pi report

Simulation appends seven messages per run (five readings, three state changes, one fault and one rejection). Use a fresh database for a repeatable demonstration. examples/ contains an actual generated simulated database and report. No physical sensor readings are represented there.

For live collection install pyserial on the host (`python -m pip install pyserial`). Connect the existing Raspberry Pi UART output to a compatible host serial interface using appropriate 3.3 V hardware and common ground; configure the host port and run:

    python telemetry.py --db live.sqlite3 --device pi-01 serial --port /dev/ttyUSB0
    python telemetry.py --db live.sqlite3 --device pi-01 report

Replace the port with the actual host port. Run the existing enhanced thermostat on the Pi with its original GPIO dependencies. Stop collection with Ctrl+C. The report supports --start and --end as UTC ISO timestamps (inclusive start, exclusive end; use +00:00 and six fractional digits). Device IDs are configured by the host, not authenticated. Fault messages use `fault,sensor_error`; the existing Pi script does not emit this optional format, so fault ingestion is demonstrated only by simulation. Operating state means selected mode, not HVAC demand.

## Database design and trade-offs
Devices (device_id PK) has one-to-many relationships to Readings and Events, each with a surrogate integer PK and device FK. Device/time indexes support range queries; inserts incur index maintenance. The collector assigns UTC receipt timestamps, not sensor acquisition times. Device registration, reading and associated event are atomic; failed writes roll back and terminate collection rather than silently losing data. Duplicate device IDs reuse the existing row; repeated messages are not deduplicated because the legacy protocol has no sequence number. Parameter binding, bounded frames, finite numeric validation, mode and range constraints, and foreign keys protect integrity. Temperature range -40 to 185 F is an explicit collector policy; setpoints follow the earlier 50–90 F bounds. Restrict database directory permissions to the host account. No encryption, authentication, retention policy, or hardware integration verification is claimed. Serial transport failures require operator restart; there is no retry queue.

## Verification
TEST_RESULTS.txt records 18 passing software tests (9 database and 9 earlier controller tests). Physical UART and Raspberry Pi behavior remain unverified. The optional fault protocol and simulated stream are not proof of live fault reporting.
