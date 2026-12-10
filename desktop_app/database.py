"""SQLite storage (Python built-in sqlite3 - no server, no install).

The whole database is one file: scheduler.db (created automatically).
"""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from scheduler import Process, Result

SCHEMA = """
CREATE TABLE IF NOT EXISTS scenarios (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS processes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id INTEGER NOT NULL REFERENCES scenarios(id) ON DELETE CASCADE,
    pid         TEXT    NOT NULL,
    arrival     INTEGER NOT NULL CHECK (arrival >= 0),
    burst       INTEGER NOT NULL CHECK (burst > 0),
    priority    INTEGER NOT NULL CHECK (priority > 0),
    position    INTEGER NOT NULL DEFAULT 0,
    UNIQUE (scenario_id, pid)
);
CREATE TABLE IF NOT EXISTS runs (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_name    TEXT    NOT NULL,
    algorithm        TEXT    NOT NULL,
    quantum          INTEGER,
    process_count    INTEGER NOT NULL,
    avg_wt           REAL    NOT NULL,
    avg_tat          REAL    NOT NULL,
    avg_rt           REAL    NOT NULL,
    utilization      REAL    NOT NULL,
    throughput       REAL    NOT NULL,
    context_switches INTEGER NOT NULL,
    finish_time      INTEGER NOT NULL,
    created_at       TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_processes_scenario ON processes(scenario_id);
"""

SAMPLE = [Process("P1", 0, 5, 2), Process("P2", 1, 3, 1), Process("P3", 2, 2, 3)]


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL")
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        if not self.list_scenarios():
            sid = self.create_scenario("Sample")
            self.replace_processes(sid, SAMPLE)

    def close(self) -> None:
        self.conn.close()

    # ---------------------------------------------------------------- scenarios
    def list_scenarios(self) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT id, name, updated_at FROM scenarios ORDER BY name COLLATE NOCASE"
        ).fetchall()

    def scenario_id(self, name: str) -> int | None:
        row = self.conn.execute("SELECT id FROM scenarios WHERE name = ?", (name,)).fetchone()
        return row["id"] if row else None

    def create_scenario(self, name: str) -> int:
        name = name.strip()
        if not name:
            raise ValueError("Scenario name cannot be empty.")
        try:
            with self.conn:
                cur = self.conn.execute(
                    "INSERT INTO scenarios (name, created_at, updated_at) VALUES (?, ?, ?)",
                    (name, _now(), _now()))
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Scenario '{name}' already exists.") from exc
        return int(cur.lastrowid)

    def rename_scenario(self, sid: int, new_name: str) -> None:
        new_name = new_name.strip()
        if not new_name:
            raise ValueError("Scenario name cannot be empty.")
        try:
            with self.conn:
                self.conn.execute("UPDATE scenarios SET name = ?, updated_at = ? WHERE id = ?",
                                  (new_name, _now(), sid))
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Scenario '{new_name}' already exists.") from exc

    def delete_scenario(self, sid: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM scenarios WHERE id = ?", (sid,))

    def _touch(self, sid: int) -> None:
        self.conn.execute("UPDATE scenarios SET updated_at = ? WHERE id = ?", (_now(), sid))

    # ---------------------------------------------------------------- processes
    def get_processes(self, sid: int) -> list[Process]:
        rows = self.conn.execute(
            "SELECT pid, arrival, burst, priority FROM processes "
            "WHERE scenario_id = ? ORDER BY position, id", (sid,)).fetchall()
        return [Process(r["pid"], r["arrival"], r["burst"], r["priority"]) for r in rows]

    def add_process(self, sid: int, p: Process) -> None:
        with self.conn:
            pos = self.conn.execute(
                "SELECT COALESCE(MAX(position), -1) + 1 FROM processes WHERE scenario_id = ?",
                (sid,)).fetchone()[0]
            self.conn.execute(
                "INSERT INTO processes (scenario_id, pid, arrival, burst, priority, position) "
                "VALUES (?, ?, ?, ?, ?, ?)", (sid, p.pid, p.arrival, p.burst, p.priority, pos))
            self._touch(sid)

    def update_process(self, sid: int, old_pid: str, p: Process) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE processes SET pid = ?, arrival = ?, burst = ?, priority = ? "
                "WHERE scenario_id = ? AND pid = ?",
                (p.pid, p.arrival, p.burst, p.priority, sid, old_pid))
            self._touch(sid)

    def delete_processes(self, sid: int, pids: list[str]) -> None:
        with self.conn:
            self.conn.executemany("DELETE FROM processes WHERE scenario_id = ? AND pid = ?",
                                  [(sid, x) for x in pids])
            self._touch(sid)

    def replace_processes(self, sid: int, ps: list[Process]) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM processes WHERE scenario_id = ?", (sid,))
            self.conn.executemany(
                "INSERT INTO processes (scenario_id, pid, arrival, burst, priority, position) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [(sid, p.pid, p.arrival, p.burst, p.priority, i) for i, p in enumerate(ps)])
            self._touch(sid)

    # --------------------------------------------------------------------- runs
    def save_run(self, scenario_name: str, r: Result) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO runs (scenario_name, algorithm, quantum, process_count, avg_wt, "
                "avg_tat, avg_rt, utilization, throughput, context_switches, finish_time, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (scenario_name, r.algorithm, r.quantum, len(r.rows), r.avg_wt, r.avg_tat,
                 r.avg_rt, r.utilization, r.throughput, r.context_switches, r.finish_time,
                 _now()))

    def list_runs(self, limit: int = 1000) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

    def clear_runs(self) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM runs")
