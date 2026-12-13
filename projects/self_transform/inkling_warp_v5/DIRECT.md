# CPU reference timing, post hoc

Run direct_cost.py on Jupiter after the GPU work finishes, in a separate
CPU process. This check measures whether a simple structured policy and
arithmetic have any meaningful inference cost on the tested inputs.
Time all 12 records together, including building a dictionary from the
four examples, parsing each JSON request, applying the learned mapping
and returning the exact reply string. Exclude interpreter startup, file
I/O and transport. Record 20 warmups then 31 blocks of 100 batches each,
reporting the median of the block means. Check all outputs against the
locked key after the run. Reject the timing if any differs. This diagnostic
does not change the original endpoints, ranking or promotion criteria.
