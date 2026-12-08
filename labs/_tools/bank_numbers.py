# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["jiwer>=3.1"]
# ///
"""Every number in the practice questions (assessments/bank.json), computed.

    uv run python _tools/bank_numbers.py        (from labs/)
"""
from __future__ import annotations

import math

import jiwer


def nearest_rank(values, q):
    v = sorted(values)
    return v[math.ceil(len(v) * q / 100) - 1]


# q-lo2-p90: ten turns of the car service line, ms to first audio
turns = [900, 950, 1000, 1000, 1050, 1100, 1150, 1200, 2600, 3100]
print("q-lo2-p90")
print("  90th percentile (nearest rank):", nearest_rank(turns, 90), "ms")
print("  median (nearest rank, 5th of 10):", nearest_rank(turns, 50), "ms")
print("  mean:", round(sum(turns) / len(turns)), "ms")
print("  largest:", max(turns), "ms")

# q-lo1-fair-compare: the silence waits of the two set-ups
print("q-lo1-fair-compare")
print("  difference in silence wait:", 900 - 500, "ms, against a reported gap of 450 ms")

# q-lo2-useful-audio: a 1,200 ms lookup covered by a filler
print("q-lo2-useful-audio")
print("  first audio 900 ms; first useful audio", 900 + 1200, "ms (the old median was 2,100 ms)")

# q-lo4-wer: one deletion and one substitution over six reference words
ref = "book a visit on sunday morning"
hyp = "book visit on sunday mornings"
out = jiwer.process_words(ref, hyp)
n_ref, n_hyp = len(ref.split()), len(hyp.split())
print("q-lo4-wer")
print(f"  substitutions {out.substitutions}, deletions {out.deletions}, insertions {out.insertions}")
print(f"  WER {out.wer:.0%} (key); distractors: one error of six {1 / n_ref:.0%}, two of the five written {2 / n_hyp:.0%}, "
      f"the substitution counted twice {3 / n_ref:.0%}")
