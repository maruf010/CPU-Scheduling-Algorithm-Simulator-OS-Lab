<#
.SYNOPSIS
    CPU scheduling engine written in PowerShell (works on Windows PowerShell 5.1 and PowerShell 7).

.DESCRIPTION
    All scheduling logic of the desktop app lives in this script. The Python UI only
    sends the processes to it and draws the returned JSON.

    Input  : process list in the same text format as the C++ version
                 <count>
                 <id> <arrival> <burst> <priority>
                 ...
             read from -InputFile, or from standard input.
    Output : JSON  { "results": [ { algorithm, quantum, gantt[], rows[], avg_wt, ... } ] }
             or     { "error": "message" }   (exit code 2)

    Rules (same as src/main.cpp):
      * single CPU, no I/O, clock starts at 0, idle gaps are reported as "IDLE"
      * ties -> earlier arrival -> smaller process ID (ordinal string compare)
      * smaller priority number = higher priority

.PARAMETER Algorithm
    FCFS | SJF | SRTF | PNP (priority non-preemptive) | PP (priority preemptive) | RR | ALL

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scheduler.ps1 -Algorithm ALL -InputFile ..\..\sample_data\processes.txt -Pretty

.EXAMPLE
    Get-Content processes.txt | powershell -NoProfile -ExecutionPolicy Bypass -File scheduler.ps1 -Algorithm RR -Quantum 3
#>
param(
    [ValidateSet('FCFS', 'SJF', 'SRTF', 'PNP', 'PP', 'RR', 'ALL')]
    [string]$Algorithm = 'FCFS',
    [int]$Quantum = 2,
    [string]$InputFile = '',
    [switch]$Pretty
)

Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'

# --------------------------------------------------------------------------- I/O
function Write-Out([string]$Text) {
    $enc = New-Object System.Text.UTF8Encoding -ArgumentList $false
    $w = New-Object System.IO.StreamWriter -ArgumentList ([Console]::OpenStandardOutput()), $enc
    $w.Write($Text)
    $w.Flush()
}

function Stop-WithError([string]$Message) {
    Write-Out (ConvertTo-Json -InputObject @{ error = $Message } -Compress)
    exit 2
}

function Read-InputText {
    if ($InputFile) {
        if (-not (Test-Path -LiteralPath $InputFile)) { Stop-WithError "Input file not found: $InputFile" }
        return [System.IO.File]::ReadAllText((Resolve-Path -LiteralPath $InputFile).Path, [System.Text.Encoding]::UTF8)
    }
    $r = New-Object System.IO.StreamReader -ArgumentList ([Console]::OpenStandardInput()), ([System.Text.Encoding]::UTF8)
    return $r.ReadToEnd()
}

# ------------------------------------------------------------------- parsing
# Returns processes sorted by (arrival, id). Each has .Order = position in that
# order, so every tie-break "earlier arrival, then smaller ID" is just "smaller Order".
function Read-Processes([string]$Text) {
    $tok = @($Text.Trim() -split '\s+' | Where-Object { $_ -ne '' })
    if ($tok.Count -eq 0) { Stop-WithError 'Input is empty.' }
    $n = 0
    if (-not [int]::TryParse($tok[0], [ref]$n)) { Stop-WithError 'First value must be the process count.' }
    if ($n -lt 1 -or $n -gt 10000 -or $tok.Count -lt (1 + 4 * $n)) {
        Stop-WithError 'Invalid process count or missing data.'
    }
    $seen = New-Object 'System.Collections.Generic.HashSet[string]' -ArgumentList ([StringComparer]::Ordinal)
    $list = New-Object System.Collections.Generic.List[object]
    for ($j = 0; $j -lt $n; $j++) {
        $b = 1 + 4 * $j
        $id = [string]$tok[$b]
        $a = 0; $bu = 0; $pr = 0
        $ok = [int]::TryParse($tok[$b + 1], [ref]$a) -and [int]::TryParse($tok[$b + 2], [ref]$bu) -and
              [int]::TryParse($tok[$b + 3], [ref]$pr)
        if (-not $ok) { Stop-WithError "Line $($j + 2): arrival, burst and priority must be whole numbers." }
        if ($id -ieq 'IDLE') { Stop-WithError "'IDLE' is reserved and cannot be used as a Process ID." }
        if ($a -lt 0) { Stop-WithError "Line $($j + 2): arrival time must be >= 0." }
        if ($bu -le 0) { Stop-WithError "Line $($j + 2): burst time must be > 0." }
        if ($pr -le 0) { Stop-WithError "Line $($j + 2): priority must be > 0." }
        if (-not $seen.Add($id)) { Stop-WithError "Process ID '$id' already exists." }
        $list.Add([pscustomobject]@{ Id = $id; Arrival = $a; Burst = $bu; Priority = $pr; Index = $j; Order = 0 })
    }
    $cmp = [System.Comparison[object]] {
        param($x, $y)
        if ($x.Arrival -ne $y.Arrival) { return $x.Arrival.CompareTo($y.Arrival) }
        return [string]::CompareOrdinal($x.Id, $y.Id)
    }
    $list.Sort($cmp)
    for ($i = 0; $i -lt $list.Count; $i++) { $list[$i].Order = $i }
    return , $list.ToArray()
}

# ------------------------------------------------------------------- helpers
function Add-Segment($Gantt, [string]$Id, [int]$Order, [int]$Start, [int]$End) {
    if ($End -le $Start) { return }
    if ($Gantt.Count -gt 0) {
        $last = $Gantt[$Gantt.Count - 1]
        if ($last.Order -eq $Order -and $last.End -eq $Start) { $last.End = $End; return }
    }
    $Gantt.Add([pscustomobject]@{ Id = $Id; Order = $Order; Start = $Start; End = $End })
}

function New-Result([string]$Name, $QuantumValue, $P, $Gantt, [int[]]$First) {
    $n = $P.Count
    $completion = New-Object int[] $n
    $busy = 0; $finish = 0; $switches = 0; $prev = -1
    $segments = New-Object System.Collections.Generic.List[object]
    foreach ($s in $Gantt) {
        if ($s.End -gt $finish) { $finish = $s.End }
        if ($s.Order -ge 0) {
            $busy += $s.End - $s.Start
            $completion[$s.Order] = $s.End
            if ($prev -ge 0 -and $prev -ne $s.Order) { $switches++ }
            $prev = $s.Order
        } else {
            $prev = -1
        }
        $segments.Add([ordered]@{ pid = $s.Id; start = $s.Start; end = $s.End })
    }
    $rows = [object[]]::new($n)   # (New-Object would wrap it and break the JSON shape in PS 5.1)
    $sumWT = 0.0; $sumTAT = 0.0; $sumRT = 0.0
    for ($o = 0; $o -lt $n; $o++) {
        $proc = $P[$o]          # NB: PowerShell names are case-insensitive ($p == $P)
        $tat = $completion[$o] - $proc.Arrival
        $wt = $tat - $proc.Burst
        $rt = $First[$o] - $proc.Arrival
        $sumWT += $wt; $sumTAT += $tat; $sumRT += $rt
        $rows[$proc.Index] = [ordered]@{
            pid = $proc.Id; arrival = $proc.Arrival; burst = $proc.Burst; priority = $proc.Priority
            completion = $completion[$o]; turnaround = $tat; waiting = $wt; response = $rt
        }
    }
    $util = 0.0; $thr = 0.0
    if ($finish -gt 0) { $util = 100.0 * $busy / $finish; $thr = [double]$n / $finish }
    return [ordered]@{
        algorithm        = $Name
        quantum          = $QuantumValue
        gantt            = $segments.ToArray()
        rows             = $rows
        avg_wt           = $sumWT / $n
        avg_tat          = $sumTAT / $n
        avg_rt           = $sumRT / $n
        utilization      = $util
        throughput       = $thr
        context_switches = $switches
        finish_time      = $finish
    }
}

# ---------------------------------------------------------------- algorithms
# Event-driven: time jumps straight to the next arrival / completion, so even
# huge burst times are processed instantly.

function Invoke-NonPreemptive($P, [string]$Name, [int[]]$Key) {
    $n = $P.Count
    $gantt = New-Object System.Collections.Generic.List[object]
    $first = New-Object int[] $n
    $ready = New-Object System.Collections.Generic.List[int]
    $k = 0; $t = 0; $finished = 0
    while ($finished -lt $n) {
        while ($k -lt $n -and $P[$k].Arrival -le $t) { $ready.Add($k); $k++ }
        if ($ready.Count -eq 0) {
            $next = $P[$k].Arrival
            Add-Segment $gantt 'IDLE' -1 $t $next
            $t = $next
            continue
        }
        $bi = 0; $best = $ready[0]
        for ($r = 1; $r -lt $ready.Count; $r++) {
            $o = $ready[$r]
            if ($Key[$o] -lt $Key[$best] -or ($Key[$o] -eq $Key[$best] -and $o -lt $best)) { $best = $o; $bi = $r }
        }
        $ready.RemoveAt($bi)
        $first[$best] = $t
        Add-Segment $gantt $P[$best].Id $best $t ($t + $P[$best].Burst)
        $t += $P[$best].Burst
        $finished++
    }
    return New-Result $Name $null $P $gantt $first
}

function Invoke-Preemptive($P, [string]$Name, [bool]$UsePriority) {
    $n = $P.Count
    $gantt = New-Object System.Collections.Generic.List[object]
    $first = New-Object int[] $n
    $rem = New-Object int[] $n
    $prio = New-Object int[] $n
    for ($o = 0; $o -lt $n; $o++) { $first[$o] = -1; $rem[$o] = $P[$o].Burst; $prio[$o] = $P[$o].Priority }
    $key = $rem
    if ($UsePriority) { $key = $prio }
    $ready = New-Object System.Collections.Generic.List[int]
    $k = 0; $t = 0; $finished = 0
    while ($finished -lt $n) {
        while ($k -lt $n -and $P[$k].Arrival -le $t) { $ready.Add($k); $k++ }
        if ($ready.Count -eq 0) {
            $next = $P[$k].Arrival
            Add-Segment $gantt 'IDLE' -1 $t $next
            $t = $next
            continue
        }
        $bi = 0; $best = $ready[0]
        for ($r = 1; $r -lt $ready.Count; $r++) {
            $o = $ready[$r]
            if ($key[$o] -lt $key[$best] -or ($key[$o] -eq $key[$best] -and $o -lt $best)) { $best = $o; $bi = $r }
        }
        if ($first[$best] -lt 0) { $first[$best] = $t }
        # run until it finishes or the next process arrives (only then can a preemption happen)
        $run = $rem[$best]
        if ($k -lt $n -and ($P[$k].Arrival - $t) -lt $run) { $run = $P[$k].Arrival - $t }
        Add-Segment $gantt $P[$best].Id $best $t ($t + $run)
        $t += $run
        $rem[$best] -= $run
        if ($rem[$best] -eq 0) { $ready.RemoveAt($bi); $finished++ }
    }
    return New-Result $Name $null $P $gantt $first
}

function Invoke-RoundRobin($P, [int]$Q) {
    $n = $P.Count
    $gantt = New-Object System.Collections.Generic.List[object]
    $first = New-Object int[] $n
    $rem = New-Object int[] $n
    for ($o = 0; $o -lt $n; $o++) { $first[$o] = -1; $rem[$o] = $P[$o].Burst }
    $queue = New-Object System.Collections.Generic.Queue[int]
    $k = 0; $t = 0; $finished = 0
    while ($finished -lt $n) {
        while ($k -lt $n -and $P[$k].Arrival -le $t) { $queue.Enqueue($k); $k++ }
        if ($queue.Count -eq 0) {
            $next = $P[$k].Arrival
            Add-Segment $gantt 'IDLE' -1 $t $next
            $t = $next
            continue
        }
        $x = $queue.Dequeue()
        if ($first[$x] -lt 0) { $first[$x] = $t }
        $run = [Math]::Min($Q, $rem[$x])
        Add-Segment $gantt $P[$x].Id $x $t ($t + $run)
        $t += $run
        $rem[$x] -= $run
        # processes that arrived during this slice join the queue before the preempted one
        while ($k -lt $n -and $P[$k].Arrival -le $t) { $queue.Enqueue($k); $k++ }
        if ($rem[$x] -gt 0) { $queue.Enqueue($x) } else { $finished++ }
    }
    return New-Result "Round Robin (q=$Q)" $Q $P $gantt $first
}

function Invoke-Algorithm([string]$Code, $P) {
    $n = $P.Count
    $arr = New-Object int[] $n; $bur = New-Object int[] $n; $pri = New-Object int[] $n
    for ($o = 0; $o -lt $n; $o++) { $arr[$o] = $P[$o].Arrival; $bur[$o] = $P[$o].Burst; $pri[$o] = $P[$o].Priority }
    switch ($Code) {
        'FCFS' { return Invoke-NonPreemptive $P 'FCFS' $arr }
        'SJF'  { return Invoke-NonPreemptive $P 'SJF (Non-preemptive)' $bur }
        'SRTF' { return Invoke-Preemptive $P 'SRTF (Preemptive SJF)' $false }
        'PNP'  { return Invoke-NonPreemptive $P 'Priority (Non-preemptive)' $pri }
        'PP'   { return Invoke-Preemptive $P 'Priority (Preemptive)' $true }
        'RR'   { return Invoke-RoundRobin $P $Quantum }
    }
}

# ---------------------------------------------------------------------- main
try {
    if ($Quantum -le 0) { Stop-WithError 'Time quantum must be > 0.' }
    $procs = Read-Processes (Read-InputText)
    $codes = @($Algorithm)
    if ($Algorithm -eq 'ALL') { $codes = @('FCFS', 'SJF', 'SRTF', 'PNP', 'PP', 'RR') }
    $results = New-Object System.Collections.Generic.List[object]
    foreach ($c in $codes) { $results.Add((Invoke-Algorithm $c $procs)) }
    $payload = @{ results = $results.ToArray() }
    if ($Pretty) { Write-Out (ConvertTo-Json -InputObject $payload -Depth 6) }
    else { Write-Out (ConvertTo-Json -InputObject $payload -Depth 6 -Compress) }
    exit 0
} catch {
    Stop-WithError ("Engine error: " + $_.Exception.Message + " @ " + $_.InvocationInfo.ScriptLineNumber + ": " + $_.InvocationInfo.Line.Trim())
}

