# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["jiwer>=3.1"]
# ///
"""Every number on the slides, computed on a parallel example: the same company's spare-parts
order line (part codes such as P-113), on the browser channel. The labs work on the visit line,
so the slides show the method without the labs' answers.

    uv run python _tools/slide_examples.py        (from labs/)

Sections: 1 a cascaded agent traced, first and streaming; 2 a speech-to-speech session on the same
turns; 3 voice activity and endpointing on two scripted orders; 4 error rates on four short
utterances. All stand-ins and timings are the course's assumed figures.
"""
from __future__ import annotations

import asyncio
import os
import random
import sys
from pathlib import Path

LABS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LABS))
os.chdir(LABS)
import voicelab as U  # noqa: E402

CHANNEL = "browser"

SAID = [
    ("P-01", "en", "Hi I need a new filter for my split unit", {"name": "check_stock", "args": {"part": "P-113"}},
     "We have that filter in stock. Shall I send it to the address on your account, or will you collect it?"),
    ("P-02", "ar", "ابي اطلب ريموت جديد للمكيف", {"name": "check_stock", "args": {"part": "P-207"}},
     "الريموت متوفر. هل تريد التوصيل إلى العنوان المسجل، أم تستلمه من الفرع؟"),
    ("P-03", "en", "Please send it to my address", {"name": "place_order", "args": {"part": "P-113"}},
     "Your order is placed. It will reach you in two working days, and you will get a message before delivery."),
    ("P-04", "ar", "كم سعر الفلتر لو سمحت", None,
     "سعر الفلتر يظهر في الطلب قبل التأكيد، ولا يُخصم شيء قبل أن توافق."),
    ("P-05", "en", "Can I return a part that does not fit", None,
     "Yes. You can return an unused part within the return period, and I can start that for you now."),
    ("P-06", "ar", "متى يوصل الطلب حقي", {"name": "track_order", "args": {"order": "O-3304"}},
     "طلبك في الطريق، ويصل خلال يوم عمل واحد."),
]
TOOL_MS = {"check_stock": 900, "place_order": 1100, "track_order": 700}


def timings(text, rng, start=300.0):
    out, t = [], start
    for w in text.split():
        dur = 170 + 45 * len(w) + rng.uniform(-30, 40)
        out.append({"w": w, "start_ms": round(t, 1), "end_ms": round(t + dur, 1)})
        t += dur + rng.uniform(40, 110)
    return out


rng = random.Random(113)
TURNS = [{"turn": tid, "lang": lang, "said": said, "words": timings(said, rng), "tool": tool, "reply": reply}
         for tid, lang, said, tool, reply in SAID]


class Backend:
    async def call(self, name, args):
        await U.sleep_ms(TOOL_MS[name])
        return {"ok": True}


async def detect_end(q_in, q_stt, silence_ms):
    silence, heard = 0, False
    while True:
        f = await q_in.get()
        if f is U.END:
            return
        q_stt.put_nowait(f)
        if f.speech:
            heard, silence = True, 0
        elif heard:
            silence += 20
            if silence >= silence_ms:
                return


async def first_agent(turn, tracer, silence_ms=800):
    tid = turn["turn"]
    stt, llm, tts = U.StandInRecogniser(), U.StandInModel(TURNS), U.StandInSynthesiser()
    q_in, q_stt = asyncio.Queue(), asyncio.Queue()
    feeder = asyncio.create_task(U.caller_audio(turn, q_in, channel=CHANNEL, tracer=tracer))
    await detect_end(q_in, q_stt, silence_ms)
    tracer.mark(tid, "vad", "end_of_turn")
    q_stt.put_nowait(U.END)
    text = await stt.batch(q_stt)
    tracer.mark(tid, "recogniser", "final")
    reply = []
    async for item in llm.stream(tid, text):
        if isinstance(item, U.ToolCall):
            tracer.mark(tid, "tool", "start")
            llm.tool_result(tid, await Backend().call(item.name, item.args))
            tracer.mark(tid, "tool", "end")
        else:
            reply.append(item.text)
    tracer.mark(tid, "synthesiser", "request")
    chunks = await tts.batch(" ".join(reply))
    tracer.mark(tid, "synthesiser", "first_chunk")
    sp = U.Speaker(tid, tracer, channel=CHANNEL)
    for c in chunks:
        await sp.play(c)
    await sp.drain()
    feeder.cancel()


async def clauses(words):
    buf = []
    async for w in words:
        buf.append(w)
        if (w.endswith((",", ".", "?", "!", "،", "؟")) and len(buf) >= 3) or len(buf) >= 12:
            yield " ".join(buf)
            buf = []
    if buf:
        yield " ".join(buf)


async def streaming_agent(turn, tracer, silence_ms=800, filler=True):
    tid = turn["turn"]
    stt, llm, tts = U.StandInRecogniser(), U.StandInModel(TURNS), U.StandInSynthesiser()
    q_in, q_stt = asyncio.Queue(), asyncio.Queue()
    feeder = asyncio.create_task(U.caller_audio(turn, q_in, channel=CHANNEL, tracer=tracer))
    heard = asyncio.create_task(U.fallback_recognise(stt, q_stt, tracer, tid))
    await detect_end(q_in, q_stt, silence_ms)
    tracer.mark(tid, "vad", "end_of_turn")
    q_stt.put_nowait(U.END)
    text = await heard
    sp = U.Speaker(tid, tracer, channel=CHANNEL)
    say = asyncio.Queue()

    async def mouth():
        while (piece := await say.get()) is not None:
            await U.fallback_speak(tts, piece, sp, tracer, tid)
    m = asyncio.create_task(mouth())

    async def words():
        async for item in llm.stream(tid, text):
            if isinstance(item, U.ToolCall):
                tracer.mark(tid, "tool", "start")
                if filler:
                    say.put_nowait({"en": "One moment, checking that.", "ar": "لحظة، أتأكد لك."}[turn["lang"]])
                llm.tool_result(tid, await Backend().call(item.name, item.args))
                tracer.mark(tid, "tool", "end")
            else:
                yield item.text
    async for c in clauses(words()):
        say.put_nowait(c)
    say.put_nowait(None)
    await m
    await sp.drain()
    feeder.cancel()


def first(ev, stage, event):
    return min(e["t_ms"] for e in ev if e["stage"] == stage and e["event"] == event)


def table(tracer):
    rows = []
    for t in TURNS:
        ev = tracer.for_turn(t["turn"])
        a, b, c = first(ev, "caller", "speech_end"), first(ev, "vad", "end_of_turn"), first(ev, "recogniser", "final")
        d, e, f = first(ev, "synthesiser", "request"), first(ev, "synthesiser", "first_chunk"), first(ev, "caller", "first_audio")
        rows.append({"turn": t["turn"], "endpoint": b - a, "recognition": c - b, "model_and_tools": d - c,
                     "synthesis": e - d, "outbound": f - e, "ttfa": f - a})
    return rows


async def run_all(agent, **kw):
    tr = U.Tracer()
    for t in TURNS:
        await agent(t, tr, **kw)
    return tr


def section1():
    print("== 1 · the spare-parts line, browser channel, six turns")
    for name, agent, kw in (("first agent", first_agent, {}), ("streaming, clauses, fillers", streaming_agent, {}),
                            ("same, 500 ms silence", streaming_agent, {"silence_ms": 500})):
        rows = table(U.run(run_all(agent, **kw)))
        ttfa = [r["ttfa"] for r in rows]
        stages = {k: round(sum(r[k] for r in rows) / len(rows)) for k in ("endpoint", "recognition", "model_and_tools", "synthesis", "outbound")}
        print(f"{name:>30}: mean stage ms {stages} · p50 {U.percentile(ttfa, 50):.0f} · p90 {U.percentile(ttfa, 90):.0f} · mean {sum(ttfa)/len(ttfa):.0f}")
    tr = U.run(run_all(first_agent))
    print("one trace, P-01, first agent:")
    tr.show("P-01")


REPLIES = [{"turn": t["turn"], "lang": t["lang"], "tool": t["tool"], "reply": t["reply"],
            "filler": {"en": "One moment please.", "ar": "لحظة من فضلك."}[t["lang"]]} for t in TURNS]


async def session_turn(turn, tracer, session):
    tid = turn["turn"]
    session.start_turn(tid)
    q = asyncio.Queue()
    feeder = asyncio.create_task(U.caller_audio(turn, q, channel=CHANNEL, tracer=tracer))

    async def pump():
        while (f := await q.get()) is not U.END:
            await session.send(f)
    pumper = asyncio.create_task(pump())
    sp = U.Speaker(tid, tracer, channel=CHANNEL)

    async def tool(ev):
        await U.sleep_ms(TOOL_MS[ev["name"]])
        session.send_tool_result(ev["call_id"], {"ok": True})
    tasks = []
    while True:
        ev = await session.events.get()
        tracer.mark(tid, "session", ev["type"], **({"text": ev["text"]} if "text" in ev else {}))
        if ev["type"] == "audio":
            await sp.play(U.AudioChunk(ev["ms"], ev["text"]))
        elif ev["type"] == "tool_call":
            tasks.append(asyncio.create_task(tool(ev)))
        elif ev["type"] == "response_done":
            break
    await sp.drain()
    pumper.cancel()
    feeder.cancel()


def section2():
    print("== 2 · the same six turns on a speech-to-speech session")
    async def go():
        tr, se = U.Tracer(), U.StandInSession(REPLIES)
        for t in TURNS:
            await session_turn(t, tr, se)
        return tr
    tr = U.run(go())
    ttfa, lead = [], []
    for t in TURNS:
        ev = tr.for_turn(t["turn"])
        ttfa.append(first(ev, "caller", "first_audio") - first(ev, "caller", "speech_end"))
        # how far the session's audio runs ahead of what the caller has heard, at the end of the response
        done = first(ev, "session", "response_done")
        heard_until = max(e["t_ms"] for e in ev if e["stage"] == "caller" and e["event"] == "audio_done")
        lead.append(heard_until - done)
    print(f"p50 {U.percentile(ttfa, 50):.0f} · p90 {U.percentile(ttfa, 90):.0f} · audio still queued when the response is done: median {U.percentile(lead, 50):.0f} ms")
    tr.show("P-04")


# ------------------------------------------------------------------ 3 · voice activity and endpointing

# Two scripted spare-parts orders: (who, words, pause after in ms). Pauses inside a turn are marked
# with "|". Hand-written; the energies are made from the word times with a fixed seed.
ORDERS = {
    "O-1": ["the part code is one one | three", "uh | the one for the bedroom unit", "yes please"],
    "O-2": ["رقم الطلب أربعة صفر | سبعة سبعة اثنين", "ابيه يوصل البيت | بكرة", "ايوه"],
}
PAUSES = {"O-1": [800, 900], "O-2": [700, 650]}


def make_order(oid, rng):
    floor, level, t = -55.0, -22.0, 500.0
    words, turns, speech = [], [], []
    pauses = iter(PAUSES[oid])
    for line in ORDERS[oid]:
        start = t
        for part_i, part in enumerate(line.split("|")):
            if part_i:
                t += next(pauses)
            for w in part.split():
                d = 110 + 48 * len(w)
                words.append({"w": w, "start_ms": t, "end_ms": t + d})
                speech.append((t, t + d))
                t += d + 70
        turns.append((start, t - 70))
        t += 3000  # the agent answers; its voice is not in the caller's channel
    n = int(t // 20) + 40
    energy = []
    for i in range(n):
        a = i * 20
        on = any(s <= a < e for s, e in speech)
        energy.append(round((level if on else floor) + rng.gauss(0, 1.0), 1))
    return energy, words, turns


def outcomes(eps, turns):
    cut = sum(any(s < x < e for x in eps) for s, e in turns)
    delays = [min(x for x in eps if x >= e) - e for s, e in turns if not any(s < x < e for x in eps)]
    return cut, round(sorted(delays)[len(delays) // 2])


def hold_endpoints(segs, words, silence, hold):
    out = []
    for k, (s, e) in enumerate(segs):
        nxt = segs[k + 1][0] if k + 1 < len(segs) else float("inf")
        got = [w for w in words if w["end_ms"] <= e + 20 and w["end_ms"] + U.PARTIAL_LAG_MS <= e + silence]
        wait = max(hold, silence) if got and got[-1]["w"] in U.HOLD_WORDS | {"one", "three", "two"} else silence
        if nxt > e + wait:
            out.append(e + wait)
    return out


def section3():
    print("== 3 · voice activity and endpointing, two spare-parts orders (six caller turns)")
    rng = random.Random(205)
    made = {oid: make_order(oid, rng) for oid in ORDERS}
    for oid, (energy, words, turns) in made.items():
        print(oid, "segments without a hangover:", len(U.fallback_vad(energy, 12, 6, 0)),
              "· with 200 ms:", len(U.fallback_vad(energy, 12, 6, 200)), "· caller turns:", len(turns))
    rules = {f"silence {x}": (lambda segs, words, x=x: U.fallback_endpoints(segs, x)) for x in (500, 700, 900)}
    rules["silence 500, hold 1000"] = lambda segs, words: hold_endpoints(segs, words, 500, 1000)
    for name, rule in rules.items():
        cut, delays = 0, []
        for energy, words, turns in made.values():
            segs = U.fallback_vad(energy, 12, 6, 200)
            eps = rule(segs, words)
            for s, e in turns:
                if any(s < x < e for x in eps):
                    cut += 1
                else:
                    delays.append(min(x for x in eps if x >= e) - e)
        print(f"   {name}: cut-ins {cut} of 6, delay of the others {sorted(round(d) for d in delays)}")


# ------------------------------------------------------------------ 4 · error rates

UTTS = [  # (reference, a recogniser's transcript), hand-written
    ("ابي فلتر للمكيف السبليت", "أبي فلتر للمكيف السبليت"),
    ("رقم الطلب أربعة صفر سبعة سبعة اثنين", "رقم الطلب 4 0 9 7 2"),
    ("I want to cancel the order", "I want to cancel the older"),
    ("ابغى ريموت جديد للمكيف بكرة", "ابقى ريموت جديد المكيف بكرة"),
]


def norm(text):
    import re
    t = re.sub("[أإآ]", "ا", text).replace("ة", "ه").lower()
    digits = {**{k: str(v) for k, v in U.DIGITS_AR.items()}, **{k: str(v) for k, v in U.DIGITS_EN.items()}}
    digits = {re.sub("[أإآ]", "ا", k).replace("ة", "ه"): v for k, v in digits.items()}
    return " ".join(digits.get(w, w) for w in t.split())


def section4():
    import jiwer
    print("== 4 · error rates on four spare-parts utterances")
    refs, hyps = [r for r, _ in UTTS], [h for _, h in UTTS]
    print("raw: WER", round(100 * jiwer.wer(refs, hyps), 1), "CER", round(100 * jiwer.cer(refs, hyps), 1))
    nr, nh = [norm(r) for r in refs], [norm(h) for h in hyps]
    print("normalised: WER", round(100 * jiwer.wer(nr, nh), 1), "CER", round(100 * jiwer.cer(nr, nh), 1),
          "· reference words:", sum(len(r.split()) for r in nr))
    for r, h in zip(nr, nh):
        print("  ", round(100 * jiwer.wer(r, h), 1), "|", r, "|", h)
    print("order number exact:", "".join(w for w in nh[1].split() if w.isdigit()) == "40772")


if __name__ == "__main__":
    section1()
    section2()
    section3()
    section4()
