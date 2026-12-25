# Where to Put Human Review: A Checklist

Use this when you're designing or reviewing a workflow or AI agent that takes actions with real consequences. The idea comes from lean thinking: human review should go where it actually lowers risk, not get sprinkled across every step.

## 1. Map the process before automating it

- [ ] Write down every step, from what kicks things off (a file arrives, someone makes a request) to the final effect.
- [ ] Mark each step as either "changes the outcome" or "just moves information, waits, or re-checks."
- [ ] Note where mistakes get in today, like retyping, copy and paste, or unclear inputs.
- [ ] Fix or remove the wasteful steps first. If you automate a wasteful process, you just get waste faster.

## 2. Sort each action by what's at stake

| What's at stake | Examples | Usual level of review |
|---|---|---|
| none | Read-only lookups, drafts nobody sends | No approval; just record it |
| internal | Internal status changes, notes to staff | Spot-check afterward |
| external | Emails or messages to people outside | Approve the exact content first |
| financial | Payments, refunds, fee changes | Approve first, with value limits |
| regulated_record | Changes to official records, bulk updates | Person starts it after validation, or approves first |

- [ ] Every kind of action in the workflow has a category.
- [ ] If anything runs with no review at all, there's a written reason why.

## 3. Pick the review point on purpose

- [ ] Inputs get validated before the person reviews, so they see a short list of problems, not raw data.
- [ ] The review happens right before the high-stakes step.
- [ ] The reviewer sees what's actually about to happen (counts, targets, exceptions), and the record keeps a fingerprint of what they saw.
- [ ] The approval is tied to the exact data being used (`approved_payload_digest` matches `action.payload_digest`).
- [ ] The approval says what it covers (one action, one batch, or a class of actions) and when it expires.

## 4. Make it one person's decision

- [ ] The approver is a specific person who signed in as themselves, not a shared inbox or service account.
- [ ] Their authority is recorded, with a reference to the policy or delegation and its dates.
- [ ] The approval time comes from a system other than the agent, and it's before the action.

## 5. Deal with exceptions out loud

- [ ] Anything the automation can't handle gets set aside with a reason, not skipped quietly or retried forever.
- [ ] Someone owns the exception list and has a deadline to clear it.
- [ ] The number of exceptions goes in the outcome.

## 6. Don't overstate the result

- [ ] If a system reports success, record it as `reported_success`. It isn't proof the work got done.
- [ ] When the result really matters, describe an independent check, like a reconciliation report.

## 7. Keep the evidence somewhere else

- [ ] Audit records are stored outside the platform that took the action, or copied there quickly.
- [ ] Each part of the record says where its information came from: the system itself, the recorder, or an independent check.
