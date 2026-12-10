"""Checks that the PowerShell engine gives exactly the same answers as the
reference engine (which itself matches the original C++ simulator)."""
import os
import random
import shutil
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import scheduler as sch  # noqa: E402
import shell_engine as engine  # noqa: E402

P = sch.Process
HAS_SHELL = False
try:
    engine.describe()
    HAS_SHELL = "not found" not in engine.describe().lower()
except Exception:
    HAS_SHELL = False


def same(a: sch.Result, b: sch.Result) -> bool:
    return (a.algorithm == b.algorithm and a.gantt == b.gantt and a.rows == b.rows
            and a.context_switches == b.context_switches and a.finish_time == b.finish_time
            and abs(a.avg_wt - b.avg_wt) < 1e-9 and abs(a.avg_tat - b.avg_tat) < 1e-9
            and abs(a.avg_rt - b.avg_rt) < 1e-9 and abs(a.utilization - b.utilization) < 1e-9)


@unittest.skipUnless(HAS_SHELL, "No shell engine available")
class ShellEngineTests(unittest.TestCase):
    def test_sample_fcfs(self):
        r = engine.run("FCFS", [P("P1", 0, 5, 2), P("P2", 1, 3, 1), P("P3", 2, 2, 3)])
        self.assertEqual([(s.pid, s.start, s.end) for s in r.gantt],
                         [("P1", 0, 5), ("P2", 5, 8), ("P3", 8, 10)])

    def test_single_process_and_idle(self):
        r = engine.run("Round Robin", [P("A", 3, 2, 1)], 1)
        self.assertEqual([(s.pid, s.start, s.end) for s in r.gantt], [("IDLE", 0, 3), ("A", 3, 5)])
        self.assertEqual(len(r.rows), 1)

    def test_random_against_reference(self):
        rng = random.Random(7)
        for _ in range(25):
            n = rng.randint(1, 12)
            ps = [P(rng.choice(["P", "p", "Job", "B"]) + str(i), rng.randint(0, 20),
                    rng.randint(1, 9), rng.randint(1, 4)) for i in range(n)]
            rng.shuffle(ps)
            q = rng.randint(1, 5)
            for got, want in zip(engine.compare_all(ps, q), sch.compare_all(ps, q)):
                self.assertTrue(same(got, want), f"{want.algorithm} q={q} {ps}")

    def test_errors(self):
        with self.assertRaises(engine.EngineError):
            engine.run("FCFS", [])
        with self.assertRaises(engine.EngineError):
            engine.run("Round Robin", [P("A", 0, 1, 1)], 0)


if __name__ == "__main__":
    unittest.main()
