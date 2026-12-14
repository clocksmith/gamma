# Reusing three constant bits in the deployed output words

The reference checked all 147,456 BF16 words. The original and final 921,867,264 bytes of the complete language head have the same SHA-256. Every transition compared both its input and output state with a separate reference. Decoding checks compare every FP32 coefficient and recover each active program body. No prompts, logits or model timings enter this study.

| Method | Installs | Removals | Read checks | ABC to BC | Under 5 ms | Under 20 ms |
|---|---:|---:|---:|---:|---:|---:|
| Interleaved bits | 50 | 50 | 180 | 10 | 100 | 100 |
| Packed bytes | 50 | 50 | 180 | 10 | 100 | 100 |
| Separate packets | 50 | 50 | 180 | 10 | 100 | 100 |

The first two methods discard the installed file. The third stores live byte strings, validates on installation and deletes a reference on removal. It makes no writes to the weights and pays no per-transition head hash. All three read the same files on demand. This is a warm file-system measurement.

## Timed operations, milliseconds

| Method | Operation | Median | p90 | p99 | Maximum |
|---|---|---:|---:|---:|---:|
| Interleaved bits | Whole change | 0.28308 | 0.31878 | 0.34040 | 0.34635 |
| Interleaved bits | Install | 0.31466 | 0.32380 | 0.34635 | 0.34635 |
| Interleaved bits | Removal | 0.25383 | 0.25612 | 0.25738 | 0.25738 |
| Interleaved bits | ABC to BC | 0.25407 | 0.25516 | 0.25552 | 0.25552 |
| Interleaved bits | Read and validate or no file | 0.01098 | 0.02823 | 0.04668 | 0.04786 |
| Interleaved bits | Source hash | 0.12462 | 0.12613 | 0.12718 | 0.12865 |
| Interleaved bits | Commit | 0.02285 | 0.04072 | 0.04238 | 0.04995 |
| Interleaved bits | Destination hash | 0.12418 | 0.12566 | 0.12642 | 0.12686 |
| Packed bytes | Whole change | 0.28579 | 0.32608 | 0.35873 | 0.37316 |
| Packed bytes | Install | 0.28918 | 0.35086 | 0.37316 | 0.37316 |
| Packed bytes | Removal | 0.25487 | 0.32216 | 0.32608 | 0.32608 |
| Packed bytes | ABC to BC | 0.25444 | 0.25582 | 0.25760 | 0.25760 |
| Packed bytes | Read and validate or no file | 0.01089 | 0.02821 | 0.04526 | 0.05022 |
| Packed bytes | Source hash | 0.12460 | 0.12633 | 0.12999 | 0.13558 |
| Packed bytes | Commit | 0.01301 | 0.07436 | 0.08026 | 0.08062 |
| Packed bytes | Destination hash | 0.12418 | 0.12564 | 0.12687 | 0.12711 |
| Separate packets | Whole change | 0.01092 | 0.02619 | 0.03278 | 0.03398 |
| Separate packets | Install | 0.02345 | 0.02835 | 0.03398 | 0.03398 |
| Separate packets | Removal | 0.00020 | 0.00052 | 0.00082 | 0.00082 |
| Separate packets | ABC to BC | 0.00052 | 0.00076 | 0.00082 | 0.00082 |

The subintervals are measured over the whole 100-step route, including removals that never read a program. All 64 affected rows are hashed before and after each physical change. The full-head check took 0.3663 s at the end and is separate.

## Decode one FP32 view, milliseconds

| Method | Readout | Median | p90 | p99 | Maximum |
|---|---|---:|---:|---:|---:|
| Interleaved bits | Clean | 0.05637 | 0.05671 | 0.05816 | 0.05816 |
| Packed bytes | Clean | 0.05623 | 0.05706 | 0.05899 | 0.05899 |
| Separate packets | Clean | 0.05621 | 0.05735 | 0.05808 | 0.05808 |
| Interleaved bits | BF01 | 0.09724 | 0.09924 | 0.22215 | 0.22215 |
| Packed bytes | BF01 | 0.13739 | 0.13922 | 0.14121 | 0.14121 |
| Separate packets | BF01 | 0.07047 | 0.08076 | 0.08799 | 0.08799 |
| Interleaved bits | FQ01 | 0.12964 | 0.13177 | 0.13967 | 0.13967 |
| Packed bytes | FQ01 | 0.15786 | 0.16011 | 0.16245 | 0.16245 |
| Separate packets | FQ01 | 0.10576 | 0.10722 | 0.10847 | 0.10847 |
| Interleaved bits | Binary | 0.02937 | 0.02962 | 0.03099 | 0.03099 |
| Packed bytes | Binary | 0.01403 | 0.01510 | 0.01784 | 0.01784 |
| Separate packets | Binary | 0.01318 | 0.01541 | 0.01597 | 0.01597 |
| Expanded views | Reference selection | 0.00004 | 0.00005 | 0.00008 | 0.00080 |

A decoded view consumes 589,824 bytes. Keeping all three in FP32 used 1,769,472 bytes and took 1.2814 ms for preparation and checks. Selecting a pointer to an existing view is measured separately. This operation does no decoding.

## Storage

| Additional bytes | Interleaved bits | Packed bytes | Separate packets | Expanded views |
|---|---:|---:|---:|---:|
| Three active readouts, payload plus envelope | 0 | 0 | 55,488 | 1,769,472 |
| Clean weight backup for removal | 0 | 0 | 0 | 0 |
| Program file read on installation | 18,496 | 18,496 | 18,496 | 18,496 |
| Coefficient view during a read | 589,824 | 589,824 | 589,824 | Already stored |

All use the pre-existing head. The edited region is 294,912 bytes. All three files still cost 55,488 bytes on disk. The active slots in both physical methods consume the original head capacity. Selection uses a layout tag and three bits. The run stores eight state digests (256 bytes per layout), three packet hashes (96 bytes), the 64 IDs as int32 (256 bytes per handle) and the shared E8 alphabet (7,712 bytes). Audit metadata, body reconstruction buffers, the interpreter, native decoder and allocator overhead are separate. The program-body check allocates 18,432 bytes while testing extraction. A standalone reference process used 41.32 MiB peak RSS and 0.012 s. The runtime comparison peaked at 914.60 MiB over 1.258 s.

Bit packing achieves the same resident capacity as the interleaved fields. All three readouts address one set of destination codes. Choosing one of them is an external operation. Every active view requires the matching decoder. The unchanged model cannot interpret a tagged head directly.
