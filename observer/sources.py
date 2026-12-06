"""The sources, all read-only (observer-r1 section 3.2).

Pure readers: each takes paths or text and returns dicts, and none decides a
verdict. Every child goes through `guard.run`, every transcript read through
`guard.read_tail` or, for the newest wake call, `guard.read_back`;
nothing here writes. `gather` joins the readers into one dict
per session, the input `verdict.decide` reads.

Times are epoch floats. A file that is absent reads None; a file that is present
but unreadable or misshapen reads None and adds `{path, what}` to the session's
`errors`, which the verdict and the record name.
"""
import datetime
import glob
import json
import math
import os
import re

from observer import guard

ZONES = ("clear", "notice", "wind-down", "reserve", "exhausted")
STAMPS = ("activity.json", "helper-activity.json", "turn-ended.json")
UNTIMED = ("api-request-blob", "last-prompt", "mode", "permission-mode", "atis-latch",
           "file-history-snapshot", "ai-title", "cost-state")
AGENTS = "agentik-agents"
PS_ARGV = ["ps", "-axo", "pid,ppid,etime,command"]

# claude's options that take the next word as their value; any other option is a flag
CLAUDE_VALUED = ("--session-id", "--resume", "-r", "--model", "--permission-mode", "--settings",
                 "--add-dir", "--plugin-dir", "--append-system-prompt", "--system-prompt",
                 "--mcp-config", "--allowedTools", "--allowed-tools", "--disallowedTools",
                 "--disallowed-tools", "--agents", "--agent", "--fallback-model",
                 "--output-format", "--input-format", "--max-turns", "--setting-sources",
                 "--betas", "--name")
AGY_VALUED = ("--resume", "-r", "--conversation-id", "--session-id", "--model", "-m",
              "--add-dir", "--cwd", "--workspace", "--project-id", "--environment-id",
              "--output-format", "--input-format", "--permission-mode", "--settings")
AGY_MARKS = ("OK", "CHECKPOINT", "RESPAWN")
AGY_WAITING_STATUSES = ("WAITING", "WAITING_FOR_USER", "WAITING_APPROVAL", "PENDING_APPROVAL", "PENDING")
AGY_APPROVAL_STATUSES = ("WAITING_FOR_USER", "WAITING_APPROVAL", "PENDING_APPROVAL")
AGY_RATE_LIMIT_RE = re.compile(r"rate[_\s-]?limit|quota|429|resource[_\s-]?exhausted|usage[_\s-]?limit",
                               re.IGNORECASE)
AGY_CLAUDE_BUCKET_RE = re.compile(r"claude|opus|sonnet|haiku|gpt|3p|\bo[134](?:-|\b)", re.IGNORECASE)
SID = re.compile(r"^[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$")
GLOB_WORD = re.compile(r"\S*\*\S*")


# ---- time ------------------------------------------------------------------

EPOCH_MAX = 253402300799  # 9999-12-31T23:59:59Z, the last second `iso` can write


def epoch(value):
    """A finite number within 0 to EPOCH_MAX as an epoch float; None otherwise.

    An `at` or `ts` outside that range (a millisecond epoch, `1e300`) is
    misshapen: read as absent, it can never reach `iso` or `hhmm`.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        value = float(value)
    except OverflowError:
        return None
    if value != value or not 0 <= value <= EPOCH_MAX:
        return None
    return value


def parse_iso(text):
    """An ISO 8601 time as an epoch float; None when it is not one. A time
    without a zone is read as UTC."""
    if not isinstance(text, str) or not text:
        return None
    try:
        when = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    return epoch(when.timestamp())


def iso(at):
    """An epoch as `YYYY-MM-DDTHH:MM:SSZ`, UTC; None for None or an epoch out of range."""
    at = epoch(at)
    if at is None:
        return None
    when = datetime.datetime.fromtimestamp(at, datetime.timezone.utc)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def etime_seconds(text):
    """`ps`'s elapsed time, `[[dd-]hh:]mm:ss`, in seconds; None when misshapen."""
    days = 0
    if "-" in text:
        head, text = text.split("-", 1)
        if not head.isdigit():
            return None
        days = int(head)
    parts = text.split(":")
    if not 2 <= len(parts) <= 3 or not all(p.isdigit() for p in parts):
        return None
    seconds = 0
    for part in parts:
        seconds = seconds * 60 + int(part)
    return days * 86400 + seconds


def natural(name):
    """A sort key that orders `2026-10-16-10` after `2026-10-16-9`."""
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", name)]


# ---- files -----------------------------------------------------------------

def _read_text(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def read_json(path, errors=None):
    """A JSON file's value; None when absent, or unreadable or misshapen (noted)."""
    try:
        text = _read_text(path)
    except FileNotFoundError:
        return None
    except OSError as exc:
        if errors is not None:
            errors.append({"path": path, "what": "unreadable: %s" % (exc.strerror or exc)})
        return None
    try:
        return json.loads(text)
    except ValueError:
        if errors is not None:
            errors.append({"path": path, "what": "misshapen: not JSON"})
        return None


def _mtime(path):
    try:
        return os.stat(path).st_mtime
    except OSError:
        return None


def _born(path, names):
    """The earliest time a state directory shows: its birth time where the platform keeps one, and
    the mtimes of the directory and its entries. A stampless directory's age is read from it (nice-1
    ruling 2); None when nothing can be stat'ed."""
    times = []
    for target in [path] + [os.path.join(path, n) for n in names]:
        try:
            st = os.lstat(target)
        except OSError:
            continue
        times.append(st.st_mtime)
        if target == path and getattr(st, "st_birthtime", None):
            times.append(st.st_birthtime)
    return min(times) if times else None


def _stamp(path, errors, keys=("at",)):
    """A one-line stamp `{..., "at": <epoch float>}`; None when absent or misshapen."""
    value = read_json(path, errors)
    if value is None:
        return None
    if not isinstance(value, dict) or not all(epoch(value.get(k)) is not None for k in keys):
        errors.append({"path": path, "what": "misshapen: no epoch %s" % "/".join(keys)})
        return None
    return value


# ---- processes -------------------------------------------------------------

def _cli_args(words, valued):
    """(options, prompt) of a claude or agy command line after its program word."""
    options, i = {}, 0
    while i < len(words):
        word = words[i]
        if not word.startswith("-") or word == "-":
            break
        if "=" in word and word.startswith("--"):
            name, value = word.split("=", 1)
            options[name] = value
            i += 1
        elif word in valued and i + 1 < len(words):
            value = words[i + 1]
            if word in ("--resume", "-r") and not SID.match(value):
                options[word] = None
                i += 1
            else:
                options[word] = value
                i += 2
        else:
            options[word] = True
            i += 1
    return options, " ".join(words[i:])


def _claude_args(words):
    """(options, prompt) of a claude command line after its program word."""
    return _cli_args(words, CLAUDE_VALUED)


def _launcher(words):
    """The respawn launcher's facts when the command is one: its form, `--chain`, `--profile`
    and `args`, the text after its `--` (claude's own words; None without any)."""
    names = [os.path.basename(w) for w in words]
    form = None
    for i, name in enumerate(names):
        if name == "agentik-session" and "run" in names[i + 1:i + 2]:
            form, rest = "agentik-session run", words[i + 2:]
            break
        if name == "-m" and words[i + 1:i + 3] == ["claude_session", "run"]:
            form, rest = "python -m claude_session run", words[i + 3:]
            break
    if form is None:
        return None
    chain, profile, args = None, None, None
    for i, word in enumerate(rest):
        if word == "--":
            args = " ".join(rest[i + 1:]) or None
            break
        if word == "--chain" and i + 1 < len(rest):
            chain = rest[i + 1]
        elif word.startswith("--chain="):
            chain = word.split("=", 1)[1]
        elif word == "--profile" and i + 1 < len(rest):
            profile = rest[i + 1]
    return {"form": form, "chain": chain, "profile": profile, "args": args}


def loop_glob(prompt):
    """The charter glob a `/loop` prompt names, as written; None without one."""
    if not prompt or not prompt.startswith("/loop"):
        return None
    for word in GLOB_WORD.findall(prompt):
        word = word.strip("`'\".,;:()")
        if word.endswith(".md"):
            return word
    return None


def processes(ps_text):
    """The `ps -axo pid,ppid,etime,command` listing, read: one dict per process.

    Each: `pid`, `ppid`, `elapsed` (seconds), `command`, and `claude` (whether its
    program is `claude`; a shell whose text merely holds `claude --session-id` is
    not one). A claude process also has `sid` (from `--session-id` or `--resume`,
    None without one), `model`, `resumed`, `prompt` (the first prompt), `loop`
    (the prompt when it is a `/loop` line), `glob` (the charter glob it names)
    and `launcher` (the respawn launcher's facts when it is the parent: `pid`,
    `form`, `chain`, `profile`, `args`).
    """
    rows = []
    for line in ps_text.splitlines():
        parts = line.split(None, 3)
        if len(parts) < 4 or not parts[0].isdigit() or not parts[1].isdigit():
            continue
        rows.append({"pid": int(parts[0]), "ppid": int(parts[1]),
                     "elapsed": etime_seconds(parts[2]), "command": parts[3],
                     "claude": False, "agy": False})
    by_pid = {row["pid"]: row for row in rows}
    for row in rows:
        words = row["command"].split()
        prog = os.path.basename(words[0])
        if prog == "claude":
            options, prompt = _claude_args(words[1:])
            sid = options.get("--session-id") or options.get("--resume") or options.get("-r")
            parent = by_pid.get(row["ppid"])
            launcher = _launcher(parent["command"].split()) if parent else None
            if launcher:
                launcher["pid"] = parent["pid"]
            model = options.get("--model")
            row.update({"claude": True, "sid": sid if isinstance(sid, str) and SID.match(sid) else None,
                        "model": model if isinstance(model, str) else None,
                        "resumed": "--resume" in options or "-r" in options,
                        "prompt": prompt, "loop": prompt if prompt.startswith("/loop") else None,
                        "glob": loop_glob(prompt), "launcher": launcher})
        elif prog == "agy":
            options, prompt = _cli_args(words[1:], AGY_VALUED)
            sid = (options.get("--conversation-id") or options.get("--session-id")
                   or options.get("--resume") or options.get("-r"))
            model = options.get("--model") or options.get("-m")
            row.update({"agy": True, "sid": sid if isinstance(sid, str) and SID.match(sid) else None,
                        "model": model if isinstance(model, str) else None,
                        "resumed": "--resume" in options or "-r" in options,
                        "prompt": prompt, "loop": None, "glob": None, "launcher": None})
    return rows


# ---- the session plugin's root ---------------------------------------------

def session_dir(root, sid):
    """One session's state directory, every stamp as an epoch float or None.

    Keys: `dir`, `exists`, `readable`, `errors`, `activity`, `helper_activity`,
    `turn_ended`, `calls` (one `{path, at, agent, description}` per open helper call), `limited`,
    `respawn`, `charter_path`, `meter` (with `ts_at` and `started_at`),
    `request`, `respawn_config` (`resolved.json`'s `session.respawn`), and `born` (`_born`, the
    directory's earliest time) when it holds no stamp file.
    """
    path = os.path.join(root, "sessions", sid)
    out = {"sid": sid, "dir": path, "exists": os.path.isdir(path), "readable": False,
           "errors": [], "activity": None, "helper_activity": None, "turn_ended": None,
           "calls": [], "limited": None, "respawn": None, "charter_path": None, "meter": None,
           "request": None, "respawn_config": None, "born": None}
    if not out["exists"]:
        return out
    try:
        names = os.listdir(path)
    except OSError as exc:
        out["errors"].append({"path": path, "what": "unreadable: %s" % (exc.strerror or exc)})
        return out
    out["readable"] = True
    errors = out["errors"]
    join = lambda name: os.path.join(path, name)  # noqa: E731
    out["activity"] = _stamp(join("activity.json"), errors)
    out["helper_activity"] = _stamp(join("helper-activity.json"), errors)
    out["turn_ended"] = _stamp(join("turn-ended.json"), errors)
    out["limited"] = _stamp(join("limited.json"), errors)
    out["respawn"] = _stamp(join("respawn.json"), errors, keys=("written",))
    if not (out["activity"] or out["helper_activity"] or out["turn_ended"]):
        out["born"] = _born(path, names)
    charter = read_json(join("charter.json"), errors)
    if isinstance(charter, dict) and isinstance(charter.get("path"), str):
        out["charter_path"] = charter["path"]
    elif charter is not None:
        errors.append({"path": join("charter.json"), "what": "misshapen: no path"})
    meter = read_json(join("meter.json"), errors)
    if isinstance(meter, dict):
        meter["ts_at"] = parse_iso(meter.get("ts"))
        meter["started_at"] = parse_iso(meter.get("started"))
        out["meter"] = meter
    elif meter is not None:
        errors.append({"path": join("meter.json"), "what": "misshapen: not an object"})
    request = read_json(join("request.json"), errors)
    if isinstance(request, dict):
        out["request"] = request
    resolved = read_json(join("resolved.json"), errors)
    if isinstance(resolved, dict):
        respawn = (resolved.get("session") or {}).get("respawn")
        if isinstance(respawn, dict):
            out["respawn_config"] = respawn
    if "calls" in names:
        calls_dir = join("calls")
        try:
            call_names = sorted(os.listdir(calls_dir))
        except OSError:
            call_names = []
        for name in call_names:
            call_path = os.path.join(calls_dir, name)
            value = read_json(call_path, errors)
            at = value.get("at") if isinstance(value, dict) else None
            if epoch(at) is None:
                at = _mtime(call_path)
            agent, description = _call_names(value)
            out["calls"].append({"path": call_path, "at": at, "agent": agent, "description": description})
    return out


def _call_names(value):
    """`(agent type, description)` a helper call's file carries, at its top level or under `tool_input`;
    None for each it does not (slice 4 ruling 2f)."""
    agent = description = None
    top = value if isinstance(value, dict) else {}
    for where in (top, top.get("tool_input")):
        if not isinstance(where, dict):
            continue
        for key in ("subagent_type", "agent_type"):
            if agent is None and isinstance(where.get(key), str) and where[key].strip():
                agent = where[key].strip()
        if description is None and isinstance(where.get("description"), str) and where["description"].strip():
            description = where["description"].strip()
    return agent, description


def session_ids(root):
    """The sids with a state directory, sorted."""
    try:
        return sorted(n for n in os.listdir(os.path.join(root, "sessions"))
                      if os.path.isdir(os.path.join(root, "sessions", n)))
    except OSError:
        return []


def ledger(root):
    """`ledger.jsonl`: `{"sessions": {sid: [ended, ...]}, "chains": [...], "errors": [...]}`.

    A session row has no `kind` and an `ended`; a chain line is `restart` or
    `stop`, with `chain`, `at`, `from_session` and `to_session`, and the launcher's
    `restarts_24h`, `cap`, `start_model` and `repo` as written (None when absent).
    """
    path = os.path.join(root, "ledger.jsonl")
    out = {"path": path, "sessions": {}, "chains": [], "errors": []}
    try:
        text = _read_text(path)
    except FileNotFoundError:
        return out
    except OSError as exc:
        out["errors"].append({"path": path, "what": "unreadable: %s" % (exc.strerror or exc)})
        return out
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            out["errors"].append({"path": path, "what": "misshapen: line %d not JSON" % n})
            continue
        if not isinstance(row, dict):
            continue
        kind = row.get("kind")
        if kind in ("restart", "stop"):
            out["chains"].append({"kind": kind, "chain": row.get("chain"), "at": parse_iso(row.get("at")),
                                  "from_session": row.get("from_session") or row.get("session"),
                                  "to_session": row.get("to_session"), "line": n,
                                  "restarts_24h": row.get("restarts_24h"), "cap": row.get("cap"),
                                  "start_model": row.get("start_model"), "repo": row.get("repo")})
        elif kind is None and isinstance(row.get("session"), str):
            ended = parse_iso(row.get("ended"))
            if ended is not None:
                out["sessions"].setdefault(row["session"], []).append(ended)
    return out


ALL_CHAINS = "*"


def stop_path(root, chain):
    """`respawn/<chain>/STOP`, or `respawn/STOP` for every chain."""
    if chain == ALL_CHAINS:
        return os.path.join(root, "respawn", "STOP")
    return os.path.join(root, "respawn", chain, "STOP")


def stop_files(root):
    """The owner's holds, `{chain: mtime}`; `respawn/STOP`, which holds every chain, is `*`."""
    base = os.path.join(root, "respawn")
    out = {}
    if os.path.isfile(stop_path(root, ALL_CHAINS)):
        out[ALL_CHAINS] = _mtime(stop_path(root, ALL_CHAINS))
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return out
    for name in names:
        if os.path.isfile(stop_path(root, name)):
            out[name] = _mtime(stop_path(root, name))
    return out


NO_WINDOW = "none"  # band.json's `window` on a login with no five-hour window


def band(root):
    """`admission/band.json` as `{path, value}`; None when absent or not an object."""
    path = os.path.join(root, "admission", "band.json")
    value = read_json(path)
    if not isinstance(value, dict):
        return None
    return {"path": path, "value": value}


def _figure(value):
    """A finite number a float holds, else None: a band's figure never reaches the verdict otherwise."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return value if math.isfinite(value) else None
    except OverflowError:
        return None


def _printable(text):
    """Whether a string encodes, since a lone surrogate from JSON would stop the report's print."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _demand(entry):
    """A `none` entry's `demand` as `{band, until}`, `until` an epoch; None without a name and a time."""
    demand = entry.get("demand")
    if not isinstance(demand, dict):
        return None
    name, until = demand.get("band"), parse_iso(demand.get("until"))
    if not isinstance(name, str) or not name or not _printable(name) or until is None:
        return None
    return {"band": name, "until": until}


def session_band(bnd, sid):
    """The band one session reads, `{path, resets_at}`; None with no band file. `accounts[sessions[sid]]`
    when both are there and it is an object, else the top level, as the session plugin's `session_band`
    reads it. An entry with no reset shows none: the top level is another login's. A `none` entry also
    carries `window`, `p7`, `at` and `demand`, and its `until` comes first as on the session line; its
    `P`, `peak` and `room` are null and nothing here reads them."""
    if bnd is None:
        return None
    value = bnd["value"]
    of, accounts = value.get("sessions"), value.get("accounts")
    key = of.get(sid) if isinstance(of, dict) else None
    entry = accounts.get(key) if isinstance(accounts, dict) and isinstance(key, str) else None
    if not isinstance(entry, dict):
        entry = value
    out = {"path": bnd["path"], "resets_at": parse_iso(entry.get("resetsAt"))}
    if entry.get("window") == NO_WINDOW:
        until = parse_iso(entry.get("until"))
        out.update({"window": NO_WINDOW, "resets_at": until if until is not None else out["resets_at"],
                    "p7": _figure(entry.get("P7")),
                    "at": parse_iso(entry.get("at")), "demand": _demand(entry)})
    return out


# ---- the relay's root ------------------------------------------------------

def _night_reason(status):
    reason = status.get("reason") or ""
    state = status.get("state") or ""
    if not reason and ":" in state:
        reason = state.split(":", 1)[1]
    return reason


def nights(relay_root):
    """The newest night per repo root: `{realpath(root): {...}}`.

    Newest by name, in natural order. A night without `root` joins no repo and is
    ignored. Each: `night`, `path`, `state`, `reason`, `pid`, `mtime` (its stop
    time, the relay's last write), `rows`, `resume`, `root`.
    """
    base = os.path.join(relay_root, "nights")
    try:
        names = sorted(os.listdir(base), key=natural)
    except OSError:
        return {}
    out = {}
    for name in names:
        path = os.path.join(base, name, "status.json")
        status = read_json(path)
        if not isinstance(status, dict) or not isinstance(status.get("root"), str):
            continue
        rows = [r for r in status.get("rows") or [] if isinstance(r, dict)]
        resume = [r for r in status.get("resume") or [] if isinstance(r, str)]
        out[os.path.realpath(status["root"])] = {
            "night": status.get("night") or name, "path": path, "state": status.get("state") or "",
            "reason": _night_reason(status), "pid": status.get("pid"), "mtime": _mtime(path),
            "rows": rows, "resume": resume, "root": status["root"]}
    return out


# ---- the watched repo ------------------------------------------------------

def charter(path):
    """A charter's `## Next act` first line, its Done-ness lines and its agents row.

    `{path, next_act, done, done_lines, agents}`; None when the file cannot be read.
    """
    try:
        text = _read_text(path)
    except OSError:
        return None
    part, next_act, done_lines, agents = None, None, [], None
    for line in text.splitlines():
        stripped = line.strip()
        if line.startswith("## "):
            part = line[3:].strip().lower()
            continue
        if part is None and stripped.startswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if len(cells) >= 2 and cells[0] == "agents":
                agents = cells[1]
        elif part == "done-ness" and stripped.startswith("- [x]"):
            done_lines.append(stripped[5:].strip())
        elif part == "next act" and next_act is None and stripped:
            next_act = stripped
    return {"path": path, "next_act": next_act, "done": len(done_lines),
            "done_lines": done_lines, "agents": agents}


def newest_charter(cwd, pattern):
    """The newest file the loop line's glob matches, relative to the cwd."""
    if not cwd or not pattern:
        return None
    matches = [p for p in glob.glob(os.path.join(cwd, pattern)) if os.path.isfile(p)]
    if not matches:
        return None
    return max(matches, key=lambda p: (natural(os.path.basename(p)), _mtime(p) or 0))


def find_repo(path):
    """The nearest ancestor of path (itself included) holding `.git`; None without one."""
    if not path:
        return None
    probe = os.path.abspath(path)
    if not os.path.isdir(probe):
        probe = os.path.dirname(probe)
    while True:
        if os.path.exists(os.path.join(probe, ".git")):
            return probe
        parent = os.path.dirname(probe)
        if parent == probe:
            return None
        probe = parent


QUESTION = re.compile(r"^## (\d+)\.\s*(.*)$")
ANSWER = "**Your answer:**"


def open_questions(repo):
    """`OPEN-QUESTIONS.md`'s `## N.` blocks whose `**Your answer:**` line is empty, as `N. title`."""
    try:
        text = _read_text(os.path.join(repo, "OPEN-QUESTIONS.md"))
    except OSError:
        return []
    out, block = [], None
    for line in text.splitlines():
        if line.startswith("## "):
            match = QUESTION.match(line)
            block = "%s. %s" % (match.group(1), match.group(2).strip()) if match else None
            continue
        if block is not None and line.strip().startswith(ANSWER):
            if not line.strip()[len(ANSWER):].strip():
                out.append(block)
            block = None
    return out


def transcript_tail(path, cap=guard.TAIL_CAP):
    """The time of the last timestamped `assistant` or `user` line in the transcript's last 64 KiB.

    An epoch float; None when the file is absent or holds none. Only a
    top-level `timestamp` counts; the untimed line types are skipped.
    """
    if not path:
        return None
    try:
        lines = guard.read_tail(path, cap)
    except OSError:
        return None
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("type") in UNTIMED:
            continue
        if row.get("type") not in ("assistant", "user"):
            continue
        at = parse_iso(row.get("timestamp"))
        if at is not None:
            return at
    return None


WAKE_TOOL = "ScheduleWakeup"


def wake_stopped(path, since=None, ceiling=guard.BACK_CEILING):
    """The time of the transcript's newest ScheduleWakeup call when it was `stop: true`.

    A sleeping sitting and a stopped loop leave the same stamp, the wake tool's
    name; only the call's input tells them apart. `since` is that stamp's time,
    the hook's record of the call. The read goes backward through
    `guard.read_back`, under the `ceiling`, and stops at the first row older than
    `since - WAKE_SLACK`: the slack because the transcript stamps the call's row
    when the model's message is written, before the hook stamps its use. The
    bound is the call's own time, not `now`, so a loop stopped hours ago still
    reads stopped; and not the 64 KiB tail, which the rows after a stop call (a
    70 KB `api-request` row, hook attachments, the turn's system rows) outgrow.
    With no `since` only the ceiling bounds it. None when the file is absent,
    holds no such call above the floor or within the ceiling, or the newest one
    armed a wake. It shares wake_pending's one read per file state.
    """
    if not path:
        return None
    since = epoch(since)
    at, given = _newest_wake_cached(path, float("-inf") if since is None else since - WAKE_SLACK, ceiling)
    if at is None or given.get("stop") is not True:
        return None
    return at


def _row(line):
    """A transcript line as a dict; None when it is not a JSON object."""
    try:
        row = json.loads(line)
    except ValueError:
        return None
    return row if isinstance(row, dict) else None


def _wake_input(row):
    """The input of an `assistant` row's last ScheduleWakeup call, `{}` when it has none; None when
    the row holds no such call."""
    if not row or row.get("type") != "assistant":
        return None
    message = row.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    calls = [b for b in content if isinstance(b, dict) and b.get("type") == "tool_use"
             and b.get("name") == WAKE_TOOL] if isinstance(content, list) else []
    if not calls:
        return None
    given = calls[-1].get("input")
    return given if isinstance(given, dict) else {}


# The runtime clamps a wake's delaySeconds to [WAKE_MIN, WAKE_MAX]. A wake may fire a
# little late: it stays pending WAKE_GRACE past its due, the 5 min the wake ceiling
# (65 min) adds to the clamp's hour. So no row older than WAKE_MAX + WAKE_GRACE can
# hold a pending wake, and the backward read stops at the first such row.
WAKE_MIN, WAKE_MAX, WAKE_GRACE = 60, 3600, 300
# A call's transcript row is stamped when the model's message is written, and the hook stamps
# the call's use after it, seconds later as a rule: the stop reader looks back WAKE_SLACK, 5 min,
# before the hook's stamp for the call's row.
WAKE_SLACK = 300
_WAKE_CACHE = {}
WAKE_CACHE_CAP = 64


def _newest_wake(path, floor, ceiling):
    """`(at, input)` of the transcript's newest ScheduleWakeup call no older than `floor`;
    `(None, None)` when there is none, or the call's row has no timestamp.

    Read backward through `guard.read_back`, at most `ceiling` bytes; it stops at
    the first row whose timestamp is older than `floor`. OSError passes up.
    """
    lines = guard.read_back(path, ceiling)
    try:
        for line in lines:
            row = _row(line)
            if row is None:
                continue
            at = parse_iso(row.get("timestamp"))
            if at is not None and at < floor:
                return None, None
            given = _wake_input(row)
            if given is not None:
                return (at, given) if at is not None else (None, None)
    finally:
        lines.close()
    return None, None


def _newest_wake_cached(path, floor, ceiling):
    """`_newest_wake`, one read per (path, inode, size, mtime, ceiling) serving every floor no older
    than the read's; a call older than `floor` reads as none, and an absent file `(None, None)`."""
    try:
        st = os.stat(path)
    except OSError:
        return None, None
    key = (path, st.st_ino, st.st_size, st.st_mtime_ns, ceiling)
    cached = _WAKE_CACHE.get(key)
    if cached is not None and cached[0] <= floor:
        at, given = cached[1]
    else:
        try:
            at, given = _newest_wake(path, floor, ceiling)
        except OSError:
            return None, None
        if len(_WAKE_CACHE) >= WAKE_CACHE_CAP:
            _WAKE_CACHE.clear()
        _WAKE_CACHE[key] = (floor, (at, given))
    if at is None or at < floor:
        return None, None
    return at, given


# The meter's `ts` is written to the second on the main thread's PostToolUse, so a PreToolUse within
# a second of it may be a call that returned in that second or the next call, opened just after the
# last one returned (nice-1 ruling 4): inside that band the transcript tells them apart.
CALL_BAND = 1


def call_returned(path, since, tool, ceiling=guard.BACK_CEILING):
    """Whether the transcript's newest `tool` call has its result: True when a `tool_result` row for its
    `tool_use` id follows it, False when none does, None when the file is absent or the read meets no
    such call before a row older than `since - WAKE_SLACK` (`since` the PreToolUse stamp's time; the
    call's row is stamped before the hook's) or the `ceiling`. Read backward through `guard.read_back`.
    """
    since = epoch(since)
    if not path or since is None:
        return None
    floor, results = since - WAKE_SLACK, set()
    lines = guard.read_back(path, ceiling)
    try:
        for line in lines:
            row = _row(line)
            if row is None:
                continue
            at = parse_iso(row.get("timestamp"))
            if at is not None and at < floor:
                return None
            message = row.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, list):
                continue
            blocks = [b for b in content if isinstance(b, dict)]
            if row.get("type") == "user":
                results.update(b.get("tool_use_id") for b in blocks if b.get("type") == "tool_result")
            elif row.get("type") == "assistant":
                uses = [b for b in blocks if b.get("type") == "tool_use" and b.get("name") == tool]
                if uses:
                    return uses[-1].get("id") in results
    except OSError:
        return None
    finally:
        lines.close()
    return None


def wake_pending(path, ended, ceiling=guard.BACK_CEILING):
    """The wake the transcript's newest ScheduleWakeup call armed, when it was still to come at `ended`,
    the turn's end.

    `{"at": W, "due": W + D, "path": path}`, D the call's `delaySeconds` clamped
    to [WAKE_MIN, WAKE_MAX], while `W + D > ended`: a wake that came due before
    the turn ended was spent, its own turn run (nice-1 ruling 5). None when the
    file is absent, holds no such call within WAKE_MAX + WAKE_GRACE seconds
    before `ended` or the `ceiling` bytes, or the newest one was `stop: true` or
    carries no numeric delay. The stamps hold no wake record, so a wake armed in
    a turn before the newest is read from the transcript, which may hold hundreds
    of KiB after it: the read is bounded by the turn's end, as `wake_stopped`'s
    is by its stamp, not by `now` or the 64 KiB tail, so a wake overdue by hours
    is still found and the verdict reads it stuck (d). One read per (path,
    inode, size, mtime) serves every later turn end.
    """
    ended = epoch(ended)
    if not path or ended is None:
        return None
    at, given = _newest_wake_cached(path, ended - WAKE_MAX - WAKE_GRACE, ceiling)
    if at is None or given.get("stop") is True:
        return None
    delay = epoch(given.get("delaySeconds"))
    if delay is None:
        return None
    due = at + min(max(delay, WAKE_MIN), WAKE_MAX)
    if due <= ended:
        return None
    return {"at": at, "due": due, "path": path}


def agents_status(since_minutes=30):
    """`agentik-agents status --json --since <minutes>`, parsed; None when the tool is absent.

    A run that fails or prints no JSON object gives `{"agents": [], "error": ...}`.
    """
    result = guard.run([AGENTS, "status", "--json", "--since", str(int(since_minutes))])
    if result.code in (126, 127):
        return None
    if result.code != 0:
        return {"agents": [], "error": "exit %d" % result.code}
    try:
        value = json.loads(result.out)
    except ValueError:
        return {"agents": [], "error": "not JSON"}
    if not isinstance(value, dict):
        return {"agents": [], "error": "not an object"}
    value["agents"] = [r for r in value.get("agents") or [] if isinstance(r, dict)]
    return value


def git_log_since(repo, since=None):
    """`[(sha, subject, epoch)]` on HEAD since an epoch; the last commit alone when since is None.

    None when git says no (not a repository, no commit).
    """
    argv = ["git", "-C", repo, "log", "--format=%h%x09%s%x09%ct"]
    if since is None:
        argv.append("--max-count=1")
    else:
        argv.append("--since=%s" % iso(since).replace("Z", "+00:00"))
    argv.append("HEAD")
    result = guard.run(argv)
    if result.code != 0:
        return None
    out = []
    for line in result.out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and parts[-1].isdigit():
            out.append((parts[0], "\t".join(parts[1:-1]), float(parts[-1])))
    return out


def git_dirty(repo):
    """Whether the tree has changes; None when git says no."""
    result = guard.run(["git", "-C", repo, "--no-optional-locks", "status", "--porcelain"])
    if result.code != 0:
        return None
    return bool(result.out.strip())


def git_worktrees(repo):
    """The worktrees' paths; None when git says no."""
    result = guard.run(["git", "-C", repo, "worktree", "list", "--porcelain"])
    if result.code != 0:
        return None
    return [line[len("worktree "):] for line in result.out.splitlines() if line.startswith("worktree ")]


def ps_listing():
    """The live process listing's text, through the guard."""
    result = guard.run(PS_ARGV)
    return result.out if result.code == 0 else ""


# ---- antigravity (agentik-harness) -----------------------------------------

def agy_session_ids(harness_root):
    """The conversation IDs with a state directory under `<harness_root>/sessions`, sorted."""
    if not harness_root:
        return []
    try:
        return sorted(n for n in os.listdir(os.path.join(harness_root, "sessions"))
                      if os.path.isdir(os.path.join(harness_root, "sessions", n)))
    except OSError:
        return []


def agy_bucket_for_model(model):
    """Which Antigravity quota bucket a model draws from: `claude` (`3p-*`) or `gemini` (`gemini-*`)."""
    if isinstance(model, str) and AGY_CLAUDE_BUCKET_RE.search(model):
        return "claude"
    return "gemini"


def _parse_agy_usage_bucket(by_id, id_5h, id_7d):
    g5, gw = by_id.get(id_5h), by_id.get(id_7d)
    if not g5 and not gw:
        return None
    rem_5h = _figure(g5.get("remaining_fraction")) if g5 else None
    rem_7d = _figure(gw.get("remaining_fraction")) if gw else None
    used_5h = round(max(0.0, min(1.0, 1.0 - rem_5h)), 4) if rem_5h is not None else None
    used_7d = round(max(0.0, min(1.0, 1.0 - rem_7d)), 4) if rem_7d is not None else None
    reset_5h = parse_iso(g5.get("reset_time")) if g5 else None
    reset_7d = parse_iso(gw.get("reset_time")) if gw else None
    if reset_5h is not None and reset_5h <= 0:
        reset_5h = None
    if reset_7d is not None and reset_7d <= 0:
        reset_7d = None
    return {"used_5h": used_5h, "used_7d": used_7d, "reset_5h": reset_5h, "reset_7d": reset_7d}


def agy_usage(harness_root):
    """`<harness_root>/agy-usage.json`, normalized per bucket (`gemini`, `claude`); None when absent."""
    if not harness_root:
        return None
    path = os.path.join(harness_root, "agy-usage.json")
    value = read_json(path)
    if not isinstance(value, dict):
        return None
    cmd = value.get("command")
    data = cmd.get("data") if isinstance(cmd, dict) else value.get("data", value)
    groups = data.get("groups") if isinstance(data, dict) else []
    by_id = {}
    for g in groups or []:
        if not isinstance(g, dict):
            continue
        if g.get("id"):
            by_id[str(g["id"])] = g
        for b in g.get("buckets") or []:
            if isinstance(b, dict) and b.get("id"):
                by_id[str(b["id"])] = b
    buckets = {}
    gem = _parse_agy_usage_bucket(by_id, "gemini-5h", "gemini-weekly")
    if gem is not None:
        buckets["gemini"] = gem
    cl = _parse_agy_usage_bucket(by_id, "3p-5h", "3p-weekly")
    if cl is not None:
        buckets["claude"] = cl
    if not buckets:
        return None
    default = buckets.get("gemini") or buckets.get("claude")
    return {"path": path, "mtime": _mtime(path), "buckets": buckets,
            "used_5h": default["used_5h"], "used_7d": default["used_7d"],
            "reset_5h": default["reset_5h"], "reset_7d": default["reset_7d"]}


def _agy_mark(mark, ratio):
    if isinstance(mark, str) and mark in AGY_MARKS:
        return mark
    if ratio is not None:
        if ratio >= 0.90:
            return "RESPAWN"
        if ratio >= 0.80:
            return "CHECKPOINT"
    return "OK"


def _cid(value, own):
    """A conversation id of the sid shape other than the session's own; None otherwise."""
    if isinstance(value, str) and SID.match(value) and value != own:
        return value
    return None


def _mode(value):
    """`interactive` or `unattended`; None otherwise."""
    return value if value in ("interactive", "unattended") else None


def _abs_path(value):
    """An absolute path string that prints; None otherwise."""
    if isinstance(value, str) and value.startswith("/") and _printable(value):
        return value
    return None


def agy_session_dir(harness_root, cid):
    """One Antigravity session's harness state directory (`meter.json`), read-only."""
    path = os.path.join(harness_root, "sessions", cid) if harness_root else ""
    out = {"sid": cid, "host": "agy", "dir": path, "exists": bool(path) and os.path.isdir(path),
           "readable": False, "errors": [], "activity": None, "helper_activity": None,
           "turn_ended": None, "calls": [], "limited": None, "respawn": None,
           "charter_path": None, "meter": None, "request": None, "respawn_config": None,
           "born": None}
    if not out["exists"]:
        return out
    try:
        names = os.listdir(path)
    except OSError as exc:
        out["errors"].append({"path": path, "what": "unreadable: %s" % (exc.strerror or exc)})
        return out
    out["readable"] = True
    errors = out["errors"]
    meter_path = os.path.join(path, "meter.json")
    raw = read_json(meter_path, errors)
    if isinstance(raw, dict):
        tokens = _figure(raw.get("estimated_tokens"))
        if tokens is None:
            tokens = _figure(raw.get("tokens"))
        ceiling = _figure(raw.get("ceiling_tokens"))
        ratio = _figure(raw.get("ratio"))
        if ratio is None and tokens is not None and ceiling is not None and ceiling > 0:
            ratio = round(tokens / float(ceiling), 4)
        pct = round(ratio * 100.0, 1) if ratio is not None else _figure(raw.get("pct_context"))
        mark = _agy_mark(raw.get("mark"), ratio)
        ts_at = (epoch(raw.get("updated_at_epoch"))
                 or parse_iso(raw.get("updated_at"))
                 or parse_iso(raw.get("ts"))
                 or _mtime(meter_path))
        running_sub = raw.get("running_subagents")
        if isinstance(running_sub, bool) or not isinstance(running_sub, int) or running_sub < 0:
            running_sub = 0
        reset_5h = parse_iso(raw.get("reset_5h"))
        if reset_5h is None:
            reset_5h = epoch(raw.get("reset_5h"))
        cwd = None
        for key in ("cwd", "workspace", "repo"):
            val = raw.get(key)
            if isinstance(val, str) and val:
                cwd = val
                break
        out["meter"] = {
            "handover_state": raw.get("handover_state") if isinstance(raw.get("handover_state"), str) else None,
            "successor_cid": _cid(raw.get("successor_cid"), cid),
            "predecessor_cid": _cid(raw.get("predecessor_cid"), cid),
            "handover_path": _abs_path(raw.get("handover_path")),
            "handed_over_at": epoch(raw.get("handed_over_at")),
            "handover_requested_at": epoch(raw.get("handover_requested_at")),
            "handover_mode": _mode(raw.get("handover_mode")),
            "session_mode": _mode(raw.get("session_mode")),
            "conversation_id": raw.get("conversation_id") or cid,
            "workspace": raw.get("workspace") if isinstance(raw.get("workspace"), str) else None,
            "repo": raw.get("repo") if isinstance(raw.get("repo"), str) else None,
            "cwd": cwd,
            "model": raw.get("model") if isinstance(raw.get("model"), str) else None,
            "agent_state": raw.get("agent_state") if isinstance(raw.get("agent_state"), str) else None,
            "tool_confirmation_pending": bool(raw.get("tool_confirmation_pending", False)),
            "running_subagents": running_sub,
            "estimated_tokens": int(tokens) if tokens is not None else None,
            "ceiling_tokens": int(ceiling) if ceiling is not None else None,
            "ratio": ratio,
            "pct_context": pct,
            "mark": mark,
            "zone": mark,
            "band": raw.get("band") if isinstance(raw.get("band"), str) else None,
            "quota_bucket": raw.get("quota_bucket") if raw.get("quota_bucket") in ("claude", "gemini") else None,
            "used_5h": _figure(raw.get("used_5h")),
            "used_7d": _figure(raw.get("used_7d")),
            "reset_5h_at": reset_5h,
            "ts_at": ts_at,
        }
    elif raw is not None:
        errors.append({"path": meter_path, "what": "misshapen: not an object"})
    if out["meter"] is None:
        out["born"] = _born(path, names)
    return out


def agy_transcript_path(data_dir, cid):
    """`<data_dir>/brain/<cid>/.system_generated/logs/transcript.jsonl`; None when inputs empty."""
    if not data_dir or not cid:
        return None
    return os.path.join(data_dir, "brain", cid, ".system_generated", "logs", "transcript.jsonl")


def agy_transcript(path, cap=guard.TAIL_CAP):
    """Structured turn state from an Antigravity `transcript.jsonl`'s last `cap` bytes.

    Read strictly through `guard.read_tail`. Returns None when the file is absent,
    unreadable, or holds no JSON objects.
    """
    if not path:
        return None
    try:
        lines = guard.read_tail(path, cap)
    except OSError:
        return None
    rows = [r for r in (_row(line) for line in lines) if r is not None]
    if not rows:
        return None

    last_at = None
    model = None
    tokens = None
    last_planner = None  # (idx, at, status, calls)
    last_user_idx = -1
    user_turns = 0  # USER_INPUT rows within the tail: a lower bound on a long transcript
    last_user_at = None  # the newest USER_INPUT's time: the owner's own input, never a system wakeup
    last_system_idx = -1
    generic_done = 0
    generic_running = []
    generic_waiting = []
    direct_ask = None
    direct_approval = None
    last_error = None

    for i, row in enumerate(rows):
        at = parse_iso(row.get("created_at") or row.get("timestamp"))
        if at is None:
            at = epoch(row.get("at"))
        if at is not None:
            last_at = at
        rtype = row.get("type") or ""
        status = str(row.get("status") or "").upper()

        if rtype == "PLANNER_RESPONSE":
            if isinstance(row.get("model"), str) and row["model"]:
                model = row["model"]
            if "input_tokens" in row:
                inp = _figure(row.get("input_tokens")) or 0
                cread = _figure(row.get("cache_read_tokens")) or 0
                outp = _figure(row.get("output_tokens")) or 0
                exact = int(inp + cread + outp)
                if exact > 0:
                    tokens = exact
            calls = [c for c in (row.get("tool_calls") or [])
                     if isinstance(c, dict) and isinstance(c.get("name"), str)]
            last_planner = (i, at or last_at, status, calls)
            generic_done = 0
            generic_running = []
            generic_waiting = []
            direct_ask = None
            direct_approval = None
            if status == "DONE":
                last_error = None
            elif status == "ERROR":
                msg = str(row.get("content") or row.get("error") or "")
                last_error = {"at": at or last_at, "message": msg[:120],
                              "rate_limit": bool(AGY_RATE_LIMIT_RE.search(msg))}
        elif rtype == "USER_INPUT":
            user_turns += 1
            if at is not None:
                last_user_at = at
            last_user_idx = i
            last_error = None
            direct_ask = None
            direct_approval = None
        elif rtype == "SYSTEM_MESSAGE":
            last_system_idx = i
        elif rtype == "ASK_QUESTION":
            direct_ask = (at or last_at) if status != "DONE" else None
        elif rtype == "GENERIC":
            if row.get("tool_confirmation_pending") is True or status in AGY_WAITING_STATUSES:
                generic_waiting.append((at or last_at, status, str(row.get("content") or "")))
            elif status == "RUNNING":
                generic_running.append((at or last_at, str(row.get("content") or "")))
            elif status == "DONE":
                generic_done += 1
            elif status == "ERROR":
                generic_done += 1
                msg = str(row.get("content") or row.get("error") or "")
                last_error = {"at": at or last_at, "message": msg[:120],
                              "rate_limit": bool(AGY_RATE_LIMIT_RE.search(msg))}
        if row.get("tool_confirmation_pending") is True:
            tool_name = row.get("tool") if isinstance(row.get("tool"), str) else None
            direct_approval = {"tool": tool_name, "at": at or last_at}

    active_planner = last_planner is not None and last_planner[0] > last_user_idx
    open_ask_question = None
    pending_approval = None
    open_subagents = None
    swarm_waiting = None
    open_command = None
    turn_ended_at = None

    if direct_ask is not None:
        open_ask_question = direct_ask
    elif active_planner:
        p_idx, p_at, p_status, p_calls = last_planner
        ask_calls = [c for c in p_calls if c["name"] == "ask_question"]
        if ask_calls and (generic_waiting or generic_done < len(p_calls)):
            open_ask_question = (generic_waiting[-1][0] if generic_waiting else None) or p_at or last_at

    if open_ask_question is None:
        if direct_approval is not None:
            pending_approval = direct_approval
        elif active_planner:
            p_idx, p_at, p_status, p_calls = last_planner
            approvals = [w for w in generic_waiting if w[1] in AGY_APPROVAL_STATUSES]
            if approvals:
                tool_name = p_calls[-1]["name"] if p_calls else None
                pending_approval = {"tool": tool_name, "at": approvals[-1][0] or p_at or last_at}

    if active_planner and open_ask_question is None and pending_approval is None:
        p_idx, p_at, p_status, p_calls = last_planner
        sub_calls = [c for c in p_calls if c["name"] == "invoke_subagent"]
        if sub_calls and (generic_done < len(p_calls) or generic_running):
            open_subagents = {"count": len(sub_calls), "at": p_at or last_at}
        wait_calls = [c for c in p_calls if c["name"] in ("swarm_wait", "schedule")]
        if open_subagents is None and last_system_idx < p_idx and wait_calls and (
                generic_done < len(p_calls) or generic_running or generic_waiting):
            swarm_waiting = p_at or last_at
        if open_subagents is None and swarm_waiting is None:
            cmd_calls = [c for c in p_calls
                         if c["name"] not in ("ask_question", "invoke_subagent", "swarm_wait", "schedule")]
            if cmd_calls and (generic_done < len(p_calls) or generic_running):
                chosen = next((c for c in reversed(cmd_calls) if c["name"] == "run_command"), cmd_calls[-1])
                args = chosen.get("args") if isinstance(chosen.get("args"), dict) else {}
                cmd_str = args.get("CommandLine") if isinstance(args.get("CommandLine"), str) else None
                cmd_at = (generic_running[-1][0] if generic_running else None) or p_at or last_at
                open_command = {"tool": chosen["name"], "command": cmd_str, "at": cmd_at}
        if not p_calls and p_status == "DONE" and last_error is None and last_system_idx < p_idx:
            turn_ended_at = p_at or last_at

    return {
        "path": path,
        "at": last_at,
        "model": model,
        "tokens": tokens,
        "open_ask_question": open_ask_question,
        "pending_approval": pending_approval,
        "open_subagents": open_subagents,
        "swarm_waiting": swarm_waiting,
        "open_command": open_command,
        "turn_ended_at": turn_ended_at,
        "error": last_error,
        "user_turns": user_turns,
        "last_user_at": last_user_at,
    }


# ---- the join --------------------------------------------------------------

def _chain(files, process, request, cwd):
    respawn = files.get("respawn") or {}
    if isinstance(respawn.get("chain"), str) and respawn["chain"]:
        return respawn["chain"]
    launcher = (process or {}).get("launcher")
    if not launcher:
        return None
    if launcher.get("chain"):
        return launcher["chain"]
    profile = launcher.get("profile") or request.get("profile")
    if cwd and profile:
        return "%s-%s" % (os.path.basename(os.path.normpath(cwd)), profile)
    return None


def _has_stamp_files(files):
    return any(files.get(k) for k in ("activity", "helper_activity", "turn_ended"))


def _ended_after_activity(files):
    """The turn ended at or after the newest activity stamp, as `verdict.turn_ended_after_activity`
    reads it: the case the wake reader serves."""
    ended, act = (files.get("turn_ended") or {}).get("at"), (files.get("activity") or {}).get("at")
    return ended is not None and (act is None or ended >= act)


def _recent(files, now, horizon):
    """Whether the meter or the request was written within the horizon."""
    for name in ("meter.json", "request.json"):
        mtime = _mtime(os.path.join(files["dir"], name))
        if mtime is not None and now - mtime <= horizon:
            return True
    return False


def _agy_band(meter, usage, files, model=None):
    """Merge per-session `meter.json` quota fields with the model's bucket in `<harness_root>/agy-usage.json`."""
    bucket_name = meter.get("quota_bucket") or agy_bucket_for_model(model)
    u = None
    if usage:
        buckets = usage.get("buckets")
        if isinstance(buckets, dict):
            u = buckets.get(bucket_name)
        else:
            u = usage
    used_5h = meter.get("used_5h") if meter.get("used_5h") is not None else (u or {}).get("used_5h")
    used_7d = meter.get("used_7d") if meter.get("used_7d") is not None else (u or {}).get("used_7d")
    reset_5h = meter.get("reset_5h_at") if meter.get("reset_5h_at") is not None else (u or {}).get("reset_5h")
    reset_7d = (u or {}).get("reset_7d")
    band_name = meter.get("band")
    if all(v is None for v in (used_5h, used_7d, reset_5h, reset_7d, band_name)):
        return None
    meter_path = os.path.join(files["dir"], "meter.json") if files.get("meter") and files.get("dir") else None
    path = (usage or {}).get("path") if u else (meter_path or (usage or {}).get("path"))
    return {"path": path, "bucket": bucket_name,
            "resets_at": reset_5h if reset_5h is not None else reset_7d,
            "reset_5h": reset_5h, "reset_7d": reset_7d,
            "used_5h": used_5h, "used_7d": used_7d, "band": band_name}


# An unattended successor's own stamp counts as use only this long after the handover, and the owner's
# step in a predecessor only this long after it: the handover turn's tail (design/46 section 4, ~15 s)
# writes the first stamps of both.
SUCCESSOR_SETTLE = 120


def _newest_at(session):
    """The newest meter or transcript stamp of a joined session dict; None without one."""
    if not session:
        return None
    times = [t for t in ((session.get("meter") or {}).get("ts_at"),
                         (session.get("agy_transcript") or {}).get("at")) if t is not None]
    return max(times) if times else None


def _link_successors(out, agys):
    """Set each session's `successor`: None without a `successor_cid`, else `{cid, exists, attached, active, at}`.

    `attached` is a live `agy` process carrying the successor's cid. `active` is attached, or the owner has
    taken it over without a process the listing shows, and the predecessor is superseded (design/46
    section 4.2 row 4). An `unattended` successor (its meter's `session_mode`, else the predecessor's
    `handover_mode`) works at once, so a stamp of its own later than the handover by SUCCESSOR_SETTLE is
    use. Any other successor is parked by its orient-and-park turn, which may run long, and a later hook
    stamp is not the owner: it is active only attached or after a second user turn in its transcript.
    """
    by_cid = {s["sid"]: s for s in out}
    for session in out:
        session["successor"] = None
        meter = session.get("meter") or {}
        cid = meter.get("successor_cid")
        if not cid:
            continue
        other = by_cid.get(cid)
        at = _newest_at(other)
        handed = meter.get("handed_over_at")
        attached = cid in agys
        mode = ((other or {}).get("meter") or {}).get("session_mode") or meter.get("handover_mode")
        turns = ((other or {}).get("agy_transcript") or {}).get("user_turns") or 0
        if mode == "unattended":
            used = at is not None and handed is not None and at > handed + SUCCESSOR_SETTLE
        else:
            used = turns >= 2
        session["successor"] = {"cid": cid, "exists": other is not None, "attached": attached,
                                "active": attached or used, "at": at, "mode": mode or "interactive",
                                "turns": turns}


def _gather_agy(harness_root, agy_data_dir, agys, seen_sids, live_pids, nts, questions, now):
    """Build joined session dicts for Antigravity (`agy`) sessions."""
    usage = agy_usage(harness_root) if harness_root else None
    harness_exists = bool(harness_root and os.path.isdir(harness_root))
    cids = set(agy_session_ids(harness_root)) if harness_root else set()
    out = []
    for cid in sorted((cids | set(agys)) - seen_sids):
        files = agy_session_dir(harness_root, cid)
        process = agys.get(cid)
        meter = dict(files["meter"]) if files.get("meter") else {}
        tx_path = agy_transcript_path(agy_data_dir, cid) if agy_data_dir else None
        tx = agy_transcript(tx_path) if tx_path and os.path.isfile(tx_path) else None
        if tx and tx.get("tokens") is not None and meter.get("estimated_tokens") is None:
            ceiling = meter.get("ceiling_tokens") or 350000
            ratio = round(tx["tokens"] / float(ceiling), 4) if ceiling > 0 else 0.0
            mark = _agy_mark(meter.get("mark"), ratio)
            meter.update({"estimated_tokens": tx["tokens"], "ceiling_tokens": int(ceiling),
                          "ratio": ratio, "pct_context": round(ratio * 100.0, 1),
                          "mark": mark, "zone": mark})
        cwd = meter.get("cwd") or meter.get("workspace")
        repo_hint = meter.get("repo") if isinstance(meter.get("repo"), str) and meter["repo"].startswith("/") else None
        repo = find_repo(repo_hint) or find_repo(cwd)
        repo_name = (os.path.basename(repo) if repo
                     else (os.path.basename(os.path.normpath(cwd)) if cwd
                           else (meter.get("repo") if isinstance(meter.get("repo"), str) and meter["repo"] else None)))
        started = None
        if process and process.get("elapsed") is not None:
            started = now - process["elapsed"]
        elif meter.get("ts_at") is not None:
            started = meter["ts_at"]
        elif tx and tx.get("at") is not None:
            started = tx["at"]
        model = meter.get("model")
        if not model or model == "auto":
            model = (tx or {}).get("model") or (process or {}).get("model") or model
        night = nts.get(os.path.realpath(repo)) if repo else None
        if repo and repo not in questions:
            questions[repo] = open_questions(repo)
        session = dict(files)
        session.update({
            "sid": cid, "host": "agy", "root_exists": harness_exists,
            "process": process, "cwd": cwd, "profile": None, "model": model,
            "meter": meter or None, "chain": None,
            "charter_path": None, "charter": None,
            "repo": repo, "repo_name": repo_name, "started": started,
            "transcript": {"path": tx["path"], "at": tx["at"]} if tx and tx.get("at") is not None else None,
            "agy_transcript": tx, "wake_stop": None, "wake_pending": None, "call_returned": None,
            "ledger_rows": [], "ledger_path": None, "chain_lines": [],
            "stops": [], "night": night,
            "night_pid_alive": (night["pid"] in live_pids) if night and isinstance(night.get("pid"), int) else None,
            "band": _agy_band(meter, usage, files, model=model),
            "open_questions": questions.get(repo, []) if repo else [],
            "seat": None, "helpers": [], "dirty": None,
        })
        out.append(session)
    _link_successors(out, agys)
    return out


def gather(session_root, relay_root, ps_text, now, horizon=6 * 3600, agents=None,
           harness_root=None, agy_data_dir=None):
    """Every session the sources know of, joined: one dict per sid, sorted by sid.

    The universe is the union of the claude processes with a sid, the session
    state directories, the agy processes with a cid, and the harness session
    directories (when `harness_root` is given); `verdict.decide` says which are
    gone. `agents` is `agents_status()`'s object, or None when the tool is
    absent. No git read happens here. Returns `(sessions, meta)`.
    """
    procs = processes(ps_text)
    claudes = {}
    agys = {}
    for row in procs:
        if row["claude"] and row["sid"] and row["sid"] not in claudes:
            claudes[row["sid"]] = row
        elif row["agy"] and row["sid"] and row["sid"] not in agys:
            agys[row["sid"]] = row
    anonymous = sum(1 for row in procs if row["claude"] and not row["sid"])
    anonymous_agys = sum(1 for row in procs if row["agy"] and not row["sid"])
    live_pids = {row["pid"] for row in procs}
    led = ledger(session_root)
    stops = stop_files(session_root)
    nts = nights(relay_root)
    bnd = band(session_root)
    rows = (agents or {}).get("agents") or []
    root_exists = os.path.isdir(session_root)
    questions = {}
    out = []
    seen_sids = set()
    for sid in sorted(set(session_ids(session_root)) | set(claudes)):
        seen_sids.add(sid)
        files = session_dir(session_root, sid)
        process = claudes.get(sid)
        request = files.get("request") or {}
        meter = files.get("meter") or {}
        cwd = request.get("cwd")
        charter_path = files.get("charter_path")
        if not charter_path and process:
            charter_path = newest_charter(cwd, process.get("glob"))
        repo = find_repo(charter_path) or find_repo(cwd)
        repo_name = os.path.basename(repo) if repo else (os.path.basename(os.path.normpath(cwd)) if cwd else None)
        chain = _chain(files, process, request, cwd)
        started = meter.get("started_at")
        if started is None and process and process.get("elapsed") is not None:
            started = now - process["elapsed"]
        transcript = None
        if not _has_stamp_files(files) and files["exists"] and (process or _recent(files, now, horizon)):
            path = (meter.get("transcript") or {}).get("path") or request.get("transcript_path")
            at = transcript_tail(path)
            transcript = {"path": path, "at": at} if at is not None else None
        wake_stop = pending = None
        transcript_path = (meter.get("transcript") or {}).get("path") or request.get("transcript_path")
        if (files.get("activity") or {}).get("tool") == WAKE_TOOL:
            wake_stop = wake_stopped(transcript_path, files["activity"].get("at"))
        elif _ended_after_activity(files):
            pending = wake_pending(transcript_path, files["turn_ended"]["at"])
        returned = None
        activity, ts = files.get("activity") or {}, meter.get("ts_at")
        ended = (files.get("turn_ended") or {}).get("at")
        if activity.get("event") == "PreToolUse" and ts is not None and epoch(activity.get("at")) is not None \
                and abs(activity["at"] - ts) <= CALL_BAND and (ended is None or ended < activity["at"]):
            returned = call_returned(transcript_path, activity["at"], activity.get("tool"))
        night = nts.get(os.path.realpath(repo)) if repo else None
        if repo and repo not in questions:
            questions[repo] = open_questions(repo)
        holds = [{"path": stop_path(session_root, c), "mtime": stops[c]}
                 for c in (ALL_CHAINS, chain) if c and c in stops]
        model = meter.get("model") or request.get("model") or (process or {}).get("model")
        session = dict(files)
        session.update({
            "sid": sid, "host": "claude", "root_exists": root_exists, "process": process, "cwd": cwd,
            "profile": request.get("profile"), "model": model, "chain": chain,
            "charter_path": charter_path, "charter": charter(charter_path) if charter_path else None,
            "repo": repo, "repo_name": repo_name, "started": started, "transcript": transcript, "wake_stop": wake_stop,
            "wake_pending": pending, "call_returned": returned,
            "ledger_rows": led["sessions"].get(sid, []), "ledger_path": led["path"],
            "chain_lines": [c for c in led["chains"] if chain and c["chain"] == chain],
            "stops": holds, "night": night,
            "night_pid_alive": (night["pid"] in live_pids) if night and isinstance(night.get("pid"), int) else None,
            "band": session_band(bnd, sid), "open_questions": questions.get(repo, []) if repo else [],
            "seat": next((r for r in rows if r.get("id") == sid and not r.get("parent")), None),
            "helpers": [r for r in rows if r.get("parent") == sid], "dirty": None,
        })
        out.append(session)
    if harness_root is not None or agys:
        out.extend(_gather_agy(harness_root, agy_data_dir, agys, seen_sids, live_pids, nts, questions, now))
        out.sort(key=lambda s: s["sid"])
    return out, {"anonymous": anonymous, "anonymous_agys": anonymous_agys, "ledger_errors": led["errors"],
                 "agents": agents is not None, "root_exists": root_exists}
