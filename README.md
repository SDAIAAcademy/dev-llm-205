<!-- academy:title -->
# Voice and Conversational Applications

التطبيقات الصوتية والمحادثية

AI Engineering Track · SDAIA Academy · DEV-LLM-205 · Level 200

REPLACE: one line under the title: what participants can do after the course

Participants build a voice agent fast enough to talk to. They compare a cascaded speech-to-text-to-speech pipeline with a single speech-to-speech session, handle turn-taking and interruption, measure the latency of every stage, connect a browser or telephony channel, and test recognition on Arabic dialects and code-switched speech. The case study is a synthetic bilingual appointment line with scripted callers and synthetic voices. Hosted real-time speech access and a telephony sandbox are provided; recognition and synthesis engineering in depth is DEV-MLE-302.

**Format:** Workshop: two days with labs and a short build project, with guided pre-work

**Course page:** https://sdaiaacademy.github.io/dev-llm-205/
<!-- /academy:title -->

## Outcomes

| | Outcomes | Level | Evidence |
|---|---|---|---|
| LO1 | Distinguish cascaded, speech-to-speech and full-duplex voice architectures by latency, control and inspectable text, given three product scenarios | Awareness | a justified choice per scenario |
| LO2 | Implement a cascaded agent with voice activity detection, streaming recognition, tools and streaming synthesis, given a stated latency target | Applied | a per-stage latency trace |
| LO3 | Configure end-of-turn detection and interruption handling, given 20 scripted calls | Applied | a log of correct and failed turns |
| LO4 | Measure word and character error rates on dialect and code-switched speech, given a small test set | Applied | errors by dialect and a fallback |
| LO5 | Build a voice channel that confirms key details and hands over to a person, given a browser or telephony sandbox | Performance | recorded demo calls |

<!-- academy:units -->
## Units

| Unit | Title | Sessions | Slides |
|---|---|---|---|
| Day 1 | REPLACE: the theme of this unit, in a few words | REPLACE: the title of Session 1; REPLACE: the title of Session 2; REPLACE: the title of Session 3; REPLACE: the title of Session 4 | [`slides/day1.html`](slides/day1.html) |
| Day 2 | REPLACE: the theme of this unit, in a few words | REPLACE: the title of Session 1; REPLACE: the title of Session 2; REPLACE: the title of Session 3; REPLACE: the title of Session 4 | [`slides/day2.html`](slides/day2.html) |
| Capstone | Capstone project presentations |  | [`slides/capstone.html`](slides/capstone.html) |
<!-- /academy:units -->

## Case study

**REPLACE: the name of the fictional organisation every lab works on.** REPLACE: two sentences on the case study and its synthetic data

<!-- academy:labs -->
## Labs

Every lab is a notebook in `labs/`. Open it in Google Colab from the course page, or run it locally with `uv`. Exercises raise `NotImplementedError` until they are done; the reference versions are in `labs/solutions/`.

| | Session | Lab | File |
|---|---|---|---|
| 1.1 | Day 1 · Session 1 | REPLACE: what participants build in lab 1.1 | [`D1_1.ipynb`](labs/D1_1.ipynb) |
| 1.2 | Day 1 · Session 2 | REPLACE: what participants build in lab 1.2 | [`D1_2.ipynb`](labs/D1_2.ipynb) |
| 1.3 | Day 1 · Session 3 | REPLACE: what participants build in lab 1.3 | [`D1_3.ipynb`](labs/D1_3.ipynb) |
| 1.4 | Day 1 · Session 4 | REPLACE: what participants build in lab 1.4 | [`D1_4.ipynb`](labs/D1_4.ipynb) |
| 2.1 | Day 2 · Session 1 | REPLACE: what participants build in lab 2.1 | [`D2_1.ipynb`](labs/D2_1.ipynb) |
| 2.2 | Day 2 · Session 2 | REPLACE: what participants build in lab 2.2 | [`D2_2.ipynb`](labs/D2_2.ipynb) |
| 2.3 | Day 2 · Session 3 | REPLACE: what participants build in lab 2.3 | [`D2_3.ipynb`](labs/D2_3.ipynb) |
| 2.4 | Day 2 · Session 4 | REPLACE: what participants build in lab 2.4 | [`D2_4.ipynb`](labs/D2_4.ipynb) |
<!-- /academy:labs -->

## Capstone

The appointment line on a browser or sandbox telephony channel with consent, hand-over and measured latency, defended in ten minutes

**Submission:** REPLACE: what participants submit and how: a public repository link, or a shared folder for a course without code

## Prerequisites

- DEV-LLM-201 Building Applications on Language Models
- Writes asynchronous Python

<!-- academy:tools -->
## Tools

Each line is a capability; the examples are interchangeable.

- **Voice agent framework:** Pipecat, LiveKit Agents
- **Speech recognition:** an open-weight Whisper-family model, any commercial speech API
- **Speech synthesis and speech-to-speech:** an open-weight text-to-speech model, any hosted real-time speech model
- **Voice activity and end-of-turn detection:** Silero VAD, the framework's built-in turn detector
- **Error-rate scoring:** jiwer, a short edit-distance script
<!-- /academy:tools -->

<!-- academy:sources -->
## Sources

- REPLACE: every source the course cites, with its address, in course.json under "sources"; this list is written from there
<!-- /academy:sources -->

### National references

- Personal Data Protection Law (PDPL): REPLACE: the address of the official text
- SDAIA AI Ethics Principles: REPLACE: the address of the official text
- SDAIA deepfakes guidelines: REPLACE: the address of the official text
