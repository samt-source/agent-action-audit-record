# AAAR v1 design

Status: draft, January 2027. Target: v1.0.0 on PyPI by March 30, 2027.

This note says what v1 will do, what it will not do, what it protects against, and how the code will be laid out. It builds on the v0.2 record format and the v0.2.0 package that already exist in this repo.

## Why v1

v0.2 gives you a record format, a review checker and a hash chained log. That's enough for one team to try it by hand. It's not enough for a team to drop it into a running agent. For that, three things are missing:

1. A way to capture records automatically, at the point where an agent calls a tool.
2. A way to send the same facts into the tracing tools teams already use (OpenTelemetry).
3. A clear statement of what the log can and can't prove, backed by tests that try to break it.

v1 adds those three and freezes the record format so others can build on it.

## Scope

### In v1

| Area | What it means |
|---|---|
| Record format 1.0 | The v0.2 format, frozen. Field names stop changing. Later changes only add optional fields. |
| Canonical digest | One documented way to fingerprint a payload, so an approval and an action can be matched. Same rules as v0.2 (sorted keys, no whitespace, UTF-8, no floats for money). |
| Review checks | The v0.2 checks (digest mismatch, approved after action, self approval, expired approval and so on), plus checks for batch approvals. |
| Hash chained log | Append only JSONL, one writer, each entry carries the hash of the one before. Unchanged from v0.2 except for the head anchoring below. |
| Head anchoring | A small, pluggable way to save the latest head hash somewhere the log's writer can't change: a second file, an immutable blob, or a Git commit. |
| Batch approval | One approval covering an ordered list of actions. Each item is released and checked on its own. If the approval is withdrawn or expires midway, the rest are recorded as not released. |
| MCP recorder | Middleware for the official MCP Python SDK that writes a record for each tool call, before and after it runs. |
| OpenTelemetry export | Emits `invoke_agent` and `execute_tool` spans with the record id and entry hash as attributes, and follows the GenAI semantic conventions where they exist. |
| Optional signing | Ed25519 signatures over each entry, for teams that need to show who wrote the log. Off by default. |
| Tamper benchmark | A test suite that attacks the log five ways (edit, delete, reorder, truncate, replay) and reports what was caught and the cost per record. |
| CLI | `aaar digest`, `validate`, `review`, `append`, `verify`, plus `aaar anchor` for saving and checking heads. |
| Docs | Quick start, API reference, this design note and the threat model, published as a small docs site. |

### Not in v1

1. A hosted service. AAAR is a library and a file format.
2. Many writers on one log. One writer per log; run one log per agent or per worker.
3. Deciding whether an action should be allowed. That's the job of a policy engine. AAAR records the decision and checks it against what ran.
4. Storing prompts, tool arguments or personal data. Records carry digests and short summaries. The payload itself stays in the system that owns it.
5. Proving that the outside world changed. "The tool said it worked" and "the work got done" stay separate fields, as in v0.2.
6. Languages other than Python. The format is plain JSON so others can follow, but v1 ships Python only.

## Threat model

### What we protect

1. The integrity of the record history: no one can quietly change, remove or reorder what was recorded.
2. The link between an approval and the action that ran: an approval for one thing can't be used for another.
3. The timing: you can tell whether approval came before the action.

### Who we worry about

| Actor | What they can do |
|---|---|
| A careless or buggy agent | Sends a different payload from the one that was approved; retries without a new approval. |
| An insider with access to the log file | Edits, deletes or reorders lines; cuts entries off the end. |
| An insider who controls the whole log writer | Rewrites the entire file and rebuilds a valid chain. |
| Someone replaying old records | Copies a valid entry or approval into a new place. |

### Threats and what v1 does about them

| Threat | Caught by | Notes |
|---|---|---|
| Payload changed after approval | Digest check in `review` | Fails as `digest_mismatch`. |
| Approval given after the action ran | `performed_at` and `decided_at` check | Fails as `approved_after_action`. |
| Approval reused for a second action | Approval digest plus record id | A reused approval shows the same decision on two records; flagged. |
| Edit, delete or reorder an entry | Hash chain in `verify` | Reports the first broken line. |
| Entries cut from the end | Head anchoring | A shorter chain is still valid on its own; comparing with an anchored head catches it. |
| Whole file rewritten | Head anchoring, optional signing | Without an outside head or a key the writer doesn't hold, this can't be detected. Stated plainly in the docs. |
| Entry replayed into another log | Sequence number and previous hash | The replayed entry won't fit the chain it's copied into. |
| Batch approval withdrawn midway | Per item release check | Remaining items are recorded as not released, never silently skipped. |
| Clock skew between systems | Partly | Times come from the systems that report them. The record says where each time came from; the checker warns on impossible orders but can't fix a wrong clock. |

### Out of scope

A compromised machine that holds both the log and the signing key; side channels; denial of service; deciding whether an approver had the right to approve (the record carries their authority, the reviewer judges it).

## Package layout

```text
agent-action-audit-record/
  src/aaar/
    __init__.py        public API: digest, review, AuditLog, Recorder
    model.py           typed record classes; load and dump to the JSON format
    schema.json        record format 1.0 (JSON Schema)
    digest.py          canonical bytes and sha256 fingerprints
    validate.py        schema validation
    review.py          review checks, returns findings
    log.py             append only hash chained JSONL log
    anchor.py          save and check head hashes (file, blob, git)
    sign.py            optional Ed25519 signing and checking
    batch.py           batch approval: batch digest, per item release, not released records
    recorder/
      __init__.py
      mcp.py           MCP Python SDK middleware
    export/
      __init__.py
      otel.py          OpenTelemetry span export
    cli.py             aaar command
  bench/               tamper benchmark (five attack classes) and results
  tests/               unit tests per module, plus end to end tests
  examples/            sample records and runnable scripts
  docs/                guide, checklist, this design note, threat model, docs site source
  schema/              published copy of the schema
```

Rules for the layout:

1. The core (`model`, `digest`, `validate`, `review`, `log`, `anchor`, `batch`) needs only the standard library and `jsonschema`.
2. Everything that pulls in a bigger dependency sits behind an extra: `pip install agent-action-audit-record[mcp]`, `[otel]`, `[sign]`.
3. The public API stays small. Anything not exported from `__init__.py` can change.
4. Typed classes use the standard library `dataclasses`, not pydantic, to keep the core light.

## Mapping to OpenTelemetry

| AAAR field | OpenTelemetry attribute |
|---|---|
| `actor.id` | `gen_ai.agent.name` (or `gen_ai.agent.id` where available) |
| `action.tool` | `gen_ai.tool.name` |
| `correlation_id` | `gen_ai.conversation.id` |
| `record_id` | `aaar.record.id` |
| log entry hash | `aaar.entry.hash` |
| `oversight.approval` decision | follows the authorization decision event being discussed in the GenAI conventions, once it settles |

The `aaar.*` names are placeholders until the GenAI conventions cover them.

## Milestones

Thirteen weekly milestones, tracked in the GitHub Project for this repo.

| Week | Ends | Goal |
|---|---|---|
| 1 | Jan 3 | This design note and the project board |
| 2 | Jan 10 | Toolchain (uv, ruff, pytest, pre commit, CI); typed model; MCP recorder first cut |
| 3 | Jan 17 | Demo of recording and tamper detection; head anchoring |
| 4 | Jan 24 | OpenTelemetry exporter tested against a local collector |
| 5 | Jan 31 | Tamper benchmark built and run |
| 6 | Feb 7 | v0.3.0 release with changelog and Zenodo DOI; Copilot Studio demo through the recorder |
| 7 | Feb 14 | Container image and a reference deployment with immutable storage |
| 8 | Feb 21 | Batch approval module and checks |
| 9 | Feb 28 | End to end audited agent with a human approval step recorded in the chain |
| 10 | Mar 7 | Format 1.0 freeze; feedback round with early users |
| 11 | Mar 14 | Docs site, PyPI trusted publishing, optional signing, v0.9.0rc1 |
| 12 | Mar 21 | Fixes from the release candidate; threat model review |
| 13 | Mar 30 | v1.0.0 on PyPI, GitHub and Zenodo; v1.1 backlog |

## Open questions

1. Should records carry the full approval, or a reference to an approval stored elsewhere? v0.2 carries it in full; that's simpler to check but repeats data in a batch.
2. Which head anchor should be the default: a second local file is easy, but only an outside store really helps.
3. How closely to follow the GenAI authorization decision event while it's still in review.

Comments are welcome as issues on this repo.
