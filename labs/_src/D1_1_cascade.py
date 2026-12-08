# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = []
# ///
# %% [markdown]
# # Lab 1.1 · Trace latency in a cascaded agent
#
# Day 1 · Session 1 (The cascaded pipeline and its latency budget) · 105 min. Graded lab. AI-tutor:
# an assistant may explain code and errors; the trace, the numbers and the written part are yours.
#
# The home maintenance company's visit line answers callers with a cascaded agent: a voice activity
# detector, a recogniser, a language model with the scheduling system as a tool, and a synthesiser,
# over the telephony sandbox. The head of customer service has set a target: **from the end of the
# caller's last word to the first audio the caller hears, at most 1,500 ms at the median and
# 2,000 ms at the 90th percentile.** The first version is far from it. You trace twelve test turns
# stage by stage, find where the time goes, and stream every stage until the trace meets the target
# or shows what is left.
#
# **About the stand-ins.** The recogniser, model, synthesiser and scheduling system are stand-ins
# written by the course (`voicelab.py`), with timings from `data/latency/profiles.json`: assumed
# figures for teaching, not measurements of any product. Your async code runs for real; only the
# clock is simulated, so every run gives the same trace.
#
# **Tasks**
# - [ ] 1 · Run the first agent and read one trace (10 min)
# - [ ] 2 · Per-stage time from the events (15 min)
# - [ ] 3 · Time to first audio, median and 90th percentile (10 min)
# - [ ] 4 · Stream the recogniser and the synthesiser (20 min)
# - [ ] 5 · Cut the model's stream at clause boundaries (20 min)
# - [ ] 6 · Speak while the tool works (15 min)
# - [ ] 7 · The trace against the target (15 min)
# - [ ] ✱ Stretch · Start the slot lookup from the partial transcript, and count the wasted lookups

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
FRAME_MS = PROFILE["vad"]["frame_ms"]
print(len(TURNS), "test turns · target:", TARGET["p50_ms"], "ms median,", TARGET["p90_ms"], "ms at p90")
for t in TURNS[:3]:
    print(t["turn"], t["lang"], t["dialect"], "·", t["said"], "· tool:", (t["tool"] or {}).get("name"))

# %% [markdown]
# ## 1 · Run the first agent and read one trace (10 min)
#
# Read `first_agent` before you run it. Each stage waits for the whole output of the stage before
# it: the detector waits for 800 ms of silence, the recogniser transcribes the whole turn, the
# model's whole reply is collected, and only then is it synthesised. Every stage writes events to the
# tracer (`tracer.mark(turn, stage, event)`); the time is simulated milliseconds.
#
# The detector here uses the `speech` flag each frame carries. On Day 2 you write a real one.

# %%
def make_services():
    return (U.StandInRecogniser(), U.StandInModel(U.load_turns()), U.StandInSynthesiser(), U.SlotBackEnd())


async def detect_end(q_in, q_stt, silence_ms):
    """Forward frames to the recogniser until silence_ms of non-speech follows speech."""
    silence, heard = 0, False
    while True:
        f = await q_in.get()
        if f is U.END:
            return
        q_stt.put_nowait(f)
        if f.speech:
            heard, silence = True, 0
        elif heard:
            silence += FRAME_MS
            if silence >= silence_ms:
                return


async def first_agent(turn, tracer, silence_ms=800):
    tid = turn["turn"]
    stt, llm, tts, backend = make_services()
    q_in, q_stt = asyncio.Queue(), asyncio.Queue()
    feeder = asyncio.create_task(U.caller_audio(turn, q_in, tracer=tracer))
    await detect_end(q_in, q_stt, silence_ms)
    tracer.mark(tid, "vad", "end_of_turn")
    q_stt.put_nowait(U.END)
    text = await stt.batch(q_stt)                      # the whole turn, then transcribe
    tracer.mark(tid, "recogniser", "final", text=text)
    tracer.mark(tid, "model", "request")
    reply = []
    async for item in llm.stream(tid, text):
        if isinstance(item, U.ToolCall):
            tracer.mark(tid, "tool", "start", name=item.name)
            result = await backend.call(item.name, item.args)
            tracer.mark(tid, "tool", "end")
            llm.tool_result(tid, result)
        else:
            if not reply:
                tracer.mark(tid, "model", "first_token")
            reply.append(item.text)
    tracer.mark(tid, "model", "done")
    tracer.mark(tid, "synthesiser", "request", text=" ".join(reply)[:30])
    chunks = await tts.batch(" ".join(reply))          # the whole reply, then synthesise
    tracer.mark(tid, "synthesiser", "first_chunk")
    speaker = U.Speaker(tid, tracer)
    for c in chunks:
        await speaker.play(c)
    await speaker.drain()
    feeder.cancel()


async def run_all(agent, **kw):
    tracer = U.Tracer()
    for turn in TURNS:
        await agent(turn, tracer, **kw)
    return tracer


TRACE_V0 = U.run(run_all(first_agent))
TRACE_V0.show("T-01")

# %% [markdown]
# **Look at** the gaps between consecutive events of T-01. Which single wait is longest? Which
# waits would disappear if each stage passed on its output as soon as it had some?

# %% [markdown]
# ## 2 · Per-stage time from the events (15 min)
#
# A per-stage trace splits the time to first audio into the waits along its path, one milestone to
# the next:
#
# | Stage | From | To |
# |---|---|---|
# | endpoint | `caller · speech_end` | `vad · end_of_turn` (inbound delay plus the silence wait) |
# | recognition | `vad · end_of_turn` | `recogniser · final` |
# | model and tools | `recogniser · final` | the **first** `synthesiser · request` |
# | synthesis | the first `synthesiser · request` | the **first** `synthesiser · first_chunk` |
# | outbound | the first `synthesiser · first_chunk` | `caller · first_audio` |
#
# The five add up to the time to first audio. Add a sixth column, `tool`, for the time between
# `tool · start` and `tool · end` (0 when the turn used no tool): it is part of "model and tools".
#
# ✏️ **Exercise** · `stage_times(events)` takes the events of one turn and returns a dict with the six
# keys `endpoint`, `recognition`, `model_and_tools`, `synthesis`, `outbound`, `tool`, in ms.

# %%
STAGES = ["endpoint", "recognition", "model_and_tools", "synthesis", "outbound"]


def first(events, stage, event):
    return min(e["t_ms"] for e in events if e["stage"] == stage and e["event"] == event)


def stage_times(events):
    # BEGIN SOLUTION
    t = {
        "speech_end": first(events, "caller", "speech_end"),
        "eot": first(events, "vad", "end_of_turn"),
        "final": first(events, "recogniser", "final"),
        "tts_req": first(events, "synthesiser", "request"),
        "chunk": first(events, "synthesiser", "first_chunk"),
        "audio": first(events, "caller", "first_audio"),
    }
    starts = [e["t_ms"] for e in events if e["stage"] == "tool" and e["event"] == "start"]
    ends = [e["t_ms"] for e in events if e["stage"] == "tool" and e["event"] == "end"]
    return {
        "endpoint": round(t["eot"] - t["speech_end"], 1),
        "recognition": round(t["final"] - t["eot"], 1),
        "model_and_tools": round(t["tts_req"] - t["final"], 1),
        "synthesis": round(t["chunk"] - t["tts_req"], 1),
        "outbound": round(t["audio"] - t["chunk"], 1),
        "tool": round(sum(ends) - sum(starts), 1) if starts else 0.0,
    }
    # END SOLUTION

# %%
toy = [{"t_ms": 0, "stage": "caller", "event": "speech_end"}, {"t_ms": 900, "stage": "vad", "event": "end_of_turn"},
       {"t_ms": 1000, "stage": "recogniser", "event": "final"}, {"t_ms": 1100, "stage": "tool", "event": "start"},
       {"t_ms": 1600, "stage": "tool", "event": "end"}, {"t_ms": 1900, "stage": "synthesiser", "event": "request"},
       {"t_ms": 2100, "stage": "synthesiser", "event": "first_chunk"}, {"t_ms": 2200, "stage": "caller", "event": "first_audio"}]


def fallback_stage_times(events):
    """A cruder version (the safety net): one column for everything after the endpoint."""
    a, b, c = first(events, "caller", "speech_end"), first(events, "vad", "end_of_turn"), first(events, "caller", "first_audio")
    return {"endpoint": b - a, "recognition": 0, "model_and_tools": c - b, "synthesis": 0, "outbound": 0, "tool": 0}


try:
    st = stage_times(toy)
    U.check(st == {"endpoint": 900, "recognition": 100, "model_and_tools": 900, "synthesis": 200, "outbound": 100, "tool": 500},
            "the toy turn splits into 900, 100, 900, 200 and 100 ms, with 500 ms of tool inside")
except NotImplementedError:
    stage_times = fallback_stage_times
    print("(safety net: one column after the endpoint until you finish step 2)")


def stage_table(tracer):
    rows = []
    for turn in TURNS:
        st = stage_times(tracer.for_turn(turn["turn"]))
        rows.append({"turn": turn["turn"], **st, "ttfa": round(sum(st[s] for s in STAGES), 1)})
    return rows


def print_table(rows):
    cols = ["turn"] + STAGES + ["tool", "ttfa"]
    print(" ".join(f"{c:>15}" for c in cols))
    for r in rows:
        print(" ".join(f"{r[c]:>15}" if isinstance(r[c], str) else f"{r[c]:>15.0f}" for c in cols))


TABLE_V0 = stage_table(TRACE_V0)
print_table(TABLE_V0)

# %% [markdown]
# ## 3 · Time to first audio, median and 90th percentile (10 min)
#
# The target speaks of the median and the 90th percentile, not the mean: callers remember the slow
# turns. Use the nearest-rank percentile in `U.percentile(values, q)`.
#
# ✏️ **Exercise** · `summary(rows)` returns `{"mean": ..., "p50": ..., "p90": ..., "worst_stage": ...}`, where
# `worst_stage` is the stage with the largest total time over all turns.

# %%
def summary(rows):
    # BEGIN SOLUTION
    ttfa = [r["ttfa"] for r in rows]
    totals = {s: sum(r[s] for r in rows) for s in STAGES}
    return {"mean": round(sum(ttfa) / len(ttfa), 1), "p50": U.percentile(ttfa, 50), "p90": U.percentile(ttfa, 90),
            "worst_stage": max(totals, key=totals.get)}
    # END SOLUTION

# %%
toy_rows = [{"ttfa": v, "endpoint": v, "recognition": 0, "model_and_tools": 1, "synthesis": 0, "outbound": 0}
            for v in [1000, 1200, 1300, 1400, 5000]]
try:
    s = summary(toy_rows)
    U.check((s["p50"], s["p90"], s["mean"]) == (1300, 5000, 1980.0), "median 1300, p90 5000, mean 1980 on the toy rows")
except NotImplementedError:
    def summary(rows):
        ttfa = sorted(r["ttfa"] for r in rows)
        return {"mean": sum(ttfa) / len(ttfa), "p50": ttfa[len(ttfa) // 2], "p90": ttfa[-1], "worst_stage": "endpoint"}
    print("(safety net: a cruder summary until you finish step 3)")
SUMMARY_V0 = summary(TABLE_V0)
print("first agent:", SUMMARY_V0)

# %% [markdown]
# **Look at** the worst stage and the tool column together. Which part of the time could you hide
# from the caller without making any service faster?

# %% [markdown]
# ## 4 · Stream the recogniser and the synthesiser (20 min)
#
# A streaming recogniser sends partial transcripts while the caller speaks, and its final transcript
# shortly after the end of the turn, whatever the length of the turn. A streaming synthesiser sends
# its first audio before the rest is made. `stt.stream(queue)` is an async generator of
# `("partial", text)` and `("final", text)`; `tts.stream(text)` is an async generator of audio chunks.
#
# ✏️ **Exercise** · Write `recognise(stt, q_stt, tracer, tid)`, which marks every partial
# (`"recogniser", "partial"`) and returns the final text after marking `"recogniser", "final"`; and
# `speak(tts, text, speaker, tracer, tid)`, which marks `"synthesiser", "request"` before it asks,
# `"synthesiser", "first_chunk"` when the first chunk arrives, and plays every chunk.

# %%
async def recognise(stt, q_stt, tracer, tid):
    # BEGIN SOLUTION
    async for kind, text in stt.stream(q_stt):
        tracer.mark(tid, "recogniser", kind, text=text)
        if kind == "final":
            return text
    # END SOLUTION


async def speak(tts, text, speaker, tracer, tid):
    # BEGIN SOLUTION
    tracer.mark(tid, "synthesiser", "request", text=text[:30])
    n = 0
    async for chunk in tts.stream(text):
        if n == 0:
            tracer.mark(tid, "synthesiser", "first_chunk")
        n += 1
        await speaker.play(chunk)
    # END SOLUTION


async def streaming_agent(turn, tracer, silence_ms=800, clauses=None, filler=False):
    """Version 2: streaming recognition and synthesis. Steps 5 and 6 pass clauses= and filler=."""
    tid = turn["turn"]
    stt, llm, tts, backend = make_services()
    q_in, q_stt = asyncio.Queue(), asyncio.Queue()
    feeder = asyncio.create_task(U.caller_audio(turn, q_in, tracer=tracer))
    heard = asyncio.create_task(recognise(stt, q_stt, tracer, tid))
    await detect_end(q_in, q_stt, silence_ms)
    tracer.mark(tid, "vad", "end_of_turn")
    q_stt.put_nowait(U.END)
    text = await heard
    tracer.mark(tid, "model", "request")
    speaker = U.Speaker(tid, tracer)
    say_queue = asyncio.Queue()

    async def mouth():  # speaks queued texts one after the other
        while (piece := await say_queue.get()) is not None:
            await speak(tts, piece, speaker, tracer, tid)

    mouth_task = asyncio.create_task(mouth())

    async def model_text():
        async for item in llm.stream(tid, text):
            if isinstance(item, U.ToolCall):
                tracer.mark(tid, "tool", "start", name=item.name)
                if filler:
                    say_queue.put_nowait(U.FILLERS[turn["lang"]])
                result = await backend.call(item.name, item.args)
                tracer.mark(tid, "tool", "end")
                llm.tool_result(tid, result)
            else:
                yield item.text

    if clauses is None:
        words = [w async for w in model_text()]
        say_queue.put_nowait(" ".join(words))
    else:
        async for clause in clauses(model_text()):
            say_queue.put_nowait(clause)
    say_queue.put_nowait(None)
    await mouth_task
    await speaker.drain()
    feeder.cancel()


try:
    TRACE_V2 = U.run(run_all(streaming_agent))
    STREAMED = True
except NotImplementedError:
    recognise, speak = U.fallback_recognise, U.fallback_speak
    TRACE_V2, STREAMED = U.run(run_all(streaming_agent)), False
    print("(safety net: the course's streaming versions until you finish step 4)")
TABLE_V2 = stage_table(TRACE_V2)
print_table(TABLE_V2)
print("streaming recognition and synthesis:", summary(TABLE_V2))
if STREAMED:
    U.check(summary(TABLE_V2)["p50"] < SUMMARY_V0["p50"], "streaming the two ends lowers the median")

# %% [markdown]
# ## 5 · Cut the model's stream at clause boundaries (20 min)
#
# The synthesiser still waits for the model's whole reply. Send it the first clause as soon as the
# model has written it: a clause ends at a word that ends with `,` `.` `?` `!` `،` or `؟` once it has
# at least three words, or after twelve words in any case.
#
# ✏️ **Exercise** · `clauses(words)` is an async generator: it reads words from the async iterator
# `words` and yields clause strings; the last, unfinished clause is yielded at the end.

# %%
ENDINGS = (",", ".", "?", "!", "،", "؟")


async def clauses(words):
    if False:
        yield ""  # keeps this an async generator before you fill it in
    # BEGIN SOLUTION
    buf = []
    async for w in words:
        buf.append(w)
        if (w.endswith(ENDINGS) and len(buf) >= 3) or len(buf) >= 12:
            yield " ".join(buf)
            buf = []
    if buf:
        yield " ".join(buf)
    # END SOLUTION

# %%
async def _toy_clauses():
    async def gen():
        for w in "Yes. I can book that, for Thursday morning or for Saturday evening, which suits you?".split():
            yield w
    return [c async for c in clauses(gen())]

try:
    got = U.run(_toy_clauses())
    U.check(got == ["Yes. I can book that,", "for Thursday morning or for Saturday evening,", "which suits you?"],
            "a one-word sentence waits for more words; a clause needs three words before it ends")
    TRACE_V3 = U.run(run_all(streaming_agent, clauses=clauses))
except NotImplementedError:
    TRACE_V3 = TRACE_V2
    clauses = None
    print("(safety net: no clause cutting until you finish step 5)")
TABLE_V3 = stage_table(TRACE_V3)
print_table(TABLE_V3)
print("plus clause cutting:", summary(TABLE_V3))

# %% [markdown]
# ## 6 · Speak while the tool works (15 min)
#
# On a tool turn the caller hears nothing while the scheduling system answers. A short spoken filler,
# started the moment the model asks for the tool, fills that gap: `streaming_agent(..., filler=True)`
# queues `U.FILLERS[lang]` before it awaits the tool.
#
# ✏️ **Exercise** · Write `useful_audio_ms(events)`: the time from `caller · speech_end` to the first
# `caller · audio` event whose text is not part of a filler, so you can report both numbers honestly.
# (The speaker marks `caller · audio` with the text of every chunk it starts to play.)

# %%
def useful_audio_ms(events):
    # BEGIN SOLUTION
    end = first(events, "caller", "speech_end")
    fillers = list(U.FILLERS.values())
    useful = [e["t_ms"] for e in events if e["stage"] == "caller" and e["event"] == "audio"
              and not any(e["text"] in f for f in fillers)]
    return round(min(useful) - end, 1)
    # END SOLUTION

# %%
TRACE_V4 = U.run(run_all(streaming_agent, clauses=clauses, filler=True))
TABLE_V4 = stage_table(TRACE_V4)
print_table(TABLE_V4)
SUMMARY_V4 = summary(TABLE_V4)
print("plus fillers:", SUMMARY_V4)
try:
    USEFUL = {t["turn"]: useful_audio_ms(TRACE_V4.for_turn(t["turn"])) for t in TURNS}
    tool_turns = [t["turn"] for t in TURNS if t["tool"]]
    U.check(all(USEFUL[k] > r["ttfa"] for k in tool_turns for r in TABLE_V4 if r["turn"] == k),
            "on every tool turn the useful answer comes after the filler")
    print("time to the first useful audio:", USEFUL)
except NotImplementedError:
    USEFUL = {}
    print("(safety net: no useful-audio column until you finish step 6)")

# %% [markdown]
# ## 7 · The trace against the target (15 min)
#
# Now the largest stage left is waiting for silence. The detector waits 800 ms; try shorter waits
# and see what the target needs. A shorter wait is not free: a caller who pauses inside a phone
# number is cut off. That trade is Lab 2.1's; here, note the shortest wait that meets the target.
#
# Then save the trace and the table of the version you recommend, and write three lines in the cell
# below the table: the stage you cut first and why, what fillers hide and what they do not, and what
# the remaining budget depends on.

# %%
SWEEP = []
for silence in [800, 700, 600, 500]:
    tr = U.run(run_all(streaming_agent, silence_ms=silence, clauses=clauses, filler=True))
    s = summary(stage_table(tr))
    SWEEP.append({"silence_ms": silence, **s, "meets": s["p50"] <= TARGET["p50_ms"] and s["p90"] <= TARGET["p90_ms"]})
for row in SWEEP:
    print(row)
CHOSEN = next((r["silence_ms"] for r in SWEEP if r["meets"]), 500)
FINAL = U.run(run_all(streaming_agent, silence_ms=CHOSEN, clauses=clauses, filler=True))
FINAL_TABLE = stage_table(FINAL)
print_table(FINAL_TABLE)
U.OUT.mkdir(exist_ok=True)
FINAL.save(U.OUT / "1.1_trace.jsonl")
U.write_jsonl(U.OUT / "1.1_stage_table.jsonl", FINAL_TABLE)
U.check(Path(U.OUT / "1.1_trace.jsonl").exists(), "the per-stage trace is saved in out/1.1_trace.jsonl")
U.log_run("1.1", first_agent=SUMMARY_V0, recommended={"silence_ms": CHOSEN, **summary(FINAL_TABLE)},
          sweep=SWEEP, useful_audio_ms=USEFUL)

# %% [markdown]
# **Your three lines** (edit this cell):
#
# 1. The stage I cut first, and the evidence in the table: ...
# 2. What the fillers hide, and what they do not: ...
# 3. What the remaining budget depends on: ...

# %% [markdown]
# ## ✱ Stretch · Start the slot lookup from the partial transcript
#
# On T-01 and T-05 the day is known from a partial transcript before the turn ends. Start
# `check_slots` as soon as a partial names a day, and use the result if the final transcript agrees.
# Count how often the early lookup is wasted (the caller changes the day in the same turn), and what
# it saves on the turns where it is not.

# %% [markdown]
# ## Checkpoint
#
# 1. Why is the 90th percentile in the target and not only the mean?
#    <details><summary>Answer</summary>The caller lives through single turns, not averages: a few slow turns, such as the tool turns, feel broken even when the mean looks fine. The percentile makes the tail part of the target.</details>
# 2. Streaming the recogniser and the synthesiser removed the largest stage of the first agent. Why
#    did "model and tools" then become the largest, and what removed most of it?
#    <details><summary>Answer</summary>The streaming synthesiser still waited for the model's whole reply, so the time the model spent writing it moved into that stage. Cutting the reply into clauses let the synthesiser start after the first clause, so the two stages overlap.</details>
# 3. A filler brings the first audio forward on a tool turn. What must the trace still report?
#    <details><summary>Answer</summary>The time to the first useful audio, the answer itself, which still waits for the tool. Reporting only the filler time would hide the tool's latency.</details>
#
# **Carry forward:** `out/1.1_trace.jsonl`, `out/1.1_stage_table.jsonl` and the line in
# `out/run_log.jsonl`. Lab 1.2 compares a speech-to-speech session with this streaming agent; if you
# did not finish, it loads `data/latency/streaming_trace.jsonl` instead.
