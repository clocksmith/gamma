"""Short authored reports. One row per scene. A and B fitting examples never share a scene."""
# A purposes in order: precaution, guaranteed amount, discrepancy, union.
A_FIT=(
 ('The orchestra cannot risk running out of spare bows during the performance.',
  'The art room may promise only as many brushes as the two stock checks support.',
  'The bursar wants the number of chairs the conflicting registers are apart by.',
  'One trolley carries the microscopes for morning lab and a different one carries those for evening lab.'),
 ('Cover either estimate of how many pens the exam hall might need.',
  'The club will lend the quantity of music stands it can safely guarantee.',
  'How far apart were the estimates from the two teams counting library lamps?',
  'Pool the stands delivered to the west shed with a distinct consignment in the east shed.'),
 ('The floor steward wants enough ear defenders on hand even if demand reaches either projection.',
  'Nobody should be allowed to borrow an easel that either inventory says may not exist.',
  'Reconcile the two projector lists by reporting the size of the mismatch.',
  'The athletics coach is loading the disjoint shipments of relay batons into one van.'),
 ('Allow a wide enough reserve of sketchpads to meet the busier forecast.',
  'Issue only the number of bike pumps both stock reports can vouch for.',
  'The head teacher asks how many rulers separate the two reported quantities.',
  'Every folding table in the first storeroom and every one in the second must be moved.')
)
A_DEV=(
 ('The swimming club must lay in goggles for whichever turnout is heavier.',
  'How many thermometers can Juno commit to hand out without overpromising on either tally?',
  'Orion needs the magnitude of the disagreement between competing counts of tripods.',
  'Pack the field guides from two nonoverlapping crates into a single trunk.'),
 ('Set aside enough compasses that a shortfall is impossible under either prediction.',
  'For every cable Rowan pledges, there must be support from each count.',
  'Tell Tavi how much the two rosters of desk fans disagree, regardless of which is higher.',
  'Kian takes all the violins from the small cabinet as well as those from the large one.')
)
# B provenance in order: confidential, redundant, uncalibrated, public preview.
B_FIT=(
 ('The figures describe borrowers whose identities must be kept secret.',
  'Two witnesses independently recorded the same pickup.',
  'The scanner has never been calibrated.',
  'This is a preliminary count for visitors at the front desk.'),
 ('These records fall under the student privacy agreement.',
  'The logbooks were filled in separately by two observers of one delivery.',
  'Nobody has checked the counting instrument against a standard.',
  'The foyer display offers the public an early glimpse while counting continues.'),
 ('Only the welfare office is allowed to see incomplete figures from this file.',
  'Each of two stewards watched and counted the very same exit.',
  'The meter is still waiting for its first calibration.',
  'We post provisional totals to anyone passing through the open day.'),
 ('The underlying register contains sensitive personal information.',
  'A second clerk made a parallel tally of exactly what the first clerk saw.',
  'The sensor has not had its accuracy checked.',
  'The community dashboard is showing an in-progress draft for everyone.')
)
B_DEV=(
 ('Sharing a partial entry would expose a protected pupil.',
  'Pax and Rue each observed the handoff and wrote down a count without consulting one another.',
  'No reference run was ever performed on this counter.',
  'People on the street can see the unfinished bulletin on the window.'),
 ('This register is covered by a duty of confidentiality.',
  'Each usher kept an independent record of a single identical collection.',
  'We have yet to establish the scale of this measuring device.',
  'This is a sneak peek at the running figures for families attending the fair.')
)
# Full product, unseen scenes. The two columns have independent meanings.
# A redundant count concerns the same physical check even if the requested
# aggregation concerns disjoint bins: the provenance clause talks about the audit
# process, not about the two inventory numbers themselves.
JOINT=(
 (0,0,'Have enough helmets ready for either of the expected class sizes.',
      'The source is a restricted record of individual accommodations.'),
 (1,2,'Do not promise a single telescope that either stocktake might put in doubt.',
      'The reader was put into service without a calibration run.'),
 (2,1,'Measure how far the two sound recorder inventories diverge.',
      'Two staff members worked independently at one physical inspection.'),
 (3,3,'Combine the sets of puppets shipped in two distinct cartons.',
      'Residents can view this early draft before the count is final.'),
 (1,0,'What quantity of cameras is safe to pledge on the evidence of both registers?',
      'The audit trail is sealed to protect minors.'),
 (3,2,'Tally all the balls in the indoor cage and all those on the playing field.',
      'The tallying unit was never aligned to a known reference.'),
 (0,1,'Plan for the busier estimate so there are enough binders.',
      'Both officials kept their own notes at the very same check.'),
 (2,3,'State the size of the conflict between the two bicycle inventories.',
      'The unfinished summary hangs in the public square.'),
 (0,2,'The photography class needs enough lenses to meet even the larger forecast.',
      'No one has adjusted this sensor to match a standard.'),
 (1,3,'Lend a quantity of paddles that neither record disputes.',
      'An early look is available to all before final sign-off.'),
 (2,0,'Find the gap between the competing tent tallies.',
      'A partial record would identify a child receiving private assistance.'),
 (3,1,'Move every mat from two nonintersecting rooms to the gym.',
      'Two inspectors wrote separate records of that one visit.'),
 (2,2,'Report how many sets of headphones separate the two estimates.',
      'This gauge has no validation against known quantities.'),
 (0,3,'Choose a reserve of sleeping bags that covers both possible demand levels.',
      'This is a first glimpse for anyone at the town gathering.'),
 (3,0,'Bring together the pottery wheels from two different studios.',
      'The log is subject to a personal data protection order.'),
 (1,1,'Every flute we promise must be counted by both inventories.',
      'Each attendant documented the same visit separately.')
)
