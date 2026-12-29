#!/usr/bin/env python3
"""
Data pipeline: MQTT payload -> SQLite time-series -> aggregates.

In production a subscriber (paho-mqtt) feeds ingest(); here simulated
payloads in the exact firmware JSON format are ingested so the schema,
queries and dashboard export are fully tested without a broker.
SQLite is deliberate: zero-ops, file-based, enough for 1 Hz x 4 ch
(~350k rows/day) with the index below; migration path to InfluxDB /
TimescaleDB documented in docs/architecture.md.
"""
from __future__ import annotations
import json, os, sqlite3, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "simulator"))
from energy_sim import generate  # noqa: E402

SCHEMA = """
CREATE TABLE IF NOT EXISTS telemetry(
  ts INTEGER NOT NULL, channel INTEGER NOT NULL,
  voltage_v REAL, current_a REAL, power_w REAL, energy_wh REAL,
  peak_a REAL, overcurrent INTEGER, pf REAL, thd_pct REAL,
  PRIMARY KEY(ts, channel));
CREATE INDEX IF NOT EXISTS idx_telemetry_ts ON telemetry(ts);
CREATE TABLE IF NOT EXISTS events(
  ts INTEGER, kind TEXT, detail TEXT);
"""

def connect(path=":memory:"):
    db = sqlite3.connect(path); db.executescript(SCHEMA); return db

def ingest(db, payload: dict, ts: int, channel: int = 0):
    """Ingest one firmware-format MQTT JSON payload."""
    db.execute("INSERT OR REPLACE INTO telemetry VALUES (?,?,?,?,?,?,?,?,?,?)",
               (ts, channel, payload["voltage_v"], payload["current_a"],
                payload["power_w"], payload["energy_wh"],
                payload.get("peak_a", 0), int(payload.get("overcurrent", False)),
                payload.get("pf", 1.0), payload.get("thd_pct", 0.0)))

def hourly_aggregate(db):
    return db.execute("""
      SELECT ts/3600 AS hour, AVG(power_w), MAX(power_w),
             MAX(energy_wh)-MIN(energy_wh)
      FROM telemetry GROUP BY hour ORDER BY hour""").fetchall()

def demo(db_path=None):
    db = connect(db_path or ":memory:")
    samples = generate(24, 10, seed=42)
    for s in samples:  # firmware payload format, 10 s decimation of 1 Hz
        ingest(db, {"voltage_v": round(s.voltage_v, 3),
                    "current_a": round(s.current_a, 3),
                    "power_w": round(s.power_w, 2),
                    "energy_wh": round(s.energy_wh, 3),
                    "peak_a": round(s.current_a, 3),
                    "overcurrent": s.current_a > 9.0}, int(s.t_s))
    db.commit()
    rows = db.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0]
    total = db.execute("SELECT MAX(energy_wh) FROM telemetry").fetchone()[0]
    hourly = [{"hour": int(h), "avg_w": round(a, 1), "peak_w": round(p, 1),
               "wh": round(e, 1)} for h, a, p, e in hourly_aggregate(db)]
    return {"rows_ingested": rows, "total_energy_wh": round(total, 1),
            "hourly": hourly, "simulated": True}

if __name__ == "__main__":
    out = demo(os.path.join(os.path.dirname(__file__), "..", "data",
                            "telemetry.db"))
    print(json.dumps({k: v for k, v in out.items() if k != "hourly"},
                     indent=2))
    print("hourly:", json.dumps(out["hourly"]))
