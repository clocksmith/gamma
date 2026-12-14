# Check of the four control implementations

The Mac check passed for all 16 masks in each implementation. The three ordinary FP16 methods produced identical matrix bytes, including when H was removed from HCV and C and V remained. Both linked data streams were included in their respective hashes. The other implementation used its previously recorded altered FP16 targets. Every run returned the original BF16 projections. The test used one arm64 CPU thread and eight changes per method. The 100-change paired criterion applies separately on the serving CPU.

| Operation | Extra clean bytes | Stream banks in bytes | Median change in ms | Last return in ms |
|:--|--:|--:|--:|--:|
| Backed, idle by pointer | 42,467,328 | 0 | 24.198 | 0.013 |
| Backed, also rehash idle | 42,467,328 | 0 | 24.471 | 14.692 |
| Sparse corrections | 0 | 308,736 | 54.442 | 22.140 |
| Packed index | 0 | 49,248 | 81.986 | 42.799 |
| Embedded bits | 0 | 0 | 82.756 | 43.249 |

Each method has one live array of 42,467,328 bytes and 1,032,192 factor bytes before the extra storage in the table. Neither the fastest sample nor this short median is a six-thread result. The [machine-readable recount](checked-mac.json) also charges numeric workspace, commitments, registration and peak process memory. The packed stream reserves more memory than its contents, and sparse corrections exchange space for less work. Removing the extra array alone does not recover the pointer return's latency.

The validation code distinguishes the source-check clock from whether it actually requested a hash. The original timer can report a positive subinterval for skipping the check. The caller's total includes that overhead. No elapsed time is removed.
