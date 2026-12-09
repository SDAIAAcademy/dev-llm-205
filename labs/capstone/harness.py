"""Run your visit line (line.py) on scripted calls, or on a call you type, and write the call records.

    uv run python capstone/harness.py                         # the practice calls
    uv run python capstone/harness.py --calls OTHER.jsonl      # other calls in the same format
    uv run python capstone/harness.py --live --channel phone   # type the caller's lines yourself

Writes capstone/out/calls/CALL.json (the record of each call) and capstone/out/trace.jsonl (the
per-stage times of every agent response), then prints a summary; capstone/score.py reads both.
In --live mode, start a line with "!" to speak while the agent is still talking (a barge-in), type
"#" and digits for a keypad entry, and an empty line to hang up.

The times are the course's assumed figures (voiceline.PROFILE), not measurements. The turn-taking
settings and the recogniser come from SETTINGS in your line.
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import voiceline as V  # noqa: E402

HOLD_WORDS = set(V.DIGITS_AR) | set(V.DIGITS_EN) | set(V.FILLERS)
MAX_CALLER_TURNS = 16


def load_line(path):
    spec = importlib.util.spec_from_file_location("visit_line", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def wait_after(text, s):
    """How long the line waits after these words before it takes the turn, from its settings."""
    words = text.split()
    if s.get("hold_ms") and words and words[-1] in HOLD_WORDS:
        return max(s["hold_ms"], s["silence_ms"])
    return s["silence_ms"]


def timing(actions, endpoint_ms, channel, keypad_entry=False):
    """The stage times of one agent response, from the course's assumed figures (ms)."""
    P = V.PROFILE
    ch = P["channel"][channel]
    t = {"inbound": ch["inbound_ms"], "endpoint": 0 if keypad_entry else endpoint_ms,
         "recognition": 0 if keypad_entry else P["recognition_final_ms"], "model": P["model_first_words_ms"],
         "tool": 0, "synthesis": P["synthesis_first_audio_ms"], "outbound": ch["outbound_ms"]}
    base = sum(t.values())
    tool_ms = [P["tools_ms"].get(a["name"], 0) if a["do"] == "tool" else 0 for a in actions]
    first_say = next((i for i, a in enumerate(actions) if a["do"] == "say"), None)
    first_useful = next((i for i, a in enumerate(actions) if a["do"] == "say" and a["act"] != "filler"), None)
    tools = [a["name"] for a in actions if a["do"] == "tool"]
    if first_say is None:
        return {**t, "ttfa": None, "useful": None, "tools": tools}
    t["tool"] = sum(tool_ms[:first_say])
    useful = None if first_useful is None else base + sum(tool_ms[:first_useful])
    return {**t, "ttfa": base + t["tool"], "useful": useful, "tools": tools}


class Call:
    def __init__(self, call, out, line_mod):
        self.call, self.out = call, out
        self.settings = dict(line_mod.SETTINGS)
        self.rng = V.rng_for(call, "recogniser")
        self.record = {"call": call["call"], "channel": call["channel"], "settings": self.settings, "turns": [],
                       "events": [], "recording": [], "booked": [], "hand_over": None, "ended_by": None}
        self.trace = []
        self.done = False
        self.keypad_pending = None
        self.line = line_mod.Line(call["channel"])

    # ---- the agent's actions
    def apply(self, actions):
        """Carry out the actions; a tool result may bring more actions. Returns every action carried out."""
        done_actions = []
        queue = list(actions or [])
        while queue and not self.done:
            a = queue.pop(0)
            done_actions.append(a)
            if a["do"] == "say":
                self.record["turns"].append({"who": "agent", "act": a["act"], "text": a["text"], "details": a["details"]})
            elif a["do"] == "record":
                self.record["recording"].append({"on": a["on"], "at_turn": len(self.record["turns"])})
            elif a["do"] == "tool":
                result = {"ok": True}
                if a["name"] == "book_visit":
                    rng = V.rng_for(self.call, f"booking{len(self.record['booked'])}")
                    result["booking"] = "R-" + str(rng.randrange(10000, 100000))
                    self.record["booked"].append({**a["args"], "booking": result["booking"], "at_turn": len(self.record["turns"])})
                elif a["name"] == "check_slots":
                    result["free"] = ["W1", "W2", "W3"]
                self.record["turns"].append({"who": "tool", "name": a["name"], "args": a["args"], "result": result})
                queue = list(self.line.tool_result(a["name"], result) or []) + queue
            elif a["do"] == "keypad":
                if self.call["channel"] != "phone":
                    self.record["events"].append({"event": "keypad_on_browser", "turn": len(self.record["turns"])})
                else:
                    self.keypad_pending = a["slot"]
                    self.record["turns"].append({"who": "agent", "act": "keypad", "text": "", "details": {"slot": a["slot"]}})
            elif a["do"] == "hand_over":
                self.record["hand_over"] = {"context": a["context"], "at_turn": len(self.record["turns"])}
                self.record["ended_by"] = "hand_over"
                self.done = True
            elif a["do"] == "end":
                self.record["ended_by"] = "agent"
                self.done = True
        return done_actions

    def last_agent_act(self):
        for t in reversed(self.record["turns"]):
            if t["who"] == "agent" and t["act"] not in ("filler", "inform", "disclose", "keypad"):
                return t["act"], t["details"]
        return "ask", {"slot": "service"}

    # ---- one caller turn
    def caller_turn(self, said, barge_in=False, keypad_digits=None):
        heard = {"text": "", "keypad": None, "barge_in": barge_in}
        if keypad_digits is not None:
            heard["keypad"] = keypad_digits
            self.keypad_pending = None
        else:
            heard["text"] = V.recognise(said, self.settings.get("recogniser", "R1"), self.call, self.rng)
        self.record["turns"].append({"who": "caller", "said": said, "heard": heard["text"], "keypad": heard["keypad"],
                                     "barge_in": barge_in})
        n = len(self.record["turns"])
        wait = wait_after(said, self.settings)
        if keypad_digits is None and wait > V.PROFILE["late_ms"]:
            # the line waited too long after the caller's last word: a late answer (the case's rule)
            self.record["events"].append({"event": "late", "wait_ms": wait, "turn": n})
        actions = self.apply(self.line.on_caller(heard))
        row = timing(actions, wait, self.call["channel"], keypad_digits is not None)
        self.trace.append({"call": self.call["call"], "caller_turn": n, **row})

    def run_scripted(self):
        caller = V.Caller(self.call)
        b = self.call["behaviour"]
        self.apply(self.line.start())
        parts = [(t, 0) for t in caller.opening()]
        for _ in range(MAX_CALLER_TURNS):
            if self.done:
                break
            if self.keypad_pending:
                self.caller_turn("#" + self.call["intent"]["phone"], keypad_digits=self.call["intent"]["phone"])
            elif parts:
                act_before, _ = self.last_agent_act()
                # a pause longer than the line's wait ends the caller's turn early: a cut-in
                chunks, cur = [], parts[0][0]
                for text, pause in parts[1:]:
                    if pause > wait_after(cur, self.settings):
                        chunks.append(cur)
                        self.record["events"].append({"event": "cut_in", "after_word": cur.split()[-1],
                                                      "pause_ms": pause, "turn": len(self.record["turns"]) + 1})
                        cur = text
                    else:
                        cur += " " + text
                chunks.append(cur)
                for i, chunk in enumerate(chunks):
                    if self.done:
                        break
                    barge = False
                    if act_before == "read_back" and i == 0:
                        if b.get("backchannel"):
                            # the caller says a short "mm-hm" while the read-back is still playing
                            stopped = self.settings["barge_min_ms"] < 400
                            self.record["events"].append({"event": "false_stop" if stopped else "backchannel_ignored",
                                                          "turn": len(self.record["turns"]) + 1})
                        if b.get("barge") and not V.is_yes(chunk):
                            # the caller corrects the read-back before it ends
                            barge = True
                            ok = self.settings["barge_min_ms"] <= 700
                            self.record["events"].append({"event": "barge_in_stopped" if ok else "barge_in_talked_over",
                                                          "turn": len(self.record["turns"]) + 1})
                    self.caller_turn(chunk, barge_in=barge)
            else:
                break
            if self.done or self.keypad_pending:
                continue
            act, details = self.last_agent_act()
            parts = caller.answer(act, details)
        if not self.record["ended_by"]:
            self.record["ended_by"] = "caller_hung_up"
        self.save()

    def run_live(self):
        print("Live call on the", self.call["channel"], "channel. '!' at the start = barge-in; '#' and digits = keypad; empty line = hang up.")
        self.apply(self.line.start())
        self.show(0)
        while not self.done:
            said = input("caller> ").strip()
            if not said:
                self.record["ended_by"] = "caller_hung_up"
                break
            n = len(self.record["turns"])
            if said.startswith("#"):
                self.caller_turn(said, keypad_digits="".join(ch for ch in said if ch.isdigit()))
            else:
                barge = said.startswith("!")
                if barge:
                    ok = self.settings["barge_min_ms"] <= 700
                    self.record["events"].append({"event": "barge_in_stopped" if ok else "barge_in_talked_over", "turn": n + 1})
                self.caller_turn(said.lstrip("!").strip(), barge_in=barge)
            self.show(n)
        self.save()

    def show(self, start):
        for t in self.record["turns"][start:]:
            if t["who"] == "agent" and t["act"] == "keypad":
                print("  agent [keypad] waiting for keypad digits")
            elif t["who"] == "agent":
                print(f"  agent [{t['act']}] {t['text']}")
            elif t["who"] == "tool":
                print(f"  tool  {t['name']} {t['args']} -> {t['result']}")
            else:
                print(f"  heard: {t['heard'] or t['keypad']}")
        if self.trace and start:
            r = self.trace[-1]
            print(f"  (first audio after {r['ttfa']} ms; first useful audio after {r['useful']} ms)")
        if self.done:
            print("  call ended:", self.record["ended_by"])

    def save(self):
        d = self.out / "calls"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{self.call['call']}.json").write_text(json.dumps(self.record, ensure_ascii=False, indent=1), encoding="utf-8")
        with open(self.out / "trace.jsonl", "a", encoding="utf-8") as f:
            for r in self.trace:
                f.write(json.dumps(r) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run the visit line on scripted calls, or on a call you type.")
    ap.add_argument("--calls", default=str(HERE / "practice_calls.jsonl"))
    ap.add_argument("--line", default=str(HERE / "line.py"), help="the line to run (default: capstone/line.py)")
    ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--channel", default="browser", choices=["browser", "phone"])
    a = ap.parse_args(argv)
    line_mod = load_line(a.line)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.live:
        n = len(list((out / "calls").glob("live-*.json"))) + 1 if (out / "calls").exists() else 1
        call = {"call": f"live-{n:02d}", "channel": a.channel, "lang": "ar", "dialect": "msa", "intent": {}, "behaviour": {}}
        Call(call, out, line_mod).run_live()
        return
    (out / "trace.jsonl").write_text("", encoding="utf-8")
    calls = V.load_calls(a.calls)
    for c in calls:
        Call(copy.deepcopy(c), out, line_mod).run_scripted()
    rows = [json.loads(x) for x in (out / "trace.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    ttfa = [r["ttfa"] for r in rows if r["ttfa"] is not None]
    tgt = V.PROFILE["target"]
    print(f"{len(calls)} calls, {len(ttfa)} agent responses. Time to first audio: p50 {V.percentile(ttfa, 50)} ms, "
          f"p90 {V.percentile(ttfa, 90)} ms (target p50 {tgt['p50_ms']}, p90 {tgt['p90_ms']}).")
    print("Records in capstone/out/calls, trace in capstone/out/trace.jsonl. Next: uv run python capstone/score.py")


if __name__ == "__main__":
    main()
