"""The report and the status table (observer-r1 sections 3.1 and 3.5).

`lines` gives the hand-run shape, at most twelve lines: the headline, the
owner's moves (the You lines), one line per session, and the Tools line. One move
per You line, the most urgent first (stuck, limited, waiting on you, an open
question), at most four, or every move that is stuck, limited or waiting on you
when those are more, as many as the twelve lines leave room for (seven beside the
fold line when the sessions pass one line); the rest fold into one line, from the
bottom of the rank. Session lines fold from the least urgent: the busy ones into
one line, then the idle ones, then those waiting on a helper; a session that is
stuck, limited or waiting on you keeps its own line, and when those alone pass
the cap the block's last line is `+N more in status`, a line of its own. Under
each You line whose move has a paste, one more line holds it whole: two spaces
and the line to feed in; the cap counts the pair as one.

Every function here is pure: the sessions come from `sources.gather` with the
CLI's git reads attached (`commits`, `since`, `seen`), the verdicts from
`verdict.decide`.
"""
import re
import time

from observer import sources, verdict as verdicts

CAP = 12
YOU_MAX = 4
YOU_CUT = 120  # the whole You line, `You: ` in it (slice 4 ruling 2h)
PASTE_INDENT = "  "
NOTHING_STUCK = "nothing stuck"
SUBJECT_CUT = 80
FOLD = ("busy", "idle", "waiting on a helper")
URGENCY = ("stuck", "limited", "waiting on you", "unknown", "waiting on a helper", "idle", "busy", "gone")
PHRASE = {"stuck": "%d stuck", "limited": "%d limited", "waiting on you": ("%d waits on you", "%d wait on you"),
          "unknown": "%d unknown", "waiting on a helper": ("%d waits on a helper", "%d wait on a helper"),
          "idle": "%d idle", "busy": "%d busy", "gone": "%d gone"}


def names(sessions):
    """Each session's label: its repo's name, with the sid's first 8 when the name repeats."""
    counts = {}
    for s in sessions:
        base = s.get("repo_name") or s["sid"][:8]
        counts[base] = counts.get(base, 0) + 1
    out = {}
    for s in sessions:
        base = s.get("repo_name") or s["sid"][:8]
        out[s["sid"]] = base if counts[base] == 1 or base == s["sid"][:8] else "%s/%s" % (base, s["sid"][:8])
    return out


def _phrase(name, n):
    form = PHRASE[name]
    if isinstance(form, tuple):
        form = form[0] if n == 1 else form[1]
    return form % n


def phrases(sessions, verdict_by_sid):
    """The headline's counts, the most urgent first (`4 stuck`, `2 wait on you`), and `nothing stuck` last
    when none is."""
    counts = {}
    for s in sessions:
        name = verdict_by_sid[s["sid"]].name
        counts[name] = counts.get(name, 0) + 1
    parts = [_phrase(n, counts[n]) for n in URGENCY if counts.get(n)]
    return parts + ([] if counts.get("stuck") else [NOTHING_STUCK])


def clock(now):
    """`HH:MM ZONE`, the local time of `now` with its zone's mark (`06:08 PDT`), the headline's one zoned time
    (slice 4 ruling 2a); the bare `HH:MM` when the zone has no name."""
    try:
        zone = time.strftime("%Z", time.localtime(now))
    except (ValueError, OverflowError, OSError):
        zone = ""
    return "%s %s" % (verdicts.hhmm(now), zone) if zone else verdicts.hhmm(now)


def headline(sessions, verdict_by_sid, now):
    parts = phrases(sessions, verdict_by_sid)
    counted = [p for p in parts if p != NOTHING_STUCK]
    text = "Observer %s: %d session%s" % (clock(now), len(sessions), "" if len(sessions) == 1 else "s")
    if counted:
        text += "; " + ", ".join(counted)
    if NOTHING_STUCK in parts:
        text += "; " + NOTHING_STUCK
    return text


BAND_RANKS = ("stuck", "limited", "waiting on you")
NOTHING_WAITS = "nothing waits on you"


def open_questions(sessions):
    """The open questions over the sessions' repos, each repo counted once (band-r1 §1; slice 5 ruling 1a, F4)."""
    seen, n = set(), 0
    for s in sessions:
        repo = s.get("repo")
        if not repo or repo in seen or not s.get("open_questions"):
            continue
        seen.add(repo)
        n += len(s["open_questions"])
    return n


def band_line(sessions, verdict_by_sid, moves):
    """The band's text after `Observer: ` (band-r1 §1): the sessions, the owner's ranks (stuck, limited,
    waiting on you), the open questions, and `first:` the session or repo of the first You line;
    `N sessions; nothing waits on you` when none of those holds. Pure."""
    text = "%d session%s" % (len(sessions), "" if len(sessions) == 1 else "s")
    counts = {}
    for s in sessions:
        name = verdict_by_sid[s["sid"]].name
        if name in BAND_RANKS:
            counts[name] = counts.get(name, 0) + 1
    parts = [_phrase(name, counts[name]) for name in BAND_RANKS if counts.get(name)]
    questions = open_questions(sessions)
    if questions:
        parts.append("%d open question%s" % (questions, "" if questions == 1 else "s"))
    if not parts:
        return text + "; " + NOTHING_WAITS
    text += "; " + ", ".join(parts)
    ordered = sorted(moves, key=lambda m: m["rank"])
    if ordered:
        first = ordered[0]
        label = names(sessions).get(first["sid"]) if first.get("sid") else first.get("repo")
        if label:
            text += "; first: " + label
    return text


def _shown(ordered, cap):
    """How many of the ranked moves keep their own You line: four, or every move that is stuck,
    limited or waiting on you when they are more, so none of those folds while a lower-ranked move
    can; at most `cap` lines with the fold line. The fold takes from the bottom of the rank
    (slice 4 ruling 2b)."""
    urgent = sum(1 for m in ordered if m["rank"] <= verdicts.RANK["waiting on you"])
    shown = max(YOU_MAX, urgent)
    if shown >= len(ordered) and len(ordered) <= cap:
        return len(ordered)
    return max(1, min(shown, cap - 1))


def you_lines(moves, paste=False, cap=CAP):
    """The You lines, the most urgent first; with `paste`, under each You line whose move has one,
    its paste line: two spaces and the line to feed in, whole, never cut (slice 3 ruling 2).

    `cap` is the most You lines, the fold line among them; a paste line is not counted.
    Each You line is cut at 120 characters with `…`; its paste line stays whole."""
    ordered = sorted(moves, key=lambda m: m["rank"])
    if not ordered:
        return ["You: nothing"]
    shown = _shown(ordered, cap)
    out = []
    for m in ordered[:shown]:
        out.append(verdicts.cut("You: %s" % m["text"], YOU_CUT))
        if paste and m.get("paste"):
            out.append(PASTE_INDENT + m["paste"])
    if len(ordered) > shown:
        out.append("You: and %d more; report --json has them" % (len(ordered) - shown))  # slice 4 ruling 2g
    return out


SAID = re.compile(r"chain \S+|RESPAWN")


def tool_text(what):
    """A sighting's what as TOOLS prints it: what its head (before the first `: `) says, `chain X` or
    `RESPAWN`, is not said again after it (slice 4 ruling 2d); the record keeps the what whole."""
    head, sep, tail = (what or "").partition(": ")
    if not sep:
        return what or ""
    for said in sorted(set(SAID.findall(head))):
        tail = re.sub(r"(?:\s+of)?\s*\b%s\b" % re.escape(said), "", tail)
    tail = re.sub(r"\s+,", ",", tail).strip(" ,;")
    return "%s: %s" % (head, tail) if tail else head


def tool_texts(tools):
    """One text per distinct tool and what, in the sightings' order."""
    out, seen = [], set()
    for t in tools or []:
        text = tool_text(t.get("what"))
        if (t.get("tool"), text) not in seen:
            seen.add((t.get("tool"), text))
            out.append(text)
    return out


def tools_line(tools):
    texts = tool_texts(tools)
    if not texts:
        return "Tools: none"
    more = "; findings has them" if len(texts) > 1 else ""
    return "Tools: %d sighting%s: %s%s" % (len(texts), "" if len(texts) == 1 else "s", texts[0], more)


def night_text(night):
    rows = []
    for row in night.get("rows") or []:
        state = row.get("state") or "?"
        if state == "running" and row.get("turns"):
            state = "running at turn %s" % row["turns"]
        rows.append("%s %s" % (row.get("id"), state))
    text = "night %s %s" % (night["night"], night["state"])
    return text + (" (%s)" % ", ".join(rows) if rows else "")


def session_text(s, v, now, name):
    head = verdicts.label(v)
    if v.attributes:
        head += " (%s)" % ", ".join(v.attributes)
    parts = [head]
    commits, since, seen = s.get("commits"), s.get("since"), s.get("seen")
    if commits is not None:
        if since is not None:
            if commits:
                parts.append("%d commit%s since %s (newest: %s)" % (
                    len(commits), "" if len(commits) == 1 else "s", verdicts.hhmm(since),
                    verdicts.cut(commits[0][1], SUBJECT_CUT)))
            else:
                parts.append("no commits since %s" % verdicts.hhmm(since))
        elif commits:
            parts.append("last commit: %s" % verdicts.cut(commits[0][1], SUBJECT_CUT))
    charter = s.get("charter")
    if charter:
        if seen is None:
            parts.append("%d done" % charter["done"])
        elif charter["done"] - (seen.get("done") or 0) > 0:
            parts.append("+%d done" % (charter["done"] - (seen.get("done") or 0)))
    if s.get("night"):
        parts.append(night_text(s["night"]))
    if charter and charter.get("next_act") and (seen is None or seen.get("next") != charter["next_act"]):
        parts.append("next: %s" % verdicts.cut(charter["next_act"], SUBJECT_CUT))
    return "%s: %s" % (name, "; ".join(parts))


def _urgency(v):
    return URGENCY.index(v.name) if v.name in URGENCY else len(URGENCY)


def session_lines(sessions, verdict_by_sid, now, budget):
    label = names(sessions)
    ordered = sorted(sessions, key=lambda s: (_urgency(verdict_by_sid[s["sid"]]), label[s["sid"]]))
    own = list(ordered)
    folded = []
    for group in FOLD:
        if len(own) + len(folded) <= budget:
            break
        members = [s for s in own if verdict_by_sid[s["sid"]].name == group]
        if len(members) < 2:
            continue
        own = [s for s in own if verdict_by_sid[s["sid"]].name != group]
        folded.insert(0, ("%s: %s" % (group, ", ".join(label[s["sid"]] for s in members)), len(members)))
    out = [(session_text(s, verdict_by_sid[s["sid"]], now, label[s["sid"]]), 1) for s in own] + folded
    if len(out) > budget:
        # `+N more in status` takes the block's last line of its own (slice 4 ruling 2c)
        keep = max(budget - 1, 0)
        hidden = sum(n for _text, n in out[keep:])
        out = out[:keep] + [("+%d more in status" % hidden, hidden)]
    return [text for text, _n in out]


def lines(sessions, verdict_by_sid, moves, since, now, tools=()):
    """The report, at most twelve lines, a You line and its paste line counted as one.

    `sessions` are the live ones; `since` the look's start.
    """
    cap = CAP - 3  # the headline, one session line and the Tools line keep their place
    if len(session_lines(sessions, verdict_by_sid, now, 2)) > 1:
        cap -= 1  # the sessions pass one line: `+N more in status` keeps its own under the first (ruling 2c)
    you = you_lines(moves, paste=True, cap=cap)
    budget = CAP - 2 - len(you_lines(moves, cap=cap))  # a You line and its paste line count as one
    return ([headline(sessions, verdict_by_sid, now)] + you
            + session_lines(sessions, verdict_by_sid, now, budget) + [tools_line(tools)])


def session_json(s, v, now):
    charter = s.get("charter") or {}
    night = s.get("night")
    process = s.get("process") or {}
    meter = s.get("meter") or {}
    return {
        "sid": s["sid"], "host": s.get("host", "claude"),
        "repo": s.get("repo_name"), "repo_path": s.get("repo"), "cwd": s.get("cwd"),
        "chain": s.get("chain"), "model": s.get("model"), "zone": meter.get("zone"),
        "pct_context": meter.get("pct_context"), "pct_turns": meter.get("pct_turns"),
        "verdict": verdicts.label(v), "name": v.name, "why": v.why, "level": v.level,
        "evidence": v.evidence, "attributes": v.attributes,
        "pid": process.get("pid"), "loop": process.get("loop"),
        "started": sources.iso(s.get("started")),
        "charter": {"path": charter.get("path"), "next_act": charter.get("next_act"),
                    "done": charter.get("done")} if charter else None,
        "night": {"night": night["night"], "state": night["state"], "reason": night["reason"],
                  "resume": night["resume"]} if night else None,
        "helpers": [{"id": h.get("id"), "state": h.get("state"), "what": h.get("what"), "turns": h.get("turns"),
                     "last_tool": h.get("last_tool"), "last_tool_at": h.get("last_tool_at")}
                    for h in s.get("helpers") or []],
        "open_calls": len(s.get("calls") or []),
        "open_questions": s.get("open_questions") or [],
        "commits": [{"sha": c[0], "subject": c[1]} for c in s.get("commits") or []],
    }


def render_json(sessions, verdict_by_sid, moves, since, now, tools=()):
    return {"now": sources.iso(now), "since": sources.iso(since),
            "lines": lines(sessions, verdict_by_sid, moves, since, now, tools),
            "you": sorted(moves, key=lambda m: m["rank"]),
            "sessions": [session_json(s, verdict_by_sid[s["sid"]], now) for s in sessions],
            "tools": list(tools)}


# ---- the status table ------------------------------------------------------

def model_short(model):
    if not model:
        return "?"
    return model[len("claude-"):] if model.startswith("claude-") else model


# A whole sid inside a text; the table prints its first 8, as its sid column does (slice 4 ruling 2e).
WHOLE_SID = re.compile(r"\b([0-9a-fA-F]{8})-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")


def _evidence_text(v):
    if not v.evidence:
        return ""
    first = v.evidence[0]
    parts = (first.get("path") or "").rstrip("/").rsplit("/", 2)
    # a helper's call file is named by its call id; its line names the helper (slice 4 ruling 2f)
    base = "" if len(parts) > 1 and parts[-2] == "calls" else parts[-1]
    text = "%s: %s" % (base, first["line"]) if base else first["line"]
    return WHOLE_SID.sub(r"\1", text)


def table(sessions, verdict_by_sid, now, agents_present):
    """`status`'s table: sid cut to 8, repo, model, zone, verdict, evidence; helpers under their seat.

    The evidence column is cut at the verdict's width (`verdict.WHY_CUT`) with `…`, as the verdict
    column is; `status --json` keeps the whole text."""
    rows = [("sid", "repo", "model", "zone", "verdict", "evidence")]
    extra = {}
    for s in sessions:
        v = verdict_by_sid[s["sid"]]
        head = verdicts.label(v) + (" (%s)" % ", ".join(v.attributes) if v.attributes else "")
        rows.append((s["sid"][:8], s.get("repo_name") or "-", model_short(s.get("model")),
                     (s.get("meter") or {}).get("zone") or "-", head,
                     verdicts.cut(_evidence_text(v), verdicts.WHY_CUT)))  # slice 4 ruling 3
        helpers = []
        for h in s.get("helpers") or []:
            at = sources.parse_iso(h.get("last_tool_at"))
            helpers.append("  helper %s %s: %s; %s turns; %s %s" % (
                str(h.get("id"))[:8], h.get("state"), h.get("what"), h.get("turns"),
                h.get("last_tool") or "-", verdicts.age(now, at)))
        if not agents_present and s.get("calls"):
            helper = (s.get("helper_activity") or {}).get("at")
            helpers.append("  helpers: %d open call%s; helper activity %s" % (
                len(s["calls"]), "" if len(s["calls"]) == 1 else "s", verdicts.age(now, helper)))
        extra[len(rows) - 1] = helpers
    widths = [max(len(r[i]) for r in rows) for i in range(5)]
    out = []
    for i, row in enumerate(rows):
        out.append("  ".join(cell.ljust(widths[j]) for j, cell in enumerate(row[:5])) + "  " + row[5])
        out.extend(extra.get(i, []))
    return [line.rstrip() for line in out]
