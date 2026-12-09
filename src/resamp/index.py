"""Scores and per level postings for the sample rate conversion planner.

Every accepted stream is filed under each target conversion stage, so a plan can
walk the short list for its level instead of the whole library.  The score is
worked out from the budget the level receives.

Serialisation writes the whole structure out as JSON with one space of
indentation: easy to inspect by hand, which matters while the level table is
still moving.

One unit is charged per stream and conversion stage placement.
"""

from __future__ import annotations

import json
import time

from . import Meter

LEVELS = (
    {"name": "q48", "rate": 48000, "bits": 16, "stages": 2},
    {"name": "q96", "rate": 96000, "bits": 16, "stages": 3},
    {"name": "q192", "rate": 192000, "bits": 24, "stages": 4},
    {"name": "q384", "rate": 384000, "bits": 24, "stages": 5},
    {"name": "q768", "rate": 768000, "bits": 32, "stages": 6},
)

LEVEL_BY_NAME = {level["name"]: level for level in LEVELS}

SCORE_MAX = 1000

_MAGIC = "RSM1"


def score_of(record, level):
    """Predicted score for one stream at one conversion stage."""
    return round(150 + 850 * record["bits"] / level["bits"], 3)


def _structure(records, postings):
    return {
        "records": list(records),
        "levels": [dict(level) for level in LEVELS],
        "postings": postings,
        "indexed": sum(len(ids) for ids in postings.values()),
    }


def build(records, meter=None):
    """File every stream under every conversion stage; one unit per placement."""
    meter = meter if meter is not None else Meter()
    postings = {level["name"]: [] for level in LEVELS}
    for record in records:
        for level in LEVELS:
            meter.charge(1)
            postings[level["name"]].append(record["id"])
    return _structure(records, postings)


def serialize(index):
    """Write the index out as bytes."""
    payload = {
        "magic": _MAGIC,
        "written_at": round(time.time(), 6),
        "records": index["records"],
        "postings": index["postings"],
    }
    return json.dumps(payload, indent=1).encode("utf-8")


def deserialize(data):
    """Rebuild an index from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("magic") != _MAGIC:
        raise ValueError("unknown index payload")
    postings = {name: list(ids) for name, ids in payload["postings"].items()}
    return _structure(payload["records"], postings)
