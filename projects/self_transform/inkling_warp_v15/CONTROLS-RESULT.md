# The assistant has a stronger ordinary alternative

**Taking the action from four retrieved examples and all ordered arguments from the six-block program solves 67/128.** It fixes nine calls and breaks three compared with the best single method. Future comparisons on these requests should include this two-part answer.

[Every domain](CONTROLS-TABLE.md) · [Retrieval](CATALOG-RESULT.md) · [Early states](READ-RESULT.md) · [Previous set of 57](CATALOG-EXTENDED-TABLE.md)

This is a retrospective recombination. A correct call requires exactly the right operation and exactly the right ordered argument list. Intersecting the two sets of successful components therefore scores any fixed pair without generating new answers. Across the 57 preceding controls, ten depth and linkage choices, three direct fits and three vocabulary dictionaries the strongest global choice scores 67. It gains 21 and loses 13 against using retrieval for both parts. This includes a decline from eleven to seven in local services.

One pair chosen separately for each of the six domains with the answers visible would achieve 79 in total. Choosing a pair for every request with the answers in hand would achieve 106. Only one domain reaches 80% with a fixed pair even if selected separately. None of these choices demonstrates learned selection.

The global recipe needs two sets of computations. Its retrieval source used 31,453 input and 1,931 output tokens. The field source used a different input, early hidden states and a 2,413,290-byte decoder. We have no measurement of running the combined method as one service. A ten-point gain over the single global recipe starts at 80 complete calls on this development set. Give any domain-specific competitor the corresponding domain-specific controls.

Run python3 -B assistant_controls.py after checking CONTROLS-RESULT.sha256 and its dependencies. This analysis followed inspection of the same open results. It supplies an accuracy control only.
