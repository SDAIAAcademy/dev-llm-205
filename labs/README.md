# Voice and Conversational Applications: labs

Hands-on notebooks for the SDAIA Academy course **DEV-LLM-205 Voice and Conversational Applications (التطبيقات الصوتية والمحادثية)**. Every lab works for **the home maintenance company's visit line**, a fictional company's bilingual line where residents book, move or cancel technician visits in Arabic dialects, Modern Standard Arabic, English or a mix. Each lab starts from the files committed in `data/`, so none depends on an earlier one.

## What runs, and what is a stand-in

The labs need no key, no model download, no microphone and no graphics processor: a laptop processor or a Colab CPU runtime is enough. Nothing in this folder plays or records sound.

The recogniser, the language model, the synthesiser and the speech-to-speech session in these labs are **scripted stand-ins on simulated time**, written by the course in `voicelab.py`:

| Stand-in | Stands for | What drives it |
|---|---|---|
| `StandInRecogniser` | a speech recogniser, batch or streaming | `data/latency/turns.jsonl` (what each caller said) and the assumed timings in `data/latency/profiles.json` |
| `StandInModel` | a hosted language model with tool calls, streaming its reply | the scripted replies and tool calls in `data/latency/turns.jsonl` |
| `SlotBackEnd` | the scheduling system behind the tools | `data/latency/slots.json` |
| `StandInSynthesiser` | a speech synthesiser, batch or streaming | the assumed timings in `profiles.json` |
| `StandInSession` | a hosted speech-to-speech session with server-side turn detection | `data/s2s/replies.jsonl` and the session timings in `profiles.json` |
| `Speaker` and the channel | the outbound audio and the browser or telephony channel | the channel delays in `profiles.json` |
| the scripted calls of Lab 2.1 | a caller's channel after echo cancellation, and a streaming recogniser's words | `data/turns/calls.jsonl`: one energy value per 20 ms frame, the words with their times, when the agent speaks |
| `R1`, `R2` (Lab 2.2) | a general multilingual recogniser and a dialect-tuned one | `data/asr/hyp_R1.jsonl`, `hyp_R2.jsonl`: transcripts made by the course from hand-written confusion lists, with assumed error rates |

The timings and error rates are **assumed figures written for the course, not measurements of any product or service**; every audio "chunk" is a line of text with a duration, and every call is a list of frame energies. The code you write (the asyncio wiring, the trace, the per-stage times, the percentiles, the clause cutting, the checks on what was said) runs for real on simulated time, so every run gives the same numbers, and the same code works with a real recogniser, model, synthesiser or session in their place. The course's tool examples (Pipecat, LiveKit Agents, Silero VAD, a Whisper-family model, jiwer) are named on the slides; the labs do not install them, except jiwer, which Lab 2.2 uses to check your own error-rate code.

## Quick start

**Google Colab.** Open a notebook from the table below. Its first cell clones this repository; a notebook that needs more than the standard library installs `requirements-colab.txt` in its next cell.

**Locally, in PowerShell 5.1** (install [uv](https://docs.astral.sh/uv/) first):

```powershell
git clone https://github.com/SDAIAAcademy/dev-llm-205.git
cd dev-llm-205\labs
uv sync
uv run --with jupyterlab jupyter lab
```

**Windows and long folder paths.** If an import fails with "The filename or extension is too long", keep the virtual environment in a short folder: set `$env:UV_PROJECT_ENVIRONMENT` to a short path of your choice before `uv sync`.

## Notebooks

| Day | Session | Notebook | Data |
|---|---|---|---|
| 1 | The cascaded pipeline and its latency budget | [`D1_1_cascade.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-llm-205/blob/main/labs/D1_1_cascade.ipynb) | `data/latency`: twelve caller turns, the slot calendar, the assumed timings |
| 1 | Speech-to-speech sessions and full duplex | [`D1_2_session.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-llm-205/blob/main/labs/D1_2_session.ipynb) | `data/s2s`: the session's scripted replies; `data/latency` again |
| 2 | Turn-taking, interruptions and confirming details | [`D2_1_turns.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-llm-205/blob/main/labs/D2_1_turns.ipynb) | `data/turns`: twenty scripted calls and the truth for every caller sound |
| 2 | Channels and Arabic speech | [`D2_2_dialects.ipynb`](https://colab.research.google.com/github/SDAIAAcademy/dev-llm-205/blob/main/labs/D2_2_dialects.ipynb) | `data/asr`: 100 utterances in five varieties, two channels, and two stand-in transcripts |

Exercises are marked **✏️ Exercise** and raise `NotImplementedError` until you fill them in; a safety net lets the later cells run with a cruder stand-in until you do. Complete reference versions are in `solutions/`. Cells marked **✱ Stretch** are optional. Self-checks print `ok ·` or stop with the reason.

Set `$env:VOICE_QUICK = "1"` before starting Jupyter for a quick run on part of the data; the graded run is the full one. Each lab writes its outputs and one line of `out/run_log.jsonl` (with a UTC timestamp) under `labs/out/`, which git ignores: hand in what the lab's last cell names.

## Graded labs

The four labs are graded (45% of the course together, 11.25% each). **They are not copy-proof:** the solutions are in `solutions/` in this public repository, and the data is committed. What is graded is your run log, your written notes (the three lines on the trace, the three architecture choices, the settings note, the fallback) and your explanation of them to the trainer.

## The capstone

`capstone/` holds the starter of the build project: your line (`line.py`), the harness that runs it on eight scripted practice calls or on a call you type, and the scorer. The brief, the case's rules for the line and the commands are in [`capstone/README.md`](capstone/README.md). The assessor also runs every line on calls kept off this repository.

## The data

Every turn, transcript, reply, booking and timing is **synthetic**, written by the course with fixed seeds. Customers, bookings, technicians and districts appear as codes (`C-0412`, `R-58213`, `W1`, `D-07`) and staff by role only. Phone numbers start with 05 and have nine digits: one digit short of a real mobile number, on purpose.

| Folder | Used in | Contents |
|---|---|---|
| `data/latency` | Labs 1.1 and 1.2 | `turns.jsonl` (twelve caller turns: the words, their language, the scripted reply and tool calls), `slots.json` (the calendar and bookings), `profiles.json` (assumed timings of every stand-in and channel, and the latency target), `streaming_trace.jsonl` (a reference streaming trace, used by Lab 1.2 if Lab 1.1 was not finished) |
| `data/s2s` | Lab 1.2 | `replies.jsonl` (what the session says on each turn) |
| `data/turns` | Lab 2.1 | `calls.jsonl` (twenty calls S-01 to S-20: frame energies in dB, the recogniser's words with times, the agent's lines and what each asks), `labels.jsonl` (every caller sound: a turn, a barge-in, a backchannel or noise, with its start and end) |
| `data/asr` | Lab 2.2 | `test_set.jsonl` (100 utterances U-001 to U-100: Modern Standard Arabic, Najdi, Hijazi, Egyptian and Levantine, twenty each, half on each channel, thirty code-switched; the reference and the details it carries), `hyp_R1.jsonl` and `hyp_R2.jsonl` (each stand-in's transcript, with a confidence per word) |

## For maintainers

The notebooks are generated from the percent-format sources in `_src/` by `_tools/py2nb.py` (`uv run python _tools/py2nb.py` from `labs/`), which also writes the solutions to `solutions/`. Edit the sources, not the notebooks. `_tools/slide_examples.py` computes every number on the slides from a parallel example (the spare-parts order line), and `_tools/bank_numbers.py` every number in the practice questions. Delete `labs/out/` and `labs/capstone/out/` before running the course's `academy check`.
