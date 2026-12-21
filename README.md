# TRANCHEGATE

Sequential tranche-gated grant disbursement on GenLayer. A funder
locks GEN and seals 2–6 tranches up front — each with an exact wei
amount, a milestone statement and numbered acceptance criteria. The
sealed amounts must sum to exactly the locked value.

Tranches unlock strictly in order: only the current tranche can
receive evidence, and no later tranche can be submitted, judged or
paid before every earlier tranche has passed. GenLayer validator LLMs
agree exactly on the criteria_met vector, grounded by verbatim quotes
from the sealed milestone/criteria and from the evidence. The LLMs
never choose an amount — a tranche releases its exact sealed amount
only when every criterion is met.

- First FAIL: exactly one revision with new evidence.
- Second FAIL: grant terminates, all unreleased wei refund the funder.
- Tranche deadline with no evidence: anyone expires, unreleased wei
  refund the funder.
- Consensus stall past the sealed adjudication window: adjudication
  closes, anyone refunds all unreleased wei.
- Funder cancel only before the first evidence submission; grantee
  may abandon at any time.

Conservation (held + released + refunded == locked) is asserted on
every money write; settlement is zero-before-transfer; each release
is an exact sealed integer, so double-pay and dust leaks are
structurally impossible.

## Layout

- `contracts/TrancheGate.py` — Intelligent Contract (genvm-lint pass)
- `tests/` — 52 unit tests incl. adversarial money paths; Studionet
  demo transcript
- `scripts/deploy_and_demo.py` — Studionet deploy + full demo
- `web/` — static app (sidebar, wallet connect + real signing via
  genlayer-js, live grant ledger from `data.json`)
- `docs/demo-evidence.json` — contract, txs, verdicts, balance deltas

Run tests: `python3 -m unittest discover -s tests -v`
