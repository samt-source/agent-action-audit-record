"""A tiny MCP server with two made-up tools, for the recorder demo.

Run it on its own with:  python examples/mcp/sample_server.py
"""
from mcp.server.mcpserver import MCPServer

server = MCPServer("case-records")
_records: dict[str, str] = {"42": "open"}


@server.tool()
def update_record(record_id: str, status: str) -> str:
    """Change the status of a case record."""
    if record_id not in _records:
        raise ValueError(f"no record {record_id}")
    _records[record_id] = status
    return f"record {record_id} is now {status}"


@server.tool()
def send_notice(record_id: str, message: str) -> str:
    """Send a notice to the person named on a case record."""
    return f"notice queued for record {record_id} ({len(message)} characters)"


if __name__ == "__main__":
    server.run()
