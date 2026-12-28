# Design system

## Direction: quiet paper

Warm grey ground, off-white rounded cards, black type, monospaced figures and one ultramarine accent for actions. Green, amber and red are reserved for what a figure is allowed to claim. The look follows the public descriptions of the free Uberdesigner templates paper-widgets and pdf-parse; no template code or assets were copied.

| Token | Light | Dark | Meaning |
| --- | --- | --- | --- |
| paper | #e7e5e0 | #171614 | Page |
| sheet | #f8f7f4 | #22211d | Cards |
| ink | #141416 | #f1efea | Text |
| graphite | #57544d | #aba79e | Secondary text |
| accent | #2b36ff | #a0a8ff | Actions, break-even line, cited passages |
| proof | #1b6249 | #5fbf98 | Cited and complete; verified |
| caution | #854c05 | #e0a458 | Rests on an assumption or estimate |
| hold | #963030 | #e58a84 | Unknown, conflicting or blocked |

Type: Geist and Geist Mono (variable, OFL), tabular figures throughout, from 15 px. Sentence case everywhere, no all-caps labels.

## Layout

Inside a purchase the menu has five steps: Request, Agent run, Decision, Clarify and approve, Reliability. Other screens sit under their step. The Decision screen shows the verdict with the break-even rail, then costs, with checks and agent activity closed until opened.

## The signature element

The break-even rail on the Decision screen: a line from £0 to twice the threshold, green where the incomplete supplier wins and red where its rival wins, an ultramarine mark at the break-even figure and a pin that follows the value a judge types or slides. It is the one place with motion (the pin glides; reduced motion turns it off).

## Components

Verdict block (state stamp, one-sentence recommendation, explanation, next action); cost ledger (categories by supplier, every figure a button to its evidence, winner column tinted); evidence drawer (quote, location, gate result, PDF page with the cited line outlined, or surrounding passages for spreadsheets and Word); state stamps; notices; ruled lists.

## Quality checks run

Playwright checks every screen at 1440, 768 and Pixel 7 widths for horizontal overflow and checks visible keyboard focus. Dark mode was reviewed by screenshot. A test (tests/python/test_ui_contrast.py) checks that text colours reach 4.5:1 on the page, cards and state washes in both themes. A visual-regression baseline is kept for the sign-in page.
