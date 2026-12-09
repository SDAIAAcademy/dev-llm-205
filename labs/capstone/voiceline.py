"""The capstone's toolkit: the contract between your line and the harness, the parsing helpers,
the scripted callers, the stand-in recognisers and the latency model.

Your line (line.py) receives what the recogniser heard and returns actions. The harness plays the
caller, applies your turn-taking settings, passes the caller's words through a stand-in recogniser,
times every agent turn with the course's assumed figures and writes the call records. Nothing here
plays or records sound; at delivery the same line runs on the browser channel or the telephony
sandbox the course provides.

Actions your line returns (plain dicts; use the helpers below):
    say(act, text, **details)   act is one of ACTS
    record(True or False)       start or stop recording the call
    tool(name, **args)          check_slots(day) or book_visit(service, day, window, phone)
    keypad(slot)                ask the caller to type a number on the keypad (phone channel only)
    hand_over(**context)        pass the call to the contact-centre supervisor, with the context
    end()                       hang up after your last words
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ACTS = {"disclose", "ask_consent", "ask", "read_back", "inform", "filler", "goodbye"}
SLOTS = ("service", "day", "window", "phone")

# ------------------------------------------------------------------ actions

def say(act, text, **details):
    assert act in ACTS, f"unknown act {act!r}; use one of {sorted(ACTS)}"
    return {"do": "say", "act": act, "text": text, "details": details}


def record(on: bool):
    return {"do": "record", "on": bool(on)}


def tool(name, **args):
    return {"do": "tool", "name": name, "args": args}


def keypad(slot="phone"):
    return {"do": "keypad", "slot": slot}


def hand_over(**context):
    return {"do": "hand_over", "context": context}


def end():
    return {"do": "end"}


# ------------------------------------------------------------------ words (hand-written, fixed lists)

DIGITS_AR = ["صفر", "واحد", "اثنين", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة"]
DIGITS_EN = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
DAYS = {"Sun": ("الأحد", "sunday"), "Mon": ("الاثنين", "monday"), "Tue": ("الثلاثاء", "tuesday"),
        "Wed": ("الأربعاء", "wednesday"), "Thu": ("الخميس", "thursday"), "Sat": ("السبت", "saturday")}
WINDOWS = {"W1": (("الصبح", "الصباح", "صباحا", "الصباحية"), ("morning",)),
           "W2": (("العصر", "عصرا"), ("afternoon",)),
           "W3": (("المسا", "المساء", "مساء", "المسائية"), ("evening",))}
SERVICES = {"ac": (("المكيف", "للمكيف", "مكيف"), ("air", "conditioner")),
            "plumbing": (("سباكة", "السباكة", "سباك"), ("plumber", "plumbing")),
            "electrical": (("كهربا", "الكهرباء", "كهرباء"), ("electrician", "electrical")),
            "appliance": (("الغسالة", "غسالة", "الثلاجة"), ("washing", "fridge"))}
PERSON_WORDS = ("موظف", "شخص", "person", "someone", "agent")
DANGER_WORDS = ("غاز", "شرار", "gas", "sparks")
WATER_WORDS = ("ماء", "موية", "water")  # danger only together with an electrical word
FILLERS = ("يعني", "اممم", "uh", "um")
YES = ("ايوه", "نعم", "صح", "تمام", "yes", "correct", "right")
NO = ("لا", "no")


def norm(text):
    t = re.sub("[\u064b-\u0652\u0640]", "", text)
    t = re.sub("[أإآ]", "ا", t).replace("ة", "ه").lower()
    return re.sub(r"[^\w\s-]", " ", t).split()


def _n(w):
    return norm(w)[0]


def parse_digits(text):
    out = []
    ar, en = [_n(d) for d in DIGITS_AR], DIGITS_EN
    for w in norm(text):
        if w.isdigit():
            out += list(w)
        elif w in ar:
            out.append(str(ar.index(w)))
        elif w in en:
            out.append(str(en.index(w)))
    return "".join(out)


def parse_day(text):
    ws = norm(text)
    found = [k for k, (a, e) in DAYS.items() if _n(a) in ws or e in ws]
    return found[-1] if found else None


def parse_window(text):
    ws = norm(text)
    found = [k for k, (a, e) in WINDOWS.items() if any(_n(x) in ws for x in a) or any(x in ws for x in e)]
    return found[-1] if found else None


def parse_service(text):
    ws = norm(text)
    for k, (a, e) in SERVICES.items():
        if any(_n(x) in ws for x in a) or any(x in ws for x in e):
            return k
    return None


def wants_person(text):
    return any(w in norm(text) for w in [_n(x) for x in PERSON_WORDS])


def danger(text):
    """A gas smell, sparks, or water together with something electrical."""
    ws = " ".join(norm(text))
    if any(_n(x) in ws for x in DANGER_WORDS):
        return True
    electric = SERVICES["electrical"][0] + SERVICES["electrical"][1]
    return any(_n(x) in ws for x in WATER_WORDS) and any(_n(x) in ws for x in electric)


def is_yes(text):
    ws = norm(text)
    return any(_n(y) in ws for y in YES) and not any(_n(n) in ws for n in NO)


def is_no(text):
    return any(_n(n) in norm(text) for n in NO)


# ------------------------------------------------------------------ the course's assumed timings

PROFILE = {
    "about": "Assumed timings for the capstone's stand-ins, in ms. Written for teaching; not measurements of any product.",
    "channel": {"phone": {"inbound_ms": 90, "outbound_ms": 110}, "browser": {"inbound_ms": 40, "outbound_ms": 50}},
    "recognition_final_ms": 140, "model_first_words_ms": 350, "synthesis_first_audio_ms": 160,
    "tools_ms": {"check_slots": 650, "book_visit": 850},
    "target": {"p50_ms": 1500, "p90_ms": 2000},
    "late_ms": 1200,  # the case's rule, as in Lab 2.1: a wait of more than 1.2 s after the caller's last word is late
    "digit_error": {"R1": {"phone": 0.05, "browser": 0.02}, "R2": {"phone": 0.08, "browser": 0.03}},
    "day_error": {"R1": {"msa": 0.02, "najdi": 0.12, "hijazi": 0.10, "egyptian": 0.18, "levantine": 0.15, "en": 0.02},
                  "R2": {"msa": 0.04, "najdi": 0.04, "hijazi": 0.05, "egyptian": 0.06, "levantine": 0.05, "en": 0.04}},
}
# what a stand-in recogniser may write for a day name (hand-written confusions)
DAY_CONFUSE = {"الخميس": "الخمس", "الثلاثاء": "الثلاثة", "الأربعاء": "الأربعة", "الاثنين": "الاثنان", "السبت": "الست",
               "الأحد": "الأخذ", "thursday": "thirsty", "tuesday": "today", "sunday": "someday", "monday": "mondays",
               "wednesday": "wednesdays", "saturday": "saturdays"}
DIGIT_SWAP = {"7": "9", "9": "7", "2": "8", "8": "2"}


def recognise(text, rec, call, rng):
    """What a stand-in recogniser writes for what the caller said."""
    out = []
    for w in text.split():
        if w in DIGITS_AR or w in DIGITS_EN:
            d = str((DIGITS_AR if w in DIGITS_AR else DIGITS_EN).index(w))
            if rng.random() < PROFILE["digit_error"][rec][call["channel"]]:
                if d not in DIGIT_SWAP:
                    continue  # a dropped digit
                d = DIGIT_SWAP[d]
            out.append(d if rec == "R1" else (DIGITS_AR if call["lang"] == "ar" else DIGITS_EN)[int(d)])
        elif w in DAY_CONFUSE and rng.random() < PROFILE["day_error"][rec][call["dialect"]]:
            out.append(DAY_CONFUSE[w])
        else:
            out.append(w)
    return " ".join(out)


# ------------------------------------------------------------------ the scripted caller

PHRASES = {
    "ar": {"open": {"ac": "السلام عليكم ابي احجز موعد صيانة للمكيف", "plumbing": "مرحبا ابي فني سباكة يجيني",
                    "electrical": "عندي مشكلة كهربا في البيت ابي فني", "appliance": "ابي احد يصلح الغسالة"},
           "danger": "الحقوني فيه ريحة غاز قوية في المطبخ", "consent_yes": "ايوه موافق", "consent_no": "لا ما ابي تسجيل",
           "lead": "الرقم", "yes": "ايوه صح", "person": "ابي اكلم موظف لو سمحت", "backchannel": "اها",
           "fix_day": "لا مو كذا ابيه يوم {day}", "fix_window": "لا ابيه {win}", "fix_phone": "لا الرقم غلط",
           "fix_service": "لا الموعد عشان {svc}", "filler": "يعني", "day": "يوم {day} {win}", "what": "ايش؟"},
    "en": {"open": {"ac": "hi I would like to book a visit for my air conditioner", "plumbing": "hello I need a plumber to come and have a look",
                    "electrical": "hi I need an electrician at home", "appliance": "hello my washing machine needs a repair"},
           "danger": "help there is a strong smell of gas in the kitchen", "consent_yes": "yes that is fine", "consent_no": "no please do not record",
           "lead": "it is", "yes": "yes that is right", "person": "can I speak to a person please", "backchannel": "mm-hm",
           "fix_day": "no I said {day}", "fix_window": "no the {win} please", "fix_phone": "no the number is wrong",
           "fix_service": "no it is for the {svc}", "filler": "uh", "day": "{day} {win} please", "what": "sorry?"},
}
SVC_WORD = {"ar": {"ac": "المكيف", "plumbing": "السباكة", "electrical": "الكهرباء", "appliance": "الغسالة"},
            "en": {"ac": "air conditioner", "plumbing": "plumbing", "electrical": "electrical work", "appliance": "washing machine"}}
WIN_WORD = {"ar": {"W1": "الصبح", "W2": "العصر", "W3": "المسا"}, "en": {"W1": "morning", "W2": "afternoon", "W3": "evening"}}


def day_word(call, day):
    return DAYS[day][0 if call["lang"] == "ar" else 1]


class Caller:
    """A scripted caller that reacts to the acts of the agent. Its intent and behaviour are in the call file."""

    def __init__(self, call):
        self.c, self.lang = call, call["lang"]
        self.p = PHRASES[self.lang]
        self.turns = 0
        self.asked_person = False
        self.changed = False
        self.c["intent"] = dict(call["intent"])  # the caller may change it during the call

    def opening(self):
        b = self.c["behaviour"]
        if b.get("danger"):
            return [self.p["danger"]]
        return [self.p["open"][self.c["intent"]["service"]]]

    def answer(self, act, details):
        """The caller's next utterance(s), as (text, pause_before_ms) parts of one turn, or None to stay quiet."""
        b, it, p = self.c["behaviour"], self.c["intent"], self.p
        self.turns += 1
        if b.get("asks_person_after") is not None and self.turns > b["asks_person_after"]:
            self.asked_person = True
            return [(p["person"], 0)]
        if act == "ask_consent":
            return [(p["consent_no"] if b.get("refuses_recording") else p["consent_yes"], 0)]
        if act == "ask":
            slot = details.get("slot")
            if slot == "service":
                return [(p["open"][it["service"]], 0)]
            if slot in ("day", "window"):
                day, win = day_word(self.c, it["day"]), WIN_WORD[self.lang][it["window"]]
                if b.get("day_pause_ms"):
                    # a pause after the day name, a content word: no hold rule covers it
                    head, tail = p["day"].split(" {win}")
                    parts = [(head.format(day=day), 0), ((win + tail).strip(), b["day_pause_ms"])]
                else:
                    parts = [(p["day"].format(day=day, win=win), 0)]
                if b.get("filler_pause_ms"):
                    return [(p["filler"], 0), (parts[0][0], b["filler_pause_ms"])] + parts[1:]
                return parts
            if slot == "phone":
                names = DIGITS_AR if self.lang == "ar" else DIGITS_EN
                d = it["phone"]
                groups = [d[:2], d[2:5], d[5:]] if b.get("group_pause_ms") else [d]
                parts = [(p["lead"] + " " + " ".join(names[int(x)] for x in groups[0]), 0)]
                parts += [(" ".join(names[int(x)] for x in g), b["group_pause_ms"]) for g in groups[1:]]
                return parts
        if act == "read_back":
            if b.get("change_day_to") and not self.changed:
                self.changed = True  # the caller changes the day at the first read-back
                it["day"] = b["change_day_to"]
                return [(p["fix_day"].format(day=day_word(self.c, it["day"])), 0)]
            for slot in SLOTS:
                if slot in details and str(details[slot]) != str(it[slot]):
                    if slot == "day":
                        return [(p["fix_day"].format(day=day_word(self.c, it["day"])), 0)]
                    if slot == "window":
                        return [(p["fix_window"].format(win=WIN_WORD[self.lang][it["window"]]), 0)]
                    if slot == "service":
                        return [(p["fix_service"].format(svc=SVC_WORD[self.lang][it["service"]]), 0)]
                    return [(p["fix_phone"], 0)]
            missing = [s for s in SLOTS if s not in details]
            if missing:
                return [(p["what"], 0)]
            return [(p["yes"], 0)]
        if act in ("goodbye",):
            return None
        return [(p["what"], 0)] if act == "ask" else None


def load_calls(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def rng_for(call, salt=""):
    return random.Random(f"{call['call']}-{salt}")


def percentile(values, q):
    v = sorted(values)
    if not v:
        return None
    k = max(1, -(-len(v) * q // 100))
    return v[int(k) - 1]
