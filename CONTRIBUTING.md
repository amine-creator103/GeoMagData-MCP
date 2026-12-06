# Contributing

Keep scientific changes small and cite the provider contract or independent
reference. Use synthetic fixtures unless you can document the permission to
redistribute source data. Include data coverage, exact query interval,
parameter, component, units, and expected versus observed output for a
scientific defect.

```sh
uv sync --locked --all-extras
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest --cov --cov-report=term-missing
uv run mkdocs build --strict
uv build
uv run twine check --strict dist/*
```

Use `uv run pytest -o addopts= -m live -s` only for an explicit, bounded WDC
check. Review the coverages and GitHub Actions results before proposing a
release. The maintainer account is `amine-creator103`.
