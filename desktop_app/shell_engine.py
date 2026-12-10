"""Bridge between the Python UI and the PowerShell scheduling engine.

The UI never computes a schedule itself. It sends the process list to
engine/scheduler.ps1 and turns the JSON it prints into Result objects.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import scheduler as sch   # only data classes + text format are used here

CODES = {
    "FCFS": "FCFS",
    "SJF (Non-preemptive)": "SJF",
    "SRTF (Preemptive SJF)": "SRTF",
    "Priority (Non-preemptive)": "PNP",
    "Priority (Preemptive)": "PP",
    "Round Robin": "RR",
}
ALGORITHMS = list(CODES)


class EngineError(RuntimeError):
    pass


def engine_dir() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))  # _MEIPASS = PyInstaller
    return base / "engine"


def script_path() -> Path:
    _, script = _resolve_backend()
    return script


def _resolve_backend() -> tuple[list[str], Path]:
    edir = engine_dir()
    if sys.platform == "win32":
        for name in ("powershell", "pwsh"):
            found = shutil.which(name)
            if found:
                return [found, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File"], edir / "scheduler.ps1"
        raise EngineError("PowerShell was not found on this computer.")

    bash = shutil.which("bash")
    sh_script = edir / "scheduler.sh"
    if bash and sh_script.exists():
        return [bash], sh_script

    pwsh = shutil.which("pwsh")
    ps_script = edir / "scheduler.ps1"
    if pwsh and ps_script.exists():
        return [pwsh, "-NoProfile", "-NonInteractive", "-File"], ps_script

    raise EngineError("Neither bash (scheduler.sh) nor pwsh (scheduler.ps1) was found.")


def describe() -> str:
    try:
        cmd_prefix, script = _resolve_backend()
        return f"{Path(cmd_prefix[0]).name} → {script.name}"
    except EngineError as e:
        return str(e)


def _to_result(d: dict) -> sch.Result:
    return sch.Result(
        algorithm=d["algorithm"],
        quantum=d.get("quantum"),
        gantt=[sch.Segment(s["pid"], int(s["start"]), int(s["end"])) for s in d["gantt"]],
        rows=[sch.ProcessResult(**r) for r in d["rows"]],
        avg_wt=float(d["avg_wt"]),
        avg_tat=float(d["avg_tat"]),
        avg_rt=float(d["avg_rt"]),
        utilization=float(d["utilization"]),
        throughput=float(d["throughput"]),
        context_switches=int(d["context_switches"]),
        finish_time=int(d["finish_time"]),
    )


def _call(code: str, ps: list[sch.Process], quantum: int) -> list[sch.Result]:
    if not ps:
        raise EngineError("Add at least one process first.")
    cmd_prefix, script = _resolve_backend()
    if not script.exists():
        raise EngineError(f"Engine script not found: {script}")
    cmd = [*cmd_prefix, str(script), "-Algorithm", code, "-Quantum", str(int(quantum))]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)       # no black console window
    try:
        proc = subprocess.run(cmd, input=sch.scenario_to_text(ps).encode("utf-8"),
                              capture_output=True, timeout=300, creationflags=flags)
    except subprocess.TimeoutExpired as e:
        raise EngineError("The shell engine took too long (timeout).") from e
    out = proc.stdout.decode("utf-8", "replace").strip()
    try:
        data = json.loads(out)
    except json.JSONDecodeError as e:
        err = proc.stderr.decode("utf-8", "replace").strip() or out
        raise EngineError(f"Shell engine failed (exit {proc.returncode}):\n{err[:800]}") from e
    if "error" in data:
        raise EngineError(data["error"])
    return [_to_result(r) for r in data["results"]]


def run(name: str, ps: list[sch.Process], quantum: int = 2) -> sch.Result:
    return _call(CODES[name], ps, quantum)[0]


def compare_all(ps: list[sch.Process], quantum: int = 2) -> list[sch.Result]:
    return _call("ALL", ps, quantum)        # one shell call for all six algorithms
