import json
from typing import Any, Dict, Callable
from langgraph.graph import StateGraph, END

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

def build_graph_from_spec(spec: Dict[str, Any]):
    g = StateGraph(dict)

    def make_flow(flow_desc: Dict[str, Any]):
        nodes = flow_desc["nodes"]
        for node in nodes:
            if node["kind"] != "tool_call":
                raise ValueError("This demo only handles tool_call nodes")

            tool_name = node["tool"]
            args_from_state = node.get("args_from_state", [])
            tool_fn = TOOL_REGISTRY[tool_name]

            def _node_fn(state, tn=tool_name, afs=args_from_state, fn=tool_fn, nid=node["id"]):
                kwargs = {k: state[k] for k in afs}
                if "creds" in state:
                    kwargs["creds"] = state["creds"]
                result = fn(**kwargs)
                new_state = dict(state)
                new_state[nid] = {"result": result}
                return new_state

            g.add_node(node["id"], _node_fn)

        ids = [n["id"] for n in nodes]
        for a, b in zip(ids, ids[1:]):
            g.add_edge(a, b)
        g.set_entry_point(ids[0])
        g.add_edge(ids[-1], END)
        return g.compile()

    return make_flow

def run_flow(spec_path: str, flow_id: str, inputs: Dict[str, Any]):
    spec = json.load(open(spec_path))
    flows = {f["id"]: f for f in spec["flows"]}
    if flow_id not in flows:
        raise ValueError(f"Flow {flow_id} not found")
    make_flow = build_graph_from_spec(spec)
    app = make_flow(flows[flow_id])
    result_state = app.invoke(inputs)
    last_id = flows[flow_id]["nodes"][-1]["id"]
    return result_state.get(last_id, {}).get("result", [])
