# Performance and limits

Measured on Linux x86_64, Python 3.12.3, SDK 1.30.0, NumPy 2.5.5, Pydantic
2.14.4, HTTPX 0.28.1 and SciPy 1.18.1 on 2026-12-06. Synthetic normal
observations use NumPy seed 4269. Each operation uses a warm-up followed by
15 measurements. Values are median (interquartile range) in milliseconds.

| Rows | JSON decode | Row validation | Quality | Statistics | Modified z-score | Parse peak traced bytes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 0.175 (0.009) | 0.936 (0.037) | 0.131 (0.005) | 0.264 (0.012) | 0.130 (0.008) | 83,689 |
| 1,000 | 1.714 (0.132) | 11.481 (0.989) | 1.414 (0.069) | 0.533 (0.030) | 0.165 (0.020) | 943,717 |
| 10,000 | 21.283 (0.346) | 318.102 (71.064) | 32.267 (1.593) | 6.322 (0.298) | 0.582 (0.120) | 8,954,698 |

A metadata cache hit took 0.00138 ms median (0.00006 ms IQR) over 1,000
calls. An offline in-memory MCP capabilities request took 28.54 ms median
(14.04 ms IQR) over 25 calls. The latter includes SDK result handling and
validation. Both were measured under ordinary workstation load. No upstream
requests were used in the benchmark.

Memory uses Python `tracemalloc` for the combined JSON decode and row
validation. It excludes process baseline and native allocations outside its
tracing hooks. The synthetic benchmark has one numeric component and gives
a measured example, while the production bounds are 4 MiB of fetched
bytes, 10,000 rows, 32 selected components and four active MCP calls.
Transport tests used a deterministic HTTPX fake to verify timeout,
interrupts, response caps, retry and concurrent request limits.

```sh
uv sync --locked --all-extras
uv run --no-sync python -m scripts.benchmark
```

## Audit rerun

The same seeded benchmark ran after the audit changes on the same Linux and
Python 3.12.3 environment. Values are median (IQR) in milliseconds.

| Rows | JSON decode | Row validation | Quality | Statistics | Modified z-score | Parse peak traced bytes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 0.179 (0.011) | 0.942 (0.095) | 0.130 (0.003) | 0.334 (0.013) | 0.172 (0.015) | 83,089 |
| 1,000 | 1.740 (0.223) | 10.417 (0.468) | 1.249 (0.129) | 0.588 (0.008) | 0.218 (0.023) | 939,771 |
| 10,000 | 19.568 (0.485) | 142.600 (41.955) | 13.020 (0.674) | 2.867 (0.294) | 0.637 (0.012) | 8,955,352 |

Cache hits were 0.00124 ms median (0.00005 ms IQR). Offline in-memory MCP
capabilities calls were 15.673 ms median (0.619 ms IQR). These are local
observations with ordinary system load. They describe the benchmark fixture
and are not general service latency claims.
