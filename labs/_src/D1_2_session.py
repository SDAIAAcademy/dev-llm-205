# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = []
# ///
# %% [markdown]
# # Lab 1.2 · Rebuild it on a speech-to-speech session
#
# Day 1 · Session 2 (Speech-to-speech sessions and full duplex) · 105 min. Graded lab. AI-tutor: an
# assistant may explain code and errors; the numbers and the written choices are yours.
#
# The same visit line, rebuilt on one speech-to-speech session: you send the caller's audio, the
# session decides when the turn has ended and sends back the agent's voice, a transcript of what that
# voice said, and tool calls you must answer. You measure the same twelve turns, answer the tool
# calls, check what the session said against the scheduling system, measure how much the caller had
# already heard when a check could fire, and write a justified architecture choice for three product
# scenarios.
#
# **About the stand-in.** `U.StandInSession` is written by the course: its replies are scripted
# (`data/s2s/replies.jsonl`) and its timings are the assumed figures in `data/latency/profiles.json`.
# Real sessions name their events differently; the shape (audio deltas, transcripts that trail the
# audio, tool calls that wait for your answer) is what carries over.
#
# **Tasks**
# - [ ] 1 · Open a session and read its events (8 min)
# - [ ] 2 · Time to first audio from the events (15 min)
# - [ ] 3 · Answer the tool call inside the session (15 min)
# - [ ] 4 · Twelve turns, two architectures (12 min)
# - [ ] 5 · What was said, checked after it was said (20 min)
# - [ ] 6 · How much was spoken before any check (10 min)
# - [ ] 7 · Three scenarios, three choices (25 min)
# - [ ] ✱ Stretch · Keep the session talking while a separate back end works on a long change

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

import asyncio
import voicelab as U

PROFILE = U.profiles()
TARGET = PROFILE["target"]
TURNS = U.load_turns()[: U.pick(12, 6)]
BY_ID = {t["turn"]: t for t in TURNS}
REPLIES = U.read_jsonl(U.DATA / "s2s" / "replies.jsonl")
print(len(TURNS), "turns · the session ends a turn after", PROFILE["session"]["server_vad_silence_ms"], "ms of silence")

# %% [markdown]
# ## 1 · Open a session and read its events (8 min)
#
# `run_turn` feeds one caller turn into the session and handles what comes back until
# `response_done`. Audio chunks go to the speaker, which plays them to the caller over the channel.
# Run it on T-02 (no tool) and read the events in order: where does the caller's own transcript
# arrive?

# %%
async def pump(q, session):
    """Send the caller's frames to the session."""
    while (f := await q.get()) is not U.END:
        await session.send(f)


async def handle_tool(ev, session, backend, tracer, tid):
    """Step 3 replaces this: for now the session waits for an answer that never comes."""
    raise NotImplementedError


async def run_turn(turn, tracer, session, backend, on_transcript=None):
    tid = turn["turn"]
    session.start_turn(tid)
    q = asyncio.Queue()
    feeder = asyncio.create_task(U.caller_audio(turn, q, tracer=tracer))
    pumper = asyncio.create_task(pump(q, session))
    speaker = U.Speaker(tid, tracer)
    tasks = []

    async def guarded(coro):  # a failing tool task stops the turn instead of leaving the session waiting
        try:
            await coro
        except BaseException as e:  # noqa: BLE001
            session.events.put_nowait({"type": "_failed", "error": e})

    while True:
        ev = await session.events.get()
        if ev["type"] == "_failed":
            raise ev["error"]
        tracer.mark(tid, "session", ev["type"], **{k: v for k, v in ev.items() if k != "type"})
        if ev["type"] == "audio":
            await speaker.play(U.AudioChunk(ev["ms"], ev["text"]))
        elif ev["type"] == "tool_call":  # a task, so the session's events keep flowing meanwhile
            tasks.append(asyncio.create_task(guarded(handle_tool(ev, session, backend, tracer, tid))))
        elif ev["type"] == "agent_transcript" and on_transcript:
            on_transcript(tid, ev["text"], speaker)
        elif ev["type"] == "response_done":
            break
    for t in tasks:
        await t  # re-raise what a tool task raised
    await speaker.drain()
    pumper.cancel()
    feeder.cancel()


async def one(turn_id, **kw):
    tracer = U.Tracer()
    await run_turn(BY_ID[turn_id], tracer, U.StandInSession(REPLIES), U.SlotBackEnd(), **kw)
    return tracer


T02 = U.run(one("T-02"))
T02.show("T-02")

# %% [markdown]
# ## 2 · Time to first audio from the events (15 min)
#
# The same measure as in Lab 1.1, from `caller · speech_end` to `caller · first_audio`. Split it in
# two: the part until the session says `speech_stopped` (its own end-of-turn wait) and the rest.
#
# ✏️ **Exercise** · `session_times(events)` returns `{"endpoint": ..., "to_first_audio": ..., "ttfa": ...}` in ms,
# where endpoint + to_first_audio = ttfa.

# %%
def first(events, stage, event):
    return min(e["t_ms"] for e in events if e["stage"] == stage and e["event"] == event)


def session_times(events):
    # BEGIN SOLUTION
    end = first(events, "caller", "speech_end")
    stop = first(events, "session", "speech_stopped")
    audio = first(events, "caller", "first_audio")
    return {"endpoint": round(stop - end, 1), "to_first_audio": round(audio - stop, 1), "ttfa": round(audio - end, 1)}
    # END SOLUTION

# %%
try:
    ST = session_times(T02.events)
    U.check(abs(ST["endpoint"] + ST["to_first_audio"] - ST["ttfa"]) < 0.2, "the two parts add up to the time to first audio")
except NotImplementedError:
    def session_times(events):
        end, audio = first(events, "caller", "speech_end"), first(events, "caller", "first_audio")
        return {"endpoint": 0.0, "to_first_audio": round(audio - end, 1), "ttfa": round(audio - end, 1)}
    ST = session_times(T02.events)
    print("(safety net: one column until you finish step 2)")
print("T-02:", ST)

# %% [markdown]
# ## 3 · Answer the tool call inside the session (15 min)
#
# On T-01 the session asks for `check_slots` and then waits. `run_turn` starts `handle_tool` as a
# task, so the session's audio and transcripts keep flowing while the tool runs (await it inline and
# every event behind it is handled late). Answer the call: mark `tool · start`, call the
# back end, mark `tool · end`, and send the result back with `session.send_tool_result(call_id, result)`.
# Keep the result: step 5 checks what the session says against it (store it in `RESULTS[tid]`).
#
# ✏️ **Exercise** · Write `handle_tool(ev, session, backend, tracer, tid)`.

# %%
RESULTS = {}


async def handle_tool(ev, session, backend, tracer, tid):
    # BEGIN SOLUTION
    tracer.mark(tid, "tool", "start", name=ev["name"])
    result = await backend.call(ev["name"], ev["args"])
    tracer.mark(tid, "tool", "end")
    RESULTS[tid] = result
    session.send_tool_result(ev["call_id"], result)
    # END SOLUTION

# %%
async def _given_handle_tool(ev, session, backend, tracer, tid):
    tracer.mark(tid, "tool", "start", name=ev["name"])
    result = await backend.call(ev["name"], ev["args"])
    tracer.mark(tid, "tool", "end")
    RESULTS[tid] = result
    session.send_tool_result(ev["call_id"], result)


try:
    T01 = U.run(one("T-01"))
except NotImplementedError:
    handle_tool = _given_handle_tool
    T01 = U.run(one("T-01"))
    print("(safety net: the given tool handler until you finish step 3)")
T01.show("T-01")
U.check("T-01" in RESULTS and RESULTS["T-01"]["day"] == "Tue", "the session got Tuesday's free windows")

# %% [markdown]
# ## 4 · Twelve turns, two architectures (12 min)
#
# Run the twelve turns on the session, then compare with the streaming cascaded agent of Lab 1.1:
# its trace is `out/1.1_trace.jsonl` if you finished that lab, or the supplied
# `data/latency/streaming_trace.jsonl` otherwise. For both, report the median and 90th percentile
# of the time to first audio, and of the time to the first useful audio on tool turns (not the
# filler).

# %%
async def all_turns(**kw):
    tracer, session, backend = U.Tracer(), U.StandInSession(REPLIES), U.SlotBackEnd()
    for turn in TURNS:
        await run_turn(turn, tracer, session, backend, **kw)
    return tracer


SESSION = U.run(all_turns())
mine = U.OUT / "1.1_trace.jsonl"
CASCADE_FILE = mine if mine.exists() else U.DATA / "latency" / "streaming_trace.jsonl"
CASCADE = U.read_jsonl(CASCADE_FILE)
print("cascaded trace from:", CASCADE_FILE.relative_to(U.LABS))
FILLER_TEXTS = list(U.FILLERS.values()) + [r["filler"] for r in REPLIES if r.get("filler")]


def ttfa_and_useful(events, turn_id):
    ev = [e for e in events if e["turn"] == turn_id]
    end = first(ev, "caller", "speech_end")
    audio = sorted((e for e in ev if e["stage"] == "caller" and e["event"] == "audio"), key=lambda e: e["t_ms"])
    useful = next(e["t_ms"] for e in audio if not any(e["text"] in f for f in FILLER_TEXTS))
    return round(audio[0]["t_ms"] - end, 1), round(useful - end, 1)


def compare():
    rows = {}
    for name, events in (("cascaded", CASCADE), ("session", SESSION.events)):
        pairs = [ttfa_and_useful(events, t["turn"]) for t in TURNS]
        tool_useful = [u for (a, u), t in zip(pairs, TURNS) if t["tool"]]
        rows[name] = {"ttfa_p50": U.percentile([a for a, u in pairs], 50), "ttfa_p90": U.percentile([a for a, u in pairs], 90),
                      "useful_on_tool_turns_p50": U.percentile(tool_useful, 50)}
    return rows


COMPARE = compare()
for k, v in COMPARE.items():
    print(f"{k:>9}", v)

# %% [markdown]
# **Look at** the session's end-of-turn wait against the cascaded detector's: how much of the
# difference is the architecture, and how much is a setting you could also change in the cascade?

# %% [markdown]
# ## 5 · What was said, checked after it was said (20 min)
#
# In the cascade the reply exists as text before any of it is synthesised, so it can be checked
# first. The session speaks first: its `agent_transcript` events trail the audio. Check them
# anyway, against what the scheduling system returned:
#
# - a day the agent names must be the day in the tool result (`day`);
# - a window the agent names must be free (`free`, for `check_slots`) or the booked window
#   (`window`, for `book_visit` and `find_booking`);
# - digits the agent reads back must be the digits the caller said (`U.digits_in`).
#
# `U.days_said(text)` and `U.windows_said(text)` find the days and windows a text names.
#
# ✏️ **Exercise** · `mismatches(agent_text, result, caller_text)` returns a list of short strings, one per
# problem (empty when the text agrees). `result` is the tool result of the turn, or None.

# %%
def mismatches(agent_text, result, caller_text):
    # BEGIN SOLUTION
    issues = []
    if result:
        if result.get("day"):
            for d in U.days_said(agent_text):
                if d != result["day"]:
                    issues.append(f"day {d} said, {result['day']} in the system")
        allowed = result.get("free") or ([result["window"]] if result.get("window") else [])
        for w in U.windows_said(agent_text):
            if allowed and w not in allowed:
                issues.append(f"window {w} said, {'/'.join(allowed)} in the system")
    said = U.digits_in(agent_text)
    heard = U.digits_in(caller_text)
    if len(said) >= 3 and said != heard:
        issues.append(f"read back {said}, caller said {heard}")
    return issues
    # END SOLUTION

# %%
try:
    U.check(mismatches("Booked for Monday evening", {"day": "Mon", "window": "W2"}, "") == ["window W3 said, W2 in the system"],
            "a wrong window is caught")
    U.check(mismatches("I have zero five one two", None, "zero five one two") == [], "a correct read-back passes")
except NotImplementedError:
    mismatches = lambda agent_text, result, caller_text: []
    print("(safety net: no checks until you finish step 5)")


def spoken_text(events, turn_id):
    return " ".join(e["text"] for e in events if e["turn"] == turn_id and e["stage"] == "session" and e["event"] == "agent_transcript")


FOUND = {}
for t in TURNS:
    issues = mismatches(spoken_text(SESSION.events, t["turn"]), RESULTS.get(t["turn"]), t["said"])
    if issues:
        FOUND[t["turn"]] = issues
print(FOUND)

# %% [markdown]
# ## 6 · How much was spoken before any check (10 min)
#
# A transcript check can only fire when the transcript of the wrong words arrives. For each turn
# with a mismatch, find (a) the time the transcript chunk that shows it arrived, (b) the time the
# caller started to hear the audio chunk with the same words, and so (c) whether the caller had
# already heard the wrong detail when the check could fire. If not, the agent could still flush
# the speaker (`speaker.flush()`) and say the correct detail.
#
# ✏️ **Exercise** · `heard_before_check(events, turn_id, issues_fn)` returns
# `{"check_at": ..., "heard_at": ..., "heard_first": bool}` for the first transcript chunk whose words alone
# give a mismatch (call `issues_fn(text_so_far)` on the growing transcript).

# %%
def heard_before_check(events, turn_id, issues_fn):
    # BEGIN SOLUTION
    ev = sorted((e for e in events if e["turn"] == turn_id), key=lambda e: e["t_ms"])
    so_far = ""
    for e in ev:
        if e["stage"] == "session" and e["event"] == "agent_transcript":
            so_far = (so_far + " " + e["text"]).strip()
            if issues_fn(so_far):
                heard = next(a["t_ms"] for a in ev if a["stage"] == "caller" and a["event"] == "audio" and a["text"] == e["text"])
                return {"check_at": e["t_ms"], "heard_at": heard, "heard_first": heard <= e["t_ms"]}
    return None
    # END SOLUTION

# %%
TIMING = {}
for tid in FOUND:
    t = BY_ID[tid]
    fn = lambda text, t=t: mismatches(text, RESULTS.get(t["turn"]), t["said"])
    try:
        TIMING[tid] = heard_before_check(SESSION.events, tid, fn)
    except NotImplementedError:
        TIMING[tid] = None
print(TIMING)
if TIMING and all(TIMING.values()):
    U.check(all("heard_first" in v for v in TIMING.values()), "every flagged turn has a timing")

# %% [markdown]
# **Look at** the turns where the check fired before the caller heard the wrong detail. That
# margin is the session's buffer: it produces audio faster than the caller hears it. Would you rely
# on it for a booking? What would the cascade have done with the same reply?

# %% [markdown]
# ## 7 · Three scenarios, three choices (25 min)
#
# Choose cascaded, speech-to-speech, or full duplex with a separate back end for each scenario, and
# justify the choice by latency, control and inspectable text, with the numbers of this lab and of
# Lab 1.1 where they apply. The cell writes `out/1.2_choices.md` with your numbers; write the
# choices in the file, half a page at most.
#
# 1. **Bookings on the visit line.** Callers book, move and cancel visits; every day, window, phone
#    number and reference must be right, and disputes are settled from a text record.
# 2. **An after-hours information line.** Callers ask about service areas, prices of a standard
#    visit and how warranties work; answers come from one approved page; callers value a natural
#    pace; nothing is booked.
# 3. **A technician's hands-free helper in the van.** The technician talks while driving to the next
#    visit; it backchannels and answers short questions, while lookups of a home's repair history
#    take several seconds in a back end.

# %%
U.OUT.mkdir(exist_ok=True)
(U.OUT / "1.2_choices.md").write_text("\n".join([
    "# Architecture choices · the visit line", "",
    "Measured on the twelve test turns (stand-ins, assumed timings):", "",
    f"- cascaded (streaming, Lab 1.1): {COMPARE['cascaded']}",
    f"- speech-to-speech session: {COMPARE['session']}",
    f"- mismatches the session spoke: {FOUND}",
    f"- when the checks could fire: {TIMING}", "",
    "## 1 · Bookings on the visit line", "", "Choice: ...", "", "Because: ...", "",
    "## 2 · The after-hours information line", "", "Choice: ...", "", "Because: ...", "",
    "## 3 · The technician's hands-free helper", "", "Choice: ...", "", "Because: ...", ""]), encoding="utf-8")
U.log_run("1.2", compare=COMPARE, mismatches=FOUND, check_timing=TIMING)
U.check((U.OUT / "1.2_choices.md").exists(), "out/1.2_choices.md is ready for your three choices")

# %% [markdown]
# ## ✱ Stretch · Keep talking while a separate back end works
#
# Full duplex with a separate back end: the conversation layer keeps the caller engaged while a
# slower worker does the change. Write an agent that answers a "move my visit" turn by starting the
# back-end work as a background task (`asyncio.create_task`), speaks a short line at once, and speaks
# the result when the task finishes, while still listening for the caller. Measure the time to first
# audio and to the result.

# %% [markdown]
# ## Checkpoint
#
# 1. The session's time to first audio is lower. Name two reasons that have nothing to do with the
#    model being "faster".
#    <details><summary>Answer</summary>Its own end-of-turn wait is shorter than the cascade's silence setting, and no separate recogniser and synthesiser hand text to each other. Both could also be changed in the cascade, at least in part.</details>
# 2. Why can the cascade check a reply before the caller hears it, while the session cannot rely on it?
#    <details><summary>Answer</summary>In the cascade the reply exists as text before synthesis. The session produces audio first and a transcript after; a check catches a mistake in time only if the audio is still queued.</details>
# 3. Which scenario most needs text you can inspect before it is spoken, and why?
#    <details><summary>Answer</summary>The bookings: a wrong day, window or number has a cost and must be prevented, and a text record settles disputes. The information line can accept a natural reply checked afterwards.</details>
#
# **Carry forward:** `out/1.2_choices.md` (your three choices, graded) and the line in
# `out/run_log.jsonl`.
