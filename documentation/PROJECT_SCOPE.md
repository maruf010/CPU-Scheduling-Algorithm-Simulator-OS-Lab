# Project scope and viva notes

## Project goal
Demonstrate how an operating system selects processes for a single CPU and compare common scheduling policies using a Gantt chart and performance metrics.

## Algorithms
1. FCFS: non-preemptive; processes are selected by arrival order.
2. SJF: non-preemptive; among ready processes, select the smallest burst time.
3. SRTF: preemptive; at each time unit select the ready process with the smallest remaining time.
4. Priority: implemented in both non-preemptive and preemptive forms. A smaller priority number represents a higher priority.
5. Round Robin: each ready process receives up to the chosen time quantum.

## Metrics
- Completion Time (CT): time at which a process finishes.
- Turnaround Time (TAT): CT - Arrival Time.
- Waiting Time (WT): TAT - Burst Time (for this no-I/O model).
- Response Time (RT): first CPU start - Arrival Time.
- CPU Utilization: busy CPU time / elapsed time * 100.
- Throughput: completed process count / elapsed time.
- Context Switches: count of changes from one running process to another; idle transitions are excluded.

## Current implementation boundary
- `src/main.cpp`: console simulator with scheduling, ASCII Gantt output, metrics, comparison and text-file scenarios.
- `desktop_app/`: Python desktop GUI that uses Tkinter (instead of Qt) and the built-in sqlite3 module. It adds a graphical Gantt chart, Animate/Pause/Step controls, a comparison bar chart, SQLite persistence (scenarios, processes, run history) and CSV export. Its scheduling results were cross-checked against the C++ build and match it exactly.
