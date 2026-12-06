import re
from dataclasses import dataclass
from datetime import UTC, datetime

from geomagdata_mcp.errors import GeoError

NANO = 1_000_000_000
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
STAMP = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})"
    r"(?:\.([0-9]{1,9}))?(Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)
FIXED = re.compile(
    r"(?:P([0-9]{1,6})D|PT(?=\d)(?:([0-9]{1,6})H)?"
    r"(?:([0-9]{1,6})M)?(?:([0-9]{1,6})(?:\.([0-9]{1,9}))?S)?)"
)


@dataclass(frozen=True, slots=True)
class Instant:
    text: str
    ns: int


def instant(value: str) -> Instant:
    match = STAMP.fullmatch(value)
    if match is None:
        raise GeoError("invalid_query", "Use ISO calendar datetime with seconds and a UTC offset.")
    main, fraction, offset = match.groups()
    if offset == "-00:00":
        raise GeoError("invalid_query", "An unknown UTC offset is unsupported.")
    try:
        utc = datetime.fromisoformat(main + offset).astimezone(UTC)
    except (ValueError, OverflowError) as exc:
        raise GeoError("invalid_query", "Invalid datetime or unsupported leap second.") from exc
    delta = utc - EPOCH
    whole = delta.days * 86400 + delta.seconds
    suffix = "." + fraction if fraction else ""
    return Instant(
        utc.isoformat(timespec="seconds")[:-6] + suffix + "Z",
        whole * NANO + int((fraction or "").ljust(9, "0")),
    )


def fixed_ns(cadence: str | None) -> int | None:
    match = FIXED.fullmatch(cadence or "")
    if not match:
        return None
    days, hours, minutes, seconds, fraction = match.groups()
    result = (
        int(days or 0) * 86400 + int(hours or 0) * 3600 + int(minutes or 0) * 60 + int(seconds or 0)
    ) * NANO
    return (result + int((fraction or "").ljust(9, "0"))) or None
