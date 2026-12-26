import copy
import json
import runpy
from pathlib import Path

import pytest

from aaar import AuditLog, InvalidRecord, digest, review, review_many, validate
from aaar.cli import main

ROOT = Path(__file__).parents[1]
EMAIL = ROOT / "examples/agent-email-pre-approval.json"
BULK = ROOT / "examples/bulk-update-human-trigger.json"


@pytest.fixture
def email():
    return json.loads(EMAIL.read_text("utf-8"))


@pytest.fixture
def bulk():
    return json.loads(BULK.read_text("utf-8"))


def codes(record):
    return {f.code for f in review(record)}


def test_packaged_schema_matches_published_schema():
    assert (ROOT / "src/aaar/schema.json").read_bytes() == (
        ROOT / "schema/agent-action-audit-record.schema.json").read_bytes()


def test_digest():
    assert digest({"b": 1, "a": "é"}) == digest({"a": "é", "b": 1})
    assert digest({"a": 1}) != digest({"a": "1"})
    assert digest(b"abc") == ("sha256:ba7816bf8f01cfea414140de5dae2223"
                              "b00361a396177a9cb410ff61f20015ad")
    with pytest.raises(TypeError):
        digest({1: "a"})
    with pytest.raises(ValueError):
        digest(float("nan"))


def test_published_examples_are_clean(email, bulk):
    assert review_many([email, bulk]) == []


@pytest.mark.parametrize("value", ["yesterday", "2027-01-06T10:15:03",
                                   "2027-13-06T10:15:03Z", "2027-01-06"])
def test_bad_timestamps_are_rejected(email, value):
    email["recorded_at"] = value
    with pytest.raises(InvalidRecord):
        validate(email)


def test_fractional_seconds_and_offsets(email):
    email["recorded_at"] = "2027-01-06T05:15:03.1234567-05:00"
    assert codes(email) == set()


def test_validate_reports_every_error(email):
    del email["actor"]
    email["action"]["consequence"] = "huge"
    with pytest.raises(InvalidRecord) as e:
        validate(email)
    assert len(e.value.errors) == 2


def _set(path, value):
    def change(record):
        *parents, last = path.split(".")
        for key in parents:
            record = record[key]
        record[last] = value
    return change


A = "oversight.approval."


@pytest.mark.parametrize("change, code", [
    (_set(A + "approved_payload_digest", "sha256:" + "a" * 64), "digest_mismatch"),
    (_set(A + "decided_at", "2027-01-06T10:15:00Z"), "approved_after_action"),
    (_set("action.performed_at", "2027-01-06T10:16:00Z"), "recorded_before_action"),
    (_set("action.performed_at", None), "action_time_missing"),
    (_set(A + "expires_at", "2027-01-06T10:14:55Z"), "approval_expired"),
    (_set(A + "expires_at", "2027-01-06T10:00:00Z"), "expiry_before_decision"),
    (_set(A + "approver_id", "agent:case-assistant"), "self_approval"),
    (_set(A + "approver_id", "team:inbox"), "approver_not_individual"),
    (_set(A + "scope", "class_of_actions"), "broad_approval"),
    (_set(A + "decision", "rejected"), "rejected_but_ran"),
    (_set(A + "decision", "approved_with_conditions"), "conditions_missing"),
    (_set(A + "source.basis", "self_reported"), "approval_self_reported"),
    (_set("authority.valid_from", "2027-02-01T00:00:00Z"), "authority_not_started"),
    (_set("authority.valid_to", None), "authority_no_expiry"),
    (_set("authority.valid_to", "2027-01-01T00:00:00Z"), "authority_expired"),
    (_set("oversight", {"mode": "none", "justification_if_none": "x"}),
     "high_stakes_without_approval"),
])
def test_each_weak_record_is_found(email, change, code):
    change(email)
    assert code in codes(email)


def test_item_counts(bulk):
    bulk["outcome"]["items_excepted"] = 4
    assert codes(bulk) == {"item_count_mismatch"}


def test_rejected_action_that_never_ran_is_fine(email):
    email["oversight"]["approval"]["decision"] = "rejected"
    email["outcome"]["status"] = "not_reported"
    email["action"]["performed_at"] = None
    assert codes(email) == set()


def test_reused_approval(email):
    again = copy.deepcopy(email)
    again["record_id"] = "second"
    assert [(f.code, f.record_id) for f in review_many([email, again])] == [
        ("approval_reused", "second")]


@pytest.fixture
def log(tmp_path, email, bulk):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.append(email)
    log.append(bulk)
    return log


def test_log_round_trip(log, email, bulk):
    assert log.verify().ok and log.verify().entries == 2
    assert list(log.records()) == [email, bulk]


@pytest.mark.parametrize("damage", [
    lambda lines: [lines[0].replace(b"caseworker-07", b"caseworker-99"), lines[1]],
    lambda lines: lines[1:],
    lambda lines: lines[::-1],
    lambda lines: [lines[0], lines[0], lines[1]],
    lambda lines: [lines[0], lines[1].rstrip(b"\n")],
    lambda lines: [lines[0], b"[]\n"],
    lambda lines: [lines[0], b"\xff\n"],
])
def test_damage_is_found_and_log_is_not_extended(log, email, damage):
    log.path.write_bytes(b"".join(damage(log.path.read_bytes().splitlines(True))))
    assert not log.verify().ok
    with pytest.raises(ValueError):
        log.append(email)


def test_cut_from_the_end_needs_a_saved_head(log):
    head = log.verify().head
    log.path.write_bytes(log.path.read_bytes().splitlines(True)[0])
    assert log.verify().ok  # the documented limit
    assert not log.verify(head).ok


def test_invalid_record_is_not_stored(log, email):
    del email["actor"]
    before = log.path.read_bytes()
    with pytest.raises(InvalidRecord):
        log.append(email)
    assert log.path.read_bytes() == before


def test_command_line(tmp_path, capsys):
    path = str(tmp_path / "a.jsonl")
    assert main(["validate", str(EMAIL), str(BULK)]) == 0
    assert main(["review", str(EMAIL)]) == 0
    assert main(["review", str(EMAIL), str(EMAIL)]) == 1
    assert main(["append", path, str(EMAIL)]) == 0
    head = capsys.readouterr().out.splitlines()[-1]
    assert main(["verify", path, "--head", head]) == 0
    assert main(["verify", path, "--head", "sha256:" + "1" * 64]) == 1
    assert main(["verify", str(tmp_path / "missing")]) == 2


def test_quickstart_runs(capsys):
    runpy.run_path(str(ROOT / "examples/python/quickstart.py"))
    out = capsys.readouterr().out
    assert "honest record: []" in out
    assert "['digest_mismatch']" in out
    assert "changed after it was written" in out
