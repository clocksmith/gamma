# Keep provider windows outside the warm trials

[Before the first launch](WARM.md), inspection of the old device counters identified activity in two full-input requests. Use the same [exclusion interval](WINDOW.md) as the serial versus packed trials, ahead of each new measured request. Calls already in progress finish normally. Check the guard before and after waiting. A pause has no dependence on a score, observed speed or the name of an arm. The actual device counters on every request still govern qualification. No replacement requests, changes to the order, extension of the 90 minute wall limit or changes in scoring.

After the ordinary WARM build, run python3 -B gpu/warm_window.py PATH/doppler and compare with gpu/WARM-WINDOW.sha256. Launch warm-window-guard.mjs for both the check and full measurement. Report logged pauses separately. Waiting and readmission can affect subsequent device speed.
