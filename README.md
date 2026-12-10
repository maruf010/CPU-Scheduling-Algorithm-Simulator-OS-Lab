# CPU Scheduling Algorithm Simulator (C++ console + Python desktop app)

A C++17 console application for practicing CPU scheduling algorithms, plus a **Python desktop GUI version** (`desktop_app/`) with an SQLite database.

## Desktop application (Python + Tkinter + SQLite)
No extra packages are needed. It uses only the Python standard library (`tkinter` for the GUI and `sqlite3` for the database), so it starts in under a second.

```powershell
cd desktop_app
python main.py          # or double-click run.bat
```

Features:
- **Processes tab**: add, edit (double-click/select a row), delete (multi-select or the Delete key) and generate random processes. Every change is saved to SQLite right away.
- **Scenarios**: create, rename, delete and switch between named process sets. You can import or export the C++ `.txt` format (e.g. `sample_data/processes.txt`).
- **Simulation tab**: all 6 algorithms, a coloured Gantt chart (hover a block for details), Animate / Pause / Step playback with a speed slider, a per-process table, metric cards and CSV export.
- **Compare tab**: runs all algorithms side by side, highlights the lowest average waiting time and shows a grouped bar chart.
- **History tab**: every run is stored in the database with its averages and a timestamp.
- Event-driven algorithms, so even very long bursts (millions of time units) finish instantly.
- Results match `simulator.exe` exactly. 720 random runs were cross-checked.

Database: `desktop_app/scheduler.db` is created automatically. Tables: `scenarios`, `processes`, `runs`. You can open it with any SQLite viewer, e.g. DB Browser for SQLite.

Tests: `cd desktop_app; python -m unittest discover -s tests`

Standalone `.exe` (optional): run `desktop_app\build_exe.bat`. It installs PyInstaller and creates `dist\CPUSchedulerDesktop.exe`.

| File | Purpose |
|---|---|
| `desktop_app/main.py` | Entry point |
| `desktop_app/gui.py` | Tkinter user interface |
| `desktop_app/scheduler.py` | Scheduling algorithms and metrics (no GUI/DB code) |
| `desktop_app/database.py` | SQLite storage layer |
| `desktop_app/tests/` | Unit tests |

---

## C++ console version

## Included features
- Add, display, edit and delete processes
- Process fields: ID, Arrival Time, Burst Time and Priority
- FCFS
- SJF (non-preemptive)
- SRTF (preemptive)
- Priority scheduling (preemptive and non-preemptive; smaller number = higher priority)
- Round Robin with user-selected time quantum
- ASCII Gantt chart
- Completion, turnaround, waiting and response time per process
- Average waiting, turnaround and response time
- CPU utilization, throughput and context-switch count
- Compare algorithms (Round Robin uses quantum 2 in comparison)
- Save and load process scenarios as text files
- Input validation for basic process values and duplicate IDs

## Requirements
- Windows 10/11
- g++ with C++17 support (MinGW-w64/MSYS2), or another C++17 compiler
- VS Code is recommended but not required

## Compile on Windows PowerShell
Open this folder in VS Code, then open Terminal in the project folder:

```powershell
g++ -std=c++17 -O2 -Wall -Wextra src/main.cpp -o simulator.exe
.\simulator.exe
```

If `g++` is not recognized, install/configure MinGW-w64 or MSYS2 and add its `bin` directory to PATH.

## Compile on macOS/Linux
```bash
g++ -std=c++17 -O2 -Wall -Wextra src/main.cpp -o simulator
./simulator
```

## Quick test data
Add these three processes:

| ID | Arrival | Burst | Priority |
|---|---:|---:|---:|
| P1 | 0 | 5 | 2 |
| P2 | 1 | 3 | 1 |
| P3 | 2 | 2 | 3 |

Then choose option 5 and select FCFS. Expected FCFS order: P1 (0-5), P2 (5-8), P3 (8-10).

## Notes and project scope
The C++ build is the **console/core version**. The graphical interface, animated Step/Pause controls and SQLite persistence are provided by the Python desktop app in `desktop_app/` (Tkinter rather than Qt).

## Scheduling conventions
- Single CPU; no I/O bursts.
- CPU starts at time 0; idle intervals are shown when no process is ready.
- Equal scheduling values are resolved by earlier arrival time, then lexicographically smaller process ID.
- Priority value 1 is higher than priority value 2.
- Waiting Time = Turnaround Time - Burst Time.
- Response Time = First CPU Start - Arrival Time.
- Throughput = Number of completed processes / elapsed time from 0 to final completion.
- Context switches count transitions between different non-idle processes; transitions into/out of idle are not counted.
