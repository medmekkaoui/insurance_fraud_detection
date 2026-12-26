"""Run a project Python module from a spark-submit launched application."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

if len(sys.argv) < 2:
    raise SystemExit("Usage: run_spark_module.py <module> [arguments ...]")

module = sys.argv[1]
sys.argv = [module, *sys.argv[2:]]
runpy.run_module(module, run_name="__main__")
