"""Tkinter desktop GUI for the CPU Scheduling Simulator."""
from __future__ import annotations

import csv
import random
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

import scheduler as sch          # data classes, validation, .txt format
import shell_engine as engine     # ALL scheduling logic runs in engine/scheduler.ps1
from database import Database

PALETTE = ["#2563eb", "#0d9488", "#e11d48", "#d97706", "#7c3aed", "#0891b2",
           "#db2777", "#65a30d", "#ea580c", "#4f46e5", "#16a34a", "#9333ea"]
IDLE_COLOR = "#cbd5e1"
BG = "#f8fafc"
CARD = "#ffffff"
BORDER = "#e2e8f0"
HEADER_BG = "#0f172a"
HEADER_FG = "#f8fafc"
ACCENT = "#2563eb"
ACCENT_HOVER = "#1d4ed8"
TEXT = "#0f172a"
MUTED = "#64748b"
UI_FONT = "Avenir Next" if sys.platform == "darwin" else ("Segoe UI" if sys.platform == "win32" else "DejaVu Sans")
MONO_FONT = "Menlo" if sys.platform == "darwin" else ("Consolas" if sys.platform == "win32" else "DejaVu Sans Mono")
FONT = (UI_FONT, 10)

SHORT = {"FCFS": "FCFS", "SJF (Non-preemptive)": "SJF", "SRTF (Preemptive SJF)": "SRTF",
         "Priority (Non-preemptive)": "Prio NP", "Priority (Preemptive)": "Prio P"}

ALGO_GUIDE = {
    "FCFS": "FCFS (Non-preemptive): Selects the ready process with the earliest Arrival Time. Runs until completion; no preemption.",
    "SJF (Non-preemptive)": "SJF (Non-preemptive): Among ready processes, picks the one with the smallest Burst Time. Runs until completion.",
    "SRTF (Preemptive SJF)": "SRTF (Preemptive): Always runs the ready process with the smallest Remaining Time; preempts if a shorter job arrives.",
    "Priority (Non-preemptive)": "Priority (Non-preemptive): Picks the ready process with the smallest Priority number (1 = highest). Runs until completion.",
    "Priority (Preemptive)": "Priority (Preemptive): Always runs the ready process with the smallest Priority number (1 = highest); preempts on higher-priority arrival.",
    "Round Robin": "Round Robin (Preemptive): Each ready process runs up to Quantum q. New arrivals join the queue before the preempted process.",
}


def app_dir() -> Path:
    if getattr(sys, "frozen", False):          # running as PyInstaller .exe / .app
        exe = Path(sys.executable).resolve()
        if sys.platform == "darwin" and len(exe.parents) >= 4 and exe.parents[2].name == "Contents":
            return exe.parents[3]              # folder containing the .app bundle
        return exe.parent
    return Path(__file__).resolve().parent


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("CPU Scheduling Algorithm Simulator")
        self.geometry("1220x780")
        self.minsize(1000, 660)
        self.configure(bg=BG)

        self.db = Database(app_dir() / "scheduler.db")
        self.processes: list[sch.Process] = []
        self.scenario_id: int | None = None
        self.scenario_name = ""
        self.editing_pid: str | None = None
        self.result: sch.Result | None = None
        self.compare_results: list[sch.Result] = []
        self.anim_job: str | None = None
        self.anim_t: int | None = None
        self.busy = False
        self.data_version = 0

        self.quantum_var = tk.StringVar(value="2")
        self._init_style()
        self._build_toolbar()
        self._build_tabs()
        self._build_statusbar()
        self.refresh_scenarios()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ================================================================== style
    def _init_style(self) -> None:
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", font=FONT, background=BG, foreground=TEXT)
        s.configure("TFrame", background=BG)
        s.configure("Card.TFrame", background=CARD)
        s.configure("MetricCard.TFrame", background=CARD, relief="solid", borderwidth=1)
        s.configure("TLabel", background=BG, foreground=TEXT)
        s.configure("Card.TLabel", background=CARD, foreground=TEXT)
        s.configure("Muted.TLabel", background=CARD, foreground=MUTED, font=(UI_FONT, 9))
        s.configure("Value.TLabel", background=CARD, foreground=ACCENT, font=(UI_FONT, 14, "bold"))
        s.configure("Title.TLabel", background=HEADER_BG, foreground=HEADER_FG, font=(UI_FONT, 15, "bold"))
        s.configure("SubTitle.TLabel", background=HEADER_BG, foreground="#94a3b8", font=(UI_FONT, 9))
        s.configure("TLabelframe", background=CARD, bordercolor=BORDER, relief="solid", borderwidth=1)
        s.configure("TLabelframe.Label", background=CARD, foreground=TEXT,
                    font=(UI_FONT, 10, "bold"))
        s.configure("TButton", padding=(12, 6), font=(UI_FONT, 9, "bold"),
                    background="#f1f5f9", foreground=TEXT, borderwidth=1, bordercolor=BORDER)
        s.map("TButton", background=[("active", "#e2e8f0")])
        s.configure("Accent.TButton", background=ACCENT, foreground="white",
                    font=(UI_FONT, 10, "bold"), padding=(15, 7), borderwidth=0)
        s.map("Accent.TButton", background=[("active", ACCENT_HOVER), ("disabled", "#94a3b8")])
        s.configure("Danger.TButton", background="#fef2f2", foreground="#dc2626",
                    font=(UI_FONT, 9, "bold"), padding=(11, 6), borderwidth=1, bordercolor="#fecaca")
        s.map("Danger.TButton", background=[("active", "#fee2e2")])
        s.configure("TEntry", padding=6, fieldbackground="#ffffff", bordercolor=BORDER)
        s.configure("TCombobox", padding=5, fieldbackground="#ffffff")
        s.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 8, 0, 0))
        s.configure("TNotebook.Tab", padding=(20, 9), font=(UI_FONT, 10, "bold"),
                    background="#e2e8f0", foreground=MUTED, borderwidth=0)
        s.map("TNotebook.Tab", background=[("selected", CARD), ("active", "#eff6ff")],
              foreground=[("selected", ACCENT), ("active", TEXT)])
        s.configure("Treeview", rowheight=32, fieldbackground=CARD, background=CARD,
                    bordercolor=BORDER, borderwidth=1, font=(UI_FONT, 10))
        s.configure("Treeview.Heading", font=(UI_FONT, 9, "bold"),
                    background="#f1f5f9", foreground="#334155", padding=(8, 8), relief="flat")
        s.map("Treeview", background=[("selected", "#dbeafe")],
              foreground=[("selected", "#1e40af")])
        s.configure("Status.TLabel", background="#e2e8f0", foreground="#334155",
                    padding=(14, 5), font=(MONO_FONT, 9))

    # ================================================================ toolbar
    def _build_toolbar(self) -> None:
        bar = tk.Frame(self, bg=HEADER_BG, padx=16, pady=12)
        bar.pack(fill="x")
        left = tk.Frame(bar, bg=HEADER_BG)
        left.pack(side="left")
        ttk.Label(left, text="CPU Scheduling Simulator", style="Title.TLabel").pack(anchor="w")
        ttk.Label(left, text=f"Shell Engine: {engine.describe()}",
                  style="SubTitle.TLabel").pack(anchor="w")

        right = tk.Frame(bar, bg=HEADER_BG)
        right.pack(side="right")
        tk.Label(right, text="Scenario:", bg=HEADER_BG, fg="#cbd5e1",
                 font=(UI_FONT, 10, "bold")).pack(side="left", padx=(0, 6))
        self.scn_var = tk.StringVar()
        self.scn_combo = ttk.Combobox(right, textvariable=self.scn_var, state="readonly", width=22)
        self.scn_combo.pack(side="left", padx=(0, 8))
        self.scn_combo.bind("<<ComboboxSelected>>", lambda e: self.load_scenario(self.scn_var.get()))
        for text, cmd in (("New", self.new_scenario), ("Rename", self.rename_scenario),
                          ("Delete", self.delete_scenario),
                          ("Import .txt", self.import_txt), ("Export .txt", self.export_txt)):
            ttk.Button(right, text=text, command=cmd).pack(side="left", padx=2)

    def _build_statusbar(self) -> None:
        self.status_var = tk.StringVar()
        ttk.Label(self, textvariable=self.status_var, style="Status.TLabel",
                  anchor="w").pack(fill="x", side="bottom")
        self.status(f"Engine: {engine.describe()}   |   Database: {self.db.path}")

    def status(self, msg: str) -> None:
        self.status_var.set(msg)

    def _build_tabs(self) -> None:
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=12, pady=(4, 8))
        self._build_process_tab()
        self._build_sim_tab()
        self._build_compare_tab()
        self._build_history_tab()

    # ========================================================= processes tab
    def _build_process_tab(self) -> None:
        tab = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="  Processes  ")

        form = ttk.LabelFrame(tab, text="Process details", padding=12)
        form.pack(side="left", fill="y")
        self.f_vars = {k: tk.StringVar() for k in ("pid", "arrival", "burst", "priority")}
        labels = (("pid", "Process ID"), ("arrival", "Arrival time (≥ 0)"),
                  ("burst", "Burst time (> 0)"), ("priority", "Priority (1 = highest)"))
        self.f_entries = {}
        for r, (key, text) in enumerate(labels):
            ttk.Label(form, text=text, style="Card.TLabel").grid(row=r * 2, column=0, sticky="w",
                                                                  pady=(6 if r else 0, 2))
            e = ttk.Entry(form, textvariable=self.f_vars[key], width=24)
            e.grid(row=r * 2 + 1, column=0, columnspan=2, sticky="ew")
            e.bind("<Return>", lambda ev: self.save_process())
            self.f_entries[key] = e

        btns = ttk.Frame(form, style="Card.TFrame")
        btns.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        self.save_btn = ttk.Button(btns, text="Add process", style="Accent.TButton",
                                   command=self.save_process)
        self.save_btn.pack(fill="x", pady=2)
        ttk.Button(btns, text="Clear form / New", command=self.clear_form).pack(fill="x", pady=2)
        ttk.Button(btns, text="Delete selected", style="Danger.TButton",
                   command=self.delete_selected).pack(fill="x", pady=2)

        ttk.Separator(form).grid(row=9, column=0, columnspan=2, sticky="ew", pady=14)
        ttk.Label(form, text="Quick data", style="Card.TLabel",
                  font=(UI_FONT, 10, "bold")).grid(row=10, column=0, sticky="w")
        rnd = ttk.Frame(form, style="Card.TFrame")
        rnd.grid(row=11, column=0, columnspan=2, sticky="ew", pady=4)
        self.rand_count = tk.StringVar(value="5")
        ttk.Spinbox(rnd, from_=1, to=500, textvariable=self.rand_count, width=5).pack(side="left")
        ttk.Button(rnd, text="Add random", command=self.add_random).pack(side="left", padx=6)
        ttk.Button(form, text="Remove all processes", style="Danger.TButton",
                   command=self.clear_all).grid(row=12, column=0, columnspan=2, sticky="ew", pady=4)
        ttk.Label(form, text="Tip: Enter = save, double-click a row = edit,\n"
                             "Delete key = remove. Changes are saved\nautomatically to SQLite.",
                  style="Muted.TLabel", justify="left").grid(row=13, column=0, columnspan=2,
                                                             sticky="w", pady=(14, 0))

        right = ttk.Frame(tab)
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))
        cols = ("pid", "arrival", "burst", "priority")
        self.p_tree = self._make_tree(right, cols, ("Process ID", "Arrival", "Burst", "Priority"),
                                      (140, 110, 110, 110), selectmode="extended")
        self.p_tree.bind("<<TreeviewSelect>>", self.on_process_select)
        self.p_tree.bind("<Delete>", lambda e: self.delete_selected())
        self.p_count = ttk.Label(right, text="")
        self.p_count.pack(anchor="w", pady=(6, 0))
        self._make_guide_banner(
            right,
            "Scheduling Rules & Tie-Breaking",
            "• Single CPU, no I/O bursts; clock starts at t = 0 (gaps shown as IDLE).\n"
            "• Priority: smaller number = higher priority (e.g., 1 > 2). 'IDLE' is a reserved ID.\n"
            "• Tie-breaker: Equal criteria → earlier Arrival Time → smaller Process ID (e.g., P1 < P2).",
        )

    def _make_card(self, parent, title: str, **pack_kw) -> tk.Frame:
        outer = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        outer.pack(**pack_kw)
        hdr = tk.Frame(outer, bg=CARD, padx=14, pady=9)
        hdr.pack(fill="x")
        tk.Label(hdr, text=title, bg=CARD, fg=TEXT, font=(UI_FONT, 10, "bold")).pack(anchor="w")
        tk.Frame(outer, bg=BORDER, height=1).pack(fill="x")
        body = tk.Frame(outer, bg=CARD, padx=14, pady=12)
        body.pack(fill="both", expand=True)
        return body

    def _make_guide_banner(self, parent, title: str, text: str, text_var: tk.StringVar | None = None) -> tk.Frame:
        box = tk.Frame(parent, bg="#f1f5f9", highlightbackground=BORDER,
                       highlightthickness=1, padx=14, pady=9)
        box.pack(fill="x", pady=(10, 0))
        tk.Label(box, text=f"ℹ  {title}", bg="#f1f5f9", fg=ACCENT,
                 font=(UI_FONT, 9, "bold")).pack(anchor="w")
        kw = {"textvariable": text_var} if text_var is not None else {"text": text}
        tk.Label(box, bg="#f1f5f9", fg="#334155", font=(UI_FONT, 9),
                 justify="left", anchor="w", **kw).pack(anchor="w", pady=(3, 0))
        return box

    def _make_tree(self, parent, cols, heads, widths, selectmode="browse", height=None):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode=selectmode,
                            height=height or 10)
        for c, h, w in zip(cols, heads, widths):
            tree.heading(c, text=h)
            tree.column(c, width=w, anchor="center", minwidth=50)
        vs = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vs.set)
        tree.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")
        tree.tag_configure("odd", background="#f8f9fc")
        tree.tag_configure("best", background="#d3f9d8")
        return tree

    # ======================================================== simulation tab
    def _build_sim_tab(self) -> None:
        tab = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="  Simulation  ")

        ctl = ttk.Frame(tab)
        ctl.pack(fill="x")
        ttk.Label(ctl, text="Algorithm:").pack(side="left")
        self.algo_var = tk.StringVar(value="FCFS")
        algo = ttk.Combobox(ctl, textvariable=self.algo_var, values=engine.ALGORITHMS,
                            state="readonly", width=26)
        algo.pack(side="left", padx=6)
        algo.bind("<<ComboboxSelected>>", lambda e: self._toggle_quantum())
        ttk.Label(ctl, text="Quantum:").pack(side="left", padx=(8, 0))
        self.q_spin = ttk.Spinbox(ctl, from_=1, to=1000, textvariable=self.quantum_var, width=5)
        self.q_spin.pack(side="left", padx=6)
        ttk.Button(ctl, text="▶  Run", style="Accent.TButton",
                   command=self.run_algorithm).pack(side="left", padx=(10, 2))
        ttk.Separator(ctl, orient="vertical").pack(side="left", fill="y", padx=10)
        ttk.Button(ctl, text="Animate", command=self.anim_play).pack(side="left", padx=2)
        ttk.Button(ctl, text="Pause", command=self.anim_pause).pack(side="left", padx=2)
        ttk.Button(ctl, text="Step", command=self.anim_step).pack(side="left", padx=2)
        ttk.Label(ctl, text="Speed").pack(side="left", padx=(8, 2))
        self.speed = tk.IntVar(value=6)
        ttk.Scale(ctl, from_=1, to=10, variable=self.speed, length=90).pack(side="left")
        ttk.Button(ctl, text="Export CSV", command=self.export_csv).pack(side="right")

        gbox = self._make_card(tab, "Gantt Chart", fill="x", pady=10)
        self.g_canvas = tk.Canvas(gbox, height=130, bg=CARD, highlightthickness=0)
        self.g_canvas.pack(fill="x")
        hs = ttk.Scrollbar(gbox, orient="horizontal", command=self.g_canvas.xview)
        hs.pack(fill="x")
        self.g_canvas.configure(xscrollcommand=hs.set)
        self.g_canvas.bind("<Configure>", lambda e: self.draw_gantt(self.anim_t))

        bottom = ttk.Frame(tab)
        bottom.pack(fill="both", expand=True)
        tbl = ttk.Frame(bottom)
        tbl.pack(side="left", fill="both", expand=True)
        cols = ("pid", "at", "bt", "pr", "ct", "tat", "wt", "rt")
        heads = ("Process", "Arrival", "Burst", "Priority", "Completion", "Turnaround",
                 "Waiting", "Response")
        self.r_tree = self._make_tree(tbl, cols, heads, (80,) * 8)

        mbox = self._make_card(bottom, "Performance Metrics", side="left", fill="y", padx=(12, 0))
        self.m_vars = {}
        items = (("avg_wt", "AVG WAITING", "#2563eb"), ("avg_tat", "AVG TURNAROUND", "#0d9488"),
                 ("avg_rt", "AVG RESPONSE", "#d97706"), ("util", "CPU UTILIZATION", "#16a34a"),
                 ("thr", "THROUGHPUT", "#0891b2"), ("cs", "CTX SWITCHES", "#e11d48"),
                 ("fin", "TOTAL TIME", "#475569"))
        for i, (k, t, accent) in enumerate(items):
            r, c = divmod(i, 2)
            card = tk.Frame(mbox, bg="#f8fafc", highlightbackground=BORDER,
                            highlightthickness=1)
            card.grid(row=r, column=c, sticky="nsew", padx=4, pady=4)
            if i == len(items) - 1 and len(items) % 2 == 1:
                card.grid_configure(columnspan=2)
            tk.Frame(card, bg=accent, width=4).pack(side="left", fill="y")
            inner = tk.Frame(card, bg="#f8fafc", padx=10, pady=8)
            inner.pack(side="left", fill="both", expand=True)
            self.m_vars[k] = tk.StringVar(value="—")
            tk.Label(inner, text=t, bg="#f8fafc", fg=MUTED, font=(UI_FONT, 8, "bold")).pack(anchor="w")
            tk.Label(inner, textvariable=self.m_vars[k], bg="#f8fafc", fg=TEXT,
                     font=(MONO_FONT, 14, "bold")).pack(anchor="w", pady=(2, 0))
        mbox.columnconfigure(0, weight=1, minsize=130)
        mbox.columnconfigure(1, weight=1, minsize=130)

        self.sim_guide_var = tk.StringVar()
        self._make_guide_banner(tab, "How Calculations Work", "", text_var=self.sim_guide_var)
        self._toggle_quantum()

    def _toggle_quantum(self) -> None:
        algo = self.algo_var.get()
        self.q_spin.configure(state="normal" if algo == "Round Robin" else "disabled")
        if hasattr(self, "sim_guide_var"):
            rule = ALGO_GUIDE.get(algo, "")
            formulas = (
                "Formulas:  TAT = Completion − Arrival   |   WT = TAT − Burst   |   RT = First CPU Start − Arrival\n"
                "CPU % = (Busy Time / Total Time) × 100   |   Throughput = N / Total Time   |   Ctx Switches = Process→Process (excl. IDLE)"
            )
            self.sim_guide_var.set(f"{rule}\n{formulas}")

    # =========================================================== compare tab
    def _build_compare_tab(self) -> None:
        tab = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="  Compare  ")
        ctl = ttk.Frame(tab)
        ctl.pack(fill="x")
        ttk.Label(ctl, text="Round Robin quantum:").pack(side="left")
        ttk.Spinbox(ctl, from_=1, to=1000, textvariable=self.quantum_var, width=5).pack(
            side="left", padx=6)
        ttk.Button(ctl, text="Compare all algorithms", style="Accent.TButton",
                   command=self.run_compare).pack(side="left", padx=8)
        self.best_lbl = ttk.Label(ctl, text="", foreground="#15803d",
                                  font=(UI_FONT, 10, "bold"))
        self.best_lbl.pack(side="left", padx=12)

        top = ttk.Frame(tab)
        top.pack(fill="x", pady=(10, 0))
        cols = ("alg", "wt", "tat", "rt", "util", "thr", "cs", "fin")
        heads = ("Algorithm", "Avg WT", "Avg TAT", "Avg RT", "CPU %", "Throughput",
                 "Ctx switches", "Total time")
        self.c_tree = self._make_tree(top, cols, heads, (220, 90, 90, 90, 90, 100, 100, 90),
                                      height=6)
        self.c_tree.column("alg", anchor="w")

        cbox = self._make_card(tab, "Average Times Comparison (lower is better)",
                               fill="both", expand=True, pady=(10, 0))
        self.c_canvas = tk.Canvas(cbox, bg=CARD, highlightthickness=0)
        self.c_canvas.pack(fill="both", expand=True)
        self.c_canvas.bind("<Configure>", lambda e: self.draw_chart())
        self._make_guide_banner(
            tab,
            "How Comparison Works",
            "• Runs all 6 algorithms on the current scenario in one shell engine call (Round Robin uses the Quantum above).\n"
            "• Best algorithm (highlighted in green ★) = lowest Avg Waiting Time (tie-break: lowest Avg Turnaround Time).\n"
            "• Lower Avg WT, Avg TAT & Avg RT are better; higher CPU % & Throughput are better.",
        )

    # =========================================================== history tab
    def _build_history_tab(self) -> None:
        tab = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="  History  ")
        ctl = ttk.Frame(tab)
        ctl.pack(fill="x", pady=(0, 8))
        ttk.Label(ctl, text="Every single-algorithm run is stored in the database.").pack(side="left")
        ttk.Button(ctl, text="Clear history", style="Danger.TButton",
                   command=self.clear_history).pack(side="right")
        ttk.Button(ctl, text="Refresh", command=self.refresh_history).pack(side="right", padx=6)
        cols = ("time", "scn", "alg", "n", "wt", "tat", "rt", "util", "cs")
        heads = ("Date / time", "Scenario", "Algorithm", "Processes", "Avg WT", "Avg TAT",
                 "Avg RT", "CPU %", "Ctx sw")
        self.h_tree = self._make_tree(tab, cols, heads, (150, 130, 200, 80, 80, 80, 80, 80, 70))
        self.h_tree.column("alg", anchor="w")
        self.refresh_history()
        self._make_guide_banner(
            tab,
            "How History Storage Works",
            "• Every single-algorithm run from Simulation is saved to SQLite (scheduler.db → runs table) with averages & timestamp.\n"
            "• Compare runs are excluded to keep individual simulation logs clean.",
        )

    # ============================================================= scenarios
    def refresh_scenarios(self, select: str | None = None) -> None:
        names = [r["name"] for r in self.db.list_scenarios()]
        if not names:
            self.db.create_scenario("Untitled")
            names = ["Untitled"]
        self.scn_combo["values"] = names
        target = select if select in names else (
            self.scenario_name if self.scenario_name in names else names[0])
        self.load_scenario(target)

    def load_scenario(self, name: str) -> None:
        self.anim_pause()
        self.scenario_name = name
        self.scn_var.set(name)
        self.scenario_id = self.db.scenario_id(name)
        self.processes = self.db.get_processes(self.scenario_id)
        self.result = None
        self.anim_t = None
        self.refresh_process_tree()
        self.clear_form()
        self.show_result()
        self.status(f"Loaded scenario '{name}' ({len(self.processes)} processes)")

    def new_scenario(self) -> None:
        name = simpledialog.askstring("New scenario", "Scenario name:", parent=self)
        if not name:
            return
        try:
            self.db.create_scenario(name)
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=self)
            return
        self.refresh_scenarios(select=name.strip())

    def rename_scenario(self) -> None:
        name = simpledialog.askstring("Rename scenario", "New name:",
                                      initialvalue=self.scenario_name, parent=self)
        if not name or name.strip() == self.scenario_name:
            return
        try:
            self.db.rename_scenario(self.scenario_id, name)
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=self)
            return
        self.refresh_scenarios(select=name.strip())

    def delete_scenario(self) -> None:
        if not messagebox.askyesno("Delete scenario",
                                   f"Delete scenario '{self.scenario_name}' and its processes?",
                                   parent=self):
            return
        self.db.delete_scenario(self.scenario_id)
        self.scenario_name = ""
        self.refresh_scenarios()

    def import_txt(self) -> None:
        path = filedialog.askopenfilename(title="Import scenario",
                                          filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            ps = sch.parse_scenario_text(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError) as e:
            messagebox.showerror("Import failed", str(e), parent=self)
            return
        base = name = Path(path).stem
        n = 2
        while self.db.scenario_id(name) is not None:
            name = f"{base} ({n})"
            n += 1
        sid = self.db.create_scenario(name)
        self.db.replace_processes(sid, ps)
        self.refresh_scenarios(select=name)

    def export_txt(self) -> None:
        path = filedialog.asksaveasfilename(title="Export scenario", defaultextension=".txt",
                                            initialfile=f"{self.scenario_name}.txt",
                                            filetypes=[("Text files", "*.txt")])
        if path:
            Path(path).write_text(sch.scenario_to_text(self.processes), encoding="utf-8")
            self.status(f"Exported to {path}")

    # ============================================================= processes
    def refresh_process_tree(self) -> None:
        self.p_tree.delete(*self.p_tree.get_children())
        for i, p in enumerate(self.processes):
            self.p_tree.insert("", "end", iid=p.pid, values=(p.pid, p.arrival, p.burst, p.priority),
                               tags=("odd",) if i % 2 else ())
        total = sum(p.burst for p in self.processes)
        self.p_count.configure(text=f"{len(self.processes)} process(es) · total burst = {total}")

    def _next_pid(self) -> str:
        used = {p.pid for p in self.processes}
        i = len(self.processes) + 1
        while f"P{i}" in used:
            i += 1
        return f"P{i}"

    def clear_form(self) -> None:
        self.editing_pid = None
        self.p_tree.selection_remove(*self.p_tree.selection())
        self.f_vars["pid"].set(self._next_pid())
        self.f_vars["arrival"].set("0")
        self.f_vars["burst"].set("")
        self.f_vars["priority"].set("1")
        self.save_btn.configure(text="Add process")
        self.f_entries["burst"].focus_set()

    def on_process_select(self, _event=None) -> None:
        sel = self.p_tree.selection()
        if len(sel) != 1:
            return
        p = next(x for x in self.processes if x.pid == sel[0])
        self.editing_pid = p.pid
        for k in self.f_vars:
            self.f_vars[k].set(str(getattr(p, k)))
        self.save_btn.configure(text=f"Update {p.pid}")

    def _read_form(self) -> sch.Process | None:
        try:
            p = sch.Process(self.f_vars["pid"].get().strip(),
                            int(self.f_vars["arrival"].get()),
                            int(self.f_vars["burst"].get()),
                            int(self.f_vars["priority"].get()))
        except ValueError:
            messagebox.showerror("Invalid input",
                                 "Arrival, burst and priority must be whole numbers.", parent=self)
            return None
        err = sch.validate_process(p, self.processes, ignore_pid=self.editing_pid)
        if err:
            messagebox.showerror("Invalid input", err, parent=self)
            return None
        return p

    def save_process(self) -> None:
        p = self._read_form()
        if not p:
            return
        if self.editing_pid:
            self.db.update_process(self.scenario_id, self.editing_pid, p)
            idx = next(i for i, x in enumerate(self.processes) if x.pid == self.editing_pid)
            self.processes[idx] = p
            self.status(f"Updated {p.pid}")
        else:
            self.db.add_process(self.scenario_id, p)
            self.processes.append(p)
            self.status(f"Added {p.pid}")
        self._data_changed()

    def delete_selected(self) -> None:
        sel = list(self.p_tree.selection())
        if not sel:
            return
        if not messagebox.askyesno("Delete", f"Delete {len(sel)} process(es)?", parent=self):
            return
        self.db.delete_processes(self.scenario_id, sel)
        self.processes = [p for p in self.processes if p.pid not in sel]
        self.status(f"Deleted {len(sel)} process(es)")
        self._data_changed()

    def clear_all(self) -> None:
        if self.processes and messagebox.askyesno(
                "Remove all", "Remove all processes from this scenario?", parent=self):
            self.db.replace_processes(self.scenario_id, [])
            self.processes = []
            self._data_changed()

    def add_random(self) -> None:
        try:
            n = max(1, min(500, int(self.rand_count.get())))
        except ValueError:
            n = 5
        for _ in range(n):
            self.processes.append(sch.Process(self._next_pid(), random.randint(0, 10),
                                              random.randint(1, 10), random.randint(1, 5)))
        self.db.replace_processes(self.scenario_id, self.processes)
        self.status(f"Added {n} random process(es)")
        self._data_changed()

    def _data_changed(self) -> None:
        self.data_version += 1
        self.anim_pause()
        self.result = None
        self.anim_t = None
        self.refresh_process_tree()
        self.clear_form()
        self.show_result()

    # ============================================================ simulation
    def _quantum(self) -> int | None:
        try:
            q = int(self.quantum_var.get())
            if q <= 0:
                raise ValueError
            return q
        except ValueError:
            messagebox.showerror("Invalid quantum", "Time quantum must be a whole number > 0.",
                                 parent=self)
            return None

    def _background(self, label: str, work, done) -> None:
        """Run `work()` (a shell-engine call) in a thread, then `done(value, secs)` in the UI."""
        if self.busy:
            return
        self.busy = True
        version = self.data_version
        self.configure(cursor="watch")
        self.status(f"{label}: running {engine.describe()}...")
        box: dict = {}

        def worker() -> None:
            try:
                box["value"] = work()
            except Exception as e:          # reported in the UI thread
                box["error"] = e

        th = threading.Thread(target=worker, daemon=True)
        t0 = time.perf_counter()
        th.start()

        def poll() -> None:
            if th.is_alive():
                self.after(25, poll)
                return
            self.busy = False
            self.configure(cursor="")
            if "error" in box:
                self.status("Engine error")
                messagebox.showerror("Shell engine error", str(box["error"]), parent=self)
            elif version != self.data_version:
                self.status("Processes changed while running - result discarded, run again.")
            else:
                done(box["value"], time.perf_counter() - t0)
        poll()

    def run_algorithm(self, animate: bool = False, then=None) -> None:
        self.anim_pause()
        if not self.processes:
            messagebox.showinfo("No processes", "Add or load processes first.", parent=self)
            return
        q = self._quantum()
        if q is None:
            return
        name, ps = self.algo_var.get(), list(self.processes)

        def done(result: sch.Result, secs: float) -> None:
            self.result = result
            self.db.save_run(self.scenario_name, result)
            self.refresh_history()
            self.anim_t = 0 if animate else None
            self.show_result()
            self.status(f"{result.algorithm}: avg WT {result.avg_wt:.2f}, avg TAT "
                        f"{result.avg_tat:.2f}   (shell engine {secs * 1000:.0f} ms)")
            if then:
                then()
        self._background(name, lambda: engine.run(name, ps, q), done)

    def show_result(self) -> None:
        self.r_tree.delete(*self.r_tree.get_children())
        r = self.result
        if not r:
            for v in self.m_vars.values():
                v.set("—")
            self.draw_gantt()
            return
        for i, x in enumerate(r.rows):
            self.r_tree.insert("", "end", values=(x.pid, x.arrival, x.burst, x.priority,
                                                  x.completion, x.turnaround, x.waiting,
                                                  x.response), tags=("odd",) if i % 2 else ())
        self.m_vars["avg_wt"].set(f"{r.avg_wt:.2f}")
        self.m_vars["avg_tat"].set(f"{r.avg_tat:.2f}")
        self.m_vars["avg_rt"].set(f"{r.avg_rt:.2f}")
        self.m_vars["util"].set(f"{r.utilization:.2f} %")
        self.m_vars["thr"].set(f"{r.throughput:.3f}")
        self.m_vars["cs"].set(str(r.context_switches))
        self.m_vars["fin"].set(str(r.finish_time))
        self.draw_gantt(self.anim_t)

    def _color(self, pid: str) -> str:
        if pid == sch.IDLE:
            return IDLE_COLOR
        for i, p in enumerate(self.processes):
            if p.pid == pid:
                return PALETTE[i % len(PALETTE)]
        return PALETTE[0]

    def draw_gantt(self, upto: int | None = None) -> None:
        c = self.g_canvas
        c.delete("all")
        r = self.result
        if not r or not r.gantt:
            c.create_text(max(c.winfo_width(), 400) // 2, 65, fill=MUTED, font=(UI_FONT, 11),
                          text="Choose an algorithm and press ▶ Run to see the Gantt chart")
            c.configure(scrollregion=(0, 0, c.winfo_width(), 130))
            return
        total = r.finish_time
        left, top, h = 24, 24, 52
        avail = max(c.winfo_width() - 2 * left, 300)
        unit = max(3.0, min(70.0, avail / total))
        c.configure(scrollregion=(0, 0, 2 * left + total * unit, 130))
        last_label = -1e9

        def tick(t: int, x: float) -> None:
            nonlocal last_label
            if x - last_label >= 24:
                c.create_line(x, top + h, x, top + h + 6, fill=MUTED)
                c.create_text(x, top + h + 16, text=str(t), fill=TEXT, font=(MONO_FONT, 9, "bold"))
                last_label = x

        for s in r.gantt:
            if upto is not None and s.start >= upto:
                break
            end = s.end if upto is None else min(s.end, upto)
            x0, x1 = left + s.start * unit, left + end * unit
            idle = s.pid == sch.IDLE
            rect = c.create_rectangle(x0, top, x1, top + h, fill=self._color(s.pid),
                                      outline=CARD, width=2, stipple="gray50" if idle else "")
            if x1 - x0 >= 9 * len(s.pid) + 6:
                c.create_text((x0 + x1) / 2, top + h / 2, text=s.pid,
                              fill=TEXT if idle else "white", font=(UI_FONT, 10, "bold"))
            msg = f"{s.pid}: runs from {s.start} to {s.end} ({s.end - s.start} units)"
            c.tag_bind(rect, "<Enter>", lambda e, m=msg: self.status(m))
            tick(s.start, x0)
        shown_end = total if upto is None else min(upto, total)
        tick(shown_end, left + shown_end * unit)
        if upto is not None and upto < total:
            x = left + upto * unit
            c.create_line(x, top - 8, x, top + h + 4, fill="#e11d48", width=2)
            running = next((s.pid for s in r.gantt if s.start <= upto < s.end), "")
            c.create_text(x + 6, top - 12, anchor="w", fill="#e11d48",
                          font=(UI_FONT, 9, "bold"), text=f"t = {upto}  ▶ {running}")

    # ------------------------------------------------------------- animation
    def anim_play(self) -> None:
        if self.anim_job:
            return
        if self.anim_t is None or self.result is None:
            self.run_algorithm(animate=True, then=self._anim_tick)
            return
        self._anim_tick()

    def _anim_tick(self) -> None:
        r = self.result
        if r is None or self.anim_t is None:
            return
        self.anim_t += max(1, r.finish_time // 300)
        if self.anim_t >= r.finish_time:
            self.anim_t = None
            self.anim_job = None
            self.draw_gantt()
            self.status("Animation finished")
            return
        self.draw_gantt(self.anim_t)
        delay = int(1100 / self.speed.get() ** 1.5)
        self.anim_job = self.after(max(15, delay), self._anim_tick)

    def anim_pause(self) -> None:
        if self.anim_job:
            self.after_cancel(self.anim_job)
            self.anim_job = None

    def anim_step(self) -> None:
        self.anim_pause()
        if self.anim_t is None or self.result is None:
            self.run_algorithm(animate=True, then=self._step_once)
            return
        self._step_once()

    def _step_once(self) -> None:
        if self.result is None or self.anim_t is None:
            return
        self.anim_t += 1
        if self.anim_t >= self.result.finish_time:
            self.anim_t = None
        self.draw_gantt(self.anim_t)

    def export_csv(self) -> None:
        r = self.result
        if not r:
            messagebox.showinfo("Nothing to export", "Run an algorithm first.", parent=self)
            return
        path = filedialog.asksaveasfilename(title="Export results", defaultextension=".csv",
                                            filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Algorithm", r.algorithm])
            w.writerow([])
            w.writerow(["Process", "Arrival", "Burst", "Priority", "Completion", "Turnaround",
                        "Waiting", "Response"])
            for x in r.rows:
                w.writerow([x.pid, x.arrival, x.burst, x.priority, x.completion, x.turnaround,
                            x.waiting, x.response])
            w.writerow([])
            w.writerow(["Gantt", *[f"{s.pid}({s.start}-{s.end})" for s in r.gantt]])
            for k, v in (("Avg WT", f"{r.avg_wt:.2f}"), ("Avg TAT", f"{r.avg_tat:.2f}"),
                         ("Avg RT", f"{r.avg_rt:.2f}"), ("CPU %", f"{r.utilization:.2f}"),
                         ("Throughput", f"{r.throughput:.4f}"),
                         ("Context switches", r.context_switches)):
                w.writerow([k, v])
        self.status(f"Results exported to {path}")

    # ============================================================== compare
    def run_compare(self) -> None:
        if not self.processes:
            messagebox.showinfo("No processes", "Add or load processes first.", parent=self)
            return
        q = self._quantum()
        if q is None:
            return
        ps = list(self.processes)
        self._background("Compare", lambda: engine.compare_all(ps, q), self._show_compare)

    def _show_compare(self, results: list[sch.Result], secs: float) -> None:
        self.compare_results = results
        self.status(f"Compared {len(results)} algorithms (shell engine {secs * 1000:.0f} ms)")
        best = min(self.compare_results, key=lambda r: (r.avg_wt, r.avg_tat))
        self.c_tree.delete(*self.c_tree.get_children())
        for r in self.compare_results:
            self.c_tree.insert("", "end", values=(
                r.algorithm, f"{r.avg_wt:.2f}", f"{r.avg_tat:.2f}", f"{r.avg_rt:.2f}",
                f"{r.utilization:.2f}", f"{r.throughput:.3f}", r.context_switches,
                r.finish_time), tags=("best",) if r is best else ())
        self.best_lbl.configure(text=f"★ Lowest avg waiting time: {best.algorithm} "
                                     f"({best.avg_wt:.2f})")
        self.draw_chart()

    def draw_chart(self) -> None:
        c = self.c_canvas
        c.delete("all")
        W, H = c.winfo_width(), c.winfo_height()
        res = self.compare_results
        if not res:
            c.create_text(W // 2, H // 2, fill=MUTED, font=(UI_FONT, 11),
                          text="Press 'Compare all algorithms' to see the chart")
            return
        metrics = (("Avg WT", "avg_wt", "#2563eb"), ("Avg TAT", "avg_tat", "#0d9488"),
                   ("Avg RT", "avg_rt", "#d97706"))
        vmax = max(getattr(r, m) for r in res for _, m, _ in metrics) or 1
        left, right, top, bottom = 50, W - 20, 34, H - 34
        ph = max(bottom - top, 10)
        for i in range(6):
            y = bottom - ph * i / 5
            c.create_line(left, y, right, y, fill=BORDER, dash=(3, 3))
            c.create_text(left - 6, y, anchor="e", fill=MUTED, font=(UI_FONT, 8),
                          text=f"{vmax * i / 5:.1f}")
        c.create_line(left, bottom, right, bottom, fill=MUTED)
        gw = (right - left) / len(res)
        bw = gw * 0.75 / len(metrics)
        for gi, r in enumerate(res):
            gx = left + gi * gw + gw * 0.125
            for mi, (_, attr, color) in enumerate(metrics):
                v = getattr(r, attr)
                x0 = gx + mi * bw
                y = bottom - v / vmax * ph
                c.create_rectangle(x0, y, x0 + bw - 3, bottom, fill=color, outline="")
                if bw >= 26:
                    c.create_text(x0 + bw / 2, y - 8, text=f"{v:.1f}", fill=TEXT,
                                  font=(UI_FONT, 8, "bold"))
            label = SHORT.get(r.algorithm, f"RR q={r.quantum}")
            c.create_text(left + gi * gw + gw / 2, bottom + 14, text=label, fill=TEXT,
                          font=(UI_FONT, 9, "bold"))
        x = right
        for name, _, color in reversed(metrics):
            tid = c.create_text(x, 14, anchor="e", text=name, fill=TEXT, font=(UI_FONT, 9, "bold"))
            x0 = c.bbox(tid)[0]
            c.create_rectangle(x0 - 16, 8, x0 - 4, 20, fill=color, outline="")
            x = x0 - 26

    # ============================================================== history
    def refresh_history(self) -> None:
        self.h_tree.delete(*self.h_tree.get_children())
        for i, r in enumerate(self.db.list_runs()):
            self.h_tree.insert("", "end", values=(
                r["created_at"], r["scenario_name"], r["algorithm"], r["process_count"],
                f"{r['avg_wt']:.2f}", f"{r['avg_tat']:.2f}", f"{r['avg_rt']:.2f}",
                f"{r['utilization']:.1f}", r["context_switches"]),
                tags=("odd",) if i % 2 else ())

    def clear_history(self) -> None:
        if messagebox.askyesno("Clear history", "Delete all saved runs?", parent=self):
            self.db.clear_runs()
            self.refresh_history()

    def on_close(self) -> None:
        self.anim_pause()
        self.db.close()
        self.destroy()
