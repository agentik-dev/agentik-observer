"""agentik-observer: the command line (observer-r1 section 3.1).

    agentik-observer [--version] <verb> [options]

The verbs are `status`, `report`, `watch`, `findings` and `doctor`. In this
slice only `doctor` works; the other four print that they are not in this slice
and exit 2. Exit codes report the task: 0 done, 1 a check said no, 2 usage or an
unreadable state root.
"""
import argparse
import json
import os
import shutil
import sys

from observer import __version__, roots

PROG = "agentik-observer"
VERBS = ("status", "report", "watch", "findings", "doctor")
STUB = "observer: %s: not in this slice"
AGENTS = "agentik-agents"


def _every(value):
    try:
        n = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("not a whole number of seconds: %r" % value)
    if n < 1:
        raise argparse.ArgumentTypeError("at least 1 second: %r" % value)
    return n


def build_parser():
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="A lightweight watcher over open Claude Code sessions: what each did, "
                    "what it waits on, and whether it is stuck. It reads; it never acts "
                    "on a watched session.")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    sub = parser.add_subparsers(dest="verb", metavar="<verb>")

    status = sub.add_parser("status", help="one read: a row per live session, its verdict and evidence",
                            description="One read: a table with one row per live session, its "
                                        "verdict and evidence, helpers under their seat. Writes nothing.")
    status.add_argument("--json", action="store_true", help="the same facts as JSON")
    status.add_argument("--all", action="store_true", help="every session in the state root, the gone ones too")

    report = sub.add_parser("report", help="the twelve-line read, your moves first",
                            description="The twelve-line read, the owner's moves first; moves the "
                                        "last-look cursor unless --peek.")
    report.add_argument("--peek", action="store_true", help="read without moving the cursor")
    report.add_argument("--since", metavar="T", help="override the cursor once: 3h, or 14:00")
    report.add_argument("--json", action="store_true", help="the same facts as one JSON object")
    report.add_argument("--strict", action="store_true", help="exit 1 when a session is stuck")

    watch = sub.add_parser("watch", help="redraw status every N seconds; log a report on a change",
                           description="A foreground process: redraws status every N seconds and "
                                       "appends a report to its log whenever a verdict changes.")
    watch.add_argument("--every", metavar="N", type=_every, default=300,
                       help="seconds between redraws (default 300)")

    findings = sub.add_parser("findings", help="the tool-defect ledger for agentik-hq",
                              description="The defects the observer saw in the tools it reads, "
                                          "deduplicated; --clear removes one.")
    findings.add_argument("--json", action="store_true", help="the ledger as JSON")
    findings.add_argument("--clear", metavar="ID", help="remove the finding with this id")

    doctor = sub.add_parser("doctor", help="the state roots it can read and the tools it finds",
                            description="The state roots it can read, the tools it finds and the "
                                        "config path it resolved. Writes nothing. Exits 0 when the "
                                        "session state root is readable, 2 when it is not.")
    doctor.add_argument("--json", action="store_true", help="the same facts as JSON")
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
    observer_path, observer_how = roots.resolve_observer()
    agents = shutil.which(AGENTS)
    config = config_path()
    return {
        "version": __version__,
        "ok": session["readable"],
        "session": session,
        "relay": relay,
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
        lines.append("doctor: ok, the session state root is readable")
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


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.verb is None:
        parser.print_usage(sys.stderr)
        print("%s: a verb is needed: %s" % (PROG, ", ".join(VERBS)), file=sys.stderr)
        return 2
    if args.verb == "doctor":
        return doctor(args)
    print(STUB % args.verb, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
