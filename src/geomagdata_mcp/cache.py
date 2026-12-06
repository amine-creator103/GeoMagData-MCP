import asyncio
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Mapping
from time import monotonic


def cache_key(
    provider: str, version: str, endpoint: str, params: Mapping[str, str]
) -> tuple[str, str, str, tuple[tuple[str, str], ...]]:
    return provider, version, endpoint, tuple(sorted(params.items()))


class MetadataCache[K, V]:
    def __init__(self, capacity: int, ttl: float, clock: Callable[[], float] = monotonic):
        self.capacity = capacity
        self.ttl = ttl
        self.clock = clock
        self.entries: OrderedDict[K, tuple[float, V]] = OrderedDict()
        self.locks = [asyncio.Lock() for _ in range(16)]

    async def get(self, key: K, load: Callable[[], Awaitable[V]]) -> V:
        # Fixed lock stripes avoid unbounded bookkeeping for unknown keys.
        async with self.locks[hash(key) % len(self.locks)]:
            entry = self.entries.get(key)
            if entry and entry[0] > self.clock():
                self.entries.move_to_end(key)
                return entry[1]
            self.entries.pop(key, None)
            value = await load()
            self.entries[key] = self.clock() + self.ttl, value
            while len(self.entries) > self.capacity:
                self.entries.popitem(last=False)
            return value
