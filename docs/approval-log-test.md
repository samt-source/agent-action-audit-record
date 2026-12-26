# Is Your Approval Log Good Enough?

Five yes or no questions for anyone who relies on approval records: auditors, compliance teams and the people who run the automation. You don't need any software.

**How to use it:** pick one approved action from at least three months ago. Answer using only what's in the record. If you have to ask someone, or work it out from another system, the answer is no.

| | Question | Yes means the record shows | Often looks fine, but isn't |
|---|---|---|---|
| 1 | **Who approved it?** | One named person, who signed in as themselves | "Approved" with no name, a team inbox, a shared or service account |
| 2 | **Were they allowed to?** | The policy or role behind the approval, and that it was valid on that date | A job title with no dates, or access that had already ended |
| 3 | **What did they see?** | The content they were shown, or a fingerprint of it | A summary or preview, with no record of what it said |
| 4 | **Is it the same thing that ran?** | Something that ties the approval to the exact file, message or change | An approval and an action linked only by a ticket number or a similar time |
| 5 | **Did they approve it first?** | The approval time and the action time, with the approval earlier and still current | One timestamp for both, or one old approval used again and again |

## What your answers mean

- **Five yes:** a reviewer can follow this approval without calling anyone.
- **No to 1 or 5:** fix these first. You can't show that a person made the decision before the action happened.
- **No to 3 or 4:** you can show that someone approved something, but not that they approved this.
- **No to 2:** you can show who decided, but not that the decision was theirs to make.

Then ask one more thing: **could the system that took the action also change this record?** If so, keep a copy somewhere it can't reach.

## Try it on this record

```text
Change 4471   approved = true   2027-01-05
```

It gets five no's. There's no name, no authority, nothing about what was shown, nothing tying it to the change that ran, and only one date.

## Limits

Five yes answers don't prove the record is true, or that the approver read what was in front of them. They mean there's enough there to check.

## Fixing the gaps

The [record format](../README.md) in this repo has a field for each question. The [guide](guide.md) explains how to review one.

Did one of these questions not fit how your team works? [Open an issue](https://github.com/samt-source/agent-action-audit-record/issues) and tell me what your auditor would ask instead.

Free to share and adapt with credit, under CC BY 4.0.
