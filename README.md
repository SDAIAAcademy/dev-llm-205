<!-- academy:title -->
# Voice and Conversational Applications

التطبيقات الصوتية والمحادثية

AI Engineering Track · SDAIA Academy · DEV-LLM-205 · Level 200

Build a voice agent fast enough to talk to: trace every stage, take turns cleanly, measure recognition by dialect and hand over to a person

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
| Day 1 | Fast enough to talk to | The cascade and its latency budget; Speech-to-speech sessions and full duplex | [`slides/day1.html`](slides/day1.html) |
| Day 2 | Turns, channels and dialects | Turn-taking and read-backs; Channels and Arabic speech | [`slides/day2.html`](slides/day2.html) |
| Capstone | Capstone: the visit line on a live channel |  | [`slides/capstone.html`](slides/capstone.html) |
<!-- /academy:units -->

## Case study

**The home maintenance company's visit line.** A fictional home-maintenance services company runs a bilingual phone and web line where residents book, move or cancel technician visits for air conditioning, plumbing, electrical work and appliance repair, in Najdi, Hijazi, Egyptian or Levantine Arabic, Modern Standard Arabic, English or a mix. Participants are its voice platform engineer: they trace and cut the latency of a cascaded agent, rebuild it on a speech-to-speech session, tune turn-taking on scripted calls, score recognition by dialect and build the line with consent, read-back and hand-over.

Every call, transcript, timing and model output is synthetic, written by the course with fixed seeds. Customers, bookings and districts appear as codes and staff by role only; phone numbers in the data are format-invalid on purpose. No voice is recorded in the repository: calls are word timings and frame energies, and the recogniser, model, synthesiser and speech-to-speech session of the labs are scripted stand-ins on simulated time whose timings are assumed, not measured (see [`labs/README.md`](labs/README.md)). The slides take their worked examples from a parallel line of the same company, its spare-parts order line, computed by `labs/_tools/slide_examples.py`, so that the labs stay to be solved.

## How the course runs

Two teaching days of two sessions each: an hour of concepts with checkpoints, then a lab of 105 minutes. The third unit holds the supervised check and the capstone defences.

| Part | Hours | What happens |
|---|---|---|
| Instruction | 4 | Four concept blocks of 60 minutes, each with two or three checkpoints; the opening, debriefs, wrap-ups and the capstone brief are inside them |
| Labs | 7 | Four labs of 105 minutes, one per session |
| Guided self-study | 2 | Before Day 1, 45 minutes: the setup check, a refresher on asyncio tasks, queues and cancellation, and the case brief. After Day 1, 15 minutes: read the capstone brief. After Day 2, 60 minutes: build the capstone agent and record the demo calls |
| Assessment | 1 | The supervised check, on paper, without AI assistance, at the start of the capstone unit |
| Capstone | 2 | Opening 6 minutes, a last measured run 22, defences 80 (a cohort of 16 in two rooms, eight defences of 10 minutes each), changeovers 8, close 4 |

<!-- academy:labs -->
## Labs

Every lab is a notebook in `labs/`. Open it in Google Colab from the course page, or run it locally with `uv`. Exercises raise `NotImplementedError` until they are done; the reference versions are in `labs/solutions/`.

| | Session | Lab | File |
|---|---|---|---|
| 1.1 | Day 1 · Session 1 | Trace latency in a cascaded agent | [`D1_1_cascade.ipynb`](labs/D1_1_cascade.ipynb) |
| 1.2 | Day 1 · Session 2 | Rebuild it on a speech-to-speech session | [`D1_2_session.ipynb`](labs/D1_2_session.ipynb) |
| 2.1 | Day 2 · Session 1 | Tune turn-taking on scripted calls | [`D2_1_turns.ipynb`](labs/D2_1_turns.ipynb) |
| 2.2 | Day 2 · Session 2 | Score recognition by dialect | [`D2_2_dialects.ipynb`](labs/D2_2_dialects.ipynb) |
<!-- /academy:labs -->

## Capstone

The appointment line on a browser or sandbox telephony channel with consent, hand-over and measured latency, defended in ten minutes.

Individual; AI-full in the build. The line is built on the course starter in `labs/capstone/`, which runs as it stands on scripted practice calls; the assessor also runs it on calls kept off the repository. The brief, the case's rules for the line and the commands are in [`labs/capstone/README.md`](labs/capstone/README.md).

**Submission:** a public GitHub repository link, individual: the visit line built on the course starter (labs/capstone/), on the browser channel or the telephony sandbox the course provides, that announces itself as an AI system, asks consent before recording, confirms the booking details by read-back and hands over to a person; with the recorded demo calls (the call records and latency traces the harness writes, and any audio recorded in the sandbox with the participant's own voice and consent), a latency report against the target and the turn-taking and fallback settings with their reasons. Before the defence the assessor runs the agent on calls kept off the repository. Then a ten-minute defence: seven minutes including a live call in which the assessor interrupts and changes a detail, and three minutes of questions.

| Rubric criterion | Weight |
|---|---|
| Measured latency: a per-stage trace of the demo calls, time to first audio against the target, the bottleneck named with evidence | 20 |
| Confirmation and correction: read-back of the service, day, window and phone number before booking, a correction taken and the booking reference given, on the assessor's calls | 20 |
| Turn-taking: end-of-turn and barge-in settings with their log, on the assessor's calls | 15 |
| Responsible voice behaviour: announces the AI system, asks consent before recording and records nothing on a refusal, hands over to a person with the context on request and on the stated triggers | 20 |
| Dialect fallback: the fallback from the recognition scores applied to the key details | 10 |
| The live call: what the agent did when the assessor interrupted and changed a detail, explained from its own trace | 15 |

The rubric weights and the split of the ten minutes into seven and three are the course's own choices.

## Assessment

From the catalog:

- Supervised check without AI assistance: locate a bottleneck in a latency trace (15%)
- Graded labs (45%)
- Build project with defence (40%)
- Passing: 70% overall and a pass on the supervised check
- Authenticity: Latency traces, and a live call in which the assessor interrupts and changes a detail
- Certificate: completion with assessed work

The course's own rules, set where the catalog leaves the detail open:

- A pass on the supervised check is 60% of its marks.
- The four graded labs weigh the same: 11.25% of the course each. Each is marked on its run log line and its written output (the three lines on the trace, the three architecture choices, the settings note with its log of turns, the fallback).
- The graded labs are **not copy-proof**: their solutions are in `labs/solutions/` in this public repository. The run logs, the written notes, the latency traces and the live call carry the weight of authenticity.

## AI use

From the catalog: AI-off for the supervised check. AI-tutor in the labs. AI-full in the build project, which the participant defends live.

In the labs an assistant may explain code and errors; the measurements, settings and notes are the participant's own.

## Responsible use

From the catalog: Covers voice as personal data, consent to record, disclosure of the AI system and synthetic-voice misuse. The build project must announce itself, ask consent before recording and pass a hand-over test.

What the national texts say, as the course reads them:

- A call recording kept with a caller's number or booking is personal data under the Personal Data Protection Law, whose Article 1 defines personal data as any data that may lead to identifying an individual. The same article counts biometric data that identifies a person as sensitive data (in the authoritative Arabic text, «بيانات السمات الحيوية التي تحدد الهوية»), which a voiceprint used to recognise callers would be.
- The SDAIA AI Ethics Principles include transparency and explainability (Principle 6, «الشفافية والقابلية للتفسير»): people affected by an AI system are told how it reaches its outcomes.
- The SDAIA Deepfakes Guidelines ask for the explicit consent of a person whose likeness is used, and for synthetic content to be disclosed and labelled.

The case's own rules, labelled as such:

- **Disclose, then ask.** The line says it is an AI system in its first sentence, and asks consent before it records. On a refusal nothing is recorded and the call goes on, or is handed over.
- **No cloned voice.** The line speaks in a stock synthetic voice, never a voice cloned from a member of staff or anyone else.
- **Hand-over triggers.** A caller who asks for a person, two failed confirmations of the same detail, or any mention of danger (a gas smell, sparks, water near electrics) goes to the contact-centre supervisor, with the call's context.
- **Segregation of duties.** The head of customer service sets the latency target and the hand-over rules; the data protection officer decides what is recorded and how long it is kept; the voice platform engineer measures and recommends settings; a second engineer reviews every change to a setting before it goes live; the contact-centre supervisor takes the calls the line hands over and does not change its settings.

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

## What is not in this repository

The supervised-check paper and its key, the lab marking notes, the rubric guide, the assessor's calls and the script that runs them, a reference capstone line, and the data generators are held by the trainers, not published. No voice recording, model weight or key is in the repository, and no model is called by the labs.

<!-- academy:sources -->
## Sources

### Voice agent frameworks and components

- [Pipecat: open-source Python framework for real-time voice and multimodal agents](https://github.com/pipecat-ai/pipecat)
- [LiveKit Agents: a framework for realtime voice agents](https://github.com/livekit/agents)
- [LiveKit Agents documentation: the turn detector](https://docs.livekit.io/agents/build/turns/turn-detector/)
- [Smart Turn: an open native-audio turn detection model](https://github.com/pipecat-ai/smart-turn)
- [Silero VAD: a voice activity detector](https://github.com/snakers4/silero-vad)
- [Whisper: general-purpose speech recognition](https://github.com/openai/whisper)
- [jiwer: word and character error rates](https://github.com/jitsi/jiwer)

### Conversation, channels and Arabic speech

- [Stivers et al.: Universals and cultural variation in turn-taking in conversation (PNAS, 2009)](https://doi.org/10.1073/pnas.0903616106)
- [RFC 3551: RTP profile for audio and video conferences (PCMU and PCMA at 8,000 Hz)](https://www.rfc-editor.org/rfc/rfc3551)
- [RFC 7587: RTP payload format for the Opus speech and audio codec](https://www.rfc-editor.org/rfc/rfc7587)
- [MDN: MediaDevices.getUserMedia()](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia)
- [Wang, Alhmoud and Alqurishi: Open Universal Arabic ASR Leaderboard](https://arxiv.org/abs/2412.13788)

### National references

- [SDAIA: Personal Data Protection Law (English translation)](https://sdaia.gov.sa/en/SDAIA/about/Documents/PersonalDataProtectionLaw.pdf)
- [SDAIA: AI Ethics Principles](https://sdaia.gov.sa/en/SDAIA/about/Documents/ai-principles.pdf)
- [SDAIA: Deepfakes Guidelines](https://sdaia.gov.sa/en/SDAIA/about/Files/File0001.pdf)
<!-- /academy:sources -->

### National references

- Personal Data Protection Law (PDPL): [English translation](https://sdaia.gov.sa/en/SDAIA/about/Documents/PersonalDataProtectionLaw.pdf) · [Arabic, the authoritative text](https://sdaia.gov.sa/ar/SDAIA/about/Documents/PersonalDataProtectionLawAr.pdf). Article 1 (personal data and sensitive data) is cited from the English translation and checked against the Arabic text.
- SDAIA AI Ethics Principles: [English](https://sdaia.gov.sa/en/SDAIA/about/Documents/ai-principles.pdf) · [Arabic](https://sdaia.gov.sa/ar/SDAIA/about/Documents/ai-principles.pdf)
- SDAIA Deepfakes Guidelines: [English](https://sdaia.gov.sa/en/SDAIA/about/Files/File0001.pdf) · [Arabic](https://sdaia.gov.sa/ar/SDAIA/about/Files/File0001.pdf)
