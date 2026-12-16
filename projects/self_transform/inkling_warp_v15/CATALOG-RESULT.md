# Retrieved examples choose 118 right actions and produce 59 complete calls

**Half the correctly chosen actions still had wrong fields.** On 128 open requests across six known domains, Inkling answered 19 correctly with just a catalog, 51 with an example for each action and 59 with four retrieved examples. The complete ordered call is the unit of success. No action ran.

## What the stronger controls rule out

- [Prompt scores](CATALOG-TABLE.md) include all attempts. Retrieval made 127 valid calls. The travel subset shows why action accuracy alone can be misleading. All 20 selected the right action and seven filled it in correctly.
- [Separating names and values](ARGUMENTS-TABLE.md) was a diagnostic added after the first domain scores. Even with the answers in hand, choosing the best valid response per request from those three policies and repairing every action and field name would give 85 complete ordered calls. Reordering the values could recover eight more. The other 35 have the wrong value multiset or no valid response with the right number of arguments. This limit applies to relabeling existing responses. A different extraction process could change the values.
- [Combining predictions](PAIRS-TABLE.md) and [adding all prefix readouts](CATALOG-EXTENDED-TABLE.md) left the best fixed action and field pair at 59 out of 128. Across 57 predictors, choosing both sources with access to each reference would give 102 correct calls. There was one request with no correct action and 25 with no correct ordered fields. Those two groups are disjoint.

## Decision

No domain reached 80% with a fixed pair of predictors, even choosing a different pair per domain in hindsight. The strongest single policy leaves more than ten points of headroom. These results keep the six domains available for testing specialization. A selector still requires two separately qualified circuits and evidence that both are useful on different domains. The 102 is an unattainable diagnostic bound for this pool. It provides no competitor that can be deployed.

The [Jupiter CPU run](receipts/desk01.jsonl) took 2,477.7 seconds on six threads. All 18 probe restoration checks passed and each domain ended with the original model digest. [Grades](receipts/desk01.score.json) and [value comparisons](receipts/desk01.parts.json) were computed on Mars. Shared prefill changes the work per policy. The single ordered trial cannot establish a speed advantage.

Reproduce with [CATALOG](CATALOG.md), [PAIRS](PAIRS.md), [CATALOG-EXTENDED](CATALOG-EXTENDED.md) and [ARGUMENTS](ARGUMENTS.md). All cases are open development material. No reserve was accessed.
