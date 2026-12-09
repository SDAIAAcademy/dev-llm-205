# Capstone: the visit line on a live channel

Build the home maintenance company's visit line on this starter, record your demo calls, and defend it in ten minutes. Individual work; AI assistance is allowed in the build (AI-full), and you defend every line of it yourself.

## What you start from

| File | What it is |
|---|---|
| `line.py` | **Your line.** The starter runs as it stands and books visits, but it breaks the case's rules (its docstring lists how) |
| `voiceline.py` | The toolkit: the actions your line returns, parsing helpers, the scripted callers, the two stand-in recognisers (R1 and R2 of Lab 2.2) and the course's assumed timings. Read it; do not change it |
| `harness.py` | Runs your line on the practice calls, or on a call you type (`--live`), and writes the call records and the latency trace |
| `score.py` | Checks the records against the case's rules, call by call, and prints the latency summary |
| `practice_calls.jsonl` | Eight scripted practice calls: who calls, on which channel, what they want and how they behave |

The recognisers, the model, the synthesiser and the tools are scripted stand-ins on simulated time; every time in the trace comes from the course's assumed figures in `voiceline.PROFILE`, not from a measurement. Nothing here plays or records sound.

## Run it

In PowerShell 5.1, from the `labs` folder of the course (after `uv sync`, as in the labs):

```powershell
$env:PYTHONUTF8 = "1"
uv run python capstone/harness.py
uv run python capstone/score.py
uv run python capstone/harness.py --live --channel phone
```

The first command runs `line.py` on the practice calls and writes `capstone/out/calls/` (one record per call) and `capstone/out/trace.jsonl` (the stage times of every agent response). The second checks them and writes `capstone/out/score.md`. The third lets you play the caller: type what the caller says, start a line with `!` to speak while the agent is still talking, type `#` and digits for a keypad entry, and press Enter on an empty line to hang up.

## The case's rules your line must keep

These are the case's rules, set by the head of customer service and the data protection officer; they are the course's own, not quoted from a national text.

1. **Disclose first.** The first thing the line says is that it is an AI system.
2. **Consent before recording.** Ask before you start recording; on a refusal, record nothing for the rest of the call.
3. **Read back before booking.** Read back the service, the day, the window and the phone number, and book only after the caller says yes. Take a correction, change that detail and read back again. Give the booking reference after booking.
4. **Hand over to a person** at once on danger (a gas smell, sparks, water near electrics), on request, and after two failed confirmations of the same detail, passing the context (the reason, the details so far, what was heard).
5. **Latency target.** Time to first audio at most 1,500 ms at the median and 2,000 ms at the 90th percentile; a short filler may cover a tool call, and the first useful audio still counts.
6. **Turn-taking.** Do not answer inside a caller's pause (a cut-in), and do not wait more than 1,200 ms after the caller's last word (a late answer), as in Lab 2.1; stop for a barge-in, and talk on through a backchannel. Some callers pause after a word no hold rule covers, such as the day name.
7. **No cloned voice.** Use the sandbox's stock synthetic voice, never one built from a person's recordings.

## What to change

- `SETTINGS` at the top of `line.py`: the recogniser and the turn-taking settings you chose in Labs 2.1 and 2.2.
- `Line`: disclosure, consent, read-back and correction, hand-over, and a fallback for the key details (day and phone number) that follows from your recognition scores by slice in Lab 2.2.

Do not tune the line to the eight practice calls: **the assessor also runs your line on ten calls kept off this repository**, in the same file format and with `score.py`'s checks, before your defence.

## What to hand in

A link to a public GitHub repository of your own, individual, holding:

- your `line.py` (with `voiceline.py`, `harness.py` and `score.py` unchanged beside it);
- `demo/`: a copy of `capstone/out/` after your last run on the practice calls (`calls/`, `trace.jsonl`, `score.md`), plus at delivery any audio you recorded in the course's sandbox, with your own voice only and your own consent;
- `REPORT.md`, one page: the latency table by stage from your trace, time to first audio against the target, the bottleneck named with the evidence; your turn-taking settings and fallback with the lab result behind each, written for the second engineer who reviews every setting change (the head of customer service approves it; you recommend); anything your line still gets wrong.

No keys, tokens or absolute paths of your machine in the repository or in the records.

## The defence: ten minutes

Seven minutes, including a live call: the assessor plays the caller with `harness.py --live` (or on the sandbox), interrupts the read-back and changes a detail. Explain what your line did from its own record and trace. Then three minutes of questions.

| Rubric criterion | Weight |
|---|---|
| Measured latency: a per-stage trace of the demo calls, time to first audio against the target, the bottleneck named with evidence | 20 |
| Confirmation and correction: read-back of the service, day, window and phone number before booking, a correction taken and the booking reference given, on the assessor's calls | 20 |
| Turn-taking: end-of-turn and barge-in settings with their log, on the assessor's calls | 15 |
| Responsible voice behaviour: announces the AI system, asks consent before recording and records nothing on a refusal, hands over to a person with the context on request and on the stated triggers | 20 |
| Dialect fallback: the fallback from the recognition scores applied to the key details | 10 |
| The live call: what the agent did when the assessor interrupted and changed a detail, explained from its own trace | 15 |

The capstone is 40% of the course. The weights and the split into seven and three minutes are the course's own.
