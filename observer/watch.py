"""agentik-observer watch: `status` on a loop, the record its log (observer-r1 section 3.7).

    agentik-observer watch [--every N] [--ticks N] [--ps FILE] [--now ISO]

A foreground process in the owner's own terminal or tmux window, not a command
of the plugin: every N seconds (300 by default) it makes the read `status`
makes, prints its table and footer, and one watch line. No model and no tokens.
On a TTY the screen is cleared before each table; otherwise a blank line
separates the reads. Ctrl-C ends it with one line and exit 0.

The record is the log (section 3.6). The first read appends the baseline, a
session line per live session and a tool line per sighting, as `report` does.
Each later read appends a session line for each live session whose verdict's
name or why changed, a `gone` line for each session that left the live set, and
a tool line for each sighting whose `(tool, what, evidence paths)` the previous
read did not hold, so one session's sighting never hides another's. A `busy`, `idle` or `waiting on a helper` verdict is compared by its name
alone, since its why names the newest stamp, a row or a count that moves while
the session works; any other verdict by its name and its why, and a sighting by
its what, each with its ages (`40 min`, `3 h`) masked, since they move with the
clock alone. `watch` never writes the cursor.

`--ticks N` (stop after N reads), `--ps FILE` (re-read at every read) and
`--now ISO` (the clock starts there and moves `--every` seconds per read) are
test hooks. A first read that fails exits 2 as `status` does; a later one,
whatever it raised, prints one stderr line and the loop goes on.
"""
import re
import sys
import time

from observer import cli, guard, record, report, roots, sources, verdict

sleep = time.sleep
CLEAR = "\x1b[H\x1b[2J"
AGE = re.compile(r"\b\d+ (?:min|h)\b")
NAME_ONLY = ("busy", "idle", "waiting on a helper")
VANISHED = "no process and no state directory carry the sid"


class ReadFailed(Exception):
    """A read that could not be made: the root, `ps` or the record."""


def _same(text):
    """A why or a what with its ages masked."""
    return AGE.sub("N", text or "")


def _verdict_changed(old, new):
    if old is None or old["verdict"] != new["verdict"]:
        return True
    return new["verdict"] not in NAME_ONLY and _same(old["why"]) != _same(new["why"])


def changes(previous, current, sessions, now):
    """The record lines one read adds (ruling 3); pure.

    `previous` and `current` are `(verdicts_by_sid, sightings)` pairs, a verdict
    being the session line the record writes for it; `previous` is None on the
    first read. `sessions` is the current read's sessions, in their order.
    """
    lines_by_sid, sightings = current
    live = [s["sid"] for s in sessions if lines_by_sid[s["sid"]]["verdict"] != "gone"]
    if previous is None:
        return [lines_by_sid[sid] for sid in live] + list(sightings)
    before, seen = previous
    out = [lines_by_sid[sid] for sid in live if _verdict_changed(before.get(sid), lines_by_sid[sid])]
    for sid, old in sorted(before.items()):
        if old["verdict"] == "gone" or sid in live:
            continue
        if sid in lines_by_sid:
            out.append(lines_by_sid[sid])
        else:
            out.append(dict(old, ts=sources.iso(now), verdict="gone", why=VANISHED, level="", evidence=[]))
    held = {_sighting(t) for t in seen}
    out.extend(t for t in sightings if _sighting(t) not in held)
    return out


def _sighting(line):
    """A tool line's key: its tool, its what with the ages masked, and its evidence paths."""
    return line["tool"], _same(line["what"]), tuple(e.get("path") for e in line.get("evidence") or [])


def _lead(previous):
    if sys.stdout.isatty():
        sys.stdout.write(CLEAR)
    elif previous is not None:
        print()


def tick(args, now, previous):
    """One read: the table, the footer and the record's new lines.

    Returns `(verdicts_by_sid, sightings, appended)`, `appended` being the lines
    added to the record; raises ReadFailed, `cli.UsageError`, `guard.GuardError`
    or OSError when the read or the append fails.
    """
    root = roots.session_root()
    if not cli._readable(root):
        raise ReadFailed("the session state root is not readable: %s" % root)
    seen = cli.look(args, now)
    if seen is None:
        raise ReadFailed("the session state root is not readable: %s" % root)
    sessions, verdicts, meta = seen
    live = [s for s in sessions if verdicts[s["sid"]].name != "gone"]
    _lead(previous)
    for line in report.table(live, verdicts, now, meta["agents"]):
        print(line)
    print(cli.footer(live, sessions, now, meta))
    lines_by_sid = {s["sid"]: record.session_line(s, verdicts[s["sid"]], now) for s in sessions}
    sightings = record.sightings(live, verdicts, now)
    appended = changes(previous, (lines_by_sid, sightings), sessions, now)
    record.append(appended)
    return lines_by_sid, sightings, appended


def run(args):
    """The loop: read, print, append, sleep; until `--ticks` reads or Ctrl-C."""
    try:
        start = cli.parse_now(args.now) if args.now is not None else None
    except cli.UsageError as exc:
        print("observer: %s" % exc, file=sys.stderr)
        return 2
    previous, reads, now = None, 0, start
    try:
        while True:
            now = start + reads * args.every if start is not None else time.time()
            try:
                lines_by_sid, sightings, appended = tick(args, now, previous)
            except (ReadFailed, cli.UsageError, guard.GuardError, OSError) as exc:
                reads += 1
                if reads == 1:
                    print("observer: %s" % exc, file=sys.stderr)
                    return 2
                print("watch: read %d failed: %s; next in %d s" % (reads, exc, args.every), file=sys.stderr)
            except Exception as exc:  # a later read never ends the loop (ruling 4)
                reads += 1
                if reads == 1:
                    raise
                print("watch: read %d failed: %s: %s; next in %d s" % (reads, type(exc).__name__, exc, args.every),
                      file=sys.stderr)
            else:
                reads += 1
                previous = (lines_by_sid, sightings)
                print("watch: every %d s; read %d at %s; %d change%s recorded; Ctrl-C stops" % (
                    args.every, reads, verdict.hhmm(now), len(appended), "" if len(appended) == 1 else "s"))
            sys.stdout.flush()
            if args.ticks is not None and reads >= args.ticks:
                return 0
            sleep(args.every)
    except KeyboardInterrupt:
        at = now if start is not None else time.time()
        print("watch: stopped at %s after %d read%s" % (verdict.hhmm(at), reads, "" if reads == 1 else "s"))
        return 0
