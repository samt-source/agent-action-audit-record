"""Automate the review checks described in docs/guide.md.

A clean review means no problem was visible in the record. It does not mean
the record is true.
"""
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from .validate import parse_time, validate

# Names that suggest an approver is not one individual. This is only a hint:
# the format does not define how identifiers are written.
_NOT_A_PERSON = ("service:", "shared:", "team:", "group:", "role:", "agent:",
                 "bot:", "workflow:", "system:")
_HIGH_STAKES = ("external", "financial", "regulated_record")


@dataclass(frozen=True)
class Finding:
    level: str  # "error": the record does not hold up. "warning": look closer.
    code: str
    message: str
    record_id: str


def review(record: dict[str, Any]) -> list[Finding]:
    """Validate one record, then return what a reviewer should look at."""
    validate(record)
    found: list[Finding] = []

    def add(level: str, code: str, message: str) -> None:
        found.append(Finding(level, code, message, record["record_id"]))

    action, authority = record["action"], record["authority"]
    oversight, outcome = record["oversight"], record["outcome"]
    recorded = parse_time(record["recorded_at"])
    performed = action["performed_at"] and parse_time(action["performed_at"])
    mode, approval = oversight["mode"], oversight.get("approval")

    if performed is None:
        if outcome["status"] != "not_reported":
            add("error", "action_time_missing",
                "An outcome was reported but there is no action time.")
    elif performed > recorded:
        add("error", "recorded_before_action",
            "The record was written before the action it describes.")

    if approval:
        decided = parse_time(approval["decided_at"])
        expires = parse_time(approval["expires_at"])

        # 1. Do the fingerprints match?
        if approval["approved_payload_digest"] != action["payload_digest"]:
            add("error", "digest_mismatch",
                "The approval covers a different payload from the one that ran.")

        # 2. Did the approval come first, and was it still current?
        if performed and mode != "post_review":
            if decided >= performed:
                add("error", "approved_after_action",
                    "The approval was not given before the action started.")
            if performed > expires:
                add("error", "approval_expired",
                    "The approval had expired when the action started.")
        if expires < decided:
            add("error", "expiry_before_decision",
                "The approval expires before it was given.")

        # 3. Is the approver a real person?
        approver = approval["approver_id"]
        if approver == record["actor"]["id"]:
            add("error", "self_approval", "The actor approved its own action.")
        elif approver.lower().startswith(_NOT_A_PERSON):
            add("warning", "approver_not_individual",
                f"The approver {approver!r} does not look like one person.")

        # 5. Is the approval scoped, and did it say yes?
        if approval["scope"] == "class_of_actions":
            add("warning", "broad_approval",
                "The approval covers a class of actions, not this one alone.")
        if (approval["decision"] == "rejected"
                and outcome["status"] != "not_reported"):
            add("error", "rejected_but_ran",
                "The approver rejected the action but an outcome was reported.")
        if (approval["decision"] == "approved_with_conditions"
                and not approval.get("conditions")):
            add("warning", "conditions_missing",
                "The approval was conditional but no conditions are recorded.")
        if approval["source"]["basis"] == "self_reported":
            add("warning", "approval_self_reported",
                "Nothing outside the reporting system confirms the approval.")

    # 4. Was the authority valid?
    if performed and performed < parse_time(authority["valid_from"]):
        add("error", "authority_not_started",
            "The action started before the authority began.")
    if authority["valid_to"] is None:
        add("warning", "authority_no_expiry", "The authority never expires.")
    elif performed and performed > parse_time(authority["valid_to"]):
        add("error", "authority_expired",
            "The authority had expired when the action started.")

    # Does the review match the stakes? See docs/oversight-checklist.md.
    if (action["consequence"] in _HIGH_STAKES
            and mode not in ("pre_approval", "human_trigger")):
        add("warning", "high_stakes_without_approval",
            f"A {action['consequence']} action ran without prior approval.")

    counts = (action.get("item_count"), outcome.get("items_succeeded"),
              outcome.get("items_excepted"))
    if None not in counts and counts[0] != counts[1] + counts[2]:
        add("warning", "item_count_mismatch",
            f"{counts[0]} items went in, {counts[1] + counts[2]} accounted for.")
    return found


def review_many(records: Iterable[dict[str, Any]]) -> list[Finding]:
    """Review several records and look for one-time approvals used twice."""
    found: list[Finding] = []
    seen: dict[tuple[str, ...], str] = {}
    for record in records:
        found += review(record)
        approval = record["oversight"].get("approval")
        if not approval or approval["scope"] == "class_of_actions":
            continue
        key = (approval["approver_id"], approval["decided_at"],
               approval["approved_payload_digest"])
        if key in seen:
            found.append(Finding(
                "error", "approval_reused",
                f"This one-time approval was already used by {seen[key]}.",
                record["record_id"]))
        else:
            seen[key] = record["record_id"]
    return found
