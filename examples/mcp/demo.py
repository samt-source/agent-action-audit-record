"""Record MCP tool calls, then show what the log catches.

    pip install ".[mcp]"
    python examples/mcp/demo.py

The agent makes three calls through the recorder: one without approval, one
with a matching approval, and one whose arguments changed after approval (the
recorder refuses that one). Then someone edits the log and verify catches it.
"""
import asyncio
import json
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mcp import Client

from aaar import AuditLog, digest, review
from aaar.recorder import McpRecorder, ToolCallRefused, tool_payload

sys.path.insert(0, str(Path(__file__).parent))
from sample_server import server


def iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds").replace("+00:00", "Z")


async def main() -> None:
    log_path = Path(tempfile.mkdtemp()) / "audit.jsonl"
    self_reported = {"reported_by": "agent runtime", "basis": "self_reported"}
    recorder = McpRecorder(
        log_path,
        actor={"id": "agent:case-assistant", "kind": "ai_agent",
               "version": "demo-1", "source": self_reported},
        requester={"id": "person:caseworker-07", "type": "person", "source": self_reported},
        authority={"basis": "policy:case-updates (agent may update; a person approves notices)",
                   "valid_from": "2026-01-01T00:00:00Z", "valid_to": "2027-12-31T23:59:59Z",
                   "source": {"reported_by": "policy service", "basis": "self_reported"}},
        consequence={"update_record": "regulated_record", "send_notice": "external"},
        server_name="case-records MCP server",
    )

    async with Client(server) as client:
        # 1. A call with no human review.
        await recorder.call_tool(client, "update_record",
                                 {"record_id": "42", "status": "in review"})

        # 2. A person approves exactly this notice, then the agent sends it.
        notice = {"record_id": "42", "message": "Your case is now in review."}
        now = datetime.now(timezone.utc)
        approved = digest(tool_payload("send_notice", notice))
        approval = {
            "approver_id": "person:caseworker-07",
            "authentication": "single sign-on with multi-factor authentication",
            "decision": "approved",
            "decided_at": iso(now - timedelta(seconds=5)),
            "presented_content_digest": approved,
            "approved_payload_digest": approved,
            "scope": "single_action",
            "expires_at": iso(now + timedelta(minutes=30)),
            "source": {"reported_by": "approval service", "basis": "observed_by_recorder"},
        }
        await recorder.call_tool(client, "send_notice", notice, approval=approval)

        # 3. The agent changes the message after approval. The call is refused.
        changed = {"record_id": "42", "message": "Your case was closed."}
        try:
            await recorder.call_tool(client, "send_notice", changed, approval=approval)
        except ToolCallRefused as refused:
            print("Refused:", refused)

    log = AuditLog(log_path)
    check = log.verify(recorder.head)
    print(f"Records written: {check.entries}. Log intact: {check.ok}")
    for record in log.records():
        codes = [f.code for f in review(record)]
        kind, mode = record["action"]["type"], record["oversight"]["mode"]
        print(f"  {kind:<26} {mode:<13} findings: {codes}")

    # Someone edits the first entry after the fact.
    lines = log_path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[0])
    entry["record"]["action"]["target"] = "nothing to see here"
    lines[0] = json.dumps(entry)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    after = log.verify(recorder.head)
    print(f"After an edit: {after.problem}")


if __name__ == "__main__":
    asyncio.run(main())
