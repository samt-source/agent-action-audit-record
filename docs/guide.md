# Guide to the Agent Action Audit Record

## The problem in one example

An AI agent or a workflow updates 300 records, sends an email, or issues a refund. Six months later an auditor asks who approved it. The log shows `approved = true`. There's no name, no time, and no way to tell whether that approval was for this change or a different one.

The record in this repo is built so you can answer four questions without chasing anyone down:

1. Who acted, and on whose behalf?
2. What gave them the authority?
3. What did the agent and the approver actually see?
4. Is the approval tied to the action that ran?

## What's in a record

| Section | What it tells you | Main fields |
|---|---|---|
| `action` | What was done | `type`, `target`, `payload_digest`, `performed_at`, `item_count`, `consequence` |
| `requester` | Who it was done for | `id`, `type` |
| `actor` | Who or what did it | `id`, `kind`, `version` |
| `authority` | What allowed it | `basis`, `delegation_chain`, `limits`, `valid_from`, `valid_to` |
| `oversight` | How a person was involved | `mode`, `approval` |
| `outcome` | What was reported afterward | `status`, `items_excepted`, `independent_check` |

Each section also has a `source`, and its `basis` is one of three values:

- `self_reported` means the system is describing itself.
- `observed_by_recorder` means the recording system saw it directly.
- `checked_against_independent_reference` means it was compared with something outside the actor's control.

That's the part I'd point a reviewer to first. The record can't make anything true. What it can do is show how much weight each piece deserves.

## Reviewing a record in five checks

1. Do the fingerprints match? `oversight.approval.approved_payload_digest` should equal `action.payload_digest`. If they don't, the approval was for something else.
2. Did the approval come first? `approval.decided_at` should be earlier than `action.performed_at`. If it's later, someone approved it after the fact.
3. Is the approver a real person? `approver_id` should be one individual who signed in as themselves, not a team inbox or a service account.
4. Was the authority still valid? `action.performed_at` should fall between `authority.valid_from` and `valid_to`, and inside any `limits`.
5. Is the approval scoped and still current? Check that it covered one action or one batch, not everything forever, and that it hadn't expired when the action ran.

## Records that look fine but don't hold up

These are the ones I'd watch for:

- an approval flag with no name or time
- approvals made from shared or service accounts
- someone approving a summary or preview when the actual action was different
- delegations that had already expired or been revoked
- one approval reused for lots of later actions because nobody recorded its scope or expiry
- approvals added after the action already ran
- approval records kept only inside the same platform that did the action

## Example 1: a monthly bulk update

`examples/bulk-update-human-trigger.json` is a made-up version of a pattern I've worked with: a partner sends a monthly file of changes to long-term loan records, and a workflow applies them to the system of record.

The workflow checks the file first, making sure every loan number is there, matches an existing record, and isn't duplicated. Then a named analyst looks over the summary and starts the batch, which is why `oversight.mode` is `human_trigger`. The record keeps a fingerprint of the summary they saw.

The approval is tied to the fingerprint of the exact file that was applied, covers only that batch, and expires the same day. The outcome shows what the workflow reported (307 applied, 5 set aside for a person to handle) and names the independent check, a reconciliation report the next day.

Most of the time savings in a process like this come from clearing out the waste before automating anything: the retyping, the waiting, the same thing being checked over and over. Putting one recorded human decision at the right spot turns out to be both faster and safer than spreading checks across every step.

## Example 2: an AI agent sending an email

`examples/agent-email-pre-approval.json` shows an agent that drafts an email to someone outside the organization. Policy lets the agent write the draft, but a person has to approve sending it. The approval comes from a service outside the agent itself, is tied to the fingerprint of the exact message and recipient, and expires after 30 minutes.

## Limits worth being honest about

- This records and reviews actions. It doesn't enforce anything.
- Fingerprints show whether what was approved matches what ran. They don't show that the approver understood it.
- A signature made with a key outside the agent proves who signed, not that they saw the exact action.
- Records kept by the same system that took the action are weaker than records kept somewhere else.
- Both examples are invented and don't describe any real organization's data.
