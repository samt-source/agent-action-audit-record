# Agent Action Audit Record (AAAR)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25638603.svg)](https://doi.org/10.5281/zenodo.25638603)

A simple record format, plus a review checklist, for the moments when an AI agent or an automated workflow actually does something: updates a record, sends a message, moves money.

Status: v0.1. It's a first draft and I'd welcome comments.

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
| `docs/guide.md` | How to read and review a record, the weak records I see most often, and the limits of the approach |
| `docs/oversight-checklist.md` | A checklist for deciding where human review belongs, based on lean thinking |

## The ideas behind it

Tie every approval to the exact action. The approval stores a fingerprint (hash) of what it covers, and you compare that with the fingerprint of what ran.

Keep a record of what the approver was shown. In my experience most disputes come from a gap between what someone saw and what actually happened.

Approvals belong to people, not shared accounts. Record who approved, how they signed in, and what gave them the authority, including when that authority expires.

Say where each piece of information came from. Was it the system describing itself, something the recording system saw directly, or something checked against an outside reference?

Don't overstate the outcome. "The tool reported success" isn't the same as "the work got done," so the record keeps them apart.

Put human review where it counts. Clear out the waste first, validate the inputs, then have one recorded human decision right before the high-stakes step, instead of scattering checks everywhere.

## Checking a record against the schema

```bash
pip install jsonschema
python -c "import json,jsonschema; s=json.load(open('schema/agent-action-audit-record.schema.json')); jsonschema.validate(json.load(open('examples/bulk-update-human-trigger.json')), s); print('valid')"
```

## What it doesn't do

It's a way to record and review actions. It doesn't enforce anything, it can't make a field true, and on its own it doesn't stop anyone from editing records after the fact. There's more on this in `docs/guide.md`. Both examples are invented and don't describe any real organization.

## Related work

This is my own practitioner work. It's meant to sit alongside community efforts like the OWASP Agentic Evidence project and IEEE standards work on AI agent governance, but it's independent of them and doesn't speak for either.

## Citing and license

Citation details are in `CITATION.cff`. The archived v0.1 release is at https://doi.org/10.5281/zenodo.25638603. The work is licensed under CC BY 4.0 (see `LICENSE`), so you can use and adapt it as long as you give credit.

## About me

Sam Timothy, Sysfleet Consulting LLC. ORCID [0009-0007-2851-9401](https://orcid.org/0009-0007-2851-9401). Issues and suggestions are welcome.
