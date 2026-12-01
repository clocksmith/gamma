# Prospective follow-up: rank equals alphabet size

The frozen 73-group panel measures overall coverage across hard and ordinary
groups. This new panel tests a narrower structural prediction at the same
W2 settings: when mandatory-cut rank equals alphabet size, BITS should
return at least as many checked answers as the original Canzar engine, and
take less end-to-end time on the median of completed pairs sharing the same
checked affirmative at the alphabet-size budget. The rank test determines a
known exact minimum for this class. Groups with lower rank remain in the
report as a comparison stratum. No tuning uses the new groups.

Use these fixed public npm releases in this order: `p-limit@6.2.0`,
`p-locate@6.0.0`, `find-up@7.0.0`, `ansi-regex@6.1.0`,
`strip-json-comments@5.0.1`, `globby@14.1.0`, `fast-glob@3.3.3`,
`picomatch@4.0.2`, `debug@4.4.0`, `wrap-ansi@9.0.0`,
`kleur@4.1.5`, `pretty-format@29.7.0`, `colorette@2.0.20`,
`jsonc-parser@3.3.1`, `fs-extra@11.3.0`, `undici@6.21.1`.
Exclude files already present by SHA-256 in the 73-group panel. From each
package, take the first six distinct UTF-8 `.js`, `.mjs`, or `.cjs` files
in normalized lexicographic path order, restricted to 200–2,400 bytes.
Exclude test, coverage, examples and benchmark directories and minified files.
A package with fewer than two eligible files contributes no group.
Report all exclusions. Freeze package integrity and selected file hashes
before either solver runs.

Ask exactly two questions per group, alphabet minus one and alphabet.
Run on the same Orin and use the established CPU and memory limits and
witness replay. Report paired timings only if both finished and independently
replayed an affirmative at the alphabet budget. If fewer than three
full-rank timed pairs qualify, report the timing sample as insufficient.
Report checked-answer counts, per-group gains, timeout counts and
resource errors for both strata. The comparison supports a narrow finding
about the frozen panels and the specified interface to the original engine.
