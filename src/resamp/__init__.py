"""sample rate conversion chain planner.

Stages talk to each other through plain dicts.  The shapes below are part of the
public contract and must stay stable:

    Record = {"id": int, "stream": str, "codec": str, "rate": int, "bits": int, "ch": int, "stages": int}
    Hit    = {"id": str, "stage": str, "score": int, "bits": int}
    Spec   = {"stage": str, "min_score": int, "limit": int}
    State  = see :mod:`resamp.pipeline`

Target conversion stages are "q48", "q96", "q192", "q384", "q768".  The level table lives in
:mod:`resamp.index`.

Work is accounted in abstract units.  Every stage charges a unit for each item
it touches (a stream line, a filed stream, a posting entry, an emitted hit).
When a caller supplies a meter the stage charges that one, otherwise it charges
a throw-away meter; that keeps the accounting free of module level state and
reproducible from run to run.
"""

__all__ = ["Meter", "__version__"]

__version__ = "1"


class Meter:
    """Accumulates abstract work units."""

    __slots__ = ("ops",)

    def __init__(self):
        self.ops = 0

    def charge(self, units=1):
        units = int(units)
        if units > 0:
            self.ops += units

    def reset(self):
        self.ops = 0

    def __repr__(self):  # pragma: no cover - debugging aid
        return "Meter(ops=%d)" % self.ops
