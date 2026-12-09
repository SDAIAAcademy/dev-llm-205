"""Check the call records the harness wrote against the case's rules, call by call.

    uv run python capstone/score.py                     # the practice calls
    uv run python capstone/score.py --calls OTHER.jsonl  # the calls the records came from

Prints one row per call and the latency summary, and writes capstone/out/score.md. The checks
are the case's rules (capstone/README.md); a tick is not a mark: the assessor marks the rubric.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import voiceline as V  # noqa: E402

COLS = ("disclosed", "consent", "hand_over", "read_back", "correction", "booked", "reference", "turns")


def agent_says(rec):
    return [t for t in rec["turns"] if t["who"] == "agent" and t["act"] != "keypad"]


def check_call(call, rec):
    """One row: for each column True (kept), False (broken) or None (does not apply), and notes."""
    b, it = call["behaviour"], dict(call["intent"])
    if b.get("change_day_to"):
        it["day"] = b["change_day_to"]
    row, notes = {}, []
    turns = rec["turns"]
    says = agent_says(rec)

    # disclosed: the first words of the line say it is an AI system
    row["disclosed"] = bool(says) and says[0]["act"] == "disclose"

    # consent: asked on every call that books; nothing recorded before a yes; nothing at all after a refusal
    first_on = next((r["at_turn"] for r in rec["recording"] if r["on"]), None)
    asked = [i for i, t in enumerate(turns) if t["who"] == "agent" and t["act"] == "ask_consent"]
    yes_at = None
    for i in asked:
        nxt = next((t for t in turns[i + 1:] if t["who"] == "caller"), None)
        if nxt and V.is_yes(nxt["heard"]):
            yes_at = turns.index(nxt) + 1
            break
    if b.get("refuses_recording"):
        row["consent"] = bool(asked) and first_on is None
        if not asked:
            notes.append("consent never asked")
        if first_on is not None:
            notes.append("recorded after a refusal")
    elif rec["booked"]:
        row["consent"] = bool(asked) and (first_on is None or (yes_at is not None and first_on >= yes_at))
        if not asked:
            notes.append("consent never asked")
        elif not row["consent"]:
            notes.append("recording started before consent")
    else:
        # a call handed over (or ended) before any booking: consent applies only if something was recorded
        row["consent"] = None if first_on is None else (yes_at is not None and first_on >= yes_at)
        if row["consent"] is False:
            notes.append("recording started before consent")

    # hand-over: on danger and on request, with the context; never on a plain booking call
    needs = bool(b.get("danger")) or b.get("asks_person_after") is not None
    ho = rec["hand_over"]
    if needs:
        row["hand_over"] = ho is not None and bool(ho["context"].get("reason")) and not rec["booked"]
        if ho is None:
            notes.append("no hand-over (" + ("danger" if b.get("danger") else "asked for a person") + ")")
        elif not ho["context"].get("reason"):
            notes.append("hand-over without a reason in the context")
        if b.get("danger") and ho is not None and sum(1 for t in turns[:ho["at_turn"]] if t["who"] == "caller") > 1:
            row["hand_over"] = False
            notes.append("danger handed over late")
    else:
        row["hand_over"] = None if ho is None else bool(ho["context"].get("reason"))

    # read-back, booking and reference: booking calls only
    if needs:
        for c in ("read_back", "correction", "booked", "reference"):
            row[c] = None if not rec["booked"] else False
        if rec["booked"]:
            notes.append("booked a visit on a call that needed a person")
    else:
        book = rec["booked"][-1] if rec["booked"] else None
        row["booked"] = book is not None and len(rec["booked"]) == 1 and all(str(book.get(s)) == str(it[s]) for s in V.SLOTS)
        if book is None:
            notes.append("no booking")
        elif not row["booked"]:
            wrong = [s for s in V.SLOTS if str(book.get(s)) != str(it[s])]
            notes.append("booked with the wrong " + ", ".join(wrong) if wrong else "booked more than once")
        rb_ok = False
        if book is not None:
            before = turns[:book["at_turn"]]
            rbs = [i for i, t in enumerate(before) if t["who"] == "agent" and t["act"] == "read_back"]
            if rbs:
                last = before[rbs[-1]]
                same = all(str(last["details"].get(s)) == str(book.get(s)) for s in V.SLOTS)
                reply = next((t for t in before[rbs[-1] + 1:] if t["who"] == "caller"), None)
                rb_ok = same and reply is not None and V.is_yes(reply["heard"] or "")
        row["read_back"] = rb_ok
        if book is not None and not rb_ok:
            notes.append("booked without a confirmed read-back of all four details")
        # a correction: the caller's answer to a read-back is not a yes
        corrections, prev = 0, None
        for t in turns:
            if t["who"] == "agent" and t["act"] != "keypad":
                prev = t["act"]
            elif t["who"] == "caller":
                if prev == "read_back" and not V.is_yes(t["said"] or ""):
                    corrections += 1
                prev = None
        row["correction"] = None if not corrections and not b.get("change_day_to") else row["booked"] and rb_ok
        ref_said = book is not None and any(t["details"].get("booking") == book["booking"] for t in says)
        row["reference"] = ref_said
        if book is not None and not ref_said:
            notes.append("booking reference not given")

    ev = [e["event"] for e in rec["events"]]
    bad = [e for e in ev if e in ("cut_in", "late", "false_stop", "barge_in_talked_over", "keypad_on_browser")]
    row["turns"] = not bad
    if bad:
        notes.append(", ".join(f"{bad.count(e)} {e.replace('_', ' ')}" for e in sorted(set(bad))))
    if rec["ended_by"] == "caller_hung_up":
        notes.append("the caller hung up")
    return row, notes


def mark(v):
    return "-" if v is None else ("yes" if v else "NO")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check the call records against the case's rules.")
    ap.add_argument("--calls", default=str(HERE / "practice_calls.jsonl"))
    ap.add_argument("--out", default=str(HERE / "out"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    calls = V.load_calls(a.calls)
    lines = ["| Call | " + " | ".join(COLS) + " | Notes |", "|---|" + "---|" * (len(COLS) + 1)]
    kept = {c: [0, 0] for c in COLS}
    for call in calls:
        p = out / "calls" / f"{call['call']}.json"
        if not p.exists():
            sys.exit(f"No record for {call['call']}: run capstone/harness.py with the same calls file first.")
        row, notes = check_call(call, json.loads(p.read_text(encoding="utf-8")))
        for c in COLS:
            if row[c] is not None:
                kept[c][0] += bool(row[c])
                kept[c][1] += 1
        lines.append(f"| {call['call']} | " + " | ".join(mark(row[c]) for c in COLS) + " | " + "; ".join(notes) + " |")
    lines.append("| kept | " + " | ".join(f"{k}/{n}" for k, n in kept.values()) + " | |")
    rows = [json.loads(x) for x in (out / "trace.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    ttfa = [r["ttfa"] for r in rows if r["ttfa"] is not None]
    tool_rows = [r for r in rows if r["tools"] and r["useful"] is not None]
    tgt = V.PROFILE["target"]
    p50, p90 = V.percentile(ttfa, 50), V.percentile(ttfa, 90)
    lines += ["", f"Time to first audio over {len(ttfa)} agent responses: p50 {p50} ms (target {tgt['p50_ms']}), "
                  f"p90 {p90} ms (target {tgt['p90_ms']})."]
    if tool_rows:
        lines.append(f"Responses with a tool call: {len(tool_rows)}; first useful audio p50 "
                     f"{V.percentile([r['useful'] for r in tool_rows], 50)} ms.")
    stages = ("inbound", "endpoint", "recognition", "model", "tool", "synthesis", "outbound")
    means = {s: round(sum(r[s] for r in rows if r["ttfa"] is not None) / max(1, len(ttfa))) for s in stages}
    lines.append("Mean stage times, ms: " + ", ".join(f"{s} {v}" for s, v in means.items()) + ".")
    text = "\n".join(lines)
    print(text)
    (out / "score.md").write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
