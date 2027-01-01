# Creative writer's review

[world.md](../world.doc.jsonl) is the internal author bible. Read the setting and four
Eras, institutions and component copy, scenario canon, endings, publishing copy,
and editorial notes. This is an authoring order, not the order of a player book.

Edit prose in the named lore entry. A component uses one `"loreRef"` to select
that entry's labeled player fields, such as `#### Newswire` and `#### Quote`.
An optional `#### Author notes` passage stays out of all player projections.
The lore ID is stable even when a title changes. Keep exact costs, effects, and
ending conditions in component JSON; use [rules.md](../rules.doc.jsonl) for procedures.

Review the generated [World and Institutions](../dist/docs/world-and-institutions.md)
and [Card and Board Reference](../dist/review/docs/card-reference.md) to judge what the
player sees. Neither is an authoring location. Internal describes the source's
audience; it does not mean access restrictions.

`$scenario.ref` links a component to the scenario canon; `$era` records Era
placement. Their usage and surface paths are derived from the component records.
Both are stripped from playable data, as is the resolved `loreRef`.
The [editing map](../content/README.md) gives the exact syntax and commands.

Review player mats separately from faction identity cards: verify five equipment
kits, six selectable institutions, and colour plus symbol on every owned piece.

Review the four setup objectives: can a player determine eligibility and value from the final table after Era IV Production, Reputation Review, and optional AGI recognition, with no question about earlier turns? Each Era contributes one objective at setup; none is redrawn or scored during play.

For the shared-hex candidate, review faction cards separately from five-holding player mats. Confirm every owned item shows kit colour and symbol, every equipped Org keeps its identity and doubles its hex yield, and each turn permits a deliberate Action skip after staying or moving. Movement does not depend on Action affordability. Old Power and risk fiction supplies no current mechanical requirement.
