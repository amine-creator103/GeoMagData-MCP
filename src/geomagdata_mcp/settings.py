from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    max_samples: int = 10_000
    max_preview: int = 200
    max_bytes: int = 4_194_304
    max_columns: int = 32
    deadline: float = 24.0
    request_spacing: float = 1.0
    connections: int = 2
    attempts: int = 2
    cache_capacity: int = 32
    cache_ttl: float = 900.0

    def __post_init__(self) -> None:
        bounds = (
            ("max_samples", self.max_samples, 1, 10_000),
            ("max_preview", self.max_preview, 0, 200),
            ("max_bytes", self.max_bytes, 1, 4_194_304),
            ("max_columns", self.max_columns, 1, 32),
            ("connections", self.connections, 1, 2),
            ("attempts", self.attempts, 1, 2),
            ("cache_capacity", self.cache_capacity, 1, 32),
        )
        for name, value, low, high in bounds:
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"{name} must be an integer between {low} and {high}.")
        timers = (
            ("deadline", self.deadline, 0.001, 60),
            ("request_spacing", self.request_spacing, 0, 60),
            ("cache_ttl", self.cache_ttl, 0.001, 3600),
        )
        for name, duration, min_seconds, max_seconds in timers:
            if type(duration) not in (int, float) or not min_seconds <= duration <= max_seconds:
                raise ValueError(f"{name} must be between {min_seconds} and {max_seconds} seconds.")


ORIGIN = "https://wdcapi.bgs.ac.uk"
HAPI_VERSION = "3.2"
