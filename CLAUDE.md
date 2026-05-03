# WebP Converter

## Overview
Interactive CLI to convert images to WebP format using cwebp.

## Development

### Setup
```sh
pip install -e ".[dev]"
```

### Test
```sh
pytest -v
```

### Build for PyPI
```sh
pip install build twine
python -m build
twine upload dist/*
```

## Code Style
- Python 3.8+ compatible — use `from __future__ import annotations` in every module.
- Use `.format()` for strings instead of f-strings for consistency.
- No runtime type annotation subscripts (use `from __future__ import annotations`).
