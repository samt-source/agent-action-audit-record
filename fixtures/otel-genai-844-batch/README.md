# Batch approval fixture for OpenTelemetry semantic conventions PR 844

A small, offline fixture for the batch approval case discussed in
[open-telemetry/semantic-conventions-genai#844](https://github.com/open-telemetry/semantic-conventions-genai/pull/844):
one human approval that releases many tool calls, with a mixed outcome.

It is synthetic telemetry, not a capture from an SDK run. It checks what a
consumer can and cannot work out from the attributes in PR 844.

## The case

Taken from the batch approval worked example in the FINOS AI Governance
Framework MI-24 control ([finos/ai-governance-framework#485](https://github.com/finos/ai-governance-framework/pull/485)),
reduced to five items. One approver releases a payee update list with a
single approval. A release gate evaluates each item at release time.

| Item | What happens | Expected classification |
| --- | --- | --- |
| A | passes the release check, executes once | `executed` |
| C | dispatched, the call times out, result unknown | `dispatched_outcome_unknown` |
| B | payee changed after approval, refused (digest mismatch); by policy this withdraws the approval for the rest | `refused` |
| D, E | not released, approval withdrawn | `not_released` |
| X (control) | unrelated single approval, same tool, same trace, executed | `executed` |

## Two variants

- `as_proposed`: only attributes defined in PR 844. Each item is one decision
  evaluation with its own `gen_ai.authorization.decision.id`.
- `with_approval_ref`: the same telemetry plus `example.authorization.approval.id`
  on each decision event. The name is a placeholder for the approval or grant
  correlation described as options 2 and 3 in the thread. It is not a proposed
  name; naming and whether it belongs in PR 844 are for the maintainers.

## What the checks show

The expected results are fixed in `fixture.json` before the reader runs.

1. Every item is representable today, including the timeout as
   outcome unknown rather than failed.
2. Under `as_proposed`, batch membership cannot be determined. Grouping by
   trace or by tool name pulls in the unrelated control X.
3. Under `with_approval_ref`, membership is recovered exactly and a per batch
   summary can be computed (1 executed, 1 outcome unknown, 1 refused,
   2 not released).

Two controls mutate the input to show the checks are live: changing the
timeout's `error.type` makes the reader say `failed`, and dropping the
reference from one item makes the membership check fail.

The reader judges each attempt on its own. Any attempt whose span status is
not `ERROR` counts as success, because OpenTelemetry recommends leaving status
`UNSET` on success. So a decision is `executed` if any attempt succeeded,
`dispatched_outcome_unknown` if none succeeded and one timed out, and `failed`
otherwise. Three regression tests cover this: an `UNSET` success, a timeout
followed by a successful retry under the same decision id, and a retry that
also times out.

## Limits

- The `refused` and `not_released` split relies on producer chosen
  `decision.reason` codes (`digest_mismatch`, `approval_withdrawn`). The act
  of withdrawing the approval is still not recorded as its own event; only
  its effect on each item is.
- `error.type = timeout` stands in for "no result came back". A real
  instrumentation may record this differently.

## Run

Python 3.9 or later, standard library only:

```
python -m unittest check_batch_fixture.py -v
```

Expected: 8 tests, all pass.
