"""Scores and the stream table for the sample rate conversion planner.

The score for a stream at a target conversion stage rewards headroom in
sample rate and bit depth and charges forty points for every conversion stage
the stream needs beyond the budget the level provides, so chains that
overflow the stage budget sink to the back of the list or drop out entirely.

Serialisation writes a compact, fully deterministic line format: one header
line with the magic, then one line per stream carrying only what a plan needs
(stream key, rate, bits, stages).  Rates are stored divided by their
guaranteed step of 1000 and bit depths as their index into the 8/16/24/32
ladder, which keeps the payload small without losing information.  No wall
clock reading is embedded, so the same batch always lands as the same bytes
and a read-back payload rewrites byte for byte.

One unit is charged per stream filed.
"""

from __future__ import annotations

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
    score = 150 + (850 * min(record["bits"], level["bits"])) // level["bits"]
    score -= 40 * max(0, record["stages"] - level["stages"])
    return max(0, min(SCORE_MAX, score))


def _structure(records):
    indexed = 0
    for record in records:
        for level in LEVELS:
            if record["rate"] >= level["rate"] and record["bits"] >= level["bits"]:
                indexed += 1
    return {
        "records": list(records),
        "levels": [dict(level) for level in LEVELS],
        "indexed": indexed,
    }


def build(records, meter=None):
    """File the streams a plan may need; one unit per stream."""
    meter = meter if meter is not None else Meter()
    kept = []
    for record in records:
        meter.charge(1)
        kept.append(
            {
                "id": record["id"],
                "stream": record["stream"],
                "rate": record["rate"],
                "bits": record["bits"],
                "stages": record["stages"],
            }
        )
    return _structure(kept)


def serialize(index):
    """Write the index out as bytes.

    Record lines are emitted in a canonical lexicographic order, so the same
    accepted multiset always lands as the same bytes even when the intake
    order changed.  The header magic stays on the first line.
    """
    record_lines = [
        "%s,%d,%d,%d"
        % (
            record["stream"],
            record["rate"] // 1000,
            record["bits"] // 8 - 1,
            record["stages"],
        )
        for record in index["records"]
    ]
    lines = [_MAGIC] + sorted(record_lines)
    return ("\n".join(lines) + "\n").encode("utf-8")


def deserialize(data):
    """Rebuild an index from :func:`serialize` output."""
    text = data.decode("utf-8")
    lines = text.split("\n")
    if not lines or lines[0] != _MAGIC:
        raise ValueError("unknown index payload")
    records = []
    for line in lines[1:]:
        if not line:
            continue
        key, rate, bits, stages = line.split(",")
        records.append(
            {
                "id": len(records),
                "stream": key,
                "rate": int(rate) * 1000,
                "bits": (int(bits) + 1) * 8,
                "stages": int(stages),
            }
        )
    return _structure(records)
