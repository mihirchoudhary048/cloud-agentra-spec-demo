import json
from typing import Any, Dict, Callable

from tools.oci_tools import (
    list_instances, list_buckets,
    list_instances_all, list_buckets_all
)

TOOL_REGISTRY: Dict[str, Callable[..., Any]] = {
    "list_instances": list_instances,
    "list_buckets": list_buckets,
    "list_instances_all": list_instances_all,
    "list_buckets_all": list_buckets_all,
}

def _execute_tool_call(node: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
    tool_name = node["tool"]
    fn = TOOL_REGISTRY[tool_name]
    args = {k: state[k] for k in node.get("args_from_state", [])}
    if "creds" in state:
        args["creds"] = state["creds"]
    result = fn(**args)
    out = {node["id"]: {"result": result}}
    state.update(out)
    return out

def run_flow(spec_path: str, flow_id: str, inputs: Dict[str, Any]):
    spec = json.load(open(spec_path))
    flows = {f["id"]: f for f in spec["flows"]}
    if flow_id not in flows:
        raise ValueError(f"Flow {flow_id} not found")

    flow = flows[flow_id]
    state = dict(inputs)
    last_id = None

    for node in flow["nodes"]:
        if node["kind"] != "tool_call":
            raise ValueError("MiniFlow demo supports only 'tool_call' nodes")
        _execute_tool_call(node, state)
        last_id = node["id"]

    return state.get(last_id, {}).get("result", [])
