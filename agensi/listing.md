# Agensi listing

Copy for each field of the submission form. Keep links out of every field.

## Skill name

Supplier Quote Checker: No Guessed Costs

## Summary

Compare supplier quotes with a cited source line for every price. Missing costs stay unknown, and you learn exactly which figure would change the winner.

## What it does

- Checks that every price is on the line it cites
- Keeps missing, estimated and conditional costs unknown
- Totals each supplier with exact decimal arithmetic
- States the break-even figure for each gap that matters
- Drafts one question per gap for you to send

## Who it's for

**Procurement managers.** Try: "Compare these four quotes and tell me what is missing."

**Finance approvers.** Try: "Check this recommendation before I sign it off."

**Founders buying software or services.** Try: "Which of these is really cheapest over three years?"

## Full description

An assistant asked to compare quotes can state a figure that is in no document and name a winner the evidence does not support. This skill makes it cite a line for every price and run a checker that rejects anything the line does not state firmly. If a missing cost could change the answer, you get no winner, only the figure that would decide it.

### Known limitations

- Reads text. PDF, Word and spreadsheet quotes must first be extracted by your agent.
- Strict by design: a firm price in an unusual wording may be rejected.
- One currency, and every price must cover the whole term.
- Compares cost only, not quality, tax, payment terms or contract risk.

## Technical details

One Python script, standard library only, Python 3.10 or later. No network access or credentials. Exit codes are 0 for a recommendation, 1 when the evidence does not support one and 2 for unreadable input.

GNU Affero General Public License, version 3 only.

## Compatibility note

Requires Python 3.10+ and an agent that can run terminal commands.
