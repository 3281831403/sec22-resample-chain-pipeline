"""Request validation and result assembly.

A request is checked end to end before any work happens: exactly the three
documented keys, a known conversion stage, an integer score floor inside the
score range and an integer limit inside the supported window.  Anything else
is turned away without touching the meter, the store or the run statistics.

Assembly walks the stream table once, keeps only streams that clear the
level's rate and bit depth and the caller's score floor, orders them best
first (ties broken by stream key so the order is total and reproducible) and
then trims to the limit, so a floor never has to look at more entries than
the caller asked for.

One unit is charged per assembled request; a request answered from the store
is free.
"""

from __future__ import annotations

from . import Meter
from . import index as index_mod

SCORE_MAX = 1000
LIMIT_MAX = 50

_FIELDS = ("stage", "min_score", "limit")


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def validate(spec):
    """Return ``(ok, reason)`` for a request."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    # Set comparison (unlike sorting the keys) never raises when a caller
    # sneaks in non-string keys such as integers or tuples.
    if set(spec.keys()) != set(_FIELDS):
        return False, "bad_keys"
    level = spec["stage"]
    if not isinstance(level, str) or level not in index_mod.LEVEL_BY_NAME:
        return False, "bad_level"
    floor = spec["min_score"]
    if not _is_int(floor) or not (0 <= floor <= SCORE_MAX):
        return False, "bad_floor"
    limit = spec["limit"]
    if not _is_int(limit) or not (1 <= limit <= LIMIT_MAX):
        return False, "bad_limit"
    return True, ""


def _hit(record, name, score):
    return {
        "id": record["stream"],
        "stage": name,
        "score": score,
        "bits": record["bits"],
    }


def _assemble(index, spec):
    name = spec["stage"]
    limit = spec["limit"]
    floor = spec["min_score"]
    level = index_mod.LEVEL_BY_NAME[name]
    picked = []
    for record in index["records"]:
        if record["rate"] < level["rate"] or record["bits"] < level["bits"]:
            continue
        score = index_mod.score_of(record, level)
        if score < floor:
            continue
        picked.append((-score, record["stream"], record))
    picked.sort(key=lambda pair: (pair[0], pair[1]))
    return [_hit(record, name, -neg) for neg, _key, record in picked[:limit]]


def run(index, cache, spec, meter=None):
    """Assemble the hits for a request."""
    meter = meter if meter is not None else Meter()
    hits = cache.get(spec)
    if hits is not None:
        return [dict(hit) for hit in hits]
    meter.charge(1)
    hits = _assemble(index, spec)
    cache.put(spec, [dict(hit) for hit in hits])
    return hits
