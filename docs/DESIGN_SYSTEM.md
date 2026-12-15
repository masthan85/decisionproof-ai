# Design system

## Relationship to the author's private design system

The author's private design-system repository was inspected at the start of the build. It has no open-source licence of its own, and its NOTICE lists third-party sources with their own terms. To keep this public repository free of private or restricted material, **no code, styles, tokens or assets were copied from it**. What was used is its process: its frontend design route, its engineering and accessibility checklist (360, 768 and 1440 px, light and dark, keyboard, reduced motion), its rule that demo data stays clearly labelled, and its requirement for a privacy review and a security pass. The private repository was not modified.

## Direction: an assay ledger

Procurement decisions are audited, so the interface borrows from the assay office and the ledger: quiet paper, dark ink, ruled tables and a hallmark. Colour is reserved for what a figure is allowed to claim, never for decoration.

| Token | Light | Dark | Meaning |
| --- | --- | --- | --- |
| paper | #f2f4f1 | #12171d | Page |
| sheet | #ffffff | #1a2028 | Surfaces |
| ink | #1b2430 | #e8ece8 | Text |
| graphite | #56606d | #a3adb8 | Secondary text |
| proof | #1d6a50 | #5fbf98 | Cited and complete; verified |
| caution | #9a5807 | #e0a458 | Rests on an assumption or estimate |
| hold | #9c3535 | #e58a84 | Unknown, conflicting or blocked |
| mark | #2c4ea0 | #8ea8f0 | Break-even line and cited passages |

Type: Public Sans (variable, OFL), one family, tabular figures throughout, scale 1.25 from 15 px. Sentence case everywhere, no all-caps labels.

## The signature element

The break-even rail on the Decision screen: a line from £0 to twice the threshold, green where the incomplete supplier wins and red where its rival wins, a blue mark at the break-even figure and a pin that follows the value a judge types or slides. It is the one place with motion (the pin glides; reduced motion turns it off).

## Components

Verdict block (state stamp, one-sentence recommendation, explanation, next action); cost ledger (categories by supplier, every figure a button to its evidence, winner column tinted); evidence drawer (quote, location, gate result, PDF page with the cited line outlined, or surrounding passages for spreadsheets and Word); state stamps; notices; ruled lists.

## Quality checks run

Playwright checks every screen at 1440, 768 and Pixel 7 widths for horizontal overflow and checks visible keyboard focus. Dark mode was reviewed by screenshot. Contrast of state colours on their washes was chosen for at least 4.5:1 but was not measured with a tool.
