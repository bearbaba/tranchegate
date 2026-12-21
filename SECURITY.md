# TRANCHEGATE security model

Money-moving verdicts are exact-match, fail-closed:

| Risk | Control | Proof |
|---|---|---|
| Early release | Only current tranche accepts evidence; next activates only in the PASS settlement tx | `test_second_tranche_cannot_pay_before_first`, demo tranche order |
| Partial-criteria payout | PASS iff every criterion met; any unmet = FAIL, 0 released | `test_partial_criteria_releases_nothing` |
| LLM-chosen amount | Release = sealed tranche wei; candidate carries no amount | `_validate_candidate`, verdict `released_wei` |
| Tolerance on money field | Validators must agree on the whole criteria_met vector, zero tolerance | `test_validator_disagreement_no_payment` |
| Fabricated grounding | Verbatim quote checks at leader, validator and pre-settlement stages | `test_fabricated_quote_*` |
| Double-pay / replay | Status machine + zero-before-transfer; adjudicate replay reverts | `test_adjudicate_replay_after_release_rejected_no_double_pay` |
| Evidence replay | Grantee + evidence SHA-256 fingerprint, contract-wide | `test_evidence_replay_across_grants_rejected` |
| Schedule ambiguity | Tranche amounts sum to exactly locked value or creation reverts | `test_one_wei_mismatch_rejected`, demo negative tx |
| Funds locked forever | Expiry, consensus-timeout refund, abandon paths | `test_expire_*`, `test_consensus_timeout_*` |
| Funder clawback mid-grant | Cancel only before first evidence | `test_cancel_after_first_release_rejected` |
| Prompt injection | Untrusted delimiters, delimiter-bearing input rejected | `test_injection_evidence_fails_and_moves_nothing` |
| Dust / accounting leak | Exact integer tranches; conservation asserted every write | `test_stats_conservation`, demo final stats |

Trade-off, sealed up front: if consensus never settles inside the
adjudication window, unreleased wei refund the funder even if the
evidence was good — the window must fit consensus retries.
