"""Reader and checks for the PR 844 batch approval fixture.

Standard library only. Run: python -m unittest check_batch_fixture.py -v
"""

import copy
import json
import unittest
from collections import Counter, defaultdict
from pathlib import Path

FIXTURE = json.loads((Path(__file__).parent / "fixture.json").read_text(encoding="utf-8"))
APPROVAL_ATTR = "example.authorization.approval.id"
DECISION_ID = "gen_ai.authorization.decision.id"


def variant(name):
    """Return (events, spans) for a variant, deriving with_approval_ref from as_proposed."""
    v = FIXTURE["variants"][name]
    if "derive_from" not in v:
        return copy.deepcopy(v["events"]), copy.deepcopy(v["spans"])
    events, spans = variant(v["derive_from"])
    add = v["add_event_attribute"]
    for e in events:
        e["attributes"][add["name"]] = add["values"][e["attributes"][DECISION_ID]]
    return events, spans


def _succeeded(span):
    # OTel leaves status UNSET on success, so only ERROR means the call failed.
    return span["status"] != "ERROR"


def _timed_out(span):
    return span["status"] == "ERROR" and span["attributes"].get("error.type") == "timeout"


def classify(events, spans):
    """Classify each decision from telemetry alone. Each attempt is judged on its own.

    approved + any non-ERROR attempt (OK or UNSET) -> executed
    approved + no success, any timeout attempt     -> dispatched_outcome_unknown (not failed)
    approved + only other ERROR attempts           -> failed
    approved + no span                             -> approved_no_dispatch_observed (indeterminate)
    denied, reason approval_withdrawn -> not_released
    denied, any other reason          -> refused
    """
    by_decision = defaultdict(list)
    for s in spans:
        by_decision[s["attributes"].get(DECISION_ID)].append(s)
    out = {}
    for e in events:
        a = e["attributes"]
        did = a[DECISION_ID]
        if a["gen_ai.authorization.decision.outcome"] == "denied":
            out[did] = (
                "not_released"
                if a.get("gen_ai.authorization.decision.reason") == "approval_withdrawn"
                else "refused"
            )
            continue
        dispatched = by_decision.get(did, [])
        if not dispatched:
            out[did] = "approved_no_dispatch_observed"
        elif any(_succeeded(s) for s in dispatched):
            out[did] = "executed"
        elif any(_timed_out(s) for s in dispatched):
            out[did] = "dispatched_outcome_unknown"
        else:
            out[did] = "failed"
    return out


def group_by(events, key):
    groups = defaultdict(set)
    for e in events:
        k = key(e)
        if k is not None:
            groups[k].add(e["attributes"][DECISION_ID])
    return {k: sorted(v) for k, v in groups.items()}


def group_by_approval(events):
    return group_by(events, lambda e: e["attributes"].get(APPROVAL_ATTR))


class ItemClassification(unittest.TestCase):
    def test_every_item_is_representable_today(self):
        events, spans = variant("as_proposed")
        self.assertEqual(classify(events, spans), FIXTURE["expected"]["item_classification"])

    def test_timeout_is_outcome_unknown_not_failed(self):
        events, spans = variant("as_proposed")
        self.assertEqual(classify(events, spans)["d_C"], "dispatched_outcome_unknown")

    def test_control_timeout_check_is_live(self):
        # If the span carried a different error, the same reader must say failed.
        events, spans = variant("as_proposed")
        spans[1]["attributes"]["error.type"] = "tool_error"
        self.assertEqual(classify(events, spans)["d_C"], "failed")

    def test_unset_status_is_success_not_failure(self):
        # OTel recommends leaving status UNSET on success (reported by vivekparekh8).
        events, spans = variant("as_proposed")
        spans[0]["status"] = "UNSET"
        self.assertEqual(classify(events, spans)["d_A"], "executed")

    def test_timeout_then_successful_retry_is_executed(self):
        # Same decision id, timeout then success (reported by adityareddy-dev).
        events, spans = variant("as_proposed")
        retry = copy.deepcopy(spans[1])
        retry["status"] = "UNSET"
        del retry["attributes"]["error.type"]
        spans.append(retry)
        self.assertEqual(classify(events, spans)["d_C"], "executed")

    def test_retry_that_also_times_out_stays_outcome_unknown(self):
        # Guard: a retry only counts when it succeeds.
        events, spans = variant("as_proposed")
        spans.append(copy.deepcopy(spans[1]))
        self.assertEqual(classify(events, spans)["d_C"], "dispatched_outcome_unknown")


class BatchMembershipAsProposed(unittest.TestCase):
    def test_no_attribute_links_decisions_to_the_approval(self):
        events, _ = variant("as_proposed")
        self.assertEqual(group_by_approval(events), {})

    def test_trace_and_tool_groupings_pull_in_the_unrelated_control(self):
        events, _ = variant("as_proposed")
        true_batch = ["d_A", "d_B", "d_C", "d_D", "d_E"]
        by_trace = group_by(events, lambda e: e["trace_id"])
        by_tool = group_by(events, lambda e: e["attributes"]["gen_ai.tool.name"])
        for grouping in (by_trace, by_tool):
            self.assertNotIn(true_batch, grouping.values())
            self.assertTrue(
                any("d_X" in members and "d_A" in members for members in grouping.values())
            )


class BatchMembershipWithApprovalRef(unittest.TestCase):
    def test_approval_ref_recovers_exact_membership(self):
        events, _ = variant("with_approval_ref")
        self.assertEqual(
            group_by_approval(events), FIXTURE["expected"]["with_approval_ref"]["batch_members"]
        )

    def test_batch_summary(self):
        events, spans = variant("with_approval_ref")
        states = classify(events, spans)
        summary = {
            appr: dict(Counter(states[d] for d in members))
            for appr, members in group_by_approval(events).items()
            if appr == "appr-batch-v1"
        }
        self.assertEqual(summary, FIXTURE["expected"]["with_approval_ref"]["batch_summary"])

    def test_control_membership_check_is_live(self):
        # Drop the reference from one item: the membership check must fail.
        events, _ = variant("with_approval_ref")
        del events[3]["attributes"][APPROVAL_ATTR]
        self.assertNotEqual(
            group_by_approval(events), FIXTURE["expected"]["with_approval_ref"]["batch_members"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
