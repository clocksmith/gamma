# Measuring review in parallel agent work: methods reference

This directory publishes the normalization and rejection-screening rules,
a matching specification, and a synthetic fixture. It contains no conversation
material, event IDs, record-level extracts, or real-world adjudications. A
synthetic pass checks the implementation contracts below; it does not reproduce
an empirical rejection rate or a human decision.

## Extracts and matching

- Form the event key from client, session, timestamp in milliseconds, recorded
  role, and a SHA-256 digest of UTF-8 text after splitting on whitespace and
  joining with one ASCII space. Do not lowercase, strip punctuation, or apply
  Unicode normalization. Identical keys collapse. Keys need not correspond
  one-to-one with real conversational events.
- Identify assistant reports by the delivery-word rule. Resolve candidate
  revision mentions against the pinned mainline Git histories. Keep a report
  only when exactly one resolved revision falls within the timing tolerance:
  2 minutes before through 3 days after its Git committer time, inclusive.
  This is a matching tolerance, not a measurement of clock drift.
- Keep the first qualifying report per client/session/revision. For each
  retained report, inspect subsequent user-role events in that same session,
  up to 6 hours and before the next retained report for a different revision.
  A user-role event is not necessarily a human-authored decision.
- The full case-insensitive rejection phrase rule is in [methods.py](methods.py).
  A match only flags a candidate. Review attribution and context separately:
  did the owner make the statement, and did it concern the exact reported
  artifact? A pasted quotation, exact revision mention, or discussion of a
  different task does not establish rejection. Auditing positives alone cannot
  estimate recall or the underlying rejection rate.

## Prospective scoring

Record the assignment ID, artifact version, rubric ID, and owner disposition
separately. Pause the active-review timer for queue waiting and unrelated
work. A review switch is a transition between assignment IDs; resumption is
measured from opening the next review item to the first logged evaluation
action (for example, recording a check result, criterion judgment, or review
comment). Opening a file is not itself a decision. At the deadline, freeze one
version per assignment and score all assessable versions against a rubric
recorded before exposure. Record later criteria separately. A returned or
rejected artifact may still be assessable; an assignment with no assessable
artifact contributes no completion.

## Synthetic check

From this directory, run:

    python3 -B -m unittest -v test_methods.py

The fixture checks whitespace normalization and key sensitivity, both matching
time boundaries, and why phrase matching cannot distinguish a direct objection
from pasted material. It is not a replay of the private research records.
