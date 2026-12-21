"""Build web/data.json from docs/demo-evidence.json."""
import json
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ev = json.load(open(os.path.join(ROOT, "docs", "demo-evidence.json")))

status_map = {"RELEASED": "passed", "ACTIVE": "current",
              "SUBMITTED": "current", "REVISION": "current",
              "LOCKED": "locked", "FAILED": "failed",
              "REFUNDED": "refunded"}

grants = []
for gid, g in ev["grants"].items():
    grants.append({
        "grant_id": gid,
        "status": g["status"],
        "funder": g["funder"],
        "grantee": g["grantee"],
        "current_tranche": g["current_tranche"],
        "released_wei": str(g["released"]),
        "refunded_wei": str(g["refunded"]),
        "held_wei": str(g["held"]),
        "total_wei": str(g["locked_wei"]),
        "tranches": [{
            "amount_wei": str(t["amount_wei"]),
            "milestone": t["milestone"],
            "criteria": [t["criteria"]],
            "status": status_map.get(t["status"], "locked"),
            "attempts": t["attempts"],
        } for t in g["tranches"]],
    })

verdicts = []
for key, v in ev["verdicts"].items():
    verdicts.append({
        "grant_id": v["grant_id"],
        "tranche_index": v["tranche_index"],
        "attempt": v["attempt"],
        "verdict": v["outcome"],
        "criteria_met": v["criteria_met"],
        "released_wei": str(v["released_wei"]),
        "quote": v["quote_evidence"],
        "quote_sealed": v["quote_sealed"],
        "reason": v["reason"],
    })

negatives = [{"title": t["label"], "detail": "Rejected on-chain; "
              "state and balances unchanged.", "tx": t["tx"]}
             for t in ev["txs"] if t["kind"] == "negative"]
txs = [{"label": t["label"], "hash": t["tx"]} for t in ev["txs"]]
stats = ev["stats"]

data = {
    "contract": ev["contract"],
    "stats": {
        "grants": stats["grants_created"],
        "passed": stats["tranches_released"],
        "released_wei": str(stats["total_released_wei"]),
        "refunded_wei": str(stats["total_refunded_wei"]),
        "held_wei": str(stats["total_held_wei"]),
        "locked_wei": str(stats["total_locked_wei"]),
    },
    "grants": grants,
    "verdicts": verdicts,
    "negatives": negatives,
    "txs": txs,
}
with open(os.path.join(ROOT, "web", "data.json"), "w") as fh:
    json.dump(data, fh, indent=2)
print(f"web/data.json: contract {data['contract']}, "
      f"{len(grants)} grants, {len(verdicts)} verdicts, "
      f"{len(negatives)} negatives, {len(txs)} txs")
