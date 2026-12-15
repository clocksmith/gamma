# Two different baseline readers

The [first public auditor](audit_bursts.py) stopped at `ValueError: base`. That failure stands. The [committed generation hashes](https://github.com/clocksmith/gamma/commit/c7515c1dfb5075e17d3b09e7923ae9d8955b969b), private generations, [grades](head-session/grades.json), timing windows and threshold are unchanged.

I imported the exact reference score digest from [the rank study](../slot_calls/fit_calls.py). That study used its own projection reader. These turns and [the previous service replay](../phase_service/phase_session.py) both use the direct [two-byte reader](../two_byte/read_sites.py). At the same checkpoint all 16 top decisions agree, but the YES and NO logits differ from the rank reader by up to 0.00001145 and 0.00002003 respectively. This comparison does not isolate the numerical cause.

The [corrected recount](recount.py) first requires the archived rejection. It then checks the full checkpoint and compares the unedited opening and closing scores against the previous two-byte replay. Its [closing file](../phase_service/phase-session/closing.json) was pinned by [admission](admission.json) in [61c499571](https://github.com/clocksmith/gamma/commit/61c49957140fc18a8a75eb10072132107e5f5f04) before timing. Both sets of scores, both digests and all top decisions match exactly. No tolerance is applied. Only the expected reader digest in the verifier is changed for the recount. The tests include a changed start and end that agree with each other but disagree with the admitted reader.

This is a disclosed correction after the run. Use the recount as a development measurement. The original evaluator did not pass as written.
