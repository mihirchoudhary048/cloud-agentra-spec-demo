
# Cloud Agentra — Agent Spec Demo (LangGraph + MiniFlow)

This demo proves **Agent Spec portability** with a Streamlit UI and two runtimes:
- **LangGraph** (graph runtime)
- **MiniFlow** (tiny reference executor; no deps)

## Quickstart (VS Code)
1. **Extract** this folder (or open it in VS Code).
2. **Create venv**
   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate
   ```
3. **Install deps**
   ```bash
   pip install -r requirements.txt
   ```
4. (Optional) **Mock mode** if OCI creds aren’t set:
   ```bash
   # Windows PowerShell:
   setx MOCK true
   # macOS/Linux (current shell):
   export MOCK=true
   ```
5. **Run UI**
   ```bash
   streamlit run app/streamlit_app.py
   ```
   Open the URL shown (usually http://localhost:8501).

## Inputs
- **list_instances_flow** needs: `region`, `compartment_id`
- **list_buckets_flow** needs: `region`, `compartment_id`, `namespace`

## Real OCI mode
- Ensure `~/.oci/config` exists (profile DEFAULT) or run on OCI Compute with Instance Principals.
- Provide valid `region`, `compartment_id`, and `namespace`.
- Unset `MOCK` (or set to false).

## Files
- `agentspec/cloudops_demo.agentspec.json` — portable spec with two flows.
- `runners/run_langgraph_from_spec.py` — executes spec on LangGraph.
- `runners/run_miniflow_from_spec.py` — executes spec on MiniFlow (no deps).
- `tools/oci_tools.py` — read-only tools with mock fallback.
- `app/streamlit_app.py` — Streamlit UI.

## Notes
- This demo restricts to simple **tool_call** nodes to keep the executor tiny.
- You can add WayFlow later by creating `runners/run_wayflow_from_spec.py` and wiring its API.
