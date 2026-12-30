# Agent Action Audit Record (AAAR)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25644347.svg)](https://doi.org/10.5281/zenodo.25644347)

A simple record format, plus a review checklist, for the moments when an AI agent or an automated workflow actually does something: updates a record, sends a message, moves money.

Status: the record format is v0.2 and the Python package is v0.2.0. It's still a first draft, and I'd welcome comments.

![AAAR demo: a changed call is refused, and an edited log is caught](docs/media/aaar-demo.gif)

*Output of `python examples/mcp/demo.py`: the recorder refuses a call whose arguments changed after approval, and `verify` catches an edit to the log.*

Watch the 2 minute demo with narration: [AAAR on YouTube](https://www.youtube.com/watch?v=DjnDRyvqMIc)

## Why I made this

I've spent years building automation for public-sector and regulated organizations. The automation part is rarely what goes wrong. What goes wrong is the record afterward. Months later someone asks who approved a change, and the log says `approved = true` with no name, no time, and nothing tying it to the change that actually ran.

When an agent takes a consequential action, you should be able to answer four questions from the record alone:

1. Who acted, and on whose behalf?
2. What gave them the authority?
3. What did the agent, and the person who approved it, actually see?
4. Is the approval tied to the exact action that ran?

AAAR is my attempt at the smallest record that answers those four. Each part of the record also says where its information came from, so a reviewer can tell "the system says so" apart from something that was checked independently.

## What's here

| Path | What it is |
|---|---|
| `schema/agent-action-audit-record.schema.json` | The record format, as a JSON Schema |
| `examples/` | Two made-up records: a bulk update a person triggers, and an AI agent sending an email after approval |
| `src/aaar/` | A small Python package that checks records, reviews them and keeps them in a log, plus an MCP recorder |
| `examples/mcp/` | A sample MCP server and a demo of the recorder |
| [`docs/approval-log-test.md`](docs/approval-log-test.md) | A one-page test for the approval records you already have |
| [`docs/design.md`](docs/design.md) | The v1 plan: scope, threat model, package layout and milestones |
| `docs/guide.md` | How to read and review a record, the weak records I see most often, and the limits of the approach |
| `docs/oversight-checklist.md` | A checklist for deciding where human review belongs, based on lean thinking |

## What changed in v0.2

Every record now has `action.performed_at`, the time the action started. In v0.1 you only had the time the record was written, so an approval given after the action but before the record could slip through. To update a v0.1 record, add that field and set `record_version` to `0.2`. Use `null` only if the action never ran.

## The ideas behind it

Tie every approval to the exact action. The approval stores a fingerprint (hash) of what it covers, and you compare that with the fingerprint of what ran.

Keep a record of what the approver was shown. In my experience most disputes come from a gap between what someone saw and what actually happened.

Approvals belong to people, not shared accounts. Record who approved, how they signed in, and what gave them the authority, including when that authority expires.

Say where each piece of information came from. Was it the system describing itself, something the recording system saw directly, or something checked against an outside reference?

Don't overstate the outcome. "The tool reported success" isn't the same as "the work got done," so the record keeps them apart.

Put human review where it counts. Clear out the waste first, validate the inputs, then have one recorded human decision right before the high-stakes step, instead of scattering checks everywhere.

## Quick start (Python 3.10 or later)

![Terminal recording: a record is validated, reviewed and added to the log. After someone edits the approver in the log, aaar verify reports that line 1 was changed.](docs/demo/quickstart.gif)

The recording shows real output. The commands are in [`docs/demo/demo.sh`](docs/demo/demo.sh).

```bash
git clone https://github.com/samt-source/agent-action-audit-record.git
cd agent-action-audit-record
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install .
python examples/python/quickstart.py
```

It makes up an email that someone approved and writes the record for it. Then it breaks things twice: first the email changes after the approval, then someone edits the log. Here's what you should see:

```text
Findings on the honest record: []
Findings on the changed email: ['digest_mismatch']
Log intact: True
After an edit: line 1 was changed after it was written
```

To use it in your own code:

```python
from aaar import AuditLog, digest, review

digest(payload)                        # goes in both the approval and the action
review(record)                         # runs the checks from docs/guide.md
head = AuditLog("audit.jsonl").append(record)   # save `head` somewhere else
```

Or skip the code and use the command line:

```bash
aaar validate examples/*.json
aaar review examples/*.json
aaar append audit.jsonl examples/agent-email-pre-approval.json
aaar verify audit.jsonl --head sha256:...
```

Each log entry carries the hash of the one before it, so you'll notice if someone edits an entry, deletes one from the middle or changes the order. It won't catch everything. If someone can rewrite the whole file, they can redo the hashes too, and if they chop entries off the end, what's left still looks fine. That's why `append` gives you the latest hash. Keep it somewhere the person or system writing the log can't touch, and pass it to `verify` later.

## Recording MCP tool calls automatically

If your agent calls tools through the Model Context Protocol (MCP), the recorder writes a record for every call, so you don't have to build records by hand.

```bash
pip install ".[mcp]"
python examples/mcp/demo.py
```

The demo runs three calls against a small sample server. One has no human review, one has a matching approval, and one changes its arguments after approval, which the recorder refuses before it reaches the server. Then it edits the log and shows that verify catches it:

```text
Refused: approval does not cover this call to 'send_notice': the arguments differ from what was approved
Records written: 2. Log intact: True
  mcp.tool.update_record     none          findings: ['high_stakes_without_approval']
  mcp.tool.send_notice       pre_approval  findings: []
After an edit: line 1 was changed after it was written
```

In your own code:

```python
from aaar.recorder import McpRecorder

recorder = McpRecorder("audit.jsonl", actor=actor, requester=requester, authority=authority)
async with Client(server) as client:
    await recorder.call_tool(client, "update_record", {"record_id": "42", "status": "closed"})
```

The recorder sits on the client side and works with the MCP Python SDK's `Client` or `ClientSession`. It records what the client saw; it can't confirm that the server did what it reported.

## Development

```
uv sync --all-extras      # install with dev and MCP extras
uv run pytest             # run the tests
uvx ruff check .          # lint
uvx pre-commit install    # run the checks on every commit
```

CI runs the lint and the tests on Python 3.10 and 3.13 for every push and pull request.

## What it doesn't do

It's a way to record and review actions. It doesn't enforce anything, it can't make a field true, and on its own it doesn't stop anyone from editing records after the fact. There's more on this in `docs/guide.md`. Both examples are invented and don't describe any real organization.

## Related work

This is an independent project. It's meant to sit alongside community efforts like the OWASP Agentic Evidence project and IEEE standards work on AI agent governance, but it isn't part of them and doesn't speak for either.

## Citing and license

Citation details are in `CITATION.cff`. The archived v0.2.0 release is at https://doi.org/10.5281/zenodo.25644347. The work is licensed under CC BY 4.0 (see `LICENSE`), so you can use and adapt it as long as you give credit. The Python code in `src/`, `tests/` and `examples/python/` is under the MIT license (see `LICENSE-CODE`).

## About me

Sam Timothy, Sysfleet Consulting LLC. ORCID [0009-0007-2851-9401](https://orcid.org/0009-0007-2851-9401). Issues and suggestions are welcome.
