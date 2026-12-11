"""The wheel version and the version the CLI prints must be the same string.

They are two separate declarations (pyproject.toml and avs.__version__), and
1.3.0 shipped a wheel labelled 1.3.0 whose `avs --version` still said 1.2.0.
"""
from __future__ import annotations

import re
from pathlib import Path

import avs

PYPROJECT = Path(__file__).resolve().parent.parent / "pyproject.toml"


def test_package_version_matches_pyproject():
    text = PYPROJECT.read_text(encoding="utf-8")
    m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    assert m, "pyproject.toml has no version line"
    assert m.group(1) == avs.__version__, (
        f"pyproject says {m.group(1)}, avs.__version__ says {avs.__version__}"
    )


def test_console_script_is_declared():
    text = PYPROJECT.read_text(encoding="utf-8")
    assert 'avs = "avs.cli:main"' in text
