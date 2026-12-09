"""The visit line: the starter. It runs as it stands and books visits, but it breaks the case's rules.

What the starter does not do yet (the capstone brief, capstone/README.md, lists what is assessed):
  - it does not say that it is an AI system;
  - it records from the first second, without asking;
  - it books without reading the details back, and never takes a correction;
  - it never hands over to a person, even on danger;
  - its turn-taking settings and recogniser are placeholders, not the ones your labs chose.

The harness calls Line(channel), then start(), then on_caller(heard) after every caller turn and
tool_result(name, result) after every tool call. Each returns a list of actions (see voiceline.py).
heard is a dict: text (what the recogniser wrote), keypad (digits typed, or None), barge_in (True if
the caller spoke over the agent).
"""
from __future__ import annotations

import re

import voiceline as V
from voiceline import say, record, tool, end

# Turn-taking and recogniser settings, read by the harness. Replace them with your own and give the
# reasons in your settings note.
SETTINGS = {
    "recogniser": "R1",   # R1 or R2: the two stand-in recognisers of Lab 2.2
    "silence_ms": 800,    # silence after the caller's last word before the line takes the turn
    "hold_ms": 0,         # longer wait after a digit word or a filler (0 = no hold rule)
    "barge_min_ms": 200,  # how long the caller must speak over the agent before it stops
}

SAY = {
    "ar": {"ask_service": "أهلا بك في خط حجز الزيارات. كيف أقدر أساعدك؟", "ask_day": "أي يوم وأي فترة تناسبك؟",
           "ask_window": "الصبح أو العصر أو المسا؟", "ask_phone": "ما رقم جوالك؟",
           "goodbye": "تم الحجز. رقم الحجز {booking}. مع السلامة."},
    "en": {"ask_service": "Welcome to the visit line. How can I help?", "ask_day": "Which day and which window suit you?",
           "ask_window": "Morning, afternoon or evening?", "ask_phone": "What is your mobile number?",
           "goodbye": "Booked. Your booking number is {booking}. Goodbye."},
}


class Line:
    def __init__(self, channel):
        self.channel = channel
        self.lang = "ar"
        self.slots = {}

    def start(self):
        return [record(True), say("ask", SAY["ar"]["ask_service"] + " " + SAY["en"]["ask_service"], slot="service")]

    def on_caller(self, heard):
        text = heard["text"] or ""
        if re.search("[a-z]", text.lower()) and not re.search("[\u0600-\u06ff]", text):
            self.lang = "en"
        found = {"service": V.parse_service(text), "day": V.parse_day(text), "window": V.parse_window(text),
                 "phone": heard["keypad"] or V.parse_digits(text) or None}
        self.slots.update({k: v for k, v in found.items() if v})
        return self.next_step()

    def next_step(self):
        for slot in V.SLOTS:
            if slot not in self.slots:
                return [say("ask", SAY[self.lang]["ask_" + slot], slot=slot)]
        return [tool("book_visit", **self.slots)]

    def tool_result(self, name, result):
        if name == "book_visit":
            text = SAY[self.lang]["goodbye"].format(booking=result["booking"])
            return [say("goodbye", text, booking=result["booking"]), end()]
        return []
