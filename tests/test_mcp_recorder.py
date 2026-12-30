import asyncio
import importlib.util

import pytest

from aaar import AuditLog, digest, review
from aaar.recorder import McpRecorder, ToolCallRefused, tool_payload

SOURCE = {"reported_by": "test", "basis": "self_reported"}


class FakeResult:
    def __init__(self, is_error=False):
        self.is_error = is_error


class FakeClient:
    def __init__(self, fail=False, is_error=False):
        self.calls, self.fail, self.is_error = [], fail, is_error

    async def call_tool(self, name, arguments=None, **kwargs):
        self.calls.append((name, arguments, kwargs))
        if self.fail:
            raise ConnectionError("server went away")
        return FakeResult(self.is_error)


def make(tmp_path, **kw):
    return McpRecorder(
        tmp_path / "audit.jsonl",
        actor={"id": "agent:a", "kind": "ai_agent", "version": "1", "source": SOURCE},
        requester={"id": "person:p", "type": "person", "source": SOURCE},
        authority={"basis": "policy:test", "valid_from": "2026-01-01T00:00:00Z",
                   "valid_to": "2030-01-01T00:00:00Z", "source": SOURCE},
        **kw)


def approval_for(name, args, decided="2026-06-01T00:00:00Z", expires="2030-01-01T00:00:00Z"):
    d = digest(tool_payload(name, args))
    return {"approver_id": "person:approver", "authentication": "sso",
            "decision": "approved", "decided_at": decided,
            "presented_content_digest": d, "approved_payload_digest": d,
            "scope": "single_action", "expires_at": expires,
            "source": {"reported_by": "approval service", "basis": "observed_by_recorder"}}


def run(coro):
    return asyncio.run(coro)


def test_records_one_entry_per_call(tmp_path):
    rec, client = make(tmp_path), FakeClient()
    run(rec.call_tool(client, "update", {"id": "1"}))
    run(rec.call_tool(client, "update", {"id": "2"}))
    log = AuditLog(rec.log.path)
    assert log.verify(rec.head).ok
    records = list(log.records())
    assert len(records) == 2
    assert records[0]["action"]["payload_digest"] == digest(tool_payload("update", {"id": "1"}))
    assert records[0]["action"]["type"] == "mcp.tool.update"
    assert records[0]["outcome"]["status"] == "reported_success"


def test_passes_extra_arguments_to_client(tmp_path):
    rec, client = make(tmp_path), FakeClient()
    run(rec.call_tool(client, "update", {"id": "1"}, read_timeout_seconds=5))
    assert client.calls == [("update", {"id": "1"}, {"read_timeout_seconds": 5})]


def test_matching_approval_is_recorded_and_clean(tmp_path):
    rec, client = make(tmp_path), FakeClient()
    args = {"id": "1"}
    run(rec.call_tool(client, "notify", args, approval=approval_for("notify", args)))
    record = next(AuditLog(rec.log.path).records())
    assert record["oversight"]["mode"] == "pre_approval"
    assert review(record) == []


def test_changed_arguments_are_refused_and_not_sent(tmp_path):
    rec, client = make(tmp_path), FakeClient()
    approval = approval_for("notify", {"id": "1"})
    with pytest.raises(ToolCallRefused):
        run(rec.call_tool(client, "notify", {"id": "2"}, approval=approval))
    assert client.calls == []
    assert list(AuditLog(rec.log.path).records()) == []


def test_client_error_is_recorded_then_raised(tmp_path):
    rec = make(tmp_path)
    with pytest.raises(ConnectionError):
        run(rec.call_tool(FakeClient(fail=True), "update", {"id": "1"}))
    record = next(AuditLog(rec.log.path).records())
    assert record["outcome"]["status"] == "reported_failure"


def test_tool_error_result_is_recorded_as_failure(tmp_path):
    rec = make(tmp_path)
    run(rec.call_tool(FakeClient(is_error=True), "update", {"id": "1"}))
    record = next(AuditLog(rec.log.path).records())
    assert record["outcome"]["status"] == "reported_failure"


def test_consequence_mapping_and_review_flags_unapproved_high_stakes(tmp_path):
    rec = make(tmp_path, consequence={"pay": "financial"})
    run(rec.call_tool(FakeClient(), "pay", {"amount_cents": 100}))
    run(rec.call_tool(FakeClient(), "lookup", {"id": "1"}))
    pay, lookup = AuditLog(rec.log.path).records()
    assert pay["action"]["consequence"] == "financial"
    assert lookup["action"]["consequence"] == "internal"
    assert "high_stakes_without_approval" in [f.code for f in review(pay)]


def test_unknown_consequence_is_rejected(tmp_path):
    rec = make(tmp_path, consequence="catastrophic")
    with pytest.raises(ValueError):
        run(rec.call_tool(FakeClient(), "update", {"id": "1"}))


def test_edit_after_recording_is_caught(tmp_path):
    rec = make(tmp_path)
    run(rec.call_tool(FakeClient(), "update", {"id": "1"}))
    path = rec.log.path
    path.write_text(path.read_text().replace("mcp.tool.update", "mcp.tool.other"))
    assert not AuditLog(path).verify(rec.head).ok


@pytest.mark.skipif(importlib.util.find_spec("mcp") is None, reason="mcp extra not installed")
def test_with_real_mcp_server(tmp_path):
    from mcp import Client
    from mcp.server.mcpserver import MCPServer

    server = MCPServer("test")

    @server.tool()
    def echo(text: str) -> str:
        return text

    rec = make(tmp_path)

    async def go():
        async with Client(server) as client:
            return await rec.call_tool(client, "echo", {"text": "hi"})

    result = run(go())
    assert not result.is_error
    record = next(AuditLog(rec.log.path).records())
    assert record["outcome"]["status"] == "reported_success"
    assert AuditLog(rec.log.path).verify(rec.head).ok
