# CPU Scheduling Algorithm Simulator (C++ Console + Python Desktop App + Shell Engine)

A CPU scheduling simulator featuring a **Python Tkinter desktop GUI** backed by native **OS shell scripts** (`scheduler.sh` on macOS/Linux, `scheduler.ps1` on Windows) and SQLite persistence, plus a **C++17 console version** (`src/main.cpp`).

---

## 1. macOS (Console & Desktop GUI)

### Desktop GUI (Bash/AWK Shell Backend)
Uses only the Python standard library (`tkinter` + `sqlite3`) and built-in `bash` + `awk` (`desktop_app/engine/scheduler.sh`).

- **One-click app:** Double-click `desktop_app/dist/CPUSchedulerDesktop.app` (or `desktop_app/run.command`).
- **Run from Terminal:**
  ```bash
  cd desktop_app
  python3 main.py
  ```
- **Rebuild `.app` bundle (optional, requires PyInstaller):**
  ```bash
  ./desktop_app/build_mac_app.sh
  ```

### C++ Console Version (macOS)
```bash
g++ -std=c++17 -O2 -Wall -Wextra src/main.cpp -o simulator
./simulator
```

---

## 2. Windows (Console & Desktop GUI)

### Desktop GUI (PowerShell Backend)
Uses Python standard library (`tkinter` + `sqlite3`) and built-in PowerShell (`desktop_app/engine/scheduler.ps1`).

- **Quick launch:** Double-click `desktop_app\run.bat`.
- **Run from PowerShell:**
  ```powershell
  cd desktop_app
  python main.py
  ```
- **Build standalone `.exe` (optional, needs internet once for PyInstaller):**
  Double-click `desktop_app\build_exe.bat`. It creates `desktop_app\dist\CPUSchedulerDesktop.exe` with `engine\scheduler.ps1` bundled inside.

### C++ Console Version (Windows)
Requires `g++` with C++17 support (MinGW-w64 or MSYS2 added to `PATH`):
```powershell
g++ -std=c++17 -O2 -Wall -Wextra src/main.cpp -o simulator.exe
.\simulator.exe
```

---

## Desktop App Features
- **Processes tab**: Add, edit (click/select a row), delete (multi-select or Delete key), and generate random processes. Changes save automatically to SQLite (`desktop_app/scheduler.db`).
- **Scenarios**: Create, rename, delete, and switch between named process sets. Import/export C++ `.txt` format (e.g. `sample_data/processes.txt`).
- **Simulation tab**: All 6 algorithms, colored Gantt chart (hover a block for details), Animate / Pause / Step playback with speed slider, per-process table, metric cards, dynamic formula & rule guide, and CSV export.
- **Compare tab**: Runs all 6 algorithms side by side in one shell call, highlights the lowest average waiting time (`★`), and draws a grouped bar chart.
- **History tab**: Every single-algorithm run is stored in SQLite (`runs` table) with averages and timestamp.

## Project Structure

| File | Purpose |
|---|---|
| `desktop_app/main.py` | Desktop app entry point |
| `desktop_app/gui.py` | Tkinter user interface & charts |
| `desktop_app/shell_engine.py` | Cross-platform bridge (`scheduler.sh` on macOS/Linux, `scheduler.ps1` on Windows) |
| `desktop_app/engine/scheduler.sh` | Bash + POSIX AWK scheduling engine (macOS / Linux) |
| `desktop_app/engine/scheduler.ps1` | PowerShell scheduling engine (Windows) |
| `desktop_app/scheduler.py` | Pure-Python reference engine, data classes, validation, and `.txt` parser |
| `desktop_app/database.py` | SQLite storage layer (`scheduler.db`: `scenarios`, `processes`, `runs`) |
| `desktop_app/tests/` | Unit tests |
| `src/main.cpp` | Standalone C++17 console simulator |

## Running Tests
```bash
cd desktop_app
python3 -m unittest discover -s tests -v
```
*(On Windows PowerShell, use `python -m unittest discover -s tests -v`.)*

## Quick Test Data
Add these three processes:

| ID | Arrival | Burst | Priority |
|---|---:|---:|---:|
| P1 | 0 | 5 | 2 |
| P2 | 1 | 3 | 1 |
| P3 | 2 | 2 | 3 |

Then run **FCFS**. Expected order: `P1 (0-5)`, `P2 (5-8)`, `P3 (8-10)`.

## Scheduling Conventions
- Single CPU; no I/O bursts.
- CPU starts at time `0`; idle intervals are shown as `IDLE` (reserved ID).
- Equal scheduling values are resolved by earlier arrival time, then lexicographically smaller process ID.
- Priority value `1` is higher than priority value `2`.
- `Turnaround Time (TAT) = Completion Time - Arrival Time`
- `Waiting Time (WT) = Turnaround Time - Burst Time`
- `Response Time (RT) = First CPU Start - Arrival Time`
- `Throughput = Number of completed processes / Total elapsed time`
- `Context Switches` count transitions between different non-idle processes; transitions into/out of `IDLE` are excluded.
