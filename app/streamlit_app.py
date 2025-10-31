# app/streamlit_app.py
import os
import sys
import json
import streamlit as st
import pandas as pd

# ---------- ensure project root is importable ----------
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# ---------- runners & tools ----------
from runners.run_langgraph_from_spec import run_flow as run_langgraph_flow
from runners.run_miniflow_from_spec import run_flow as run_miniflow_flow  # <-- no ".py" here

# ---- WayFlow adapter import (runners/ or project-root fallback) ----
WAYFLOW_AVAILABLE = False
WAYFLOW_SIMULATED = False

def _no_wayflow(*args, **kwargs):
    raise RuntimeError("WayFlow adapter not available.")

try:
    # Preferred: runners/
    from runners.run_wayflow_from_spec import (
        WAYFLOW_AVAILABLE as _WFA,
        WAYFLOW_SIMULATED as _WFS,
        run_flow as run_wayflow_flow,
    )
    WAYFLOW_AVAILABLE, WAYFLOW_SIMULATED = _WFA, _WFS
except Exception:
    # Fallback: project root
    try:
        from run_wayflow_from_spec import (
            WAYFLOW_AVAILABLE as _WFA,
            WAYFLOW_SIMULATED as _WFS,
            run_flow as run_wayflow_flow,
        )
        WAYFLOW_AVAILABLE, WAYFLOW_SIMULATED = _WFA, _WFS
    except Exception:
        # Last resort: allow simulated option via env var even if module not importable
        WAYFLOW_SIMULATED = os.getenv("WAYFLOW_FAKE", "false").lower() in ("1", "true", "yes")
        run_wayflow_flow = _no_wayflow

from tools.oci_tools import to_dataframe, test_api_key

SPEC_PATH = "agentspec/cloudops_demo.agentspec.json"

# ---------- page setup ----------
st.set_page_config(page_title="Cloud Agentra — Agent Spec Demo", layout="wide")
st.title("Cloud Agentra — Agent Spec Demo")
st.caption(
    "Enter OCI API key manually, validate tenancy & namespace, then run flows on "
    "different runtimes (LangGraph / MiniFlow / WayFlow). All operations are READ-ONLY."
)

# ========== SIDEBAR: manual API key ==========
with st.sidebar:
    st.subheader("🔑 Manual OCI API Key (READ-ONLY)")
    user_ocid = st.text_input("User OCID")
    tenancy_ocid = st.text_input("Tenancy OCID")
    fingerprint = st.text_input("Fingerprint")
    region = st.text_input("Region", value="ap-mumbai-1")
    private_key_pem = st.text_area(
        "Private Key PEM (paste full content including BEGIN/END)", height=160
    )

    if "creds" not in st.session_state:
        st.session_state.creds = None
    if "namespace" not in st.session_state:
        st.session_state.namespace = ""
    if "tenancy_name" not in st.session_state:
        st.session_state.tenancy_name = ""

    if st.button("🔍 Test API Key"):
        missing = [k for k, v in {
            "User OCID": user_ocid,
            "Tenancy OCID": tenancy_ocid,
            "Fingerprint": fingerprint,
            "Region": region,
            "Private Key PEM": private_key_pem
        }.items() if not v]
        if missing:
            st.error("Please fill all fields: " + ", ".join(missing))
        else:
            try:
                creds = {
                    "user_ocid": user_ocid.strip(),
                    "tenancy_ocid": tenancy_ocid.strip(),
                    "fingerprint": fingerprint.strip(),
                    "region": region.strip(),
                    "private_key_pem": private_key_pem.strip(),
                }
                info = test_api_key(creds)
                st.session_state.creds = creds
                st.session_state.namespace = info.get("namespace", "")
                st.session_state.tenancy_name = info.get("tenancy_name", "")
                st.success(
                    f"✅ API key verified — Tenancy: {st.session_state.tenancy_name} | "
                    f"Namespace: {st.session_state.namespace} | Region: {info.get('region', region)}"
                )
            except Exception as e:
                st.error(f"❌ API key test failed: {e}")

# ========== load the Agent Spec ==========
try:
    with open(SPEC_PATH, "r", encoding="utf-8") as f:
        spec = json.load(f)
    available_flows = [f["id"] for f in spec.get("flows", [])]
except Exception as e:
    st.error(f"Failed to load Agent Spec at {SPEC_PATH}: {e}")
    st.stop()

# ========== controls ==========
col1, col2 = st.columns(2)
flow_choice = col1.selectbox("Choose a Flow", available_flows, index=0)

runtime_options = ["LangGraph", "MiniFlow"]
if WAYFLOW_AVAILABLE:
    runtime_options.append("WayFlow")
elif WAYFLOW_SIMULATED:
    runtime_options.append("WayFlow (simulated)")
runtime_choice = col2.selectbox("Choose Runtime", runtime_options, index=0)

if runtime_choice == "WayFlow (simulated)":
    st.info(
        "WayFlow is not installed. Running in **simulated** mode via MiniFlow for demo purposes."
    )

st.caption(f"Detected Tenancy: **{st.session_state.tenancy_name or '(not tested yet)'}**")

# ========== runtime dispatch helper ==========
def _run_selected(flow_id: str, inputs: dict):
    if runtime_choice == "LangGraph":
        return run_langgraph_flow(SPEC_PATH, flow_id=flow_id, inputs=inputs)
    elif runtime_choice == "MiniFlow":
        return run_miniflow_flow(SPEC_PATH, flow_id=flow_id, inputs=inputs)
    elif runtime_choice in ("WayFlow", "WayFlow (simulated)"):
        return run_wayflow_flow(SPEC_PATH, flow_id=flow_id, inputs=inputs)
    else:
        raise ValueError("Unknown runtime selected.")

# ========== run button ==========
if st.button("▶️ Run Flow"):
    if not st.session_state.creds:
        st.warning("Please test and save API key first (left sidebar).")
    else:
        with st.spinner(f"Running '{flow_choice}' on {runtime_choice}..."):
            base_inputs = {
                "region": st.session_state.creds["region"],
                "compartment_id": st.session_state.creds["tenancy_ocid"],  # root
                "tenancy_ocid": st.session_state.creds["tenancy_ocid"],    # for *_all flows
                "namespace": st.session_state.namespace or "",
                "creds": st.session_state.creds,
            }
            try:
                rows = _run_selected(flow_choice, base_inputs)
            except Exception as e:
                st.error(f"Flow execution failed: {e}")
                st.stop()

        df = to_dataframe(rows)
        st.success(f"✅ Completed on {runtime_choice}. Rows: {len(df)}")
        st.dataframe(df, use_container_width=True)

        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Download CSV",
            data=csv,
            file_name=f"{flow_choice}-{runtime_choice}.csv",
            mime="text/csv",
        )

# ========== explainer ==========
with st.expander("ℹ️ What’s happening under the hood?"):
    st.markdown("""
- Same **Agent Spec JSON** drives all flows and runtimes.
- **WayFlow** appears when the adapter is importable or when `WAYFLOW_FAKE=true` enables **simulated** mode.
- Tools are **READ-ONLY**; flows list/aggregate only.
""")
