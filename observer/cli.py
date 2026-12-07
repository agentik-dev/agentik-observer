"""agentik-observer: the command line (observer-r1 section 3.1).

    agentik-observer [--version] <verb> [options]

The verbs are `status`, `report`, `watch`, `inspect`, `findings` and `doctor`; `watch`
lives in `observer/watch.py`. Exit codes report the task, not the sessions'
states: 0 done, 1 a check said no, 2 usage or an unreadable state root.

`status`, `report` and `watch` take two test hooks, `--ps <file>` (a saved `ps
-axo pid,ppid,etime,command` listing in place of running `ps`) and `--now <iso>`
(the clock); without them the CLI runs `ps` through the guard and reads the
clock. `watch` takes a third, `--ticks N`, which stops it after N reads.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys
import time

from observer import __version__, cursor, guard, headline, record, report, resources, roots, sources, verdict

PROG = "agentik-observer"
VERBS = ("status", "report", "watch", "inspect", "findings", "doctor")
AGENTS = "agentik-agents"


def _every(value):
    try:
        n = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("not a whole number of seconds: %r" % value)
    if n < 1:
        raise argparse.ArgumentTypeError("at least 1 second: %r" % value)
    return n


def _ticks(value):
    try:
        n = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("not a whole number of reads: %r" % value)
    if n < 1:
        raise argparse.ArgumentTypeError("at least 1 read: %r" % value)
    return n


def _hooks(parser):
    parser.add_argument("--ps", metavar="FILE",
                        help="test hook: read this saved `ps -axo pid,ppid,etime,command` listing "
                             "instead of running ps")
    parser.add_argument("--now", metavar="ISO",
                        help="test hook: the clock, an ISO 8601 time (2026-10-16T12:00:00Z), "
                             "instead of the system's")
    parser.add_argument("--agents-root", metavar="DIR",
                        help="override the agentik-agents state directory")


def build_parser():
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="A lightweight watcher over open Claude Code and Antigravity sessions: what each did, "
                    "what it waits on, and whether it is stuck. It reads; it never acts "
                    "on a watched session.")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    sub = parser.add_subparsers(dest="verb", metavar="<verb>")

    status = sub.add_parser("status", help="one read: a row per live session, its verdict and evidence",
                            description="One read: a table with one row per live session, its "
                                        "verdict and evidence, helpers under their seat. Writes nothing.")
    status.add_argument("--json", action="store_true", help="the same facts as JSON")
    status.add_argument("--all", action="store_true", help="every session in the state root, the gone ones too")
    status.add_argument("--collapsed", action="store_true",
                        help="collapse child subagent and worker trees unless a child needs attention")
    _hooks(status)

    report = sub.add_parser("report", help="the twelve-line read, your moves first",
                            description="The twelve-line read, the owner's moves first; moves the "
                                        "last-look cursor unless --peek, and appends one session "
                                        "line per session and one tool line per sighting to the record.")
    report.add_argument("--peek", action="store_true", help="read without moving the cursor")
    report.add_argument("--since", metavar="T", help="override the cursor once: 3h, 90m, 14:00 or an ISO time")
    report.add_argument("--json", action="store_true", help="the same facts as one JSON object")
    _hooks(report)

    watch = sub.add_parser("watch", help="redraw the live screen every N seconds; record a verdict's change",
                           description="A foreground process in your own terminal: redraws the live "
                                       "screen (the headline, YOU with each line to paste, SESSIONS, "
                                       "CHANGES, TOOLS) every N seconds and appends to the record whenever a verdict "
                                       "changes, a session leaves or a new tool sighting appears; "
                                       "never moves the cursor. Ctrl-C stops it. With --now the clock "
                                       "starts there and moves N seconds per read; --ps is re-read "
                                       "at every read.")
    watch.add_argument("--every", metavar="N", type=_every, default=60,
                       help="seconds between redraws (default 60)")
    watch.add_argument("--ticks", metavar="N", type=_ticks,
                       help="test hook: stop after N reads instead of running until Ctrl-C")
    watch.add_argument("--collapsed", action="store_true",
                       help="start with child subagent and worker trees collapsed")
    _hooks(watch)

    inspect_p = sub.add_parser("inspect", help="one read: full untruncated diagnostic block for matching sessions",
                               description="One read: full untruncated details for sessions matching a sid "
                                           "prefix, worker name, or repo name. Writes nothing.")
    inspect_p.add_argument("target", help="sid prefix, worker name, or repo name")
    inspect_p.add_argument("--all", action="store_true", help="include gone sessions too")
    inspect_p.add_argument("--json", action="store_true", help="the same facts as JSON")
    _hooks(inspect_p)

    findings = sub.add_parser("findings", help="the tool lines of the record, for agentik-hq",
                              description="The record's tool lines: each sighting of a tool the "
                                          "observer reads misbehaving, one line per sighting. Writes nothing.")
    findings.add_argument("--json", action="store_true", help="the lines as JSON")
    findings.add_argument("--since", metavar="T", help="from a time: 3h, 90m, 14:00 or an ISO time")

    doctor = sub.add_parser("doctor", help="the state roots it can read and the tools it finds",
                            description="The state roots it can read, the tools it finds and the "
                                        "config path it resolved. Writes nothing. Exits 0 when the "
                                        "session state root is readable, 2 when it is not.")
    doctor.add_argument("--json", action="store_true", help="the same facts as JSON")
    doctor.add_argument("--agents-root", metavar="DIR",
                        help="override the agentik-agents state directory")
    return parser


def config_path():
    """`${XDG_CONFIG_HOME:-~/.config}/agentik/observer/config.yaml` (observer-r1 section 4)."""
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(os.path.expanduser(base), "agentik", "observer", "config.yaml")


def _readable(path):
    if not os.path.isdir(path) or not os.access(path, os.R_OK | os.X_OK):
        return False
    try:
        os.listdir(path)
    except OSError:
        return False
    return True


def _count_dirs(path):
    """The folders directly under path; 0 when it is absent or unreadable."""
    try:
        with os.scandir(path) as entries:
            return sum(1 for entry in entries if entry.is_dir())
    except OSError:
        return 0


def _creatable(path):
    """Whether path is a writable folder, or its nearest existing parent is."""
    probe = path
    while not os.path.exists(probe):
        parent = os.path.dirname(probe)
        if parent == probe:
            return False
        probe = parent
    return os.path.isdir(probe) and os.access(probe, os.W_OK | os.X_OK)


def _read_root(resolved, child):
    path, how = resolved
    readable = _readable(path)
    return {"path": path, "found_by": how, "exists": os.path.exists(path), "readable": readable,
            child: _count_dirs(os.path.join(path, child)) if readable else 0}


def doctor_facts():
    session = _read_root(roots.resolve_session(), "sessions")
    relay = _read_root(roots.resolve_relay(), "nights")
    harness = _read_root(roots.resolve_harness(), "sessions")
    observer_path, observer_how = roots.resolve_observer()
    agents = shutil.which(AGENTS)
    config = config_path()
    return {
        "version": __version__,
        "ok": session["readable"] or harness["readable"],
        "session": session,
        "relay": relay,
        "harness": harness,
        "observer": {"path": observer_path, "found_by": observer_how,
                     "exists": os.path.isdir(observer_path),
                     "writable": _creatable(observer_path)},
        "agents": {"name": AGENTS, "on_path": agents is not None, "path": agents},
        "config": {"path": config, "exists": os.path.isfile(config)},
    }


def _how(found_by):
    """How a root was found, shown when it was not by its agentik name."""
    return " (%s)" % found_by if found_by in (roots.BY_ENV, roots.BY_OLD_NAME) else ""


def _root_state(facts, child):
    if not facts["exists"]:
        state = "absent"
    elif not facts["readable"]:
        state = "unreadable"
    else:
        state = "readable, %d %s" % (facts[child], child)
    return state + _how(facts["found_by"])


def _tilde(path):
    """A path under the home folder as `~/...`, for the table; JSON keeps it whole."""
    home = os.path.expanduser("~")
    if home not in ("", "/", "~") and (path == home or path.startswith(home + os.sep)):
        return "~" + path[len(home):]
    return path


def doctor_table(facts):
    observer = facts["observer"]
    if observer["exists"]:
        observer_state = "writable" if observer["writable"] else "not writable"
    else:
        observer_state = "absent, creatable" if observer["writable"] else "absent, not creatable"
    agents = facts["agents"]
    config = facts["config"]
    rows = [
        ("root", "state", "path"),
        ("session", _root_state(facts["session"], "sessions"), facts["session"]["path"]),
        ("relay", _root_state(facts["relay"], "nights"), facts["relay"]["path"]),
        ("harness", _root_state(facts["harness"], "sessions"), facts["harness"]["path"]),
        ("observer", observer_state + _how(observer["found_by"]), observer["path"]),
        ("agents", "on PATH" if agents["on_path"] else "not on PATH: helpers as a count",
         agents["path"] or agents["name"]),
        ("config", "present, read in a later slice" if config["exists"] else "absent: the defaults",
         config["path"]),
    ]
    widths = [max(len(row[i]) for row in rows) for i in range(2)]
    lines = ["%s %s" % (PROG, facts["version"])]
    for name, state, path in rows:
        lines.append("%-*s  %-*s  %s" % (widths[0], name, widths[1], state, _tilde(path)))
    if facts["ok"]:
        if facts["session"]["readable"]:
            lines.append("doctor: ok, the session state root is readable")
        else:
            lines.append("doctor: ok, the harness state root is readable")
    return "\n".join(lines)


def doctor(args):
    facts = doctor_facts()
    if args.json:
        print(json.dumps(facts, indent=2, sort_keys=True))
    else:
        print(doctor_table(facts))
    if not facts["ok"]:
        print("doctor: the session state root is not readable: %s" % facts["session"]["path"],
              file=sys.stderr)
        return 2
    return 0


class UsageError(Exception):
    """A value the user gave that the verb cannot read; exit 2."""


def parse_now(value):
    """`--now`'s ISO time as an epoch; the system clock without it."""
    if value is None:
        return time.time()
    at = sources.parse_iso(value)
    if at is None:
        raise UsageError("--now: not an ISO 8601 time: %r" % value)
    return at


RELATIVE = re.compile(r"^(\d+)\s*([mhd])$")


def parse_since(value, now):
    """`--since`: `3h`, `90m`, `2d` before now; `14:00`, the last such local time; or an ISO time."""
    match = RELATIVE.match(value.strip())
    if match:
        return now - int(match.group(1)) * {"m": 60, "h": 3600, "d": 86400}[match.group(2)]
    clock = re.match(r"^(\d{1,2}):(\d{2})$", value.strip())
    if clock:
        hour, minute = int(clock.group(1)), int(clock.group(2))
        if hour > 23 or minute > 59:
            raise UsageError("--since: not a time of day: %r" % value)
        today = datetime.datetime.fromtimestamp(now).replace(hour=hour, minute=minute, second=0, microsecond=0)
        at = today.timestamp()
        return at - 86400 if at > now else at
    at = sources.parse_iso(value)
    if at is None:
        raise UsageError("--since: not 3h, 90m, 14:00 or an ISO time: %r" % value)
    return at


def _ps_text(args):
    if args.ps is None:
        return sources.ps_listing()
    try:
        with open(args.ps, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError as exc:
        raise UsageError("--ps: cannot read %s: %s" % (args.ps, exc.strerror or exc))


def look(args, now):
    """One read of every source: (sessions, verdicts by sid, meta); None when no session root is readable."""
    session_root = roots.session_root()
    harness_root = roots.harness_root()
    agents_root = roots.agents_root(getattr(args, "agents_root", None))
    if not _readable(session_root) and not _readable(harness_root):
        print("observer: the session state root is not readable: %s" % session_root, file=sys.stderr)
        return None
    cfg = verdict.config()
    ps_text = _ps_text(args)
    agents = sources.agents_status(cfg["quiet"] // 60)
    sessions, meta = sources.gather(
        session_root, roots.relay_root(), ps_text, now, cfg["horizon"], agents,
        harness_root=harness_root, agy_data_dir=roots.agy_data_dir(),
        agents_root=agents_root, allow_lsof=(args.ps is None),
    )
    dirty = {}
    for s in sessions:
        if s.get("repo"):
            if s["repo"] not in dirty:
                dirty[s["repo"]] = sources.git_dirty(s["repo"])
            s["dirty"] = dirty[s["repo"]]

    by_sid = {s["sid"]: s for s in sessions}
    verdicts = {}
    for s in sessions:
        if s.get("parent_cid") is not None:
            verdicts[s["sid"]] = verdict.decide(s, now, cfg)
    for s in sessions:
        if s.get("parent_cid") is None:
            continue
        cv = verdicts[s["sid"]]
        if cv.name == "gone":
            continue
        anc = report._top_ancestor(s, by_sid)
        parent = by_sid.get(anc) if anc else None
        if parent is not None:
            parent["has_active_children"] = True
            if cv.name in ("busy", "waiting on a helper", "stuck", "waiting on you"):
                parent["working_children_count"] = (parent.get("working_children_count") or 0) + 1
    for s in sessions:
        if s["sid"] not in verdicts:
            verdicts[s["sid"]] = verdict.decide(s, now, cfg)
    for s in sessions:
        pcid = s.get("parent_cid")
        if pcid is None or s.get("worker_role") != "subagent" or s.get("process") is not None:
            continue
        if verdicts[s["sid"]].name == "gone":
            continue
        anc = report._top_ancestor(s, by_sid)
        parent = by_sid.get(anc) if anc else by_sid.get(pcid)
        if parent is not None and verdicts[parent["sid"]].name == "gone":
            s["parent_gone"] = True
            verdicts[s["sid"]] = verdict.decide(s, now, cfg)

    meta["quotas"] = sources.quotas(harness_root, roots.session_roots(), now,
                                    observer_root=roots.observer_root(),
                                    agents_root=agents_root, agents_data=agents)
    meta["resources"] = resources.snapshot(now, sessions=sessions, allow_bg=False) if args.ps is None else None
    return sessions, verdicts, meta


def _moves(live, verdicts, now=None, copy_safe=False):
    top_live, _kids, _counts = report.hierarchy(live, verdicts)
    top_names = report.names(top_live)
    all_names = report.names(live)
    out = []
    for s in live:
        label = top_names.get(s["sid"]) or all_names.get(s["sid"])
        out.extend(verdict.moves(s, verdicts[s["sid"]], label, now))
    return out + verdict.question_moves(top_live, copy_safe=copy_safe)


def footer(live, sessions, now, meta):
    """`status`'s last line, which `watch` prints under each table too."""
    text = "status: %d live of %d known at %s; %d claude process%s without a sid" % (
        len(live), len(sessions), report.clock(now), meta["anonymous"], "" if meta["anonymous"] == 1 else "es")
    agys = meta.get("anonymous_agys") or 0
    if agys:
        text += "; %d agy process%s without a cid" % (agys, "" if agys == 1 else "es")
    augs = meta.get("anonymous_auggies") or 0
    if augs:
        text += "; %d auggie process%s without a sid" % (augs, "" if augs == 1 else "es")
    return text


def status(args):
    try:
        now = parse_now(args.now)
        seen = look(args, now)
    except UsageError as exc:
        print("observer: %s" % exc, file=sys.stderr)
        return 2
    if seen is None:
        return 2
    sessions, verdicts, meta = seen
    live = [s for s in sessions if verdicts[s["sid"]].name != "gone"]
    top_all, _all_kids, _all_counts = report.hierarchy(sessions, verdicts, all_sessions=sessions, show_all=True)
    top_live, _live_kids, _live_counts = report.hierarchy(live, verdicts, all_sessions=sessions)
    shown = sessions if args.all else live
    top_shown, kids_map, counts_map = report.hierarchy(
        shown, verdicts, all_sessions=sessions, show_all=args.all,
    )
    if args.json:
        all_moves = _moves(live, verdicts, now) + resources.resource_moves(meta.get("resources"))
        out = {"now": sources.iso(now),
               "quotas": meta.get("quotas") or [],
               "resources": meta.get("resources"),
               "gate_jobs": meta.get("gate_jobs") or [],
               "projects": report.projects_json(top_shown, verdicts, kids_map, counts_map),
               "sessions": [report.session_json(s, verdicts[s["sid"]], now,
                                                children=kids_map.get(s["sid"]),
                                                verdict_by_sid=verdicts,
                                                child_counts_val=counts_map.get(s["sid"]))
                            for s in top_shown],
               "moves": [{k: m[k] for k in m if k != "paste"}  # status --json unchanged (slice 3 ruling 2)
                         for m in sorted(all_moves, key=lambda m: m["rank"])],
               "tools": record.sightings(live, verdicts, now),
               "known": len(top_all), "anonymous_claudes": meta["anonymous"],
               "anonymous_agys": meta.get("anonymous_agys", 0), "agents": meta["agents"]}
        print(json.dumps(out, indent=2, sort_keys=True))
        return 0
    use_color = sys.stdout.isatty() and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb"
    for line in report.table(shown, verdicts, now, meta["agents"], all_sessions=sessions,
                             show_all=args.all, collapsed=getattr(args, "collapsed", False),
                             color=use_color):
        print(line)
    print(footer(top_live, top_all, now, meta))
    return 0


def report_verb(args):
    try:
        now = parse_now(args.now)
        override = parse_since(args.since, now) if args.since else None
        seen = look(args, now)
    except UsageError as exc:
        print("observer: %s" % exc, file=sys.stderr)
        return 2
    if seen is None:
        return 2
    sessions, verdicts, meta = seen
    live = [s for s in sessions if verdicts[s["sid"]].name != "gone"]
    top_live, _kids, _counts = report.hierarchy(live, verdicts, all_sessions=sessions)
    last = cursor.read()
    logs = {}
    for s in live:
        at, entry = cursor.since(last, s)
        s["seen"] = entry
        s["since"] = override if override is not None else at
        if s.get("repo"):
            key = (s["repo"], s["since"])
            if key not in logs:
                logs[key] = sources.git_log_since(s["repo"], s["since"])
            s["commits"] = logs[key]
    since = override if override is not None else last.get("at")
    moves = _moves(live, verdicts, now)
    tools = record.sightings(live, verdicts, now)
    quotas = meta.get("quotas") or ()
    if args.json:
        print(json.dumps(report.render_json(live, verdicts, moves, since, now, tools,
                                            quotas=quotas, all_sessions=sessions),
                         indent=2, sort_keys=True))
    else:
        for line in report.lines(live, verdicts, moves, since, now, tools, quotas=quotas):
            print(line)
    code = 0
    try:  # every run, --peek included; a fresh file keeps its fresh_s, whoever wrote it (ruling 1b; review F2)
        headline.write(headline.facts(top_live, verdicts, moves, now, "report", headline.report_fresh_s(now)))
    except (guard.GuardError, OSError, ValueError) as exc:
        print("observer: headline.json was not written: %s" % exc, file=sys.stderr)
        code = 2
    try:
        record.append([record.session_line(s, verdicts[s["sid"]], now) for s in top_live] + tools)
        if not args.peek:
            per = {}
            for s in top_live:
                charter = s.get("charter") or {}
                commits = s.get("commits") or []
                old = s.get("seen") or {}
                per[s["sid"]] = {"done": charter.get("done"), "next": charter.get("next_act"),
                                 "commit": commits[0][0] if commits else old.get("commit")}
            cursor.write(now, per)
    except (guard.GuardError, OSError) as exc:
        print("observer: the record or the cursor was not written: %s" % exc, file=sys.stderr)
        return 2
    return code


def _matches_target(s, query):
    q = query.strip().lower()
    if not q:
        return False
    sid = (s.get("sid") or "").lower()
    if sid.startswith(q):
        return True
    q_worker = q.lstrip("@")
    wname = (s.get("worker_name") or "").lower()
    if wname and (wname == q_worker or wname.startswith(q_worker)):
        return True
    rname = (s.get("repo_name") or "").lower()
    return bool(rname and rname == q)


def inspect_cmd(args):
    query = (args.target or "").strip()
    if not query:
        print("observer: inspect: target must not be empty", file=sys.stderr)
        return 2
    try:
        now = parse_now(args.now)
        seen = look(args, now)
    except UsageError as exc:
        print("observer: %s" % exc, file=sys.stderr)
        return 2
    if seen is None:
        return 2
    sessions, verdicts, _meta = seen
    live = [s for s in sessions if verdicts[s["sid"]].name != "gone"]
    pool = sessions if args.all else live
    matches = [s for s in pool if _matches_target(s, query)]
    _top, kids_map, counts_map = report.hierarchy(
        pool, verdicts, all_sessions=sessions, show_all=args.all,
    )
    all_names = report.names(pool)
    moves_by_sid = {}
    for s in matches:
        smoves = verdict.moves(s, verdicts[s["sid"]], all_names.get(s["sid"]), now)
        if s.get("open_questions") and s.get("parent_cid") is None:
            smoves.extend(verdict.question_moves([s], copy_safe=True))
        moves_by_sid[s["sid"]] = smoves

    if args.json:
        print(json.dumps(
            report.inspect_json(matches, verdicts, kids_map, counts_map, moves_by_sid, query, now),
            indent=2, sort_keys=True,
        ))
        return 0 if matches else 1

    if not matches:
        gone_matches = [s for s in sessions if verdicts[s["sid"]].name == "gone" and _matches_target(s, query)]
        if gone_matches and not args.all:
            print("inspect: no live session matched %r (%d gone; pass --all to include)" % (
                query, len(gone_matches)), file=sys.stderr)
        else:
            print("inspect: no session matched %r" % query, file=sys.stderr)
        return 1

    for line in report.inspect_lines(matches, verdicts, kids_map, moves_by_sid, now):
        print(line)
    return 0


def findings(args):
    try:
        since = parse_since(args.since, time.time()) if args.since else None
    except UsageError as exc:
        print("observer: %s" % exc, file=sys.stderr)
        return 2
    rows = record.read(since=since, kind="tool")
    if args.json:
        print(json.dumps(rows, indent=2, sort_keys=True))
        return 0
    if not rows:
        print("findings: none in %s" % record.path())
        return 0
    for row in rows:
        paths = ", ".join(e.get("path") or "?" for e in row.get("evidence") or [])
        print("%s %s: %s (%s)" % (row.get("ts"), row.get("tool"), row.get("what"), paths))
    return 0


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.verb is None:
        parser.print_usage(sys.stderr)
        print("%s: a verb is needed: %s" % (PROG, ", ".join(VERBS)), file=sys.stderr)
        return 2
    if args.verb == "doctor":
        return doctor(args)
    if args.verb == "status":
        return status(args)
    if args.verb == "report":
        return report_verb(args)
    if args.verb == "inspect":
        return inspect_cmd(args)
    if args.verb == "findings":
        return findings(args)
    from observer import watch  # here, not at the top: watch reads through this module
    return watch.run(args)


if __name__ == "__main__":
    sys.exit(main())
