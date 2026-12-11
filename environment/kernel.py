"""Choose the Soar kernel the harness talks to: Soar 9.6.6 (C++) or Soar-Lite-Rust.

pysoarlib imports `Python_sml_ClientInterface`. Soar-Lite-Rust's `soarlite.sml` keeps that
module's names, so selecting Soar-Lite means binding that import name to `soarlite.sml`
before pysoarlib is first imported. Everything above it (pysoarlib, the factory connector,
`BabaConnector`, the adapter and the engine) is unchanged.

    BABA_KERNEL=soar   (default) Soar 9.6.6 from SOAR_HOME
    BABA_KERNEL=lite   Soar-Lite-Rust; its Python package is found at SOARLITE_PYTHON,
                       default ../Soar-Lite-Rust/python beside this repository

This is an explicit selection of one kernel, not a second route to the same one, so it does
not reintroduce the two-bindings ambiguity soar-env-factory's O-01 warns about.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOARLITE = ROOT.parent / "Soar-Lite-Rust" / "python"

_selected: str | None = None


def select(kind: str | None = None) -> str:
    """Bind the SML module name to the chosen kernel. Call before importing pysoarlib."""
    global _selected
    kind = (kind or os.environ.get("BABA_KERNEL") or "soar").lower()
    if _selected is not None:
        if kind != _selected:
            raise RuntimeError(f"kernel already selected as {_selected!r}; cannot switch to {kind!r}")
        return _selected
    if kind == "lite":
        if "pysoarlib.SoarClient" in sys.modules:
            raise RuntimeError("select('lite') must run before pysoarlib is imported")
        path = Path(os.environ.get("SOARLITE_PYTHON", DEFAULT_SOARLITE))
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
        import soarlite.sml as sml  # noqa: E402

        sys.modules["Python_sml_ClientInterface"] = sml
    elif kind != "soar":
        raise ValueError(f"unknown kernel {kind!r}; use 'soar' or 'lite'")
    _selected = kind
    return kind


def selected() -> str:
    return _selected or "soar"
