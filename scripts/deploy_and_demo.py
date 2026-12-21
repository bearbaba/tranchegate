"""TRANCHEGATE Studionet deploy + full demo (test GEN only).

Isolated funder/grantee wallets funded from the Studionet faucet; a
third wallet triggers adjudications/timeouts so balance deltas around
settlement equal the sealed tranche amounts exactly. Keys persist
outside the repo (0600). Resumable via TRANCHEGATE_ADDRESS.
"""
import hashlib
import json
import os
import time

from genlayer_py import create_account, create_client
from genlayer_py.chains import studionet

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
KEY_DIR = os.path.expanduser("~/.local/share/tranchegate")
SUFFIX = os.environ.get("DEMO_SUFFIX", "20261221")
GEN = 10 ** 18


def sha(t):
    return hashlib.sha256(t.encode()).hexdigest()


def wallet(name):
    os.makedirs(KEY_DIR, mode=0o700, exist_ok=True)
    path = os.path.join(KEY_DIR, f"{name}.key")
    if os.path.exists(path):
        return create_account(open(path).read().strip())
    acct = create_account()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(acct.key.hex() + "\n")
    return acct


def schedule(*tranches):
    return json.dumps([{
        "amount_wei": str(amount), "milestone": milestone,
        "criteria": criteria, "criteria_count": count,
    } for amount, milestone, criteria, count in tranches])


# Main grant: 3 tranches, T2 fails once then passes on revision.
M_A1 = "Milestone 1: ship the public grant dashboard."
C_A1 = ("Criterion 1: the dashboard names the product GrantBoard. "
        "Criterion 2: the dashboard shows tranche progress bars.")
E_A1 = ("GrantBoard release notes. The dashboard names the product "
        "GrantBoard in the header, and the dashboard shows tranche "
        "progress bars for every active grant.")
M_A2 = "Milestone 2: publish the security review summary."
C_A2 = ("Criterion 1: the summary names the reviewer NorthPeak Labs. "
        "Criterion 2: the summary reports zero critical findings.")
E_A2_BAD = ("Weekly notes: the team discussed roadmap colours, "
            "community calls and a new logo draft for next quarter.")
E_A2 = ("Security review summary. The summary names the reviewer "
        "NorthPeak Labs, and the summary reports zero critical "
        "findings across the disbursement contract.")
M_A3 = "Milestone 3: release the public API documentation."
C_A3 = ("Criterion 1: the documentation lists the create_grant "
        "endpoint. Criterion 2: the documentation gives a rate limit "
        "of 600 requests per minute.")
E_A3 = ("API documentation. The documentation lists the create_grant "
        "endpoint with examples, and the documentation gives a rate "
        "limit of 600 requests per minute for public clients.")

# Fail-terminate grant.
M_B1 = "Milestone 1: deliver the field sensor prototype."
C_B1 = ("Criterion 1: the prototype is named FieldSense One. "
        "Criterion 2: the prototype battery lasts 30 days.")
E_B1 = "A poem about rain on tin roofs and rivers after midnight."
E_B1B = "Meeting minutes about office chairs and holiday schedules."
M_B2 = "Milestone 2: ship one hundred sensor units."
C_B2 = ("Criterion 1: the shipment count is 100 units. "
        "Criterion 2: the shipment destination is Da Nang warehouse.")

# Small grants for timeout / cancel / expire.
M_S = "Milestone: publish the status page."
C_S = ("Criterion 1: the status page names the service StatusGate. "
       "Criterion 2: the status page shows uptime of 99.9 percent.")
E_S = ("Status page. The status page names the service StatusGate "
       "and the status page shows uptime of 99.9 percent.")


def main():
    funder, grantee, trigger = wallet("funder"), wallet("grantee"), \
        wallet("trigger")
    accounts = {"funder": funder, "grantee": grantee, "trigger": trigger}
    clients = {k: create_client(chain=studionet, account=v)
               for k, v in accounts.items()}
    log, txs, deltas, verdicts = [], [], {}, {}

    def note(line):
        print(line, flush=True)
        log.append(line)

    for name, acct in accounts.items():
        bal = int(clients["trigger"].get_balance(acct.address))
        note(f"{name} wallet {acct.address} balance {bal}")
        if bal < GEN // 2:
            clients["trigger"].fund_account(acct.address, GEN)
            note(f"funded {name} 1 test GEN via faucet, balance "
                 f"{int(clients['trigger'].get_balance(acct.address))}")

    def fees():
        e = clients["trigger"].estimate_transaction_fees()
        return {"distribution": e["distribution"],
                "feeValue": e["feeValue"]}

    def wait_final(tx):
        for i in range(12):
            try:
                return clients["trigger"].wait_for_transaction_receipt(
                    tx, wait_until="finalized", retries=300)
            except Exception as e:
                note(f"wait retry {i+1} {tx}: {str(e)[:100]}")
                time.sleep(10)
        raise RuntimeError(tx)

    addr = os.environ.get("TRANCHEGATE_ADDRESS", "").strip()
    if addr:
        note(f"reusing deployed TrancheGate {addr}")
        ev = os.path.join(ROOT, "docs", "demo-evidence.json")
        if os.path.exists(ev):
            old = json.load(open(ev))
            if old.get("contract", "").lower() == addr.lower():
                txs, deltas = old.get("txs", []), \
                    old.get("balance_deltas", {})
    else:
        code = open(os.path.join(ROOT, "contracts",
                                 "TrancheGate.py")).read()
        tx = clients["funder"].deploy_contract(
            code=code, account=funder, args=[], fees=fees())
        receipt = wait_final(tx)
        note(f"deploy TrancheGate: tx={tx} receipt keys="
             f"{sorted(receipt.keys())} status={receipt.get('status')} "
             f"result={receipt.get('result')}")
        txs.append({"label": "deploy TrancheGate", "tx": tx,
                    "kind": "flow",
                    "status": str(receipt.get("status")),
                    "result": str(receipt.get("result"))})
        addr = receipt.get("to_address") or receipt.get("recipient")
        assert addr, receipt
        note(f"TRANCHEGATE_ADDRESS={addr}")

    def read(fn, args):
        for i in range(20):
            try:
                out = clients["trigger"].read_contract(
                    address=addr, function_name=fn, args=args,
                    account=trigger)
                break
            except Exception as e:
                if "busy" in str(e).lower() or "retry" in str(e).lower():
                    note(f"read {fn} busy retry {i+1}")
                    time.sleep(15)
                    continue
                raise
        note(f"read {fn}{args} -> {out}")
        return out

    assert read("get_protocol_version", []) == "tranchegate-v1"

    def balance(a):
        return int(clients["trigger"].get_balance(a))

    def write(label, fn, args, value=0, who="funder", kind="flow"):
        for i in range(10):
            try:
                tx = clients[who].write_contract(
                    address=addr, function_name=fn, args=args,
                    account=accounts[who], value=value, fees=fees())
                break
            except Exception as e:
                if "nonce" in str(e).lower():
                    note(f"{label}: nonce retry {i+1}")
                    time.sleep(8)
                    clients[who] = create_client(
                        chain=studionet, account=accounts[who])
                    continue
                raise
        receipt = wait_final(tx)
        note(f"{label}: tx={tx} status={receipt.get('status')} "
             f"result={receipt.get('result')}")
        if tx not in {t["tx"] for t in txs}:
            txs.append({"label": label, "tx": tx, "kind": kind,
                        "status": str(receipt.get("status")),
                        "result": str(receipt.get("result"))})
        return tx

    def get_grant(gid):
        out = read("get_grant", [gid])
        return json.loads(out) if out else None

    def conserved(gid):
        g = get_grant(gid)
        assert g and g["conserved"], g
        return g

    def create(gid, locked, sched, window=86400, adj=86400):
        if not get_grant(gid):
            write(f"create grant {gid} lock {locked} wei",
                  "create_grant",
                  [gid, grantee.address, sched, window, adj],
                  value=locked)
        return conserved(gid)

    def submit(gid, text):
        g = get_grant(gid)
        if g["tranches"][g["current_tranche"]]["status"] in (
                "ACTIVE", "REVISION"):
            write(f"submit evidence {gid} tranche "
                  f"{g['current_tranche']}", "submit_evidence",
                  [gid, f"https://example.com/tranchegate/{gid}",
                   text, sha(text)], who="grantee")
        return conserved(gid)

    def adjudicate(gid, idx, attempt, outcome):
        key = f"{gid}#{idx}#{attempt}"
        out = read("get_verdict", [gid, idx, attempt])
        v = json.loads(out) if out else None
        if not v:
            fb, gb = balance(funder.address), balance(grantee.address)
            for i in range(1, 9):
                write(f"adjudicate {gid} tranche {idx} attempt "
                      f"{attempt} (try {i})", "adjudicate", [gid],
                      who="trigger", kind="verdict")
                out = read("get_verdict", [gid, idx, attempt])
                v = json.loads(out) if out else None
                if v:
                    break
                note(f"{key} no verdict yet try {i}")
            assert v, key
            fa, ga = balance(funder.address), balance(grantee.address)
            deltas[key] = {"funder_delta_wei": fa - fb,
                           "grantee_delta_wei": ga - gb}
            note(f"{key} funder delta {fa-fb}, grantee delta {ga-gb}")
        note(f"{key} verdict outcome={v['outcome']} "
             f"criteria_met={v['criteria_met']} "
             f"released={v['released_wei']} digest={v['verdict_digest']}")
        assert v["outcome"] == outcome, v
        verdicts[key] = v
        conserved(gid)
        return v

    a = GEN // 100  # 0.01 GEN unit

    # Negative: tranche amounts not summing to locked value.
    gid_bad = f"tg-badsum-{SUFFIX}"
    if not get_grant(gid_bad):
        write("create grant amounts sum != locked (expect rejection)",
              "create_grant",
              [gid_bad, grantee.address,
               schedule((3 * a, M_S, C_S, 2), (3 * a, M_S, C_S, 2)),
               86400, 86400], value=5 * a, kind="negative")
        assert get_grant(gid_bad) is None

    # Main grant: 0.03 + 0.03 + 0.04, T2 FAIL -> revision -> PASS.
    gid_a = f"tg-main-{SUFFIX}"
    create(gid_a, 10 * a, schedule((3 * a, M_A1, C_A1, 2),
                                   (3 * a, M_A2, C_A2, 2),
                                   (4 * a, M_A3, C_A3, 2)))
    g = get_grant(gid_a)
    if g["tranches"][0]["status"] == "ACTIVE" and \
            g["tranches"][0]["attempts"] == 0:
        write("submit evidence by funder not grantee (expect rejection)",
              "submit_evidence",
              [gid_a, "https://example.com/x", E_A1, sha(E_A1)],
              kind="negative")
        write("submit evidence wrong hash (expect rejection)",
              "submit_evidence",
              [gid_a, "https://example.com/x", E_A1, sha("other")],
              who="grantee", kind="negative")
        write("expire before deadline (expect rejection)",
              "expire_tranche", [gid_a], who="trigger", kind="negative")
    submit(gid_a, E_A1)
    if not read("get_verdict", [gid_a, 0, 1]):
        write("cancel after evidence (expect rejection)",
              "cancel_grant", [gid_a], kind="negative")
    v = adjudicate(gid_a, 0, 1, "PASS")
    assert v["released_wei"] == 3 * a
    assert deltas[f"{gid_a}#0#1"]["grantee_delta_wei"] == 3 * a
    g = conserved(gid_a)
    assert g["current_tranche"] == 1 and g["held"] == 7 * a, g
    if not any("replay" in t["label"] for t in txs):
        write("adjudicate replay after release (expect rejection)",
              "adjudicate", [gid_a], who="trigger", kind="negative")
    submit(gid_a, E_A2_BAD)
    v = adjudicate(gid_a, 1, 1, "FAIL")
    assert v["released_wei"] == 0
    assert deltas[f"{gid_a}#1#1"] == {"funder_delta_wei": 0,
                                      "grantee_delta_wei": 0}
    g = conserved(gid_a)
    assert g["tranches"][1]["status"] == "REVISION", g
    assert g["tranches"][2]["status"] == "LOCKED", g
    if g["tranches"][1]["attempts"] == 1:
        write("revision replay identical evidence (expect rejection)",
              "submit_evidence",
              [gid_a, "https://example.com/x", E_A2_BAD, sha(E_A2_BAD)],
              who="grantee", kind="negative")
    submit(gid_a, E_A2)
    v = adjudicate(gid_a, 1, 2, "PASS")
    assert v["released_wei"] == 3 * a
    submit(gid_a, E_A3)
    v = adjudicate(gid_a, 2, 1, "PASS")
    assert v["released_wei"] == 4 * a
    g = conserved(gid_a)
    assert g["status"] == "COMPLETED" and g["held"] == 0, g
    assert g["released"] == 10 * a and g["refunded"] == 0, g

    # Fail-terminate grant: FAIL, revision FAIL -> refund all.
    gid_b = f"tg-fail-{SUFFIX}"
    create(gid_b, 5 * a, schedule((2 * a, M_B1, C_B1, 2),
                                  (3 * a, M_B2, C_B2, 2)))
    submit(gid_b, E_B1)
    adjudicate(gid_b, 0, 1, "FAIL")
    submit(gid_b, E_B1B)
    fb, gb = balance(funder.address), balance(grantee.address)
    adjudicate(gid_b, 0, 2, "FAIL")
    g = conserved(gid_b)
    assert g["status"] == "TERMINATED_FAIL", g
    assert g["refunded"] == 5 * a and g["held"] == 0, g
    note(f"{gid_b} terminal refund funder delta check in verdict "
         f"deltas: {deltas.get(gid_b + '#0#2')}")

    # Consensus timeout grant: 20s adjudication window, nobody judges.
    gid_c = f"tg-timeout-{SUFFIX}"
    create(gid_c, 2 * a, schedule((a, M_S, C_S, 2), (a, M_S, C_S, 2)),
           adj=20)
    submit(gid_c, E_S)
    g = get_grant(gid_c)
    if g["status"] == "ACTIVE":
        deadline = g["tranches"][0]["adjudication_deadline_at"]
        wait = deadline + 2 - int(time.time())
        if wait > 0:
            note(f"waiting {wait}s adjudication window closes")
            time.sleep(wait)
        write("adjudicate after consensus timeout (expect rejection)",
              "adjudicate", [gid_c], who="trigger", kind="negative")
        fb, gb = balance(funder.address), balance(grantee.address)
        write("consensus timeout refund all unreleased to funder",
              "refund_after_consensus_timeout", [gid_c], who="trigger")
        fa, ga = balance(funder.address), balance(grantee.address)
        deltas[gid_c + "#timeout"] = {"funder_delta_wei": fa - fb,
                                      "grantee_delta_wei": ga - gb}
        assert (fa - fb, ga - gb) == (2 * a, 0), (fa - fb, ga - gb)
    g = conserved(gid_c)
    assert g["status"] == "TIMEOUT_REFUNDED" and g["refunded"] == 2 * a, g

    # Cancel grant.
    gid_d = f"tg-cancel-{SUFFIX}"
    create(gid_d, 2 * a, schedule((a, M_S, C_S, 2), (a, M_S, C_S, 2)))
    if get_grant(gid_d)["status"] == "ACTIVE":
        write("cancel before evidence full refund", "cancel_grant",
              [gid_d])
    assert conserved(gid_d)["status"] == "CANCELLED"

    # Expire grant: 5s tranche window, no evidence.
    gid_e = f"tg-expire-{SUFFIX}"
    create(gid_e, 2 * a, schedule((a, M_S, C_S, 2), (a, M_S, C_S, 2)),
           window=5)
    g = get_grant(gid_e)
    if g["status"] == "ACTIVE":
        wait = g["tranche_deadline_at"] + 2 - int(time.time())
        if wait > 0:
            note(f"waiting {wait}s tranche deadline")
            time.sleep(wait)
        write("expire after tranche deadline refund unreleased",
              "expire_tranche", [gid_e], who="trigger")
    assert conserved(gid_e)["status"] == "EXPIRED"

    stats = json.loads(read("get_stats", []))
    note(f"final stats: {stats}")
    assert stats["total_released_wei"] + stats["total_refunded_wei"] \
        + stats["total_held_wei"] == stats["total_locked_wei"]
    grants = {}
    for gid in (gid_a, gid_b, gid_c, gid_d, gid_e):
        grants[gid] = conserved(gid)
    evidence = {
        "contract": addr, "protocol": "tranchegate-v1",
        "funder": funder.address, "grantee": grantee.address,
        "trigger": trigger.address,
        "grants": grants, "verdicts": verdicts,
        "balance_deltas": deltas, "stats": stats, "txs": txs,
    }
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    with open(os.path.join(ROOT, "docs", "demo-evidence.json"), "w") as fh:
        json.dump(evidence, fh, indent=2)
    with open(os.path.join(ROOT, "tests",
                           "studionet-demo-transcript.txt"), "w") as fh:
        fh.write("\n".join(log) + "\n")
    note(f"TRANCHEGATE_ADDRESS={addr}")
    note(f"tx count: {len(txs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
