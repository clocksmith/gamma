# IQ03 GPU replay gate

Development replay of the 48 known v2 records at 9d3f243c9. No new holdout.
Use four archived supports per packet, entry and interior positions only,
original coefficients calibrated with the twelve-term norm at +0.25.
No grid or retuning. Require at least 30/48 exact original-contract answers
combined, no lost base arithmetic controls, and a clean answer of 36 on
the known quote leak for both packets. Report native vs Q16 drift separately.
Require packets under 460 bytes and exact recovery of codes, scales and
FP16 device views plus one reset answer per task. Both standalone undos
must finish under 3000 ms including regeneration and digest verification.
Report resident factor switches separately. Stop before new tasks if any
condition fails. A pass permits further experiments only.

Use the pinned model on Jupiter at zero cloud spend. Interrupt for live
provider activity. Resume the same manifest by reloading a clean session,
retaining every finished answer and checking identical packets across
restarts. Any runtime repair requires a new hash and explicit record.
