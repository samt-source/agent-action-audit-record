"""An agent drafts an email, someone approves it, and we keep the record.

It's all made up and nothing gets sent. Run: python quickstart.py
"""
import json
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from aaar import AuditLog, digest, review


def stamp(t):
    return t.isoformat().replace("+00:00", "Z")


now = datetime.now(timezone.utc)
runtime = {"reported_by": "agent runtime", "basis": "self_reported"}

# 1. The agent drafts an email. This is exactly what would go out.
email = {"to": "client@example.org", "subject": "Your request",
         "body": "Your documents were received."}

# 2. Someone reads it and says yes. We keep a fingerprint of what they saw.
approval = {
    "approver_id": "person:caseworker-07",
    "authentication": "single sign-on with multi-factor authentication",
    "decision": "approved",
    "decided_at": stamp(now - timedelta(minutes=1)),
    "presented_content_digest": digest(email),
    "approved_payload_digest": digest(email),
    "scope": "single_action",
    "expires_at": stamp(now + timedelta(minutes=30)),
    "source": {"reported_by": "approval service", "basis": "observed_by_recorder"},
}

# 3. You'd send the email here, then write the record.
started = stamp(datetime.now(timezone.utc))
record = {
    "record_version": "0.2",
    "record_id": "quickstart-0001",
    "recorded_at": stamp(datetime.now(timezone.utc)),
    "action": {"type": "email.send", "target": "external recipient",
               "payload_digest": digest(email),
               "performed_at": started,
               "consequence": "external"},
    "requester": {"id": "person:caseworker-07", "type": "person", "source": runtime},
    "actor": {"id": "agent:case-assistant", "kind": "ai_agent",
              "version": "1.0", "source": runtime},
    "authority": {"basis": "policy:external-correspondence",
                  "valid_from": "2026-01-01T00:00:00Z",
                  "valid_to": stamp(now + timedelta(days=90)), "source": runtime},
    "oversight": {"mode": "pre_approval", "approval": approval},
    "outcome": {"status": "reported_success", "reported_by": "mail gateway",
                "source": {"reported_by": "mail gateway", "basis": "self_reported"}},
}
print("Findings on the honest record:", review(record))

# 4. Now say the agent swapped the recipient after the approval.
changed = json.loads(json.dumps(record))
changed["action"]["payload_digest"] = digest({**email, "to": "someone@else.example"})
print("Findings on the changed email:", [f.code for f in review(changed)])

# 5. Save the record, then tamper with the log.
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "audit.jsonl"
    log = AuditLog(path)
    log.append(record)
    print("Log intact:", log.verify().ok)
    path.write_text(path.read_text("utf-8").replace("caseworker-07", "caseworker-99"),
                    encoding="utf-8")
    print("After an edit:", log.verify().problem)
