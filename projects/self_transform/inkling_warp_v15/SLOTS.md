# Two expert formats can share 170 row addresses

**An exact placement fits 85 complete rows of each format in the existing GPU upload arena.** This is the capacity limit for this arena with the original fields and scales. It raises a practical question. When layers take turns reading the same buffers, is it cheaper to protect the most recently used row or the one whose next possible read comes first?

## Why the addresses fit

Keep the four arenas in [the physical check](PAGED.md) unchanged. The two weight arrays have the same layout in their own units. The two scale arrays also agree with each other. Each array holds 256 units. In a weight array row a of the four-bit format uses unit a. Row b of the eight-bit format uses 2b and 2b+1. In a scale array reverse their roles. Thus the two rows can collide exactly when **floor(a/2) = b** or **floor(b/2) = a**.

The two layouts for a row are fixed by one address used by all four fields. A bit shifted off an address gives its parent. Pick alternating depths in this binary tree. Use addresses 1, 4–7, 16–31 and 64–127 for each format. None of their parents are included. Each row occupies three units summed over one weight and its corresponding scale array. The 512 units of that pair therefore cannot hold more than floor(512 / 3) = 170 independent rows. This is the **even** layout. A second **wide** layout allocates 96 four-bit addresses at 0–31 and 64–127, and 64 eight-bit addresses at 64–127. There are eight outer layers using the former and four using the latter. The second layout favors the more frequent group.

A call can require all 128 rows of one format. Pin all requested hits, write missing rows into free or evicted addresses in its pool, and allow overflow into other addresses of that format in numerical order when necessary. Each insertion invalidates all opposite-format neighbors. Because a single call uses only one format this cannot evict its own active selection. On a hit or miss substitute **only the address after routing**. The ordered IDs, coefficient order and original rows in the host bank remain intact. Discarding the mapping undoes the binding. The data cache still needs its temporary copies. Consistent relabeling supplies no specialization.

## Counting traffic

On the [same GPU choices](DEVICE.md), check the expert identity at both ends of every addressed field in four simulated 256-unit buffers. Reject any mismatch or source hash failure. Require the original byte counts and every [relaxed oracle bound](RESIDENCY.md) to bracket the simulated data bytes. Charge all remapped IDs at four bytes each, even if the address happened to match. Each mapping uses 28,160 B in persistent typed arrays. There are additional allocation, sorting, host lookup, queue and synchronization costs. The comparison concerns host submissions in bytes. It cannot qualify for a rung.

The policy sees the current list and earlier lists only. Use one access per distinct row per call. Treat each 12 outer calls as one cycle including for a chunk. Retention priorities, higher survives, are as follows.

| Rule | Priority |
|---|---|
| lru | Last use |
| freq | Count since the request began |
| density | Count divided by calls since last use |
| decay | Count with a half-life of four cycles |
| soon | Inverse number of calls until this layer recurs |
| clock | Decayed count divided by calls until this layer recurs |

Use completed cycles since last use for decay. Empty addresses go first. Evict older ties first, then lower address. Start each request empty. No clock signal uses future IDs.

The primary candidate is **wide-clock**. Compare against the smallest total for each of the two compact specialists among all ten non-clock layout controls and the current, flexible recency, local frequency and prior-frequency controls. Show even-clock separately. Require at least 5% savings on **both** specialists for further work on this policy. If the conventional replacement methods explain the savings, take no credit for the specialist knowing its own future. A physical claim would additionally need equal logits, timed real transfers, paired lifecycle costs and a stronger production comparison.

## Reproduction

Check SLOTS.sha256. Run `node gpu/slots_screen.mjs` for all 16,384 cross-format conflict tests and 14,400 simulated calls including oversized chunks. After the recovery and traffic checks in DEVICE and RESIDENCY, pass the private run folder as one argument to the same command. Save the aggregate JSON at receipts/RUN.slots.json and run `python3 -B gpu/slots_report.py RUN`. Only previously recorded readbacks enter this simulation. No prompts, grading keys or reserves.
