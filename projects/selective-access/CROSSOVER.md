# Locked follow-up on later diff hunks

On first hunks, 37 of 37 unordered pairs touching at least seven 256-byte blocks favored the core plus local scheme over dictionary-free indexed zstd at the same block size. Ten of the other 161 pairs favored the core. Only pytest and Django contributed large pairs.

Test the literal prediction "at least seven intersecting blocks in total favors core, otherwise zstd" on every later diff hunk that shares no 256-byte block with the original first hunk of its own file. Use all pairs of those hunks in distinct files of one package, Cartesian product once per unordered file pair. No changes to the 99 archives. Score against the 256-byte indexed zstd -19 and also the 256-ID composed global bank. Record counts, margins and exceptions. No claim of independent corpora, selector savings, or a decision rule for other block sizes. Ties count as no core advantage.
