# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = []
# ///
# %% [markdown]
# # Lab 2.1 · Tune turn-taking on scripted calls
#
# Day 2 · Session 1 (Turn-taking, interruptions and confirming details) · 105 min. Graded lab.
# AI-tutor: an assistant may explain code and errors; the settings, the log and the note are yours.
#
# The visit line answers too early when callers pause in the middle of a phone number, and stops
# talking when a caller only says "mm-hm". You write the pieces that decide when a caller has
# finished and whether a sound during the agent's speech is a real interruption: a voice activity
# detector with hysteresis, silence endpointing, a rule that holds the turn when it is plainly
# unfinished, and a barge-in rule. You tune them on calls S-01 to S-12 and report them on S-13 to
# S-20, which you do not tune on, then log every caller turn of all twenty calls as correct or failed,
# with the reason, and write the settings note the second engineer reviews.
#
# **About the data.** Twenty scripted calls, written by the course: the caller's channel as one energy
# value (dB) per 20 ms frame, the words the stand-in recogniser returns with their times, and when the
# agent speaks (the agent's own voice is not in the caller's channel, as after echo cancellation).
# `data/turns/labels.jsonl` gives the truth for every caller sound: a turn, a barge-in, a backchannel
# or noise, with its start and end. No voice is recorded; the energies are synthetic.
#
# **Tasks**
# - [ ] 1 · Twenty calls on one timeline (8 min)
# - [ ] 2 · A voice activity detector with hysteresis (15 min)
# - [ ] 3 · Silence endpointing and its trade (20 min)
# - [ ] 4 · Hold the turn when it is plainly unfinished (15 min)
# - [ ] 5 · Barge-in, backchannel or noise (15 min)
# - [ ] 6 · The log of correct and failed turns (20 min)
# - [ ] 7 · The settings note (12 min)
# - [ ] ✱ Stretch · A different silence threshold after the agent asks for a number

# %%
import os, sys, subprocess
from pathlib import Path

IN_COLAB = "google.colab" in sys.modules
if IN_COLAB:
    REPO_URL = "https://github.com/SDAIAAcademy/dev-llm-205.git"
    if not Path("/content/dev-llm-205").exists():
        subprocess.run(["git", "clone", "-q", REPO_URL, "/content/dev-llm-205"], check=True)
    os.chdir("/content/dev-llm-205/labs")
else:
    while not Path("_tools").exists() and Path.cwd() != Path.cwd().parent:
        os.chdir("..")  # solutions/ notebooks run from labs/
sys.path.insert(0, os.getcwd())

import statistics
import voicelab as U

CALLS = U.load_calls()
LABELS = U.load_call_labels()
TUNE = [c for c in CALLS if int(c["call"][2:]) <= 12]
HELD_OUT = [c for c in CALLS if int(c["call"][2:]) > 12]
if U.QUICK:
    TUNE, HELD_OUT = TUNE[:4], HELD_OUT[:3]
F = U.FRAME_MS
print(len(TUNE), "tuning calls,", len(HELD_OUT), "held-out calls")

# %% [markdown]
# ## 1 · Twenty calls on one timeline (8 min)
#
# Look at the second caller turn of S-02: the caller reads a phone number. Each row is 200 ms; the
# bar is the loudest frame above the noise floor. Find the pauses between the groups of digits.

# %%
kinds = {}
for r in LABELS:
    kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
print("caller sounds by kind:", kinds)
S02 = next(c for c in CALLS if c["call"] == "S-02")
turn2 = [r for r in LABELS if r["call"] == "S-02" and r["kind"] == "turn"][1]
U.show_call(S02, turn2["start_ms"] - 400, turn2["end_ms"] + 1000)

# %% [markdown]
# ## 2 · A voice activity detector with hysteresis (15 min)
#
# A frame is speech when it is loud enough above the call's noise floor (`U.noise_floor`, the 10th
# percentile of the call's frames). One threshold flickers: a quiet frame inside a word ends the
# speech, and the next loud frame starts it again. Use two thresholds and a hangover:
#
# - speech **starts** at the first frame at or above `floor + start_db`;
# - once on, a frame below `floor + stop_db` is quiet; speech **ends** when quiet frames have lasted
#   `hang_ms`, and the segment's end is the time of the first of those quiet frames;
# - a frame between the two thresholds keeps the current state.
#
# ✏️ **Exercise** · `vad(energy_db, start_db, stop_db, hang_ms)` returns a list of `(start_ms, end_ms)`
# segments. Frame `i` covers `i * 20` to `(i + 1) * 20` ms. A segment still open at the end of the
# call ends at the end of the call (or at the first quiet frame, if it was going quiet).

# %%
def vad(energy_db, start_db=12, stop_db=6, hang_ms=200):
    # BEGIN SOLUTION
    floor = U.noise_floor(energy_db)
    segs, on, below, start, end = [], False, 0, 0, 0
    for i, x in enumerate(energy_db):
        if not on:
            if x >= floor + start_db:
                on, start, below = True, i * F, 0
        elif x < floor + stop_db:
            if below == 0:
                end = i * F
            below += 1
            if below * F >= hang_ms:
                on = False
                segs.append((start, end))
        else:
            below = 0
    if on:
        segs.append((start, end if below else len(energy_db) * F))
    return segs
    # END SOLUTION

# %%
# floor -50: 20 quiet frames, a word with one quiet frame inside, a short gap, a word, quiet again
toy = [-50.0] * 20 + [-30.0] * 10 + [-49.0] + [-30.0] * 5 + [-50.0] * 4 + [-30.0] * 8 + [-50.0] * 30
try:
    U.check(vad(toy, 12, 6, 0) == [(400, 600), (620, 720), (800, 960)],
            "without a hangover every quiet frame splits the speech: three segments")
    U.check(vad(toy, 12, 6, 200) == [(400, 960)], "with a 200 ms hangover the two words are one segment")
except NotImplementedError:
    vad = U.fallback_vad
    print("(safety net: the course's detector until you finish step 2)")
s01 = CALLS[0]["energy_db"]
print("S-01:", len(vad(s01, 12, 6, 0)), "segments without a hangover,", len(vad(s01, 9, 9, 0)),
      "with one threshold and none,", len(vad(s01, 12, 6, 200)), "with hysteresis and 200 ms")

# %% [markdown]
# ## 3 · Silence endpointing and its trade (20 min)
#
# The simplest end-of-turn rule: the turn ends when a speech segment is followed by `silence_ms` of
# silence. The endpoint is `segment end + silence_ms`, unless the next segment starts first.
#
# Each caller turn in the labels is then:
# - **cut_in** when an endpoint falls inside it (the agent would answer while the caller is still
#   talking, in a pause);
# - **late** when the first endpoint after its end is more than `U.LATE_MS` (1,200 ms) after it: the
#   case's rule, set by the head of customer service, since the rest of the pipeline needs the
#   remaining budget;
# - **ok** otherwise, with its delay: endpoint minus the true end.
#
# ✏️ **Exercise** · `endpoints(segments, silence_ms)` returns the list of endpoint times.

# %%
def endpoints(segments, silence_ms):
    # BEGIN SOLUTION
    out = []
    for k, (s, e) in enumerate(segments):
        nxt = segments[k + 1][0] if k + 1 < len(segments) else float("inf")
        if nxt > e + silence_ms:
            out.append(e + silence_ms)
    return out
    # END SOLUTION

# %%
try:
    U.check(endpoints([(0, 1000), (1500, 2000)], 800) == [2800] and endpoints([(0, 1000), (1900, 2000)], 800) == [1800, 2800],
            "a 500 ms pause holds an 800 ms wait; a 900 ms pause does not")
except NotImplementedError:
    endpoints = U.fallback_endpoints
    print("(safety net: the course's endpointing until you finish step 3)")


def turn_outcomes(call, eps):
    """Each labelled turn (and barge-in, which is also a turn) of the call: ok, cut_in or late."""
    rows = []
    for lab in (r for r in LABELS if r["call"] == call["call"] and r["kind"] in ("turn", "barge_in")):
        inside = [t for t in eps if lab["start_ms"] < t < lab["end_ms"]]
        after = [t for t in eps if t >= lab["end_ms"]]
        if inside:
            rows.append({**lab, "outcome": "cut_in", "at_ms": round(inside[0], 1)})
        elif not after or after[0] - lab["end_ms"] > U.LATE_MS:
            rows.append({**lab, "outcome": "late", "delay_ms": round(after[0] - lab["end_ms"], 1) if after else None})
        else:
            rows.append({**lab, "outcome": "ok", "delay_ms": round(after[0] - lab["end_ms"], 1)})
    return rows


def tally(rows):
    out = {k: sum(r["outcome"] == k for r in rows) for k in ("ok", "cut_in", "late")}
    delays = [r["delay_ms"] for r in rows if r["outcome"] == "ok"]
    out["median_delay_ms"] = round(statistics.median(delays)) if delays else None
    return out


def score_silence(calls, silence_ms, vad_args=(12, 6, 200)):
    rows = []
    for c in calls:
        rows += turn_outcomes(c, endpoints(vad(c["energy_db"], *vad_args), silence_ms))
    return tally(rows)


SILENCE_SWEEP = [{"silence_ms": s, **score_silence(TUNE, s)} for s in range(400, 1100, 100)]
for r in SILENCE_SWEEP:
    print(r)

# %% [markdown]
# Read the sweep: what does each 100 ms of waiting buy in cut-ins, and what does it cost in delay?
# Lab 1.1 met the latency target with 600 ms of silence and not with 700. Note the cut-ins at 600.

# %% [markdown]
# ## 4 · Hold the turn when it is plainly unfinished (15 min)
#
# Waiting longer on every turn is expensive. Wait longer only when the words say the caller has not
# finished: when the last word the recogniser has returned is a digit or a filler (`U.HOLD_WORDS`, a
# fixed list). A word reaches you `U.PARTIAL_LAG_MS` (160 ms) after it ends, so at the moment the
# ordinary endpoint would fire, look at the last word that ended before the segment's end and has
# arrived by then.
#
# ✏️ **Exercise** · `endpoints_hold(segments, words, silence_ms, hold_ms)`: as `endpoints`, but when
# that last word is in `U.HOLD_WORDS`, the wait is `hold_ms` instead of `silence_ms`.

# %%
def last_word_before(words, seg_end, t_ms):
    """The last word that ended by the segment's end (with one frame of margin) and has arrived by t_ms."""
    got = [w for w in words if w["end_ms"] <= seg_end + F and w["end_ms"] + U.PARTIAL_LAG_MS <= t_ms]
    return got[-1]["w"] if got else None


def endpoints_hold(segments, words, silence_ms, hold_ms):
    # BEGIN SOLUTION
    out = []
    for k, (s, e) in enumerate(segments):
        nxt = segments[k + 1][0] if k + 1 < len(segments) else float("inf")
        wait = silence_ms
        if last_word_before(words, e, e + silence_ms) in U.HOLD_WORDS:
            wait = max(hold_ms, silence_ms)
        if nxt > e + wait:
            out.append(e + wait)
    return out
    # END SOLUTION

# %%
toy_words = [{"w": "خمسة", "start_ms": 600, "end_ms": 990}, {"w": "سبعة", "start_ms": 1700, "end_ms": 2000}]
try:
    U.check(endpoints_hold([(600, 1000), (1700, 2000)], toy_words, 500, 1000) == [3000],
            "a 700 ms pause after a digit no longer ends the turn; the number ends with the longer wait")
    HOLD_DONE = True
except NotImplementedError:
    HOLD_DONE = False
    def endpoints_hold(segments, words, silence_ms, hold_ms):
        return endpoints(segments, silence_ms)
    print("(safety net: no hold until you finish step 4)")


def score_hold(calls, silence_ms, hold_ms, vad_args=(12, 6, 200)):
    rows = []
    for c in calls:
        rows += turn_outcomes(c, endpoints_hold(vad(c["energy_db"], *vad_args), c["words"], silence_ms, hold_ms))
    return tally(rows)


HOLD_SWEEP = [{"silence_ms": s, "hold_ms": h, **score_hold(TUNE, s, h)}
              for s in (400, 500, 600) for h in range(900, 1400, 100)]
for r in HOLD_SWEEP:
    print(r)
# the setting: the fewest failures within Lab 1.1's budget of 600 ms, then the shortest silence,
# then the shortest hold
best = min(HOLD_SWEEP, key=lambda r: (r["cut_in"] + r["late"], r["silence_ms"], r["hold_ms"]))
SILENCE_MS, HOLD_MS = best["silence_ms"], best["hold_ms"]
print("chosen on the tuning calls: silence", SILENCE_MS, "ms, hold", HOLD_MS, "ms:", best)

# %% [markdown]
# Why does a hold longer than about 1,100 ms make turns late? Look at which turns: they end on a digit.

# %% [markdown]
# ## 5 · Barge-in, backchannel or noise (15 min)
#
# While the agent speaks, the caller's channel can carry a real interruption ("no, Thursday, not
# Wednesday"), a backchannel ("mm-hm") or noise (a door). Stop the agent for the first only.
#
# The rule: from `min_ms` after a segment starts, and while it lasts, check every 20 ms. Stop at the
# first moment when the words that have arrived from this segment are **not** all backchannel words
# (`U.BACKCHANNEL_WORDS`); no words yet counts as "not all backchannel", so a long sound with no words
# stops the agent too. If the segment ends first, do not stop.
#
# ✏️ **Exercise** · `stop_time(segment, words, min_ms)` returns the time to stop, or `None`.

# %%
def stop_time(segment, words, min_ms):
    # BEGIN SOLUTION
    s, e = segment
    t = s + min_ms
    while t <= e:
        got = [w["w"] for w in words if w["start_ms"] >= s - F and w["start_ms"] < e and w["end_ms"] + U.PARTIAL_LAG_MS <= t]
        if not (got and all(w in U.BACKCHANNEL_WORDS for w in got)):
            return t
        t += F
    return None
    # END SOLUTION

# %%
toy_bc = [{"w": "mm-hm", "start_ms": 1000, "end_ms": 1300}]
toy_no = [{"w": "no", "start_ms": 1000, "end_ms": 1200}, {"w": "thursday", "start_ms": 1260, "end_ms": 1700}]
try:
    U.check(stop_time((1000, 1300), toy_bc, 400) is None, "a 300 ms backchannel ends before the rule looks: no stop")
    U.check(stop_time((1000, 1700), toy_no, 400) == 1400, "an interruption stops the agent 400 ms in")
except NotImplementedError:
    def stop_time(segment, words, min_ms):
        s, e = segment
        return s + min_ms if e - s >= min_ms else None
    print("(safety net: a length-only rule until you finish step 5)")

STOP_OK_MS = 1000  # a barge-in counts as handled when the agent stops within 1 s of its start


def interruption_outcomes(call, segs, min_ms):
    rows = []
    for lab in (r for r in LABELS if r["call"] == call["call"] and r["kind"] in ("barge_in", "backchannel", "noise")):
        hit = [g for g in segs if g[0] < lab["end_ms"] and g[1] > lab["start_ms"]]
        stop = stop_time(hit[0], call["words"], min_ms) if hit else None
        if lab["kind"] == "barge_in":
            ok = stop is not None and stop - lab["start_ms"] <= STOP_OK_MS
            rows.append({**lab, "outcome": "ok" if ok else "missed", "stop_ms": stop})
        else:
            rows.append({**lab, "outcome": "false_stop" if stop is not None else "ok", "stop_ms": stop})
    return rows


def score_barge(calls, min_ms, vad_args=(12, 6, 200)):
    rows = []
    for c in calls:
        rows += interruption_outcomes(c, vad(c["energy_db"], *vad_args), min_ms)
    return {"min_ms": min_ms, **{f"{k}_{o}": sum(r["kind"] == k and r["outcome"] == o for r in rows)
                                 for k, o in [("barge_in", "ok"), ("barge_in", "missed"), ("backchannel", "false_stop"), ("noise", "false_stop")]}}


BARGE_SWEEP = [score_barge(TUNE, m) for m in range(200, 800, 100)]
for r in BARGE_SWEEP:
    print(r)
MIN_MS = min(BARGE_SWEEP, key=lambda r: (r["barge_in_missed"] + r["backchannel_false_stop"] + r["noise_false_stop"], r["min_ms"]))["min_ms"]
print("chosen on the tuning calls: min_ms", MIN_MS)

# %% [markdown]
# ## 6 · The log of correct and failed turns (20 min)
#
# The evidence for LO3 is a log of every caller turn and every sound during the agent's speech, on
# all twenty calls, with the chosen settings: correct or failed, and why. The reason must let the
# second engineer find the moment in the call.
#
# ✏️ **Exercise** · `reason(row, call)` returns a short reason for a failed row, from the data: for a
# cut-in, the word before the pause and whether it was in the hold list; for a late turn, the last
# word and the hold; for a missed barge-in or a false stop, the kind, its length and the words heard.
# Return `""` for an ok row.

# %%
def words_in(call, s, e):
    return [w["w"] for w in call["words"] if s - F <= w["start_ms"] < e]


def reason(row, call):
    # BEGIN SOLUTION
    if row["outcome"] == "ok":
        return ""
    if row["outcome"] == "cut_in":
        before = [w["w"] for w in call["words"] if row["start_ms"] - F <= w["start_ms"] and w["end_ms"] <= row["at_ms"]]
        last = before[-1] if before else "?"
        held = "in the hold list" if last in U.HOLD_WORDS else "not in the hold list"
        return f"pause after '{last}' ({held}) longer than the wait"
    if row["outcome"] == "late":
        last = words_in(call, row["start_ms"], row["end_ms"])[-1]
        return f"ended on '{last}', held {HOLD_MS} ms"
    length = round(row["end_ms"] - row["start_ms"])
    heard = " ".join(words_in(call, row["start_ms"], row["end_ms"])) or "no words"
    return f"{row['kind']} of {length} ms ({heard})"
    # END SOLUTION

# %%
LOG = []
for c in CALLS if not U.QUICK else TUNE + HELD_OUT:
    half = "tuning" if int(c["call"][2:]) <= 12 else "held-out"
    segs = vad(c["energy_db"], 12, 6, 200)
    rows = [dict(r, check="end_of_turn") for r in turn_outcomes(c, endpoints_hold(segs, c["words"], SILENCE_MS, HOLD_MS))]
    rows += [dict(r, check="interruption") for r in interruption_outcomes(c, segs, MIN_MS)]
    for r in rows:
        try:
            why = reason(r, c)
        except NotImplementedError:
            why = "(reason not written yet)" if r["outcome"] != "ok" else ""
        LOG.append({"call": r["call"], "seg": r["seg"], "half": half, "kind": r["kind"], "check": r["check"], "outcome": r["outcome"],
                    **{k: r[k] for k in ("delay_ms", "at_ms", "stop_ms") if r.get(k) is not None}, "reason": why})
LOG.sort(key=lambda r: (r["seg"], r["check"]))
U.write_jsonl(U.OUT / "2.1_turn_log.jsonl", LOG)
SUMMARY = {}
for half in ("tuning", "held-out"):
    rows = [r for r in LOG if r["half"] == half]
    SUMMARY[half] = {"turns": sum(r["check"] == "end_of_turn" for r in rows),
                     "sounds_during_agent": sum(r["check"] == "interruption" for r in rows),
                     "failed": {o: sum(r["outcome"] == o for r in rows) for o in ("cut_in", "late", "missed", "false_stop")}}
print(SUMMARY)
for r in LOG:
    if r["outcome"] != "ok":
        print(r["seg"], r["half"], r["check"], r["outcome"], "·", r["reason"])
U.check(len({(r["seg"], r["check"]) for r in LOG}) == len(LOG),
        "one log line per caller turn and per sound during the agent's speech, saved in out/2.1_turn_log.jsonl")

# %% [markdown]
# ## 7 · The settings note (12 min)
#
# The second engineer reviews every change of setting before it goes live, and the head of customer
# service approves it. Write the note they read: the settings, the evidence on the held-out calls
# (not the tuning calls), the failures that remain and what would fix them, and what to watch after
# the change. The cell below writes the numbers; edit the four lines in it.

# %%
NOTE = f"""# Turn-taking settings for the visit line: proposal for review

Settings: detector start {12} dB and stop {6} dB above the noise floor, hangover 200 ms;
silence {SILENCE_MS} ms; hold {HOLD_MS} ms after a digit or a filler; barge-in after {MIN_MS} ms
unless only backchannel words were heard.

Tuned on S-01 to S-12; reported on S-13 to S-20: {SUMMARY['held-out']}

1. What the evidence on the held-out calls shows: ...
2. The failures that remain, and what would fix them: ...
3. What this costs in latency against the Lab 1.1 budget: ...
4. What to watch after the change, and who decides: ...
"""
(U.OUT / "2.1_settings.md").write_text(NOTE, encoding="utf-8")
print(NOTE)
U.log_run("2.1", silence_ms=SILENCE_MS, hold_ms=HOLD_MS, min_ms=MIN_MS, hold_written=HOLD_DONE,
          tuning=SUMMARY["tuning"], held_out=SUMMARY["held-out"])

# %% [markdown]
# Edit the four lines in `out/2.1_settings.md` (or in the cell above and run it again). Hand in
# `out/2.1_turn_log.jsonl`, `out/2.1_settings.md` and your line of `out/run_log.jsonl`.

# %% [markdown]
# ## ✱ Stretch · A different silence threshold after the agent asks for a number
#
# The agent knows what it just asked (`asks` in each agent line: `number`, `day` or `confirm`).
# Without the hold list, use a longer silence wait for the turn that answers a request for a number,
# and the ordinary wait elsewhere. Compare it with the hold rule: which cut-ins does each remove,
# what does each cost, and which would still work if the recogniser's words came late? Then try the
# same idea for the turn that answers "which day?", where the remaining cut-ins are.

# %% [markdown]
# ## Checkpoint
#
# 1. Why tune on S-01 to S-12 and report on S-13 to S-20?
#    <details><summary>Answer</summary>Settings chosen on a set of calls fit those calls; only calls not used for tuning show how they will do on new callers. Reporting the tuning calls would flatter the settings.</details>
# 2. The hold rule left some cut-ins. Why can it not catch them, and what could?
#    <details><summary>Answer</summary>They are pauses after a content word with no filler, so the words give no sign the caller is still speaking. A longer silence wait would, at a cost on every turn; so might a model of turn completion that reads the words and the audio, or the stretch rule for questions that expect a long answer.</details>
# 3. Why does the barge-in rule wait a few hundred milliseconds before it may stop the agent?
#    <details><summary>Answer</summary>Backchannels and short noises are over within a few hundred milliseconds; waiting that long lets them pass. A longer wait makes the caller talk over the agent for longer before it stops.</details>
