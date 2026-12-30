"""Record every MCP tool call as an audit record.

Wrap the client an agent uses to call tools. Each call through the recorder
writes one record to an AuditLog: who asked, which agent acted, the tool and a
fingerprint of its arguments, when it ran, any approval, and what the server
reported back.

    recorder = McpRecorder("audit.jsonl", actor=..., requester=..., authority=...)
    async with Client(server) as client:
        result = await recorder.call_tool(client, "update_record", {"id": "42"})

The recorder works with any object that has an async ``call_tool(name,
arguments)`` method, so it fits the MCP Python SDK's ``Client`` and
``ClientSession`` without depending on either. It records what it sees at the
client. It cannot tell whether the server did what it reported.

If an approval is passed and its ``approved_payload_digest`` does not match the
call, the recorder refuses the call before it reaches the server and records
nothing as performed. Use ``tool_payload`` to compute the digest an approver
should sign off on.
"""
from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from os import PathLike
from typing import Any, Protocol

from ..digest import digest
from ..log import AuditLog

_CONSEQUENCES = ("none", "internal", "external", "financial", "regulated_record")


class ToolCaller(Protocol):
    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None,
                        *args: Any, **kwargs: Any) -> Any: ...


class ToolCallRefused(Exception):
    """The call did not match its approval, so it was not sent."""


def tool_payload(name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    """The exact value that is fingerprinted for a tool call."""
    return {"tool": name, "arguments": arguments or {}}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class McpRecorder:
    """Write one audit record per MCP tool call.

    actor, requester and authority are the record sections from the AAAR
    format. They describe the agent, the person or service it acts for, and
    what lets it act. ``consequence`` is either one category for every tool or
    a mapping from tool name to category; tools not in the mapping are
    recorded as ``internal``.
    """

    def __init__(self, log: AuditLog | str | PathLike[str], *,
                 actor: dict[str, Any], requester: dict[str, Any],
                 authority: dict[str, Any],
                 consequence: str | dict[str, str] = "internal",
                 server_name: str = "MCP server",
                 justification_if_none: str = "Tool call recorded without human review",
                 clock: Callable[[], str] = _now):
        self.log = log if isinstance(log, AuditLog) else AuditLog(log)
        self.actor, self.requester, self.authority = actor, requester, authority
        self.consequence = consequence
        self.server_name = server_name
        self.justification = justification_if_none
        self.clock = clock
        self.head: str | None = None  # latest head hash; save it outside the log

    def _consequence(self, name: str) -> str:
        value = (self.consequence if isinstance(self.consequence, str)
                 else self.consequence.get(name, "internal"))
        if value not in _CONSEQUENCES:
            raise ValueError(f"unknown consequence {value!r}")
        return value

    async def call_tool(self, client: ToolCaller, name: str,
                        arguments: dict[str, Any] | None = None, *,
                        approval: dict[str, Any] | None = None,
                        target: str | None = None,
                        correlation_id: str | None = None,
                        **kwargs: Any) -> Any:
        """Call a tool through ``client`` and record it.

        Extra keyword arguments go to ``client.call_tool`` unchanged. If the
        call raises, the failure is recorded and the error is raised again.
        """
        payload_digest = digest(tool_payload(name, arguments))
        if approval is not None and approval.get("approved_payload_digest") != payload_digest:
            raise ToolCallRefused(
                f"approval does not cover this call to {name!r}: "
                "the arguments differ from what was approved")

        performed_at = self.clock()
        try:
            result = await client.call_tool(name, arguments, **kwargs)
        except Exception as error:
            self._write(name, payload_digest, performed_at, approval, target,
                        correlation_id, "reported_failure",
                        f"client error: {type(error).__name__}")
            raise
        is_error = bool(getattr(result, "is_error", None) or getattr(result, "isError", None))
        self._write(name, payload_digest, performed_at, approval, target, correlation_id,
                    "reported_failure" if is_error else "reported_success", self.server_name)
        return result

    def _write(self, name: str, payload_digest: str, performed_at: str,
               approval: dict[str, Any] | None, target: str | None,
               correlation_id: str | None, status: str, reported_by: str) -> None:
        if approval is not None:
            oversight: dict[str, Any] = {"mode": "pre_approval", "approval": approval}
        else:
            oversight = {"mode": "none", "justification_if_none": self.justification}
        record: dict[str, Any] = {
            "record_version": "0.2",
            "record_id": f"aaar-{uuid.uuid4()}",
            "recorded_at": self.clock(),
            "action": {
                "type": f"mcp.tool.{name}",
                "target": target or f"{self.server_name}: {name}",
                "payload_digest": payload_digest,
                "performed_at": performed_at,
                "consequence": self._consequence(name),
            },
            "requester": self.requester,
            "actor": self.actor,
            "authority": self.authority,
            "oversight": oversight,
            "outcome": {
                "status": status,
                "reported_by": reported_by,
                "source": {"reported_by": reported_by, "basis": "self_reported"},
            },
        }
        if correlation_id:
            record["correlation_id"] = correlation_id
        self.head = self.log.append(record)
