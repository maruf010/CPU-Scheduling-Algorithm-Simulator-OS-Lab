"""Reference scheduling engine + shared data classes (pure Python).

The desktop UI does NOT use these algorithm functions. All scheduling at runtime
is done by the PowerShell engine (engine/scheduler.ps1, via shell_engine.py).
This module provides the data classes, validation and .txt format, and the
algorithms here are kept as a reference that the tests compare the shell engine against.

Same rules as the original C++ simulator (src/main.cpp):
* single CPU, no I/O, clock starts at 0, idle gaps shown as "IDLE"
* ties -> earlier arrival -> lexicographically smaller process ID
* smaller priority number = higher priority

The algorithms are event-driven (they jump from event to event instead of
ticking one time unit at a time), so even very long bursts run instantly.
"""
from __future__ import annotations

import heapq
from collections import deque
from dataclasses import dataclass, field
from typing import Callable

IDLE = "IDLE"


@dataclass(frozen=True)
class Process:
    pid: str
    arrival: int
    burst: int
    priority: int = 1


@dataclass
class Segment:
    pid: str
    start: int
    end: int


@dataclass
class ProcessResult:
    pid: str
    arrival: int
    burst: int
    priority: int
    completion: int
    turnaround: int
    waiting: int
    response: int


@dataclass
class Result:
    algorithm: str
    quantum: int | None
    gantt: list[Segment] = field(default_factory=list)
    rows: list[ProcessResult] = field(default_factory=list)
    avg_wt: float = 0.0
    avg_tat: float = 0.0
    avg_rt: float = 0.0
    utilization: float = 0.0
    throughput: float = 0.0
    context_switches: int = 0
    finish_time: int = 0


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def validate_process(p: Process, existing: list[Process] | None = None,
                     ignore_pid: str | None = None) -> str | None:
    """Return an error message, or None when the process is valid."""
    if not p.pid or any(ch.isspace() for ch in p.pid):
        return "Process ID must be non-empty and contain no spaces."
    if p.pid.upper() == IDLE:
        return "'IDLE' is reserved and cannot be used as a Process ID."
    if p.arrival < 0:
        return "Arrival time must be >= 0."
    if p.burst <= 0:
        return "Burst time must be > 0."
    if p.priority <= 0:
        return "Priority must be > 0."
    if existing:
        for e in existing:
            if e.pid == p.pid and e.pid != ignore_pid:
                return f"Process ID '{p.pid}' already exists."
    return None


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _add(gantt: list[Segment], pid: str, start: int, end: int) -> None:
    if end <= start:
        return
    if gantt and gantt[-1].pid == pid and gantt[-1].end == start:
        gantt[-1].end = end
    else:
        gantt.append(Segment(pid, start, end))


def _arrival_order(ps: list[Process]) -> list[int]:
    return sorted(range(len(ps)), key=lambda i: (ps[i].arrival, ps[i].pid))


def _finalize(name: str, quantum: int | None, ps: list[Process],
              gantt: list[Segment], first: list[int]) -> Result:
    r = Result(name, quantum, gantt)
    n = len(ps)
    completion: dict[str, int] = {}
    busy = 0
    for s in gantt:
        r.finish_time = max(r.finish_time, s.end)
        if s.pid != IDLE:
            busy += s.end - s.start
            completion[s.pid] = s.end
    for i, p in enumerate(ps):
        ct = completion.get(p.pid, 0)
        tat = ct - p.arrival
        r.rows.append(ProcessResult(p.pid, p.arrival, p.burst, p.priority,
                                    ct, tat, tat - p.burst, first[i] - p.arrival))
    if n:
        r.avg_wt = sum(x.waiting for x in r.rows) / n
        r.avg_tat = sum(x.turnaround for x in r.rows) / n
        r.avg_rt = sum(x.response for x in r.rows) / n
    if r.finish_time > 0:
        r.utilization = 100.0 * busy / r.finish_time
        r.throughput = n / r.finish_time
    prev = ""
    for s in gantt:
        if s.pid == IDLE:
            prev = ""
            continue
        if prev and prev != s.pid:
            r.context_switches += 1
        prev = s.pid
    return r


# --------------------------------------------------------------------------- #
# Algorithms
# --------------------------------------------------------------------------- #
def _non_preemptive(ps: list[Process], name: str,
                    key: Callable[[Process], int]) -> Result:
    n = len(ps)
    order = _arrival_order(ps)
    heap: list[tuple] = []
    gantt: list[Segment] = []
    first = [0] * n
    k = t = 0
    while k < n or heap:
        while k < n and ps[order[k]].arrival <= t:
            i = order[k]
            heapq.heappush(heap, (key(ps[i]), ps[i].arrival, ps[i].pid, i))
            k += 1
        if not heap:
            nxt = ps[order[k]].arrival
            _add(gantt, IDLE, t, nxt)
            t = nxt
            continue
        i = heapq.heappop(heap)[3]
        first[i] = t
        _add(gantt, ps[i].pid, t, t + ps[i].burst)
        t += ps[i].burst
    return _finalize(name, None, ps, gantt, first)


def _preemptive(ps: list[Process], name: str, use_priority: bool) -> Result:
    n = len(ps)
    order = _arrival_order(ps)
    rem = [p.burst for p in ps]
    first = [-1] * n
    heap: list[tuple] = []
    gantt: list[Segment] = []
    k = t = 0

    def push(i: int) -> None:
        heapq.heappush(heap, (ps[i].priority if use_priority else rem[i],
                              ps[i].arrival, ps[i].pid, i))

    while k < n or heap:
        while k < n and ps[order[k]].arrival <= t:
            push(order[k])
            k += 1
        if not heap:
            nxt = ps[order[k]].arrival
            _add(gantt, IDLE, t, nxt)
            t = nxt
            continue
        i = heapq.heappop(heap)[3]
        if first[i] < 0:
            first[i] = t
        next_arrival = ps[order[k]].arrival if k < n else t + rem[i]
        run = min(rem[i], next_arrival - t)
        _add(gantt, ps[i].pid, t, t + run)
        t += run
        rem[i] -= run
        if rem[i] > 0:
            push(i)
    return _finalize(name, None, ps, gantt, first)


def fcfs(ps, quantum=None):
    return _non_preemptive(ps, "FCFS", lambda p: p.arrival)


def sjf(ps, quantum=None):
    return _non_preemptive(ps, "SJF (Non-preemptive)", lambda p: p.burst)


def srtf(ps, quantum=None):
    return _preemptive(ps, "SRTF (Preemptive SJF)", use_priority=False)


def priority_np(ps, quantum=None):
    return _non_preemptive(ps, "Priority (Non-preemptive)", lambda p: p.priority)


def priority_p(ps, quantum=None):
    return _preemptive(ps, "Priority (Preemptive)", use_priority=True)


def round_robin(ps: list[Process], quantum: int | None = 2) -> Result:
    quantum = int(quantum or 2)
    if quantum <= 0:
        raise ValueError("Time quantum must be > 0.")
    n = len(ps)
    order = _arrival_order(ps)
    rem = [p.burst for p in ps]
    first = [-1] * n
    gantt: list[Segment] = []
    q: deque[int] = deque()
    k = t = 0

    def admit() -> None:
        nonlocal k
        while k < n and ps[order[k]].arrival <= t:
            q.append(order[k])
            k += 1

    while k < n or q:
        admit()
        if not q:
            nxt = ps[order[k]].arrival
            _add(gantt, IDLE, t, nxt)
            t = nxt
            admit()
        i = q.popleft()
        if first[i] < 0:
            first[i] = t
        run = min(quantum, rem[i])
        _add(gantt, ps[i].pid, t, t + run)
        t += run
        rem[i] -= run
        admit()                      # arrivals during the slice go first
        if rem[i] > 0:
            q.append(i)
    return _finalize(f"Round Robin (q={quantum})", quantum, ps, gantt, first)


ALGORITHMS: dict[str, Callable[..., Result]] = {
    "FCFS": fcfs,
    "SJF (Non-preemptive)": sjf,
    "SRTF (Preemptive SJF)": srtf,
    "Priority (Non-preemptive)": priority_np,
    "Priority (Preemptive)": priority_p,
    "Round Robin": round_robin,
}


def run(name: str, ps: list[Process], quantum: int = 2) -> Result:
    if not ps:
        raise ValueError("Add at least one process first.")
    return ALGORITHMS[name](list(ps), quantum)


def compare_all(ps: list[Process], quantum: int = 2) -> list[Result]:
    return [run(name, ps, quantum) for name in ALGORITHMS]


# --------------------------------------------------------------------------- #
# Text scenario format (compatible with the C++ version)
# --------------------------------------------------------------------------- #
def parse_scenario_text(text: str) -> list[Process]:
    tokens = text.split()
    if not tokens:
        raise ValueError("File is empty.")
    try:
        n = int(tokens[0])
    except ValueError as exc:
        raise ValueError("First value must be the process count.") from exc
    if n < 0 or n > 10000 or len(tokens) < 1 + 4 * n:
        raise ValueError("Invalid process count or missing data.")
    out: list[Process] = []
    for j in range(n):
        pid, a, b, pr = tokens[1 + 4 * j: 5 + 4 * j]
        try:
            p = Process(pid, int(a), int(b), int(pr))
        except ValueError as exc:
            raise ValueError(f"Invalid number in line {j + 2}.") from exc
        err = validate_process(p, out)
        if err:
            raise ValueError(f"Line {j + 2}: {err}")
        out.append(p)
    return out


def scenario_to_text(ps: list[Process]) -> str:
    lines = [str(len(ps))] + [f"{p.pid} {p.arrival} {p.burst} {p.priority}" for p in ps]
    return "\n".join(lines) + "\n"
