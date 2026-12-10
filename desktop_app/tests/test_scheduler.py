"""Run:  python -m unittest discover -s tests   (from the desktop_app folder)"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import scheduler as sch  # noqa: E402
from database import Database  # noqa: E402

P = sch.Process
SAMPLE = [P("P1", 0, 5, 2), P("P2", 1, 3, 1), P("P3", 2, 2, 3)]


def order(r):
    return [(s.pid, s.start, s.end) for s in r.gantt]


class SchedulerTests(unittest.TestCase):
    def test_fcfs(self):
        r = sch.fcfs(SAMPLE)
        self.assertEqual(order(r), [("P1", 0, 5), ("P2", 5, 8), ("P3", 8, 10)])
        self.assertAlmostEqual(r.avg_wt, (0 + 4 + 6) / 3)

    def test_sjf(self):
        self.assertEqual(order(sch.sjf(SAMPLE)), [("P1", 0, 5), ("P3", 5, 7), ("P2", 7, 10)])

    def test_srtf(self):
        self.assertEqual(order(sch.srtf(SAMPLE)),
                         [("P1", 0, 1), ("P2", 1, 4), ("P3", 4, 6), ("P1", 6, 10)])

    def test_priority_preemptive(self):
        self.assertEqual(order(sch.priority_p(SAMPLE)),
                         [("P1", 0, 1), ("P2", 1, 4), ("P1", 4, 8), ("P3", 8, 10)])

    def test_round_robin(self):
        r = sch.round_robin(SAMPLE, 2)
        self.assertEqual(order(r), [("P1", 0, 2), ("P2", 2, 4), ("P3", 4, 6),
                                    ("P1", 6, 8), ("P2", 8, 9), ("P1", 9, 10)])

    def test_idle_gap(self):
        r = sch.fcfs([P("A", 3, 2, 1)])
        self.assertEqual(order(r), [("IDLE", 0, 3), ("A", 3, 5)])
        self.assertAlmostEqual(r.utilization, 40.0)
        self.assertEqual(r.context_switches, 0)

    def test_large_burst_is_fast(self):
        ps = [P(f"P{i}", i * 1000, 1_000_000, i % 5 + 1) for i in range(300)]
        for r in sch.compare_all(ps, 50_000):
            self.assertEqual(r.finish_time, 300_000_000)

    def test_validation(self):
        self.assertIsNotNone(sch.validate_process(P("", 0, 1, 1)))
        self.assertIsNotNone(sch.validate_process(P("P1", -1, 1, 1)))
        self.assertIsNotNone(sch.validate_process(P("P1", 0, 0, 1)))
        self.assertIsNotNone(sch.validate_process(P("P1", 0, 1, 0)))
        self.assertIsNotNone(sch.validate_process(P("P1", 0, 1, 1), SAMPLE))
        self.assertIsNone(sch.validate_process(P("P1", 0, 1, 1), SAMPLE, ignore_pid="P1"))

    def test_text_roundtrip(self):
        self.assertEqual(sch.parse_scenario_text(sch.scenario_to_text(SAMPLE)), SAMPLE)
        with self.assertRaises(ValueError):
            sch.parse_scenario_text("2\nP1 0 5 2\nP1 1 3 1\n")


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.db = Database(os.path.join(self.dir.name, "t.db"))

    def tearDown(self):
        self.db.close()
        self.dir.cleanup()

    def test_crud(self):
        self.assertEqual([r["name"] for r in self.db.list_scenarios()], ["Sample"])
        sid = self.db.create_scenario("Lab 1")
        self.db.add_process(sid, P("X", 0, 4, 1))
        self.db.add_process(sid, P("Y", 1, 2, 2))
        self.db.update_process(sid, "Y", P("Z", 1, 3, 2))
        self.assertEqual(self.db.get_processes(sid), [P("X", 0, 4, 1), P("Z", 1, 3, 2)])
        self.db.delete_processes(sid, ["X"])
        self.assertEqual(len(self.db.get_processes(sid)), 1)
        with self.assertRaises(ValueError):
            self.db.create_scenario("Lab 1")
        self.db.delete_scenario(sid)
        self.assertIsNone(self.db.scenario_id("Lab 1"))

    def test_runs(self):
        self.db.save_run("Sample", sch.fcfs(SAMPLE))
        runs = self.db.list_runs()
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["algorithm"], "FCFS")
        self.db.clear_runs()
        self.assertEqual(self.db.list_runs(), [])


if __name__ == "__main__":
    unittest.main()
