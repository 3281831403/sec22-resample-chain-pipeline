"""Run summary.

The summary is the only thing most operators look at, so it stays small and
flat: counters, the busiest audio codecs and the conversion stage total.  It
carries no wall clock reading, so the same run always renders as the same
text and a replayed run can be diffed byte for byte against the original.
"""

from __future__ import annotations

import json

from . import __version__


def build(state):
    """Collect the counters for a run."""
    stats = state["stats"]
    records = state["records"]

    per_kind = {}
    for record in records:
        name = record["codec"]
        per_kind[name] = per_kind.get(name, 0) + 1
    busiest = sorted(per_kind.items(), key=lambda pair: (-pair[1], pair[0]))[:3]

    cache_stats = state["cache"].stats()
    accepted = int(stats.get("accepted", 0))
    rejected = int(stats.get("rejected", 0))
    return {
        "streams": accepted,
        "rejected": rejected,
        "reject_reasons": dict(stats.get("reject_reasons", {})),
        "total": accepted + rejected,
        "indexed": int(state["index"]["indexed"]),
        "plans": int(stats.get("plans", 0)),
        "candidates": int(stats.get("candidates", 0)),
        "cache_hits": int(cache_stats["hits"]),
        "cache_misses": int(cache_stats["misses"]),
        "top_codecs": [[name, count] for name, count in busiest],
        "stages": sum(int(record["stages"]) for record in records),
        "version": __version__,
    }


def render(report):
    """Render a summary as text."""
    return json.dumps(report, indent=1, sort_keys=True)
