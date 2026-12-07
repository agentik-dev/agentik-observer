"""agentik-observer watch: the live screen, the record its log (observer-r1 section 3.7; slice 3).

    agentik-observer watch [--every N] [--ticks N] [--ps FILE] [--now ISO]

A foreground process in the owner's own terminal or tmux window, not a command
of the plugin: every N seconds (60 by default) it makes the read `status` makes
and draws one screen (`screen`, pure): the header (the report's counts, then
`read N · every S s · Ctrl-C stops`), YOU (each owner's move, the line to paste
printed whole on its own line under it), SESSIONS (one line per live session,
the stuck first, `next:` cut to the width), CHANGES (the record lines this run
appended, newest first, at most 8) and TOOLS (one line per distinct sighting). No model
and no tokens. On a TTY the screen is cleared before each draw, the block names
bold, `stuck` red and `waiting on you` yellow; none of it under `NO_COLOR` or on
a pipe, where a blank line separates the reads and the width is 100. Ctrl-C
ends it with one line and exit 0.

The record is the log (section 3.6). The first read appends the baseline, a
session line per live session and a tool line per sighting, as `report` does.
Each later read appends a session line for each live session whose verdict's
name or why changed, a `gone` line for each session that left the live set, and
a tool line for each sighting whose `(tool, what, evidence paths)` the previous
read did not hold, so one session's sighting never hides another's. A `busy`, `idle` or `waiting on a helper` verdict is compared by its name
alone, since its why names the newest stamp, a row or a count that moves while
the session works; any other verdict by its name and its why, and a sighting by
its what, each with its ages (`40 min`, `3 h`) masked, since they move with the
clock alone. `watch` never writes the cursor and never reads the record.

After each read's append it writes `headline.json` (`observer/headline.py`),
the band's facts, with `fresh_s` max(180, 3 x `--every`); a failed write prints
its own stderr line after the screen, so a TTY's clear never wipes it, and the
read still counts, so no record line repeats.

`--ticks N` (stop after N reads), `--ps FILE` (re-read at every read) and
`--now ISO` (the clock starts there and moves `--every` seconds per read) are
test hooks. A first read that fails exits 2 as `status` does; a later one,
whatever it raised, prints one stderr line and the loop goes on.
"""
import os
import re
import shutil
import sys
import threading
import time

from observer import cli, guard, headline, record, report, roots, sources, verdict

sleep = time.sleep
CLEAR = "\x1b[H\x1b[2J"
NAME_ONLY = ("busy", "idle", "waiting on a helper")
VANISHED = "no process and no state directory carry the sid"
BLOCKS = ("YOU", "SESSIONS", "CHANGES", "TOOLS")
QUOTA_BLOCK = "USAGE / QUOTA"
USAGE_REFRESH_TTL = 180
BOLD, RED, YELLOW, RESET = "\x1b[1m", "\x1b[31m", "\x1b[33m", "\x1b[0m"
HUE = {"stuck": RED, "waiting on you": YELLOW}
BAND_HUE = {"reserve": RED, "conserve": YELLOW, "paced": YELLOW}
WIDTH = 100
CHANGES_MAX = 8
WHY_SHORT = 40
ORDER = ("stuck", "limited", "waiting on you", "waiting on a helper", "idle", "busy", "unknown")
ARROW = "\u2192"
DOT = " \u00b7 "
LETTER = re.compile(r"^\(([a-z])\) ")


class ReadFailed(Exception):
    """A read that could not be made: the root, `ps` or the record."""


def _same(text):
    """A why or a what with the ages `verdict.age` wrote masked (`verdict.AGE_RE`), its other text kept."""
    return verdict.AGE_RE.sub("N", text or "")


def _unaged(why):
    """The why without its parenthesised ages, for SESSIONS' short column; a bare age stays."""
    return verdict.AGE_RE.sub(lambda m: "\0" if m.group(0).startswith("(") else m.group(0), why).replace(
        " \0", "").replace("\0", "")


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


# `record.sightings`' meter-lag what, whose minute count grows each read while the meter stays behind:
# one sighting however far behind (the refuter's F3).
METER_LAG = re.compile(r"^(meter\.json )\d+( min behind activity\.json while busy)$")


def _sighting(line):
    """A tool line's key: its tool, its what with the ages and the meter's lag masked, and its evidence paths."""
    what = METER_LAG.sub(r"\1N\2", line["what"] or "")
    return line["tool"], _same(what), tuple(e.get("path") for e in line.get("evidence") or [])


STUCK_LABELS = {
    "a": "stuck: respawn",
    "b": "stuck: open call",
    "c": "stuck: context",
    "d": "stuck: missed wake",
    "e": "stuck: batch",
    "f": "stuck: batch",
}


def named(name, why):
    """The verdict with its plain-English stuck label (`stuck: respawn`) and the why without `(a)`."""
    why = why or ""
    match = LETTER.match(why)
    if match:
        letter = match.group(1)
        if name == "stuck" and letter in STUCK_LABELS:
            return STUCK_LABELS[letter], why[match.end():]
        return "%s (%s)" % (name, letter), why[match.end():]
    return name, why


def _paint(text, hue, color):
    return hue + text + RESET if color and hue else text


def _cut_hue(prefix, word, rest, width, color, hue_map):
    """`prefix + word + rest` cut to `width`, `word` painted via `hue_map` when `color` holds."""
    plain = verdict.cut(prefix + word + rest, width)
    hue = hue_map.get(word.split(" (")[0].split(":", 1)[0].strip())
    if not color or not hue or len(plain) < len(prefix) + len(word.rstrip()):
        return plain
    bare = word.rstrip()
    return plain[:len(prefix)] + _paint(bare, hue, color) + plain[len(prefix) + len(bare):]


def _cut_painted(prefix, word, rest, width, color):
    """`prefix + word + rest` cut to the width, `word` painted by its verdict when it survives the cut."""
    return _cut_hue(prefix, word, rest, width, color, HUE)


def change_lines(appended, previous, names, now, live_count):
    """This read's CHANGES lines, in the record's order (ruling 4); pure.

    The first read (no `previous`) prints one line, the baseline; a later one a
    line per record line it appended: `HH:MM  <name>  <old> → <new>: <why>`,
    `<old> → gone` for a session that left, `tool <tool>: <what>` for a sighting.
    """
    at = verdict.hhmm(now)
    if previous is None:
        return ["baseline at %s: %d session%s" % (at, live_count, "" if live_count == 1 else "s")]
    before = previous[0]
    pad = max([len(n) for n in names.values()] + [0])
    out = []
    for line in appended:
        if line.get("kind") == "tool":
            out.append("%s  tool %s: %s" % (at, line.get("tool"), line.get("what")))
            continue
        sid = (line.get("session") or {}).get("sid") or ""
        repo = (line.get("session") or {}).get("repo")
        name = names.get(sid) or ("%s/%s" % (repo, sid[:8]) if repo else sid[:8])
        old = before.get(sid)
        old_text = named(old["verdict"], old.get("why"))[0] if old else "new"
        new_text, why = named(line["verdict"], line.get("why"))
        tail = "" if line["verdict"] in NAME_ONLY + ("gone",) or not why else ": %s" % why
        out.append("%s  %s  %s %s %s%s" % (at, name.ljust(pad), old_text, ARROW, new_text, tail))
    return out


def _helper_text(session, counts=None):
    parts = []
    csum = report.child_summary_text(counts, include_done=True)
    helpers = session.get("helpers") or []
    if helpers and not csum and not session.get("has_helper_children"):
        first = helpers[0]
        text = "helper: %s, %s turns" % (first.get("what") or first.get("id") or "?", first.get("turns", "?"))
        parts.append(text + (" +%d" % (len(helpers) - 1) if len(helpers) > 1 else ""))
    if csum:
        parts.append("swarm: %s" % csum if session.get("is_swarm_coordinator") else "children: %s" % csum)
    if session.get("host") == "api" and session.get("cost_usd") is not None:
        parts.append("$%.2f" % session["cost_usd"])
    lin = session.get("lineage")
    if lin and lin.get("label"):
        hbase = " (%s)" % lin["handover_name"] if lin.get("handover_name") else ""
        parts.append("%s%s" % (lin["label"], hbase))
    if session.get("host") == "agy" and session.get("parent_cid") is None:
        proc = session.get("process")
        if proc and proc.get("tty"):
            parts.append("tab %s" % proc["tty"])
        elif proc is None:
            parts.append("detached")
    return " \u00b7 ".join(parts)


def screen(sessions, verdict_by_sid, moves, appended, previous, now, meta, width, color):
    """The live screen as lines; pure (slice 3 rulings 1, 4 and 5).

    `sessions` are the live ones, `moves` their owner's moves (each with
    `paste`), `appended` the record lines this read appended, `previous` the
    previous read's `(verdicts_by_sid, sightings)` or None, `meta` holds
    `reads`, `every`, `tools` (the sightings), `quotas`, `all_sessions`, and
    `earlier` (the CHANGES lines of this run's earlier reads, newest first).
    """
    top_sessions, kids_map, counts_map = report.hierarchy(
        sessions, verdict_by_sid, all_sessions=meta.get("all_sessions"), show_all=False,
    )
    all_names = report.names(sessions)
    top_names = report.names(top_sessions)

    def block(title):
        return _paint(title, BOLD, color)

    left = "Observer %s  %d session%s%s%s" % (
        report.clock(now), len(top_sessions), "" if len(top_sessions) == 1 else "s",
        DOT, DOT.join(report.phrases(top_sessions, verdict_by_sid)),
    )
    right = "read %d%severy %d s%sCtrl-C stops" % (meta.get("reads", 1), DOT, meta.get("every", 60), DOT)
    gap = width - len(left) - len(right)
    if gap >= 2:
        out = [left + " " * gap + right]
    else:  # the two sides pass the width: the right goes on the next line, right-aligned (slice 4 ruling 4b)
        out = [left, right.rjust(width)]

    quotas = meta.get("quotas") or []
    if quotas:
        out += ["", block(QUOTA_BLOCK)]
        qpad = max(len(q["label"]) for q in quotas)
        bpad = max(len(q["band"]) for q in quotas)
        for q in quotas:
            qprefix = " %s  " % q["label"].ljust(qpad)
            bword = q["band"].ljust(bpad)
            qrest = "  " + report.fmt_quota_metrics(q)
            out.append(_cut_hue(qprefix, bword, qrest, width, color, BAND_HUE))

    out += ["", block("YOU")]
    you_pad = max([len(n) for n in top_names.values()] + [len(n) for n in all_names.values()] + [0])
    ordered = sorted(moves, key=lambda m: m["rank"])
    if not ordered:
        out.append(" nothing")
    for m in ordered:
        name = top_names.get(m.get("sid")) or all_names.get(m.get("sid")) or m.get("repo") or "?"
        text = m["text"]
        if text.startswith(name):
            text = text[len(name):].lstrip(":").lstrip()
        out.append(verdict.cut(" %s  %s" % (name.ljust(you_pad), text), width))
        if m.get("paste"):
            out.append(" " * (you_pad + 3) + m["paste"])

    out += ["", block("SESSIONS")]
    use_projects = report.has_project_groups(top_sessions)
    if use_projects:
        grouped = report.project_groups(top_sessions, verdict_by_sid, kids_map, counts_map, by_urgency=True)
    else:
        flat = sorted(top_sessions, key=lambda s: (
            ORDER.index(verdict_by_sid[s["sid"]].name)
            if verdict_by_sid[s["sid"]].name in ORDER else len(ORDER),
            top_names[s["sid"]],
        ))
        grouped = [(None, flat)]

    row_items = []
    for proj, members in grouped:
        if proj is not None:
            row_items.append(("project", proj, None, None, None, None))
        for s in members:
            v = verdict_by_sid[s["sid"]]
            word, why = named(v.name, v.why)
            why = _unaged(why)
            helper = _helper_text(s, counts_map.get(s["sid"]))
            if helper:
                why = "%s \u00b7 %s" % (why, helper) if why else helper
            lead_label = (" " + top_names[s["sid"]]) if proj is not None else top_names[s["sid"]]
            row_items.append(("session", s, lead_label, word,
                              "80%" if "past 80%" in v.attributes else "",
                              verdict.cut(why, WHY_SHORT)))
            kids = kids_map.get(s["sid"]) or []
            for idx, c in enumerate(kids):
                conn = report.TREE_LAST if idx == len(kids) - 1 else report.TREE_BRANCH
                cv = verdict_by_sid[c["sid"]]
                cword, cwhy = named(cv.name, cv.why)
                cwhy = _unaged(cwhy)
                if c.get("cost_usd") is not None:
                    cost_str = "$%.2f" % c["cost_usd"]
                    cwhy = "%s \u00b7 %s" % (cost_str, cwhy) if cwhy else cost_str
                indent = "   " if proj is not None else "  "
                clabel = "%s%s %s" % (indent, conn, report._child_label(c))
                row_items.append(("child", c, clabel, cword,
                                  "80%" if "past 80%" in cv.attributes else "",
                                  verdict.cut(cwhy, WHY_SHORT)))

    data_rows = [r for r in row_items if r[0] in ("session", "child")]
    sess_rows = [r for r in data_rows if r[0] == "session"]
    npad = max([len(r[2]) for r in (sess_rows or data_rows)] + [0])
    vpad = max([len(r[3]) for r in data_rows] + [0])
    wpad = max([len(r[5]) for r in data_rows] + [0])
    pct_col = any(r[4] for r in data_rows)
    for kind, obj, lead_label, word, pct, why in row_items:
        if kind == "project":
            out.append(_paint(" [%s]" % obj, BOLD, color))
            continue
        next_act = (obj.get("charter") or {}).get("next_act")
        gtxt = report.gate_text(obj.get("gate_jobs")) if kind == "session" else ""
        body = "%s  %s" % (why, gtxt) if (why and gtxt) else (why or gtxt)
        pad_body = body.ljust(wpad) if next_act else body
        rest = ("  %-3s" % pct if pct_col else "") + "  " + pad_body
        if next_act:
            rest += "  next: %s" % next_act
        out.append(_cut_painted(" %s  " % lead_label.ljust(npad), word.ljust(vpad), rest.rstrip(), width, color))
    if not data_rows:
        out.append(" none")

    out += ["", block("CHANGES")]
    feed = (list(reversed(change_lines(appended, previous, all_names, now, len(top_sessions))))
            + list(meta.get("earlier") or []))
    out += [verdict.cut(" " + line, width) for line in feed[:CHANGES_MAX]] or [" none"]

    out += ["", block("TOOLS")]
    tools = meta.get("tools") or []
    out += [verdict.cut(" " + text, width) for text in report.tool_texts(tools)] or [" none"]
    return out


def width():
    """The terminal's columns on a TTY; 100 on a pipe."""
    return shutil.get_terminal_size((WIDTH, 24)).columns if sys.stdout.isatty() else WIDTH


def color():
    """Escapes on a TTY only, and never under NO_COLOR."""
    return sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def _lead(previous):
    """A read's lead: the screen cleared where `color()` holds, else a blank line between reads."""
    if color():
        sys.stdout.write(CLEAR)
    elif previous is not None:
        print()


def maybe_refresh_usage(args, harness_root, now, run_state):
    """Spawn a non-blocking daemon refresh of stale `agy-usage.json` (`> 180s`) during live `watch`."""
    live_mode = (
        (getattr(args, "ticks", None) is None and getattr(args, "ps", None) is None)
        or os.environ.get("AGENTIK_OBSERVER_REFRESH_USAGE") == "1"
    )
    if not live_mode or not harness_root or not os.path.isdir(harness_root):
        return False
    prev_thread = run_state.get("refresh_thread")
    if prev_thread is not None and prev_thread.is_alive():
        return False
    last_at = run_state.get("last_refresh_at")
    if last_at is not None and now - last_at < USAGE_REFRESH_TTL:
        return False
    usage = sources.agy_usage(harness_root, observer_root=roots.observer_root())
    if usage is not None and usage.get("mtime") is not None and now - usage["mtime"] <= USAGE_REFRESH_TTL:
        return False
    run_state["last_refresh_at"] = now

    def _bg():
        try:
            sources.refresh_agy_usage(harness_root)
        except Exception:
            pass

    thread = threading.Thread(target=_bg, daemon=True)
    run_state["refresh_thread"] = thread
    thread.start()
    return True


def tick(args, now, previous, run=None):
    """One read: the screen and the record's new lines.

    `run` holds the run's state the screen shows: `reads` (this read's number),
    `every` and `earlier` (the CHANGES lines of the earlier reads, newest first;
    this read's are put in front). Returns `(verdicts_by_sid, sightings,
    appended)`, `appended` being the lines added to the record; raises
    ReadFailed, `cli.UsageError`, `guard.GuardError` or OSError when the read or
    the append fails.
    """
    run = run if run is not None else {"reads": 1, "every": getattr(args, "every", 60), "earlier": []}
    root = roots.session_root()
    harness_root = roots.harness_root()
    if not cli._readable(root) and not cli._readable(harness_root):
        raise ReadFailed("the session state root is not readable: %s" % root)
    maybe_refresh_usage(args, harness_root, now, run)
    seen = cli.look(args, now)
    if seen is None:
        raise ReadFailed("the session state root is not readable: %s" % root)
    sessions, verdicts, meta = seen
    live = [s for s in sessions if verdicts[s["sid"]].name != "gone"]
    top_all, _all_kids, _all_counts = report.hierarchy(sessions, verdicts, all_sessions=sessions, show_all=True)
    top_live, _kids, _counts = report.hierarchy(live, verdicts, all_sessions=sessions)
    lines_by_sid = {s["sid"]: record.session_line(s, verdicts[s["sid"]], now) for s in top_all}
    sightings = record.sightings(live, verdicts, now)
    appended = changes(previous, (lines_by_sid, sightings), top_all, now)
    record.append(appended)
    moves = cli._moves(live, verdicts, now)
    failed = None
    try:  # after the append; its own error line, so the read still counts (slice 5 ruling 1b, F8)
        headline.write(headline.facts(top_live, verdicts, moves, now, "watch", headline.watch_fresh_s(run["every"])))
    except Exception as exc:
        failed = "watch: headline.json was not written: %s" % exc
    shown = dict(run, tools=sightings, quotas=meta.get("quotas") or [], all_sessions=sessions)
    _lead(previous)
    for line in screen(live, verdicts, moves, appended, previous, now, shown, width(), color()):
        print(line)
    if failed:  # after the screen, so a TTY's clear never wipes it (slice-5 review F1)
        sys.stdout.flush()
        print(failed, file=sys.stderr)
    names = report.names(live)
    run["earlier"] = (list(reversed(change_lines(appended, previous, names, now, len(top_live))))
                      + list(run.get("earlier") or []))[:CHANGES_MAX]
    return lines_by_sid, sightings, appended


def run(args):
    """The loop: read, print, append, sleep; until `--ticks` reads or Ctrl-C."""
    try:
        start = cli.parse_now(args.now) if args.now is not None else None
    except cli.UsageError as exc:
        print("observer: %s" % exc, file=sys.stderr)
        return 2
    previous, reads, now = None, 0, start
    run = {"reads": 1, "every": args.every, "earlier": []}
    try:
        while True:
            now = start + reads * args.every if start is not None else time.time()
            run["reads"] = reads + 1
            try:
                lines_by_sid, sightings, appended = tick(args, now, previous, run)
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
            sys.stdout.flush()
            if args.ticks is not None and reads >= args.ticks:
                return 0
            sleep(args.every)
    except KeyboardInterrupt:
        at = now if start is not None else time.time()
        print("watch: stopped at %s after %d read%s" % (verdict.hhmm(at), reads, "" if reads == 1 else "s"))
        return 0
