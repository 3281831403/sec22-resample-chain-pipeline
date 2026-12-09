"""Intake for raw stream lines.

Every line is checked against the stream contract before it is kept: exactly
six pipe separated segments, a well formed stream key, a known audio codec
(case insensitive, stored lower case), and four integer fields that each sit
inside their documented range and step.  A line that fails any check is
dropped with a short reason code and never reaches the downstream stages.

One unit is charged per line examined.
"""

from __future__ import annotations

import re

from . import Meter

KINDS = ("pcm", "opus", "flac", "aac")

INT_FIELDS = ("rate", "bits", "ch", "stages")
RULES = {"rate": (8000, 768000, 1000), "bits": (8, 32, 8), "ch": (1, 64, 1), "stages": (1, 12, 1)}
NFIELDS = 6

_KEY_RE = re.compile(r"[a-z][a-z0-9_-]{1,15}\Z")
_DIGITS = re.compile(r"[0-9]{1,7}\Z")


def clean_kind(kind):
    """Normalise an audio codec spelling for storage."""
    return kind.lower()


def _bump(reasons, code):
    reasons[code] = reasons.get(code, 0) + 1


def parse_lines(lines, meter=None):
    """Split raw lines into records.

    Returns ``(records, reasons)``.  ``reasons`` maps a short code to the number
    of lines dropped for it; ids are assigned in acceptance order starting at 0.
    """
    meter = meter if meter is not None else Meter()
    records = []
    reasons = {}
    for line in lines:
        meter.charge(1)
        parts = line.strip().split("|")
        if len(parts) != NFIELDS:
            _bump(reasons, "bad_fields")
            continue
        key = parts[0]
        if not _KEY_RE.match(key):
            _bump(reasons, "bad_key")
            continue
        kind = clean_kind(parts[1])
        if kind not in KINDS:
            _bump(reasons, "bad_kind")
            continue
        values = {}
        problem = None
        for name, text in zip(INT_FIELDS, parts[2:]):
            if not _DIGITS.match(text):
                problem = name
                break
            value = int(text)
            low, high, step = RULES[name]
            if step > 1 and value % step:
                problem = name
                break
            if not (low <= value <= high):
                problem = name
                break
            values[name] = value
        if problem is not None:
            _bump(reasons, "bad_" + problem)
            continue
        record = {"id": len(records), "stream": key, "codec": kind}
        record.update(values)
        records.append(record)
    return records, reasons
