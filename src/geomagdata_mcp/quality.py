from itertools import pairwise

from geomagdata_mcp.models import ObservationRow, ParameterMetadata, QualitySummary
from geomagdata_mcp.timeaxis import Instant, fixed_ns


def summarize(
    times: list[Instant],
    rows: list[ObservationRow],
    parameters: list[ParameterMetadata],
    counts: dict[str, int],
    cadence: str | None,
) -> QualitySummary:
    instants = [stamp.ns for stamp in times]
    duplicate = len(instants) - len(set(instants))
    steps = [b - a for a, b in pairwise(instants)]
    backward = sum(delta < 0 for delta in steps)
    period = fixed_ns(cadence)
    gaps = absent = None
    flags = []
    if duplicate:
        flags.append("duplicate_timestamps")
    if backward:
        flags.append("nonmonotonic_timestamps")
    if period is not None and steps:
        if duplicate == backward == 0 and all(delta % period == 0 for delta in steps):
            gaps = sum(delta > period for delta in steps)
            absent = sum(delta // period - 1 for delta in steps)
            if gaps:
                flags.append("interior_cadence_gaps")
        else:
            flags.append("unverified_regular_grid")
    else:
        flags.append("cadence_gaps_unavailable")
    missing = sum(counts.values())
    if missing:
        flags.append("missing_values")
    if counts["invalid"]:
        flags.append("invalid_values")
    total = len(rows) * sum(p.shape[0] if p.shape else 1 for p in parameters)
    usable = sum(
        all(
            all(x is not None for x in (cell if isinstance(cell, list) else [cell]))
            for cell in row.values
        )
        for row in rows
    )
    return QualitySummary(
        samples=len(rows),
        usable_rows=usable,
        duplicate_timestamps=duplicate,
        backward_steps=backward,
        missing_values=missing,
        explicit_null_values=counts["null"],
        fill_values=counts["fill"],
        invalid_values=counts["invalid"],
        total_values=total,
        missing_fraction=missing / total if total else None,
        cadence_gaps=gaps,
        expected_missing_timestamps=absent,
        flags=flags,
    )
