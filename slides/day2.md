---
course: "Voice and Conversational Applications"
code: "DEV-LLM-205"
version: "2027.1.0"
deck: "day2"
day: 2
language: "en"
view: "trainee"
source: "https://sdaiaacademy.github.io/dev-llm-205/slides/day2.html"
---

# Voice and Conversational Applications

## Day 2: Turns, channels and dialects

#### [day2#title] Turns, channels and dialects

*SDAIA Academy · Voice and Conversational Applications*

Day 2

AI Engineering Track · 2 teaching days + capstone day · 2 sessions · 2 labs · DEV-LLM-205

#### [day2#review-day1] Where is the time now?

*Yesterday, in one question*

**Question:** A cascaded agent streams every stage, cuts clauses and speaks a filler during tools. Its trace shows, per turn: endpoint 700 ms, recognition 140, model 400, synthesis 160, outbound 50. Which stage is the next to work on?

- A. The recogniser
- B. The synthesiser
- C. The silence wait at the end of the turn
- D. The outbound channel between the agent and the caller

#### [day2#agenda] Turns, channels and dialects

*Today*

- **Session 1 · Turn-taking and read-backs**: Voice activity in frames, silence endpointing and its trade, holding a turn that is plainly unfinished, barge-in against backchannel and noise, stopping speech by cancellation, and confirming numbers, references and dates by read-back
- **Session 2 · Channels and Arabic speech**: Browser media and telephony, Arabic dialects and code-switching, word and character error rates, stated normalisation, the details a booking needs, fallbacks, synthesis quality, and voice as personal data

### Session 1: Turn-taking and read-backs

#### [day2#s1] Turn-taking and read-backs

*Session 1*

- Tune voice activity and end-of-turn settings against cut-ins and slow replies
- Tell a barge-in from a backchannel or noise, and stop speaking in time
- Confirm numbers, references and dates by read-back and take a correction

#### [day2#turn-end-signals] People hear a turn end from silence, words and voice together

*How a turn ends*

- **Silence.** The simplest signal, and the one every voice agent has. It cannot tell a finished turn from a pause.
- **Words.** "The number is zero five..." is plainly unfinished. A rule or a model can read the transcript so far.
- **Voice.** Falling pitch and slowing down mark an end. Models that read the audio itself use them.

> **In the tool slots.** The framework's built-in turn detector, or an open turn-detection model that reads the audio, sits on top of a voice activity detector.

#### [day2#vad-hysteresis] Two thresholds and a hangover stop the detector from flickering

*Voice activity detection*

- Measure the **noise floor** of the call; speech is so many dB above it
- **Start** speech above a higher threshold; **stop** it only below a lower one
- End a segment only after a **hangover** of quiet frames, so gaps between words do not end it

**16 → 5** speech segments in one spare-parts order of three caller turns, without and with a 200 ms hangover

#### [day2#silence-trade] A longer silence wait cuts in less, and makes every answer later

*Silence endpointing*

| Two spare-parts orders, six caller turns | Cut-ins | Wait before the answer, ms |
| --- | --- | --- |
| Silence 500 ms | 4 of 6 | 500 to 506 |
| Silence 900 ms | 1 of 6 | 900 to 918 |

> **The pauses that cut in.** Callers read a part code or an order number in groups, and hesitate after "uh".

#### [day2#hold-rule] Hold the turn when the last word is a digit or a filler

*Wait longer only when it is plainly unfinished*

- The recogniser's partial words arrive a little after they are spoken
- When the last word is a digit or a filler, wait the **hold** instead of the ordinary silence
- Too long a hold makes the end of every number late

**4 → 1 of 6** cut-ins of the spare-parts orders with 500 ms of silence, without and with a 1,000 ms hold

> **What it cannot see.** The one cut-in left is a pause after a content word, with no filler.

#### [day2#check-hold] Which change?

*Checkpoint*

**Question:** The spare-parts line ends turns after 500 ms of silence. Its log shows cut-ins almost only while callers read seven-digit order numbers in groups. What is the first change to try?

- A. A 1,000 ms silence wait for every turn
- B. A longer hold when the last word is a digit
- C. A higher threshold for the start of speech
- D. A longer wait before a barge-in stops the agent

#### [day2#interruptions] Stop for a barge-in; keep talking through a backchannel or noise

*Sounds while the agent speaks*

- **Barge-in.** "No, the Thursday one." Stop the agent, flush the audio still queued, and listen.
- **Backchannel.** "Mm-hm", "okay". The caller is listening: stopping here sounds broken.
- **Noise.** A door, a television. No words: carry on.

> **Echo.** The agent's own voice must not reach the detector: echo cancellation in the browser or the channel removes it, or the agent interrupts itself.

#### [day2#stop-rule] Wait a few hundred milliseconds, then stop unless only listening words were heard

*A barge-in rule*

1. **1 · Speech starts** while the agent talks
2. **2 · Wait** a minimum length: short sounds end first
3. **3 · Read the words** only backchannel words: keep talking
4. **4 · Otherwise stop** flush, listen, answer

> **The trade.** A short minimum stops for doors and "mm-hm"; a long one lets a caller talk over the agent for longer.

#### [day2#turn-log] Log every caller turn as correct or failed, with a reason you can find

*Evidence for a setting*

| Turn | Check | Outcome | Reason |
| --- | --- | --- | --- |
| O-1, turn 1 | end of turn | ok | answered 1,018 ms after the last digit (held) |
| O-2, turn 2 | end of turn | cut-in | 650 ms pause after a content word, no filler |

> **Tune on some calls, report on others.** Settings chosen on a set of calls fit those calls.

#### [day2#confirming-details] Read back every detail the booking depends on, and wait for a yes

*Confirming names, numbers and dates*

| Detail | How the line confirms it |
| --- | --- |
| Numbers | Digit by digit, in the caller's grouping; offer the keypad on the phone channel |
| Dates and windows | The weekday and the date together, and the window by name: "Thursday the 14th, the morning window" |
| Names | Spell back letter by letter, or confirm against the account; never trust a recognised name alone |
| The booking | All details in one read-back, then the tool call, never the other way round |

#### [day2#correction-flow] Change the one detail, read it back, and hand over after two failures

*When the caller corrects*

- agent: "...on Wednesday, the morning window. Is that right?"
- caller: "No, Thursday." (a barge-in: the agent stops)
- agent: "Thursday, the morning window. Is that right?"
- caller: "Yes."
- tool: book the visit

> **Two failed confirmations** of the same detail go to a person, with what the line has heard so far.

#### [day2#hand-over] Hand over on request, on repeated failure and on danger, with the context

*Handing over to a person*

- **On request.** "I want to speak to someone": hand over, do not argue.
- **On failure.** Two failed confirmations of the same detail.
- **On danger.** A gas smell, sparks, water near electrics: straight to the supervisor.

> **The context.** Details confirmed so far, what failed, and the call's transcript, so the caller never repeats themselves.

#### [day2#check-confirm] What should the line do?

*Checkpoint*

**Question:** A caller of the spare-parts line has corrected the order number twice, and the read-back is still wrong. The caller sounds annoyed. What is the right next step?

- A. Ask for the number a third time
- B. Place the order on the most likely number
- C. Apologise and end the call
- D. Hand over to a person, with what the line heard

#### [day2#lab-2-1] Tune turn-taking on scripted calls

Lab 2.1 · 105 min

Write an energy detector with hysteresis, silence endpointing, a hold rule and a barge-in rule, tune them on twelve of twenty scripted calls, and log every caller turn of all twenty as correct or failed, with the reason.

[D2_1_turns.ipynb](https://sdaiaacademy.github.io/dev-llm-205/labs/D2_1_turns.ipynb)

- [ ] Twenty calls on one timeline (8 min)
- [ ] A voice activity detector with hysteresis (15 min)
- [ ] Silence endpointing and its trade (20 min)
- [ ] Hold the turn when it is plainly unfinished (15 min)
- [ ] Barge-in, backchannel or noise (15 min)
- [ ] The log of correct and failed turns (20 min)
- [ ] The settings note (12 min)
- [ ] ✱ Stretch: A different silence threshold after the agent asks for a number

### Session 2: Channels and Arabic speech

#### [day2#s2] Channels and Arabic speech

*Session 2*

- Explain what a browser or telephone channel changes for recognition and latency
- Measure word and character error rates by dialect and for code-switched speech
- Design a fallback for the key details where recognition is weakest

#### [day2#debrief-turns] The hold rule fixed the numbers; pauses after content words still cut in

*Lab 2.1 debrief*

| Settings (solution run) | Tuning, 52 turns | Held-out, 35 turns |
| --- | --- | --- |
| Silence 600 ms, no hold | 16 cut-ins | 9 cut-ins |
| Silence 400 ms, hold 1,000 ms | 4 cut-ins | 2 cut-ins |
| Barge-in after 600 ms | 17 sounds, none wrong | 10 sounds, none wrong |

> **What is left.** Pauses after a day name with no filler, and one filler pause longer than the hold. No turn was late.

#### [day2#browser-channel] In the browser, the caller grants the microphone and the audio is wideband

*Channels · the browser*

- The page asks for the microphone; the browser always asks the user's permission, and only on a secure page
- Wideband codecs such as Opus carry speech from narrowband up to fullband, far more of the voice than the telephone
- The microphone permission is not consent to record: the line still asks

- **In the case.** The visit line's web page has a "talk to us" button. The stand-in profile gives it 40 ms inbound and 50 ms outbound.

#### [day2#telephony-channel] On the telephone, audio is narrowband and every hop adds delay

*Channels · the telephone*

- Classic telephone audio uses codecs such as PCMU and PCMA at 8,000 samples a second, in 20 ms packets
- Narrowband audio carries less of the voice: test recognition on the channel you serve
- A telephony sandbox bridges calls to your agent over a media stream; the course provides one at delivery

- **In the case.** The stand-in profile gives the telephone 90 ms inbound and 110 ms outbound, against the browser's 40 and 50.

#### [day2#check-channel] Which test set?

*Checkpoint*

**Question:** Most callers of the spare-parts line will phone in, but the team has tested recognition only on recordings made in the browser. What should change before the line goes live?

- A. Nothing, since the speech is the same
- B. Test on audio that went through the telephone channel
- C. Switch to another recogniser first
- D. Report one pooled rate over both channels

#### [day2#arabic-varieties] Callers speak dialects, Modern Standard Arabic and English in one call

*Arabic speech*

- A recogniser trained mostly on formal speech may write a dialect word as a formal one, or as another word
- Callers switch to English for a word: "appointment", "cancel"; a recogniser may write it in Arabic letters
- Report every rate **by dialect, by channel and by switching**, each with its count: a pooled rate hides who is failed

#### [day2#normalisation] Normalise the reference and the transcript by the same stated rules

*Before any error rate*

- Remove diacritics; write every alef form as a bare alef; ta marbuta as ha
- Lower-case Latin letters; remove punctuation
- Write digit words and digits the same way, one token per digit

**40.9% → 18.2%** word error rate of four spare-parts utterances, before and after normalising both sides

> **What goes wrong.** A rule applied to one side only, or a rule that hides a real error, such as merging two different words.

#### [day2#wer-cer] Count the edits that turn the reference into the transcript

*Word and character error rates*

- **Word error rate.** (substitutions + deletions + insertions) / words in the reference. Pool a slice by adding edits and words over its utterances.
- **Character error rate.** The same over characters. Kinder to a word with one wrong letter or an attached particle, common in Arabic.

| Reference | Transcript | WER |
| --- | --- | --- |
| I want to cancel the order | I want to cancel the older | 16.7% |

#### [day2#details-not-words] A low word error rate can still get the number wrong

*What the line needs*

- reference: order number four zero seven seven two
- transcript: order number 4 0 9 7 2
- scores: one word in seven wrong; the order number wrong

> **Score the details too:** phone numbers, references, days and windows, exact or wrong.

#### [day2#check-wer] What do you report?

*Checkpoint*

**Question:** The spare-parts line compares two recognisers on 60 test utterances. Which two belong in the report to the service manager? Choose two.

*Choose all that apply*

- A. Error rates by dialect and channel, each with its count
- B. One pooled word error rate per recogniser
- C. How often each gets the order number exactly right
- D. Each vendor's own published accuracy next to ours

#### [day2#synthesis-quality] Test the synthesised voice on the sentences the line must say right

*Synthesis quality*

- **Numbers and dates:** does the voice read "05" as "zero five", and a date as the line means it?
- **Arabic text:** without diacritics a word can be read two ways; check the line's own sentences
- **Listeners, not a score:** a few staff transcribe the synthesised read-backs, and the line counts the details they got wrong
- **Speed:** the stream's first audio is the synthesis stage of the latency budget

#### [day2#responsible-voice] A voice line handles personal data and must say what it is

*Responsible use*

| What | From |
| --- | --- |
| A recording kept with the caller's number is **personal data**; a voiceprint used to recognise callers is **sensitive data** («بيانات السمات الحيوية التي تحدد الهوية») | Personal Data Protection Law, Article 1 |
| People affected by an AI system are told how it works | AI Ethics Principles, Principle 6, transparency and explainability |
| A synthetic likeness needs the person's explicit consent, and synthetic content is disclosed | Deepfakes Guidelines |
| **Course rules:** say it is an AI system first, ask consent before recording, record nothing on a refusal, no cloned voices | The course and the catalog entry |

#### [day2#check-responsible] Which opening?

*Checkpoint*

**Question:** The spare-parts line will start recording calls for quality review. Which opening meets the course's rules?

- A. Record from the start and mention it at the end
- B. Greet in a warm human voice, with no mention of AI
- C. Say it is an AI system, then ask before recording
- D. Say the call may be recorded and carry on

#### [day2#lab-2-2] Score recognition by dialect

Lab 2.2 · 105 min

Score two stand-in recognisers on a small test set of synthetic caller utterances: stated normalisation, pooled word and character error rates by dialect, channel and code-switching, the accuracy of phone numbers, references and dates, and a fallback for the weakest slices.

[D2_2_dialects.ipynb](https://sdaiaacademy.github.io/dev-llm-205/labs/D2_2_dialects.ipynb)

- [ ] The test set by dialect, channel and switching (8 min)
- [ ] Normalise by stated rules (15 min)
- [ ] Word and character error rates (15 min)
- [ ] Errors by dialect and channel, pooled (15 min)
- [ ] Code-switched words (15 min)
- [ ] The details the line needs (15 min)
- [ ] A fallback for the weak slices (22 min)
- [ ] ✱ Stretch: Bootstrap intervals for each dialect

#### [day2#debrief-dialects] The better recogniser overall was the worse one for phone numbers on the phone

*Lab 2.2 debrief*

| Solution run, 100 utterances | R1 | R2 |
| --- | --- | --- |
| Word error rate, raw | 49.7% | 7.7% |
| Word error rate, normalised | 10.3% | 6.0% |
| English words kept, 30 | 13.3% | 90.0% |
| Phone numbers exact on the phone, 10 | 60% | 30% |

#### [day2#wrap-up] Three things to keep

*Day 2 · wrap-up*

- **Read the words before you answer.** Silence alone cannot tell a pause from an end; a hold after digits and fillers can.
- **Report by slice.** By dialect, channel and switching, with counts, and the details the line needs.
- **Confirm, then act.** Read back, wait for a yes, hand over after two failures; disclose and ask before recording.

#### [day2#next] Capstone: the visit line on a live channel

*Next*

- Tonight, about an hour: build the line on the starter in `labs/capstone/` and record the demo calls
- Tomorrow starts with the supervised check: on paper, without AI assistance, a latency trace to read
- Then the defences: ten minutes each, with a live call in which the assessor interrupts and changes a detail
