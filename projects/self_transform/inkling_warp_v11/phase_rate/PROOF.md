# Reading different symbols at equal payload

## The movement comparison

Fix a block code with a partition of the observable states into messages. Sending a message uses the cheapest legal destination in its class. The cost is the number of changed physical scalars. We compare the maximum over starting states of the expectation over uniform messages and optional shared randomness independent of the start.

Every start on either observed alphabet has a physical realization. For the binary observation, all starts on both within-cell parities of a pair are possible. Staying costs zero, flipping either bit costs one, and changing both is forbidden. For the [phase observation](../native_library/CAPACITY.md), every trit is possible. A different trit costs one. Thus uniform starting observations on a given alphabet give a lower bound on worst-start expense for that alphabet and any randomized decoder. Conversely, the adversary cannot increase a code's mean on its own alphabet if both sides translate the observed word by a fresh uniform word before using the code. Translation preserves the distances and the forbidden letters. This costs p common random trits or 2p common random bits on p pairs unless symmetry makes it unnecessary. It gives a distributional minimax comparison, without asserting that phase and parity are jointly uniform on the same physical grid. Deterministic linear binary maps already equalize the average over messages at every start. We measure actual movements on a fixed implementation separately.

## Four bits in a triple

A binary observation is a string of three letters from a four-letter alphabet. For each axis an adversary can exclude any one value by choosing its opposite as the start. A class with at most three members can therefore be excluded, one member per axis. Sixteen classes in 64 states must have four members each. No two can agree on any coordinate since a single exclusion could eliminate both and the other two coordinates could eliminate the rest. Conversely if each column of four entries is a permutation, three exclusions cannot cover all four. This proves necessity and sufficiency.

Sort any one class by its first entry and enumerate the 24 choices of each other column. Among 64 starting words the numbers with minimum required movement 0, 1, 2 and 3 are either

    (4,24,24,12)   or   (4,24,28,8).

The first case occurs when the involution taking a letter to its opposite is the same permutation of the four rows in every column. The code with all three columns equal in its kernel falls into this case. The second case reaches the smaller average 104/64. A binary linear kernel (a, a, L(a)) where L mixes the two bits by a shear realizes it in every coset. Output the two letters b XOR a and c XOR L(a) on observations (a,b,c). An exhaustive calculation below the level of the full kernel search checks every class.

For phase observations the triple has 27 states. Every single representative costs two moves on average. Adding a second at Hamming distance h can save at most

    E[max(0,d(X,u)−d(X,v))] = 0, 1/3, 4/9, 5/9

for h = 0,1,2,3 respectively, because each of the h nonshared positions contributes −1, 0, or 1 equiprobably. Any further representative saves at most as much as it could against the first alone. Sixteen representatives plus eleven extras therefore require at least

    2 − (11/16)(5/9) = 233/144

moves per four bits. Eleven disjoint pairs at distance three and five singletons attain the bound. The difference from 104/64 is exactly 1/144 of a changed word per four bits. This is a narrow improvement, and the amount of shared randomness matters if the starting observations are adversarial.

## The six-pair comparison

Use all additive shifts of six trits by the common words 000000, 111111 and 222222. Each orbit has a unique representative beginning with zero. For 13 distinct suffixes of length four, take the two orbits beginning with 00 and 01 followed by this suffix. Match a member of the first orbit with the member of the second shifted by one further step in every coordinate, modulo three. Paired members differ at all six positions. This produces 39 disjoint pairs and leaves 217 triples, hence 256 messages. The minimum number of changed coordinates is six minus the largest number of matching coordinates with any representative. Enumeration over the 729 starts gives the average exactly. This is a construction, with no presumption of optimality among six-trit decoders.

A full-rank linear binary decoder from twelve bits to eight has a kernel of dimension four. A kernel word is given by six two-bit linear maps on four free bits. Any output label corresponds to a translated kernel. The cost distribution over labels from an arbitrary start is given by the minimum cost in each kernel coset from zero. An affine shift just renames the labels. Each map to a pair must have rank two. Otherwise forbidding its more frequent value leaves at most eight of the sixteen kernel words and the [five-pair bound](../phase_capacity/PROOF.md) demands at least ten.

Each coordinate map thus has a two-dimensional kernel in four dimensions. There are 35 possible planes. A six-element multiset of these planes determines feasibility. The four equal-size fibers of the map are its four affine cosets. A message fails from some starting word exactly when one fiber of each map can be chosen to cover the sixteen words. This does not depend on which letters name the fibers. A common invertible change on the four input bits permutes the sixteen words, and the six pairs can be reordered. They do not change minimum total movement. Exclude a nonzero vector in the intersection of the six planes because then the assembled kernel would have fewer than sixteen elements.

Each plane has three nonzero independent linear-form choices taken one at a time in its annihilator. Choose any two distinct forms for the output bits. Swapping these forms does not affect movement. This leaves three possible assignments per plane. For each feasible multiset representative test all 729 assignments, enumerate the 729 allowed movement patterns and group them by the coset reached. Require all 256 cosets and count the minimum expense separately. An independent checker must establish coverage of all multisets and assignments before using the optimum.

For arbitrary, even nonlinear, decoders of the twelve parities use a simpler bound. Within cost 0, 1, 2 or 3 there are only 1, 13, 73 and 233 states reachable by changing at most one coordinate per pair. Each state can account for at most one message. The mean minimum movement is at least (255+243+183+23)/256 = 2.75. Dropping the one-coordinate restriction gives the weaker bound (255+243+177)/256. Neither counting argument establishes that its lower bound is attainable. Results for linear binary decoders cannot be extended to general nonlinear codes from this argument alone.
