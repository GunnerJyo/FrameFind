# Contributing

Use the source setup in README.md with CPython 3.12 and requirements-dev.txt. Keep photo processing offline and original files read-only. Submit small changes with a reproducible test and explain the effect on privacy, accessibility and CPU-only use. Do not attach personal photos, absolute paths or indexes. Use the public-domain fixtures or generated test patterns.

Before submitting, run the following from the repository root with the environment active.

```sh
python scripts/fetch_models.py
python -m ruff check src scripts tests
python -m ruff format --check src scripts tests
python -m pytest -q -rs
```

For UI changes, check keyboard navigation, small windows, light/dark themes and high DPI. Test interrupted scans and failures on the CPU path. For model changes, provide immutable sources, upstream weight licences, hashes, a cache version change and local measurements. New dependencies need documented binary as well as source terms. Contributions are submitted under Apache-2.0.
