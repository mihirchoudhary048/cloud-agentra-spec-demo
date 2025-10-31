# runners/run_wayflow_from_spec.py
"""
WayFlow adapter for the Agent Spec demo.

- Exposes WAYFLOW_AVAILABLE / WAYFLOW_SIMULATED flags so the UI can decide
  whether to show the "WayFlow" option.
- Implements run_flow(spec_path, flow_id, inputs) so it's interchangeable
  with the LangGraph/MiniFlow runners.

Current behavior:
- If wayflowcore imports successfully, we mark WAYFLOW_AVAILABLE=True.
- We then (temporarily) delegate execution to MiniFlow until your WayFlow
  step mapping is ready. This keeps the demo working while showing the
  WayFlow option in the dropdown.

To switch to *native WayFlow execution*:
  - Replace the "TODO: native WayFlow" section with real WayFlow code that:
      1) loads the Agent Spec (pyagentspec)
      2) registers/bridges tools as WayFlow steps (or via MCP)
      3) executes the selected flow and returns rows
"""

from __future__ import annotations
import os
import sys
import json
from typing import Any, Dict, List

WAYFLOW_AVAILABLE = False
WAYFLOW_SIMULATED = False  # we have the real lib, not the env-flag simulation

# Ensure project root is importable so we can reuse tools / miniflow
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# MiniFlow fallback (used until native WayFlow mapping is wired)
from runners.run_miniflow_from_spec import run_flow as _miniflow_run

try:
    # This import must succeed for the UI to show "WayFlow".
    import wayflowcore  # noqa: F401
    WAYFLOW_AVAILABLE = True
except Exception:
    WAYFLOW_AVAILABLE = False

def _load_spec(spec_path: str) -> Dict[str, Any]:
    with open(spec_path, "r", encoding="utf-8") as f:
        return json.load(f)

def run_flow(spec_path: str, flow_id: str, inputs: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Execute a flow defined in an Agent Spec using WayFlow.

    TEMP IMPLEMENTATION:
    - Delegates to MiniFlow so the demo runs end-to-end.
    - Adds a _runtime note so you can prove in the UI that WayFlow adapter was used.

    Replace the TODO block below with *native WayFlow* when ready.
    """
    if not WAYFLOW_AVAILABLE:
        raise RuntimeError("wayflowcore is not installed or failed to import.")

    spec = _load_spec(spec_path)

    # TODO: native WayFlow execution
    # Suggested steps:
    #   1) Use pyagentspec to parse `spec` and extract the selected `flow_id`
    #   2) Bridge your tools (list_instances*, list_buckets*) to WayFlow steps
    #      - either wrap your Python functions as WayFlow Steps
    #      - or expose them via MCP and call from WayFlow
    #   3) Build a WayFlow Flow/Agent, execute, and gather rows
    #
    #   Example skeleton (pseudocode):
    #       from wayflowcore.flow import Flow, Step
    #       wf = Flow([... map spec nodes -> steps ...])
    #       result = wf.run(**inputs)
    #       rows = normalize(result)
    #       return rows

    rows = _miniflow_run(spec_path, flow_id=flow_id, inputs=inputs)
    # Add a small marker column so you can show this came through the WayFlow adapter
    if isinstance(rows, list):
        for r in rows:
            if isinstance(r, dict) and "_runtime" not in r:
                r["_runtime"] = "WayFlow adapter (delegated to MiniFlow)"
    return rows
