# Serving a full prompt with half the experts on each side

Calibration base. Active expert bytes per side 7,835,222,016. Staging 125,411,328 B.
Peak tracked GPU buffers 13,512,629,600 B. Largest sampled process RSS 8,706,629,632 B.
Load through pipeline creation 50.583 s including the first expert audit. Both audits together 13.194 s.

All 64 factual traces and the three restored prefix histories matched their respective references.
Three unmodified continuations matched the original full traces. All three restricted GPU continuations matched the separate masked router including every logit. No speed decision.
