#!/usr/bin/env bash
# CPU scheduling engine written in Bash + POSIX AWK (works on macOS and Linux).
# Matches desktop_app/engine/scheduler.ps1 and desktop_app/scheduler.py.

set -u

ALGORITHM="FCFS"
QUANTUM="2"
INPUT_FILE=""

while [ "$#" -gt 0 ]; do
    case "$1" in
        -Algorithm|--algorithm)
            ALGORITHM="${2:-}"
            shift 2
            ;;
        -Quantum|--quantum)
            QUANTUM="${2:-}"
            shift 2
            ;;
        -InputFile|--input-file)
            INPUT_FILE="${2:-}"
            shift 2
            ;;
        -Pretty|--pretty)
            shift 1
            ;;
        *)
            printf '{"error":"Unknown argument: %s"}\n' "$1"
            exit 2
            ;;
    esac
done

case "$ALGORITHM" in
    FCFS|SJF|SRTF|PNP|PP|RR|ALL) ;;
    *)
        printf '{"error":"Invalid algorithm: %s"}\n' "$ALGORITHM"
        exit 2
        ;;
esac

if [ -n "$INPUT_FILE" ] && [ ! -f "$INPUT_FILE" ]; then
    printf '{"error":"Input file not found: %s"}\n' "$INPUT_FILE"
    exit 2
fi

run_awk() {
    LC_ALL=C awk -v algo="$ALGORITHM" -v q_str="$QUANTUM" '
    function json_str(s,    out, i, c) {
        gsub(/\\/, "\\\\", s)
        gsub(/"/, "\\\"", s)
        return "\"" s "\""
    }
    function fail(msg) {
        printf "{\"error\":%s}\n", json_str(msg)
        failed = 1
        exit 2
    }
    function is_int(s) {
        return (s ~ /^-?[0-9]+$/)
    }
    function min2(a, b) {
        return (a < b ? a : b)
    }
    function max2(a, b) {
        return (a > b ? a : b)
    }

    # Sort order[0..n-1] by (arrival, id) using insertion sort (clean & POSIX-safe)
    function sort_order(    i, j, key, a1, a2, swap) {
        for (i = 0; i < n; i++) order[i] = i
        for (i = 1; i < n; i++) {
            key = order[i]
            j = i - 1
            while (j >= 0) {
                a1 = order[j]
                if (in_arr[a1] > in_arr[key] || (in_arr[a1] == in_arr[key] && in_id[a1] > in_id[key])) {
                    order[j + 1] = a1
                    j--
                } else {
                    break
                }
            }
            order[j + 1] = key
        }
        for (i = 0; i < n; i++) {
            o = order[i]
            p_id[i]  = in_id[o]
            p_arr[i] = in_arr[o]
            p_bur[i] = in_bur[o]
            p_pri[i] = in_pri[o]
            p_idx[i] = o
        }
    }

    function reset_gantt() {
        g_cnt = 0
    }
    function add_seg(pid, st, en) {
        if (en <= st) return
        if (g_cnt > 0 && g_pid[g_cnt - 1] == pid && g_end[g_cnt - 1] == st) {
            g_end[g_cnt - 1] = en
        } else {
            g_pid[g_cnt] = pid
            g_start[g_cnt] = st
            g_end[g_cnt] = en
            g_cnt++
        }
    }

    function run_non_preemptive(mode,    i, k, t, done_cnt, best, best_key, cand_key, nxt) {
        reset_gantt()
        for (i = 0; i < n; i++) { used[i] = 0; first[i] = -1 }
        t = 0
        done_cnt = 0
        while (done_cnt < n) {
            best = -1
            for (i = 0; i < n; i++) {
                if (!used[i] && p_arr[i] <= t) {
                    if (mode == "FCFS") cand_key = p_arr[i]
                    else if (mode == "SJF") cand_key = p_bur[i]
                    else cand_key = p_pri[i]
                    if (best == -1 || cand_key < best_key) {
                        best = i
                        best_key = cand_key
                    }
                }
            }
            if (best == -1) {
                nxt = -1
                for (i = 0; i < n; i++) {
                    if (!used[i] && (nxt == -1 || p_arr[i] < nxt)) nxt = p_arr[i]
                }
                add_seg("IDLE", t, nxt)
                t = nxt
                continue
            }
            used[best] = 1
            first[best] = t
            add_seg(p_id[best], t, t + p_bur[best])
            t += p_bur[best]
            done_cnt++
        }
    }

    function run_preemptive(use_prio,    i, k, t, done_cnt, best, best_key, cand_key, nxt, next_arr, run_len) {
        reset_gantt()
        for (i = 0; i < n; i++) { rem[i] = p_bur[i]; first[i] = -1 }
        t = 0
        done_cnt = 0
        while (done_cnt < n) {
            best = -1
            for (i = 0; i < n; i++) {
                if (rem[i] > 0 && p_arr[i] <= t) {
                    cand_key = (use_prio ? p_pri[i] : rem[i])
                    if (best == -1 || cand_key < best_key) {
                        best = i
                        best_key = cand_key
                    }
                }
            }
            if (best == -1) {
                nxt = -1
                for (i = 0; i < n; i++) {
                    if (rem[i] > 0 && (nxt == -1 || p_arr[i] < nxt)) nxt = p_arr[i]
                }
                add_seg("IDLE", t, nxt)
                t = nxt
                continue
            }
            if (first[best] < 0) first[best] = t
            next_arr = -1
            for (i = 0; i < n; i++) {
                if (p_arr[i] > t && (next_arr == -1 || p_arr[i] < next_arr)) next_arr = p_arr[i]
            }
            run_len = rem[best]
            if (next_arr != -1 && (next_arr - t) < run_len) run_len = next_arr - t
            add_seg(p_id[best], t, t + run_len)
            t += run_len
            rem[best] -= run_len
            if (rem[best] == 0) done_cnt++
        }
    }

    function run_rr(q,    i, k, t, done_cnt, head, tail, x, run_len, nxt) {
        reset_gantt()
        for (i = 0; i < n; i++) { rem[i] = p_bur[i]; first[i] = -1 }
        k = 0; t = 0; done_cnt = 0
        head = 0; tail = 0
        while (done_cnt < n) {
            while (k < n && p_arr[k] <= t) { rq[tail++] = k; k++ }
            if (head == tail) {
                nxt = p_arr[k]
                add_seg("IDLE", t, nxt)
                t = nxt
                continue
            }
            x = rq[head++]
            if (first[x] < 0) first[x] = t
            run_len = min2(q, rem[x])
            add_seg(p_id[x], t, t + run_len)
            t += run_len
            rem[x] -= run_len
            while (k < n && p_arr[k] <= t) { rq[tail++] = k; k++ }
            if (rem[x] > 0) rq[tail++] = x
            else done_cnt++
        }
    }

    function emit_result(name, q_val,    i, s, finish_t, busy, ctx, prev, ct, tat, wt, rt, sum_wt, sum_tat, sum_rt, util, tput, orig) {
        finish_t = 0; busy = 0; ctx = 0; prev = ""
        for (i = 0; i < n; i++) comp_by_pid[p_id[i]] = 0
        for (s = 0; s < g_cnt; s++) {
            finish_t = max2(finish_t, g_end[s])
            if (g_pid[s] != "IDLE") {
                busy += (g_end[s] - g_start[s])
                comp_by_pid[g_pid[s]] = g_end[s]
                if (prev != "" && prev != g_pid[s]) ctx++
                prev = g_pid[s]
            } else {
                prev = ""
            }
        }
        for (i = 0; i < n; i++) {
            orig = p_idx[i]
            row_id[orig] = p_id[i]
            row_arr[orig] = p_arr[i]
            row_bur[orig] = p_bur[i]
            row_pri[orig] = p_pri[i]
            row_ct[orig]  = comp_by_pid[p_id[i]]
            row_tat[orig] = row_ct[orig] - p_arr[i]
            row_wt[orig]  = row_tat[orig] - p_bur[i]
            row_rt[orig]  = first[i] - p_arr[i]
        }
        sum_wt = 0; sum_tat = 0; sum_rt = 0
        for (i = 0; i < n; i++) {
            sum_wt += row_wt[i]
            sum_tat += row_tat[i]
            sum_rt += row_rt[i]
        }
        util = (finish_t > 0 ? (100.0 * busy / finish_t) : 0.0)
        tput = (finish_t > 0 ? (n * 1.0 / finish_t) : 0.0)

        printf "{\"algorithm\":%s,\"quantum\":%s,\"gantt\":[", json_str(name), (q_val == "" ? "null" : q_val)
        for (s = 0; s < g_cnt; s++) {
            if (s > 0) printf ","
            printf "{\"pid\":%s,\"start\":%d,\"end\":%d}", json_str(g_pid[s]), g_start[s], g_end[s]
        }
        printf "],\"rows\":["
        for (i = 0; i < n; i++) {
            if (i > 0) printf ","
            printf "{\"pid\":%s,\"arrival\":%d,\"burst\":%d,\"priority\":%d,\"completion\":%d,\"turnaround\":%d,\"waiting\":%d,\"response\":%d}",
                json_str(row_id[i]), row_arr[i], row_bur[i], row_pri[i], row_ct[i], row_tat[i], row_wt[i], row_rt[i]
        }
        printf "],\"avg_wt\":%.15g,\"avg_tat\":%.15g,\"avg_rt\":%.15g,\"utilization\":%.15g,\"throughput\":%.15g,\"context_switches\":%d,\"finish_time\":%d}",
            (n > 0 ? sum_wt / n : 0.0),
            (n > 0 ? sum_tat / n : 0.0),
            (n > 0 ? sum_rt / n : 0.0),
            util, tput, ctx, finish_t
    }

    BEGIN {
        failed = 0
        if (!is_int(q_str) || (q_str + 0) <= 0) fail("Time quantum must be > 0.")
        quantum = q_str + 0
        tok_cnt = 0
    }
    {
        for (i = 1; i <= NF; i++) {
            tok[tok_cnt++] = $i
        }
    }
    END {
        if (failed) exit 2
        if (tok_cnt == 0) fail("Input is empty.")
        if (!is_int(tok[0])) fail("First value must be the process count.")
        n = tok[0] + 0
        if (n < 1 || n > 10000 || tok_cnt < (1 + 4 * n)) {
            fail("Invalid process count or missing data.")
        }
        for (j = 0; j < n; j++) {
            b = 1 + 4 * j
            pid = tok[b]
            a_s = tok[b + 1]; bu_s = tok[b + 2]; pr_s = tok[b + 3]
            if (!is_int(a_s) || !is_int(bu_s) || !is_int(pr_s)) {
                fail("Line " (j + 2) ": arrival, burst and priority must be whole numbers.")
            }
            if (toupper(pid) == "IDLE") {
                fail("\x27IDLE\x27 is reserved and cannot be used as a Process ID.")
            }
            a = a_s + 0; bu = bu_s + 0; pr = pr_s + 0
            if (a < 0) fail("Line " (j + 2) ": arrival time must be >= 0.")
            if (bu <= 0) fail("Line " (j + 2) ": burst time must be > 0.")
            if (pr <= 0) fail("Line " (j + 2) ": priority must be > 0.")
            if (pid in seen) fail("Process ID \x27" pid "\x27 already exists.")
            seen[pid] = 1
            in_id[j] = pid; in_arr[j] = a; in_bur[j] = bu; in_pri[j] = pr
        }
        sort_order()

        if (algo == "ALL") {
            cnt = 6
            codes[0] = "FCFS"; codes[1] = "SJF"; codes[2] = "SRTF"
            codes[3] = "PNP";  codes[4] = "PP";  codes[5] = "RR"
        } else {
            cnt = 1
            codes[0] = algo
        }

        printf "{\"results\":["
        for (c = 0; c < cnt; c++) {
            if (c > 0) printf ","
            code = codes[c]
            if (code == "FCFS") {
                run_non_preemptive("FCFS")
                emit_result("FCFS", "")
            } else if (code == "SJF") {
                run_non_preemptive("SJF")
                emit_result("SJF (Non-preemptive)", "")
            } else if (code == "SRTF") {
                run_preemptive(0)
                emit_result("SRTF (Preemptive SJF)", "")
            } else if (code == "PNP") {
                run_non_preemptive("PNP")
                emit_result("Priority (Non-preemptive)", "")
            } else if (code == "PP") {
                run_preemptive(1)
                emit_result("Priority (Preemptive)", "")
            } else if (code == "RR") {
                run_rr(quantum)
                emit_result("Round Robin (q=" quantum ")", quantum)
            }
        }
        printf "]}\n"
    }' "${INPUT_FILE:-/dev/stdin}"
}

run_awk
