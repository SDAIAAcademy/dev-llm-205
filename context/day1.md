---
course: "Voice and Conversational Applications"
code: "DEV-LLM-205"
version: "2027.1.0"
deck: "day1"
day: 1
language: "en"
view: "trainee"
source: "https://sdaiaacademy.github.io/dev-llm-205/slides/day1.html"
---

# Voice and Conversational Applications

## Day 1: Fast enough to talk to

#### [day1#title] Fast enough to talk to

*SDAIA Academy · Voice and Conversational Applications*

Day 1

AI Engineering Track · 2 teaching days + capstone day · 2 sessions · 2 labs · DEV-LLM-205

#### [day1#visit-line] You are the voice platform engineer of a home maintenance company's visit line

*The case study*

- A fictional company: technicians for **air conditioning, plumbing, electrical work and appliances**
- Residents call to book, move or cancel a visit: morning, afternoon or evening
- Callers speak several Arabic dialects or English, and switch mid-sentence

- **Who decides.** The head of customer service sets the latency target and hand-over rules; the data protection officer decides what is recorded.
- **Who checks.** A second engineer reviews every setting change; the contact-centre supervisor takes handed-over calls.

> **Synthetic.** Calls are word timings and frame energies written by the course; customers and bookings by code (`C-0412`, `R-58213`); no voice is recorded.

#### [day1#setup-check] No key, no microphone, no download: run the first cell now

*Lab environment*

1. Open `D1_1_cascade.ipynb` from the course page in Colab, or locally with uv.
2. Run the first two cells: they load the helper module and print the twelve test turns.
3. The recogniser, model, synthesiser and session are **stand-ins on simulated time**. Your async code runs for real; the clock is simulated, so every run gives the same trace.

```powershell
# file: PowerShell 5.1 (local option)
git clone https://github.com/SDAIAAcademy/dev-llm-205.git
cd dev-llm-205\labs
uv sync
uv run --with jupyterlab jupyter lab
```

#### [day1#agenda] Fast enough to talk to

*Today*

- **Session 1 · The cascade and its latency budget**: Three voice architectures at a glance, the stages of a cascaded agent, spans and a per-stage trace, time to first audio, streaming at every stage, and tool calls during speech
- **Session 2 · Speech-to-speech sessions and full duplex**: One session that hears and speaks, events instead of stages, server-side turn detection, tool calls inside a session, what text you get and when, full duplex with a separate back end, and choosing an architecture

### Session 1: The cascade and its latency budget

#### [day1#s1] The cascade and its latency budget

*Session 1*

- Name the stages of a cascaded voice agent and what each waits for
- Read a per-stage trace and find where the time to first audio goes
- Cut the latency by streaming every stage and speaking while a tool works

#### [day1#three-architectures] Cascaded, speech-to-speech and full duplex differ in what you can see and when

*Three ways to build a voice agent*

- **Cascaded.** Recogniser, then a text model with tools, then a synthesiser. Text exists between every stage, so you can check, log and redact it. Every hand-over costs time.
- **Speech-to-speech.** One session hears audio and answers in audio. Fewer hand-overs; the text of what it said arrives with the audio or after it.
- **Full duplex, separate back end.** The conversation layer listens while it speaks and keeps the caller engaged; slow work runs in a separate back end and reports back.

> **Today.** Session 1 builds and traces the cascade; Session 2 rebuilds it on a session and compares.

#### [day1#gaps-matter] People avoid both overlap and silence between turns

*Why a voice agent must be fast*

- A study of conversation in ten languages found the same pattern everywhere: speakers **avoid talking over each other and keep the silence between turns short**
- The average gap differed between languages, but only within **250 ms** of the cross-language mean
- An agent that answers after several seconds breaks a rhythm callers feel without measuring it

**250 ms** the range of the average gap around the cross-language mean, ten languages

#### [day1#cascade-stages] Six stages stand between the caller's last word and the agent's first sound

*The cascaded pipeline*

1. **1 · Detect** voice activity, then the end of the turn
2. **2 · Recognise** audio to text
3. **3 · Model** reply, tool calls
4. **4 · Tools** the scheduling system
5. **5 · Synthesise** text to audio
6. **6 · Transport** the channel, both ways

> **What goes wrong.** Each stage waits for the whole output of the one before it, and the waits add up.

#### [day1#what-each-waits-for] Each stage can wait for everything or pass on what it has

*Batch or stream*

| Stage | Waits for everything | Streams |
| --- | --- | --- |
| Recognise | the whole turn, then transcribes it; a file-based model reads the audio in windows | partial text while the caller speaks, the final text just after the end |
| Model | the whole reply before anything moves on | tokens as they are written |
| Synthesise | the whole reply text, then all the audio | first audio from the first clause |
| Play | all the audio | chunk by chunk, as it arrives |

> **Stream at every stage.** A stage that streams lets the next one start before it finishes.

#### [day1#frameworks] A voice agent framework wires the stages and the transport for you

*Frameworks*

- **Pipecat:** an open-source Python framework for real-time voice and multimodal agents; stages pass frames along a pipeline; WebRTC and WebSocket transports
- **LiveKit Agents:** a framework for realtime voice agents that run on servers, with a turn detector and a telephony stack
- Both are async Python: what you write in the labs is the same shape of code

- **What the labs do instead.** The labs wire the stages by hand with asyncio queues and tasks, so every wait is visible in the trace. The frameworks hide the same waits behind their pipelines.

#### [day1#one-trace] A trace marks each stage's milestones on one clock

*A per-stage trace*

- 0 ms: caller's last word ends
- 841 ms: end of turn detected
- 2,295 ms: final transcript
- 2,645 ms: tool call: check stock
- 3,545 ms: tool result
- 4,345 ms: whole reply sent to the synthesiser
- 5,363 ms: synthesiser's first chunk
- 5,413 ms: first audio at the caller

- One turn of the spare-parts line, first version, browser channel
- Every stage marks **when it starts** and **when its first output appears**
- Times are measured from the end of the caller's speech, at the caller

#### [day1#time-to-first-audio] Time to first audio runs from the caller's last word to the first sound they hear

*The measure*

- **From.** The end of the caller's last word, at the caller, not when your server noticed it.
- **To.** The first audio of the agent, at the caller, after the outbound channel.
- **Reported as.** The median and the 90th percentile over many turns: the slow turns are the ones callers remember.

> **A filler counts as first audio.** Report the time to the first useful audio too, or a filler hides a slow tool.

#### [day1#check-percentile] Which report shows the problem?

*Checkpoint*

**Question:** Over ten turns of the spare-parts line, eight answer in about 1.2 seconds and two tool turns take about 4 seconds. Which figure shows the head of customer service what callers will complain about?

- A. The median time to first audio
- B. The 90th percentile time to first audio
- C. The mean time to first audio
- D. The recogniser's mean time per turn

#### [day1#stage-budget] Streaming cut the mean time to first audio from 4.4 to 1.6 seconds

*Streaming every stage*

**First version**, mean ms per stage

| Item | Value |
| --- | --- |
| Endpoint | 850 |
| Recognise | 1,143 |
| Model and tools | 1,516 |
| Synthesise | 809 |

**Streaming, clauses and fillers**

| Item | Value |
| --- | --- |
| Endpoint | 850 |
| Recognise | 140 |
| Model and tools | 425 |
| Synthesise | 160 |

The spare-parts line, six turns, browser channel (50 ms outbound not drawn). Stand-ins with assumed timings.

#### [day1#clauses] Send the synthesiser the first clause, not the whole reply

*Overlap the model and the synthesiser*

```python
# file: the idea
async def pieces(words):
    buf = []
    async for w in words:          # the model's stream
        buf.append(w)
        if ends_a_clause(w, buf):
            yield " ".join(buf)    # to the synthesiser now
            buf = []
    if buf:
        yield " ".join(buf)
```

- A clause ends at punctuation once it has a few words, or at a length cap
- Too short a piece sounds choppy: the synthesiser needs context for its intonation
- Arabic punctuation counts too: the comma ، and the question mark ؟

#### [day1#tools-during-speech] Speak while the tool works, and report when the answer arrives

*Tool calls during speech*

- model: asks for `check_stock`
- agent says: "One moment, checking that."
- tool: 900 ms in the stock system
- agent says: "We have that filter in stock..."

- The filler starts when the model asks for the tool: `asyncio.create_task`, not `await`
- It brings the first audio forward; it does **not** bring the answer forward
- Keep fillers short and honest: they say the line is working, not what it found

> **Confirm before side effects.** A tool that books or cancels waits for the caller's yes (DEV-LLM-201); a filler never replaces that.

#### [day1#endpoint-left] Once everything streams, the silence wait is the largest stage

*What is left*

**1,556 → 1,256 ms** median time to first audio of the spare-parts line, waiting 800 then 500 ms of silence

- The detector waits for silence before it ends the turn: every millisecond of that wait reaches the caller
- A shorter wait cuts in on callers who pause, for example in the middle of a phone number
- Tomorrow's first lab measures that trade on scripted calls

#### [day1#check-which-stage] Which change comes first?

*Checkpoint*

**Question:** An agent's trace shows, per turn: endpoint 600 ms, recognition 150 ms, model until the whole reply is written 1,400 ms, synthesis of the whole reply 700 ms. Which single change cuts the time to first audio most?

- A. A faster recogniser
- B. A 300 ms silence wait
- C. A streaming synthesiser that still gets the whole reply
- D. Clauses from the model's stream to the synthesiser

#### [day1#lab-1-1] Trace latency in a cascaded agent

Lab 1.1 · 105 min

Trace twelve caller turns through a cascaded agent on simulated time, then stream, cut clauses and speak during tools until the trace meets the target.

[D1_1_cascade.ipynb](https://sdaiaacademy.github.io/dev-llm-205/labs/D1_1_cascade.ipynb)

- [ ] Run the first agent and read one trace (10 min)
- [ ] Per-stage time from the events (15 min)
- [ ] Time to first audio, median and 90th percentile (10 min)
- [ ] Stream the recogniser and the synthesiser (20 min)
- [ ] Cut the model's stream at clause boundaries (20 min)
- [ ] Speak while the tool works (15 min)
- [ ] The trace against the target (15 min)
- [ ] ✱ Stretch: Start the slot lookup from the partial transcript, and count the wasted lookups

### Session 2: Speech-to-speech sessions and full duplex

#### [day1#s2] Speech-to-speech sessions and full duplex

*Session 2*

- Drive a speech-to-speech session from its events, tool calls included
- Compare it with the cascaded agent on latency, control and inspectable text
- Choose and justify an architecture for a product scenario

#### [day1#debrief-cascade] The visit line met its median target only once the silence wait came down

*Lab 1.1 debrief*

| Version (twelve turns) | Median, ms | 90th pct., ms |
| --- | --- | --- |
| First agent | 4,379 | 5,067 |
| Streaming recognition and synthesis | 2,314 | 2,952 |
| Plus clauses and fillers, 800 ms silence | 1,670 | 1,833 |
| Same, 600 ms silence | 1,470 | 1,633 |

> **The tool turns.** With fillers and 800 ms of silence, the caller heard something within 1.7 seconds, but on the six tool turns the useful answer came 3.6 to 4.4 seconds after the turn ended.

#### [day1#one-session] A speech-to-speech session hears audio and answers in audio

*Speech-to-speech*

- You open one session and stream the caller's audio into it
- It decides when the turn has ended, on the server
- It streams back the agent's voice, and asks you to run tools
- No recogniser output, model text and synthesiser input to pass between stages

- **In the tool slots.** Any hosted real-time speech model; the course provides access at delivery. The labs use a stand-in session with the same shape.

#### [day1#events-not-stages] You program a session by handling its events

*Events, not stages*

| Event | What you do |
| --- | --- |
| speech started, speech stopped | Mark the trace; stop your own playback if the caller starts again |
| audio | Play it to the caller |
| agent transcript | Log it, check it: it trails the audio |
| tool call | Run the tool as a task, send the result back |
| caller transcript | Log it: it may arrive after the agent has started to answer |
| response done | Close the turn in the trace |

#### [day1#server-turn-detection] The session ends the turn on the server, with its own setting

*Who ends the turn*

- The silence the session waits for is a setting like the cascade's, but on someone else's server
- Part of the session's speed is a shorter default wait, not a faster model
- You can usually configure it, or turn it off and send your own end-of-turn signal

> **Compare like with like.** Before calling one architecture faster, put both on the same silence wait.

#### [day1#tools-in-session] A tool call pauses the answer until you send the result

*Tools inside a session*

```python
# file: the shape
async for ev in session.events():
    if ev["type"] == "tool_call":
        # a task: audio keeps flowing meanwhile
        asyncio.create_task(answer(ev))
    elif ev["type"] == "audio":
        await speaker.play(ev)
```

- Await the tool inline and every event behind it, audio included, is handled late
- The session may speak a filler of its own before it asks
- Confirmation before a booking is still your rule: the session asks, you decide whether to run the tool

#### [day1#text-trails-audio] In a session, the text of what was said arrives after the audio

*Inspectable text*

- 0 ms: the caller stops speaking
- 549 ms: speech stopped
- 849 ms: first audio chunk sent by the session
- 899 ms: first audio at the caller
- 1,099 ms: its transcript
- 1,249 ms: what the caller said, as text
- 1,939 ms: response done

The spare-parts line, turn P-04 on the stand-in session: a price question in Arabic.

#### [day1#audio-runs-ahead] A session makes audio faster than the caller hears it

*A margin you do not control*

**3,960 ms** median audio still waiting to be heard when the response was done, spare-parts line

- A check on a late transcript can still stop audio that has not been played
- Whether it is in time depends on **where** in the reply the wrong detail sits
- Early words are heard almost at once: no check catches them

#### [day1#same-turns-two-ways] The session answered sooner; part of that is its shorter silence wait

*Measured on the same turns*

| The spare-parts line, six turns | Median, ms | 90th pct., ms |
| --- | --- | --- |
| Cascade, streaming, 800 ms silence | 1,556 | 1,838 |
| Cascade, streaming, 500 ms silence | 1,256 | 1,538 |
| Session, 500 ms silence on the server | 899 | 908 |

> **Assumed timings.** The stand-ins' figures are the course's, written for teaching; measure your own providers before choosing.

#### [day1#check-session] What can you still do?

*Checkpoint*

**Question:** A spare-parts order is read back by a session. Its transcript shows a wrong part code in the last sentence of the reply, while that sentence is still queued to play. What is the right move?

- A. Stop the queued audio and say the correct code
- B. Log the mismatch and let the reply finish
- C. Rely on the buffer to catch every mismatch
- D. Change the order in the system and say nothing

#### [day1#control-and-text] Each architecture buys speed or control with something else

*Latency, control and inspectable text*

|  | Cascaded | Speech-to-speech | Full duplex, separate back end |
| --- | --- | --- | --- |
| Latency | a sum of stages; streaming overlaps them | fewest hand-overs | talks at once; slow work in the back end |
| Control | check and redact text before it is spoken | instructions, then checks after the fact | the back end decides; the front end talks |
| Inspectable text | at every stage, before speech | trails the audio | the back end's requests and results |
| Interruptions | you build them | the session detects speech | designed in: it listens while it speaks |

#### [day1#full-duplex] A full-duplex front end keeps talking while a back end does the slow work

*Full duplex with a separate back end*

1. **Front end** listens and speaks at once, backchannels, takes interruptions
2. **Request** "look up this home's repair history"
3. **Back end** a text model with tools, several seconds
4. **Result** spoken when it is ready

> **What goes wrong.** The front end promises what the back end has not confirmed. Keep facts and actions in the back end, and the talk in the front.

#### [day1#check-choose] Which architecture fits?

*Checkpoint*

**Question:** The spare-parts line adds a returns service: the caller gives an order code and a reason, and a refund is issued to the original payment. Every refund must be traceable to what the caller agreed. Which architecture do you choose?

- A. Speech-to-speech, for the fastest answers
- B. Full duplex with a separate back end
- C. Cascaded, checking the text before it is spoken
- D. Any of them, with good instructions

#### [day1#lab-1-2] Rebuild it on a speech-to-speech session

Lab 1.2 · 105 min

Rebuild the visit line on a stand-in speech-to-speech session, measure the same turns, check what it said, and choose an architecture for three scenarios.

[D1_2_session.ipynb](https://sdaiaacademy.github.io/dev-llm-205/labs/D1_2_session.ipynb)

- [ ] Open a session and read its events (8 min)
- [ ] Time to first audio from the events (15 min)
- [ ] Answer the tool call inside the session (15 min)
- [ ] Twelve turns, two architectures (12 min)
- [ ] What was said, checked after it was said (20 min)
- [ ] How much was spoken before any check (10 min)
- [ ] Three scenarios, three choices (25 min)
- [ ] ✱ Stretch: Keep the session talking while a separate back end works on a long change

#### [day1#wrap-up] Three things to keep

*Day 1 · wrap-up*

- **Trace from the caller's side.** Time to first audio from the last word to the first sound, by stage, at the median and the 90th percentile.
- **Stream every stage.** Partials, clauses and streaming audio overlap the stages; fillers hide a tool but not its answer.
- **Know where the text is.** A cascade can check before it speaks; a session speaks first. Choose by latency, control and inspectable text.

#### [day1#next] Day 2: turns, channels and dialects

*Next*

- Fifteen minutes tonight: read the capstone brief in `labs/capstone/README.md`
- Unfinished labs can be finished at home: the run log keeps your numbers
- Tomorrow: the silence wait you noted in Lab 1.1, tested on scripted calls
