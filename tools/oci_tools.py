"""
READ-ONLY tools with manual API key auth support + MOCK fallback.
Now supports scanning ALL subcompartments (root -> children).

`creds` dict:
{
  "user_ocid": "...",
  "tenancy_ocid": "...",
  "fingerprint": "...",
  "region": "ap-mumbai-1",
  "private_key_pem": "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----"
}
"""

from typing import List, Dict, Optional
import os
import pandas as pd

USE_MOCK = os.getenv("MOCK", "false").lower() in ("1", "true", "yes")

# ---------- Auth helpers ----------
def _config_from_creds(creds: dict) -> dict:
    return {
        "user": creds["user_ocid"],
        "fingerprint": creds["fingerprint"],
        "tenancy": creds["tenancy_ocid"],
        "region": creds["region"],
        "key_content": creds["private_key_pem"],
    }

def _clients_from(creds: Optional[dict]):
    import oci
    if creds:
        cfg = _config_from_creds(creds)
        ic = oci.identity.IdentityClient(cfg)
        cc = oci.core.ComputeClient(cfg)
        oc = oci.object_storage.ObjectStorageClient(cfg)
        oc.base_client.set_region(cfg["region"])
        return ic, cc, oc

    try:
        signer = oci.auth.signers.InstancePrincipalsSecurityTokenSigner()
        ic = oci.identity.IdentityClient(config={}, signer=signer)
        cc = oci.core.ComputeClient(config={}, signer=signer)
        oc = oci.object_storage.ObjectStorageClient(config={}, signer=signer)
        return ic, cc, oc
    except Exception:
        cfg = oci.config.from_file()
        ic = oci.identity.IdentityClient(cfg)
        cc = oci.core.ComputeClient(cfg)
        oc = oci.object_storage.ObjectStorageClient(cfg)
        oc.base_client.set_region(cfg["region"])
        return ic, cc, oc

# ---------- Public helpers for UI ----------
def test_api_key(creds: dict) -> dict:
    """Validate API key and return tenancy name, namespace, region."""
    import oci
    ic, _cc, oc = _clients_from(creds)
    ten = ic.get_tenancy(creds["tenancy_ocid"]).data
    namespace = oc.get_namespace().data
    return {"tenancy_name": ten.name, "namespace": namespace, "region": creds["region"]}

# ---------- Mock data ----------
def _mock_instances(compartment_id: str, region: str) -> List[Dict]:
    return [
        {"id": "ocid1.instance.oc1..a1", "display_name": "demo-web-1",
         "lifecycle_state": "RUNNING", "shape": "VM.Standard.E4.Flex",
         "region": region, "compartment_id": compartment_id},
        {"id": "ocid1.instance.oc1..a2", "display_name": "demo-batch-1",
         "lifecycle_state": "STOPPED", "shape": "VM.Standard.A1.Flex",
         "region": region, "compartment_id": compartment_id}
    ]

def _mock_buckets(namespace: str, compartment_id: str, region: str) -> List[Dict]:
    return [
        {"name": "ca-logs", "namespace": namespace, "region": region,
         "compartment_id": compartment_id, "storage_tier": "Standard"},
        {"name": "ca-reports", "namespace": namespace, "region": region,
         "compartment_id": compartment_id, "storage_tier": "Standard"}
    ]

# ---------- Core list functions (single compartment) ----------
def list_instances(compartment_id: str, region: str, creds: Optional[dict] = None) -> List[Dict]:
    if USE_MOCK and not creds:
        return _mock_instances(compartment_id, region)

    import oci
    _ic, cc, _oc = _clients_from(creds)
    composite = oci.pagination.list_call_get_all_results
    resp = composite(cc.list_instances, compartment_id=compartment_id)
    out = []
    for i in resp.data:
        out.append({
            "id": i.id,
            "display_name": getattr(i, "display_name", ""),
            "lifecycle_state": getattr(i, "lifecycle_state", ""),
            "shape": getattr(i, "shape", ""),
            "region": region,
            "compartment_id": compartment_id
        })
    return out

def list_buckets(namespace: str, compartment_id: str, region: str, creds: Optional[dict] = None) -> List[Dict]:
    if USE_MOCK and not creds:
        return _mock_buckets(namespace, compartment_id, region)

    import oci
    _ic, _cc, oc = _clients_from(creds)
    oc.base_client.set_region(region)
    composite = oci.pagination.list_call_get_all_results
    resp = composite(oc.list_buckets, namespace_name=namespace, compartment_id=compartment_id)
    out = []
    for b in resp.data:
        out.append({
            "name": getattr(b, "name", ""),
            "namespace": namespace,
            "region": region,
            "compartment_id": compartment_id,
            "storage_tier": getattr(b, "storage_tier", "Standard")
        })
    return out

# ---------- NEW: recursive helpers ----------
def _all_compartments(tenancy_ocid: str, creds: Optional[dict]):
    """Return [ root + all ACTIVE child compartments ]"""
    import oci
    ic, _cc, _oc = _clients_from(creds)
    composite = oci.pagination.list_call_get_all_results
    # OCI supports subtree listing when compartment_id_in_subtree=True
    resp = composite(
        ic.list_compartments,
        compartment_id=tenancy_ocid,
        compartment_id_in_subtree=True,
        access_level="ANY"  # include accessible child comps
    )
    # include root tenancy explicitly
    comps = [{"id": tenancy_ocid, "name": "tenancy-root", "lifecycle_state": "ACTIVE"}]
    for c in resp.data:
        if getattr(c, "lifecycle_state", "") == "ACTIVE":
            comps.append({"id": c.id, "name": getattr(c, "name", ""), "lifecycle_state": "ACTIVE"})
    return comps

def list_instances_all(tenancy_ocid: str, region: str, creds: Optional[dict] = None) -> List[Dict]:
    """Aggregate instances across ROOT + all ACTIVE subcompartments."""
    rows = []
    for comp in _all_compartments(tenancy_ocid, creds):
        try:
            part = list_instances(compartment_id=comp["id"], region=region, creds=creds)
            # tag with compartment name for readability
            for r in part:
                r["compartment_name"] = comp["name"]
            rows.extend(part)
        except Exception as e:
            rows.append({"id": None, "display_name": None, "lifecycle_state": None,
                         "shape": None, "region": region, "compartment_id": comp["id"],
                         "compartment_name": comp["name"], "_warning": f"list_instances failed: {e}"})
    return rows

def list_buckets_all(namespace: str, tenancy_ocid: str, region: str, creds: Optional[dict] = None) -> List[Dict]:
    """Aggregate buckets across ROOT + all ACTIVE subcompartments."""
    rows = []
    for comp in _all_compartments(tenancy_ocid, creds):
        try:
            part = list_buckets(namespace=namespace, compartment_id=comp["id"], region=region, creds=creds)
            for r in part:
                r["compartment_name"] = comp["name"]
            rows.extend(part)
        except Exception as e:
            rows.append({"name": None, "namespace": namespace, "region": region,
                         "compartment_id": comp["id"], "compartment_name": comp["name"],
                         "storage_tier": None, "_warning": f"list_buckets failed: {e}"})
    return rows

def to_dataframe(rows):
    return pd.DataFrame(rows)
