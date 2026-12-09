"""Helpers shared by the DEV-LLM-205 labs: simulated time for asyncio, the case data, a tracer,
the stand-in recogniser, language model, synthesiser and speech-to-speech session, the slot back
end, and run logs.

Everything runs on a laptop processor with the standard library. Nothing downloads a model and
nothing records or plays a voice. The stand-ins are written by the course: their timings come
from data/latency/profiles.json and are assumed figures for teaching, not measurements of any
product. Your async code runs for real on them; only the clock is simulated, so a run of twelve
calls takes a fraction of a second and gives the same trace every time.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import selectors
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

LABS = Path(__file__).resolve().parent
DATA = LABS / "data"
OUT = LABS / "out"
QUICK = os.environ.get("VOICE_QUICK") == "1"


def pick(full, quick):
    """The small value in quick mode (VOICE_QUICK=1), the full value otherwise."""
    return quick if QUICK else full


# ------------------------------------------------------------------ files and checks

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def check(condition, message):
    """Stop with the message when the condition is false; print it when true."""
    if not condition:
        raise AssertionError(message)
    print("ok ·", message)


def log_run(lab: str, **metrics):
    """Append one line to out/run_log.jsonl: the lab, the metrics you report, when it ran (UTC)."""
    OUT.mkdir(exist_ok=True)
    row = {"lab": lab, "ran_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **metrics}
    with open(OUT / "run_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
    print("logged to out/run_log.jsonl:", lab)


def percentile(values, q):
    """Nearest-rank percentile: the smallest value with at least q percent of values at or below it."""
    v = sorted(values)
    if not v:
        return float("nan")
    k = max(1, -(-len(v) * q // 100))  # ceiling of n * q / 100
    return v[int(k) - 1]


# ------------------------------------------------------------------ simulated time for asyncio

class _VirtualSelector(selectors.SelectSelector):
    """A selector that never waits: when the loop would sleep, the clock jumps forward."""

    def __init__(self, clock):
        super().__init__()
        self.clock = clock

    def select(self, timeout=None):
        if timeout is None:
            raise RuntimeError("deadlock: every task waits for something that never comes "
                               "(a queue nobody fills, an event nobody sets)")
        if timeout > 0:
            self.clock[0] += timeout
        return super().select(0)


class VirtualLoop(asyncio.SelectorEventLoop):
    """An asyncio event loop whose time() is simulated: asyncio.sleep(0.5) takes no real time."""

    def __init__(self):
        self._vnow = [0.0]
        super().__init__(_VirtualSelector(self._vnow))
        self._clock_resolution = 1e-9

    def time(self):
        return self._vnow[0]


def run(coro):
    """Run a coroutine on simulated time and return its result.

    It runs on its own loop in a worker thread, so it works in a notebook (which already has a
    loop) and in a script alike. Exceptions are raised here, unchanged.
    """
    box = {}

    def target():
        loop = VirtualLoop()
        asyncio.set_event_loop(loop)
        try:
            box["value"] = loop.run_until_complete(coro)
        except BaseException as e:  # noqa: BLE001 - re-raised in the caller's thread
            box["error"] = e
        finally:
            # cancel what is still running (a feeder, a reader), as asyncio.run does, so an
            # exercise that stops early leaves no "Task was destroyed" warnings behind
            left = [t for t in asyncio.all_tasks(loop) if not t.done()]
            for t in left:
                t.cancel()
            if left:
                loop.run_until_complete(asyncio.gather(*left, return_exceptions=True))
            loop.run_until_complete(loop.shutdown_asyncgens())
            loop.close()

    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join()
    if "error" in box:
        raise box["error"]
    return box.get("value")


def now_ms() -> float:
    """Simulated milliseconds since the loop started (inside run())."""
    return round(asyncio.get_running_loop().time() * 1000, 1)


async def sleep_ms(ms: float):
    await asyncio.sleep(max(0.0, ms) / 1000)


# ------------------------------------------------------------------ the tracer

class Tracer:
    """Collects events: (t_ms, turn, stage, event, detail). Times are simulated milliseconds."""

    def __init__(self):
        self.events = []

    def mark(self, turn, stage, event, **detail):
        self.events.append({"t_ms": now_ms(), "turn": turn, "stage": stage, "event": event, **detail})

    def for_turn(self, turn):
        return [e for e in self.events if e["turn"] == turn]

    def show(self, turn, width=60):
        """Print one turn's events, with times relative to the end of the caller's speech."""
        ev = sorted(self.for_turn(turn), key=lambda e: e["t_ms"])
        t0 = next((e["t_ms"] for e in ev if e["event"] == "speech_end"), ev[0]["t_ms"] if ev else 0)
        for e in ev:
            extra = {k: v for k, v in e.items() if k not in ("t_ms", "turn", "stage", "event")}
            text = (" " + json.dumps(extra, ensure_ascii=False))[:width] if extra else ""
            print(f"{e['t_ms'] - t0:+9.1f} ms  {e['stage']:<12} {e['event']:<16}{text}")

    def save(self, path):
        write_jsonl(path, self.events)


# ------------------------------------------------------------------ the case data

PROFILES_FILE = DATA / "latency" / "profiles.json"


def profiles():
    return read_json(PROFILES_FILE)


def load_turns(path=DATA / "latency" / "turns.jsonl"):
    return read_jsonl(path)


@dataclass
class Frame:
    """20 ms of caller audio as the agent receives it: whether it holds speech, and the words that
    ended inside it. No sound is stored: the course represents calls by timings."""
    t_ms: float
    speech: bool
    words: list = field(default_factory=list)


END = object()  # put on a queue to say "the caller's turn has ended"


async def caller_audio(turn, queue: asyncio.Queue, channel="telephony_sandbox", tail_ms=2500, tracer=None):
    """Feed one caller turn into a queue, frame by frame, on simulated time.

    The caller starts speaking at the turn's first word time (measured from now). Each frame
    reaches the agent after the channel's inbound delay. After the last word the line stays
    silent for tail_ms, then END follows. The tracer gets 'speech_end' at the moment the
    caller's last word ends, at the caller.
    """
    prof = profiles()
    frame_ms = prof["vad"]["frame_ms"]
    inbound = prof["channel"][channel]["inbound_ms"] / 1000
    words = turn["words"]
    t_end = words[-1]["end_ms"]
    loop = asyncio.get_running_loop()
    if tracer is not None:
        loop.call_later(t_end / 1000, lambda: tracer.mark(turn["turn"], "caller", "speech_end"))
    t, wi = 0.0, 0
    while t < t_end + tail_ms:
        await sleep_ms(frame_ms)
        t += frame_ms
        speaking = any(w["start_ms"] < t and w["end_ms"] > t - frame_ms for w in words)
        ended = []
        while wi < len(words) and words[wi]["end_ms"] <= t:
            ended.append(words[wi]["w"])
            wi += 1
        loop.call_later(inbound, queue.put_nowait, Frame(t_ms=t, speech=speaking, words=ended))
    loop.call_later(inbound + 1e-6, queue.put_nowait, END)


# ------------------------------------------------------------------ stand-in services

@dataclass
class Token:
    text: str


@dataclass
class ToolCall:
    name: str
    args: dict


@dataclass
class AudioChunk:
    ms: float
    text: str


class StandInRecogniser:
    """Stands in for a speech recogniser. It reads the words carried by the frames (the course's
    synthetic calls carry their own transcript), and takes the time the profile says.

    batch(queue): waits for END, then returns the whole transcript after a processing time that
    grows with the length of the audio, as a file-based recogniser does.
    stream(queue): an async generator of ('partial', text) as words end, and ('final', text)
    shortly after END.
    """

    def __init__(self, profile=None):
        self.p = (profile or profiles())["recogniser"]

    async def batch(self, queue):
        words, n_frames = [], 0
        while (f := await queue.get()) is not END:
            n_frames += 1
            words += f.words
        audio_s = n_frames * profiles()["vad"]["frame_ms"] / 1000
        await sleep_ms(self.p["batch_fixed_ms"] + self.p["batch_per_audio_s_ms"] * audio_s)
        return " ".join(words)

    async def stream(self, queue):
        words = []
        pending = asyncio.Queue()
        loop = asyncio.get_running_loop()

        async def reader():
            while (f := await queue.get()) is not END:
                if f.words:
                    words.extend(f.words)
                    snapshot = " ".join(words)
                    loop.call_later(self.p["partial_lag_ms"] / 1000, pending.put_nowait, ("partial", snapshot))
            await sleep_ms(self.p["final_ms"])
            await sleep_ms(0)
            pending.put_nowait(("final", " ".join(words)))

        task = asyncio.create_task(reader())
        try:
            while True:
                kind, text = await pending.get()
                yield kind, text
                if kind == "final":
                    break
        finally:
            task.cancel()


class StandInModel:
    """Stands in for a hosted language model that streams its reply. Its replies are scripted per
    test turn (the course wrote them); its timing comes from the profile. A turn that needs the
    slot back end first yields a ToolCall, then waits for .tool_result(), then streams the reply.
    """

    def __init__(self, turns, profile=None):
        self.p = (profile or profiles())["model"]
        self.script = {t["turn"]: t for t in turns}
        self._results = {}

    def tool_result(self, turn_id, result):
        self._results[turn_id].set_result(result)

    async def stream(self, turn_id, transcript):
        t = self.script[turn_id]
        await sleep_ms(self.p["first_token_ms"])
        if t.get("tool"):
            fut = asyncio.get_running_loop().create_future()
            self._results[turn_id] = fut
            yield ToolCall(t["tool"]["name"], dict(t["tool"]["args"]))
            await fut
            await sleep_ms(self.p["first_token_after_tool_ms"])
        for i, w in enumerate(t["reply"].split()):
            if i:
                await sleep_ms(self.p["per_word_ms"])
            yield Token(w)


class SlotBackEnd:
    """Stands in for the company's scheduling system: a fixed calendar, fixed delays."""

    def __init__(self, profile=None):
        self.delay = (profile or profiles())["tools"]
        self.calendar = read_json(DATA / "latency" / "slots.json")

    async def call(self, name, args):
        await sleep_ms(self.delay[name])
        if name == "check_slots":
            day = args["day"]
            return {"day": day, "free": [w for w, n in self.calendar.get(day, {}).items() if n > 0]}
        if name == "book_visit":
            return {"booked": True, **args}
        if name == "find_booking":
            for b in self.calendar["bookings"]:
                if all(b.get(k) == v for k, v in args.items()):
                    return {"found": True, **b}
            return {"found": False}
        raise ValueError(f"unknown tool {name}")


class StandInSynthesiser:
    """Stands in for a text-to-speech service.

    batch(text): after a fixed time plus a time per word, returns all the audio chunks at once.
    stream(text): an async generator of chunks; the first comes stream_first_audio_ms after the
    text arrives, the rest faster than they can be played.
    Audio chunks carry their length in ms and the words they speak; no sound is made.
    """

    def __init__(self, profile=None):
        self.p = (profile or profiles())["synthesiser"]

    def _chunks(self, text):
        words = text.split()
        per_chunk = max(1, round(self.p["words_per_second"] * self.p["chunk_ms"] / 1000))
        return [AudioChunk(ms=len(words[i:i + per_chunk]) / self.p["words_per_second"] * 1000,
                           text=" ".join(words[i:i + per_chunk])) for i in range(0, len(words), per_chunk)]

    async def batch(self, text):
        await sleep_ms(self.p["batch_fixed_ms"] + self.p["batch_per_word_ms"] * len(text.split()))
        return self._chunks(text)

    async def stream(self, text):
        await sleep_ms(self.p["stream_first_audio_ms"])
        for i, c in enumerate(self._chunks(text)):
            if i:
                await sleep_ms(self.p["stream_per_chunk_ms"])
            yield c


class Speaker:
    """Plays audio chunks to the caller over the channel: each chunk reaches the caller after the
    outbound delay and plays for its length. The tracer gets 'first_audio' when the first chunk
    starts playing at the caller, 'audio' when each chunk starts, and 'audio_done' at the end."""

    def __init__(self, turn_id, tracer, channel="telephony_sandbox"):
        self.turn, self.tracer = turn_id, tracer
        self.out = profiles()["channel"][channel]["outbound_ms"]
        self.busy_until = 0.0
        self.played = []

    async def play(self, chunk: AudioChunk):
        arrive = now_ms() + self.out
        start = max(arrive, self.busy_until)
        loop = asyncio.get_running_loop()
        first = not self.played

        def mark():
            if first:
                self.tracer.mark(self.turn, "caller", "first_audio", text=chunk.text)
            self.tracer.mark(self.turn, "caller", "audio", text=chunk.text, ms=round(chunk.ms, 1))
        handle = loop.call_later((start - now_ms()) / 1000, mark)
        self.played.append((start, chunk, handle))
        self.busy_until = start + chunk.ms

    def flush(self):
        """Stop the caller hearing anything not yet started: queued chunks are dropped, the chunk
        playing now is cut. Returns the ms of audio dropped."""
        t = now_ms()
        dropped = 0.0
        for start, chunk, handle in self.played:
            if start > t:
                handle.cancel()
                dropped += chunk.ms
            elif start + chunk.ms > t:
                dropped += start + chunk.ms - t
        self.played = [p for p in self.played if p[0] <= t]
        self.busy_until = min(self.busy_until, t)
        self.tracer.mark(self.turn, "caller", "flushed", dropped_ms=round(dropped, 1))
        return dropped

    async def drain(self):
        await sleep_ms(self.busy_until - now_ms())
        self.tracer.mark(self.turn, "caller", "audio_done")


FILLERS = {"ar": "لحظة، أشيك لك على المواعيد.", "en": "One moment, I am checking the slots."}

# How the line's days and windows are said, in the agent's words (a fixed, hand-written list)
DAY_WORDS = {
    "Sun": ["sunday", "الأحد"], "Mon": ["monday", "الاثنين"], "Tue": ["tuesday", "الثلاثاء"],
    "Wed": ["wednesday", "الأربعاء"], "Thu": ["thursday", "الخميس"], "Sat": ["saturday", "السبت"],
    "tomorrow": ["tomorrow", "غدًا", "غدا", "بكرة"],
}
WINDOW_WORDS = {
    "W1": ["morning", "الصباحية", "الصباح", "الصبح"],
    "W2": ["afternoon", "العصر"],
    "W3": ["evening", "المسائية", "المساء", "المسا"],
}


def words_of(text):
    return [w.strip(".,?!،؟:;").lower() for w in text.split()]


def days_said(text):
    ws = words_of(text)
    return [d for d, forms in DAY_WORDS.items() if any(f in ws for f in forms)]


def windows_said(text):
    ws = words_of(text)
    return [k for k, forms in WINDOW_WORDS.items() if any(f in ws for f in forms)]


# ------------------------------------------------------------------ the speech-to-speech session

class StandInSession:
    """Stands in for a hosted speech-to-speech session. You send caller audio frames; it detects
    the end of the turn itself, and sends back events, in order:

      {"type": "speech_started"} / {"type": "speech_stopped"}
      {"type": "audio", "ms": ..., "text": ...}            a chunk of the agent's voice
      {"type": "agent_transcript", "text": ...}            what that chunk said, a little later
      {"type": "tool_call", "call_id": ..., "name": ..., "args": {...}}
      {"type": "caller_transcript", "text": ...}           what the caller said, late
      {"type": "response_done"}

    Its replies are scripted by the course (data/s2s/replies.jsonl), like the cascaded model's.
    """

    def __init__(self, replies, profile=None):
        self.p = (profile or profiles())["session"]
        self.replies = {r["turn"]: r for r in replies}
        self.events = asyncio.Queue()
        self._tool = {}
        self._turn = None
        self._words = []
        self._silence = 0.0
        self._speaking = False
        self._done = False

    def start_turn(self, turn_id):
        self._turn, self._words, self._silence, self._speaking, self._done = turn_id, [], 0.0, False, False

    async def send(self, frame):
        """Send one frame of caller audio (a Frame) or END."""
        if frame is END or self._done:
            return
        if frame.speech:
            if not self._speaking:
                self._speaking = True
                self.events.put_nowait({"type": "speech_started"})
            self._silence = 0.0
        elif self._speaking:
            self._silence += profiles()["vad"]["frame_ms"]
            if self._silence >= self.p["server_vad_silence_ms"]:
                self._done = True
                self.events.put_nowait({"type": "speech_stopped"})
                asyncio.get_running_loop().create_task(self._respond(self._turn, " ".join(self._words)))
        self._words += frame.words

    def send_tool_result(self, call_id, result):
        self._tool[call_id].set_result(result)

    async def _say(self, text):
        words = text.split()
        per = max(1, round(self.p["words_per_second"] * self.p["chunk_ms"] / 1000))
        for i in range(0, len(words), per):
            part = " ".join(words[i:i + per])
            ms = len(words[i:i + per]) / self.p["words_per_second"] * 1000
            self.events.put_nowait({"type": "audio", "ms": round(ms, 1), "text": part})
            asyncio.get_running_loop().call_later(self.p["transcript_lag_ms"] / 1000, self.events.put_nowait,
                                                  {"type": "agent_transcript", "text": part})
            await sleep_ms(self.p["per_chunk_ms"])

    async def _respond(self, turn_id, heard):
        r = self.replies[turn_id]
        loop = asyncio.get_running_loop()
        loop.call_later(self.p["caller_transcript_ms"] / 1000, self.events.put_nowait,
                        {"type": "caller_transcript", "text": heard})
        await sleep_ms(self.p["first_audio_ms"])
        if r.get("tool"):
            if r.get("filler"):
                await self._say(r["filler"])
            call_id = f"K-{turn_id[2:]}"
            self._tool[call_id] = loop.create_future()
            self.events.put_nowait({"type": "tool_call", "call_id": call_id, "name": r["tool"]["name"],
                                    "args": dict(r["tool"]["args"])})
            await self._tool[call_id]
            await sleep_ms(self.p["first_audio_after_tool_ms"])
        await self._say(r["reply"])
        await sleep_ms(self.p["transcript_lag_ms"])
        self.events.put_nowait({"type": "response_done"})


# ------------------------------------------------------------------ words and numbers

DIGITS_AR = {"صفر": 0, "واحد": 1, "اثنين": 2, "ثلاثة": 3, "أربعة": 4, "خمسة": 5, "ستة": 6, "سبعة": 7,
             "ثمانية": 8, "تسعة": 9}
DIGITS_EN = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9}


def digits_in(text):
    """The digits a text says, in order, from digit characters or English or Arabic digit words."""
    out = []
    for w in re.findall(r"[\w']+", text.lower()):
        if w.isdigit():
            out += list(w)
        elif w in DIGITS_EN:
            out.append(str(DIGITS_EN[w]))
        elif w in DIGITS_AR:
            out.append(str(DIGITS_AR[w]))
    return "".join(out)


# ------------------------------------------------------------------ fallbacks for skipped exercises
# The course's own versions, so later cells still run when an exercise is not done yet. Report
# only numbers from your own code.

async def fallback_recognise(stt, q_stt, tracer, tid):
    async for kind, text in stt.stream(q_stt):
        tracer.mark(tid, "recogniser", kind, text=text)
        if kind == "final":
            return text


async def fallback_speak(tts, text, speaker, tracer, tid):
    tracer.mark(tid, "synthesiser", "request", text=text[:30])
    n = 0
    async for chunk in tts.stream(text):
        if n == 0:
            tracer.mark(tid, "synthesiser", "first_chunk")
        n += 1
        await speaker.play(chunk)


# ------------------------------------------------------------------ Lab 2.1: scripted calls

TURNS_DIR = DATA / "turns"
FRAME_MS = 20
PARTIAL_LAG_MS = 160  # a word reaches you this long after it ends (the recogniser's partial lag)
LATE_MS = 1200  # the case's rule: an endpoint more than 1.2 s after the caller stopped is late

# Words after which a caller has plainly not finished (a fixed, hand-written list): digits, because
# numbers are read in groups, and fillers.
HOLD_WORDS = set(DIGITS_AR) | set(DIGITS_EN) | {"يعني", "اممم", "uh", "um"}
# Short listening sounds a caller makes while the agent talks (a fixed, hand-written list)
BACKCHANNEL_WORDS = {"اها", "ايوه", "مم", "mm-hm", "okay", "yeah"}


def load_calls():
    return read_jsonl(TURNS_DIR / "calls.jsonl")


def load_call_labels():
    return read_jsonl(TURNS_DIR / "labels.jsonl")


def noise_floor(energy_db):
    """The call's noise floor: the 10th percentile of its frame energies."""
    return sorted(energy_db)[len(energy_db) // 10]


def agent_speaking(call, t_ms):
    """The agent line playing at t_ms, or None."""
    for a in call["agent"]:
        if a["start_ms"] <= t_ms < a["end_ms"]:
            return a
    return None


def show_call(call, t0_ms=0, t1_ms=None, step_ms=200):
    """A text view of a call: one row per step, the loudest frame as a bar, who is speaking, the words."""
    e = call["energy_db"]
    floor = noise_floor(e)
    t1_ms = t1_ms or len(e) * FRAME_MS
    for t in range(int(t0_ms), int(t1_ms), step_ms):
        frames = e[t // FRAME_MS:(t + step_ms) // FRAME_MS] or [floor]
        top = max(frames)
        bar = "#" * min(24, max(0, int((top - floor) / 2)))
        words = " ".join(w["w"] for w in call["words"] if t <= w["start_ms"] < t + step_ms)
        agent = "agent" if agent_speaking(call, t) else ""
        print(f"{t:>7} ms {top:>6.1f} dB |{bar:<24}| {agent:<5} {words}")


def fallback_vad(energy_db, start_db=12, stop_db=6, hang_ms=200):
    """The course's voice activity detector, for when step 2 is not done yet."""
    floor = noise_floor(energy_db)
    segs, on, below, start, end = [], False, 0, 0, 0
    for i, x in enumerate(energy_db):
        if not on:
            if x >= floor + start_db:
                on, start, below = True, i * FRAME_MS, 0
        elif x < floor + stop_db:
            if below == 0:
                end = i * FRAME_MS
            below += 1
            if below * FRAME_MS >= hang_ms:
                on = False
                segs.append((start, end))
        else:
            below = 0
    if on:
        segs.append((start, end if below else len(energy_db) * FRAME_MS))
    return segs


def fallback_endpoints(segments, silence_ms):
    out = []
    for k, (s, e) in enumerate(segments):
        nxt = segments[k + 1][0] if k + 1 < len(segments) else float("inf")
        if nxt > e + silence_ms:
            out.append(e + silence_ms)
    return out
