# Independent coordinates have a strictly higher cost at three and four ternary axes

An exhaustive test extends the [four-coordinate result](../phase_four/README.md) from six group types to **all 14 groups of order sixteen**. Give each of four coordinates an arbitrary separate mapping into a common group, multiply the four outputs in any chosen order, and allow a final permutation of labels. Each command must be reachable from every starting point, moving each position by at most one. The joint decoder can also condition its choice on the other coordinates.

* At four ternary axes the best product costs **2,277** changes across 1,296 equally weighted cases. The joint minimum is **2,213**. Under the other weighting, which doubles each middle position, the totals are 6,784 and 6,544.
* At three ternary axes the joint minimum is 1,514 against 1,518, or 3,368 against 3,392 with double middle weight. With two ternary axes the product can reach both minima.
* At the four-dimensional middle position, even a product selected to minimize just this one start needs 23 changes across the 16 commands. A single valid joint decoder reaches 22.

See the [proof of coverage](PROOF.doc.jsonl), [all group costs](TABLES.doc.jsonl) and [two enumerations](REPLAY.doc.jsonl). The first constructs the products in order. The second works over relabeled binary-corner tables. The search built the group catalogue from 184 extensions of order sixteen, storing a checked isomorphism for each one. A direct 86-byte lookup realizes the joint map just as the conditional turns do. The separation concerns independent coordinate contributions. It gives no exclusive benefit to complex arithmetic and no bound for larger groups, a longer code, or a decoder that knows the starting point.

## The measured Inkling distributions

For the [actual allocation](../phase_many/README.md), we gave the product method its best rule for each of three shapes in each of fifteen states. Fixed joint turns used 550,469.6875 to 3,094,680.5625 fewer changes on average across the sixteen shifts. The single-release state A misses the required million. An oracle allowed a different decoder at each starting point used 2,018,279.9375 to 7,576,431.625 fewer changes than the joint rule. That oracle receives information about the original values. No assumption about the distribution of message digits is needed for these exact shift averages.

Both physical movement gates fail. The [fixed-message experiment](../phase_fleet/PLAN.doc.jsonl) uses the same numerical projections, a common header and actual adapter messages. It can test installation, numerical impact and export. It cannot retrospectively qualify these failed criteria or establish better model behavior.
