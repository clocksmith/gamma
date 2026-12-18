"""Original fictional decision cases, transcribed facts and local policy functions."""
import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent
rng = random.Random(1874413)
cases = []
answers = {}
questions = set()
items = set()
groups = []
lengths = []

def job(number, question, decide, rows):
    """Parse author annotations as integers. Shuffle requests before assigning IDs."""
    assert number == len(groups)+1 and question not in questions
    questions.add(question)
    pairs = []
    for line in rows.strip().splitlines():
        facts, item = line.split("|")
        assert item not in items and item == item.strip()
        items.add(item)
        assert all(32 <= ord(c) <= 126 for c in question + item)
        lengths.append(len(question) + len(item))
        assert lengths[-1] <= 230, (number, len(pairs)+1, lengths[-1])
        pairs.append((item, bool(decide(*map(int, facts.split())))))
    assert len(pairs) == 12
    count = sum(value for _, value in pairs)
    assert 3 <= count <= 9, (number, "coverage")
    rng.shuffle(pairs)
    groups.append(number)
    for k, (item, result) in enumerate(pairs, 1):
        key = f"j{number:02}-{k:02}"
        assert key not in answers
        cases.append(dict(id=key, question=question, item=item))
        answers[key] = "Yes" if result else "No"

job(1, "Fold the print run? Fold jobs of at least 30 sheets or any menu job, unless the paper is glossy.",
    lambda sheets, menu, glossy: (sheets >= 30 or menu) and not glossy, """
30 0 0|The order is for 30 matte sheets of walking maps.
12 1 1|A diner wants a dozen glossy menu sheets.
22 0 0|The club ordered 22 sheets of programs on plain, non-glossy paper.
85 0 1|There are 85 glossy sheets of concert flyers.
8 1 0|The tea room is trying a new menu on eight matte sheets.
29 0 0|A run of 29 matte sheets features a calendar.
40 1 0|The lunch menu takes 40 non-glossy sheets.
31 0 0|A gallery needs 31 matte sheets for its guide.
50 1 1|Fifty glossy sheets of dessert menus are ready.
18 0 1|The map order uses 18 glossy sheets.
75 0 0|The spring program fills 75 non-glossy sheets.
29 1 0|There are 29 sheets of brunch menus on matte stock.
""")

job(2, "Shelve this pot? Its height must fit the gap. Total weight with the pot must stay within the limit.",
    lambda h, gap, w, load, cap: h <= gap and w+load <= cap, """
16 16 2 4 6|A 16 cm pot weighs 2 kg. The gap is 16 cm. The shelf holds 4 kg of its 6 kg limit.
20 18 1 3 8|Gap 18 cm, load 3 of 8 kg. The new pot is 20 cm tall and weighs 1 kg.
9 15 3 6 8|A 9 cm, 3 kg pot awaits a shelf with a 15 cm gap and 6 kg already on it. Limit 8 kg.
18 21 4 0 4|The empty shelf has 21 cm of clearance and a 4 kg limit. The pot is 18 cm tall and 4 kg.
15 15 5 4 8|With a 15 cm gap and 4 of 8 kg used, consider a 15 cm pot weighing 5 kg.
12 16 3 2 7|Shelf limit 7 kg, current load 2 kg, gap 16 cm. The pot weighs 3 kg and stands 12 cm.
23 22 2 5 6|The pot is 23 cm high and 2 kg. The gap is 22 cm. The shelf carries 5 kg out of 6.
17 20 2 4 7|A 2 kg pot stands 17 cm. This shelf has 20 cm overhead and bears 4 of 7 kg.
10 11 1 8 8|Load and limit are both 8 kg. The gap is 11 cm. This pot is 10 cm tall and 1 kg.
14 13 3 2 5|A 14 cm pot weighs 3 kg. The shelf has a 13 cm gap and carries 2 of 5 kg.
19 19 1 1 9|The gap is 19 cm. Load is 1 of 9 kg. The new 1 kg pot stands 19 cm high.
11 12 6 0 7|Empty shelf, 7 kg limit, 12 cm gap. The pot weighs 6 kg and is 11 cm tall.
""")

job(3, "Accept this game for the swap? Require all pieces and either printed rules or a link to the rules.",
    lambda complete, paper, link: complete and (paper or link), """
1 0 1|Every piece is present. A web link replaces the missing rulebook.
0 1 1|One pawn is gone. Both a rules sheet and a link to the rules are in the box.
1 1 0|The pieces are complete and the rules are printed inside the lid. No link.
1 0 0|All the pieces check out. No instructions or link came with them.
0 0 1|The box lacks two cards and its rulebook but includes a link to the rules.
0 1 0|The printed rules are there without a link. A yellow chip is missing.
1 1 1|All pieces, a booklet of rules and a rules link are packed together.
1 0 1|There is no paper guide. All pieces are accounted for and a card links to the rules.
0 0 0|Two tiles and the instructions are missing, with no link supplied.
1 1 0|Every token and other piece is here. Rules are on paper only.
1 0 0|The box has a full set of pieces but neither rules nor a link to them.
0 1 0|There is a rulebook and no link. The set is short one wooden bridge.
""")

job(4, "Admit the tour visitor? Accept arrivals from 15 minutes early through 5 minutes late, inclusive.",
    lambda start, arrival: -15 <= arrival-start <= 5, """
600 585|The 10:00 tour visitor reached the desk at 09:45.
750 756|A visitor for the 12:30 group arrived at 12:36.
900 883|Arrival was at 14:43 for a 15:00 start.
675 680|The studio tour starts at 11:15. The visitor arrived at 11:20.
720 720|The visitor checked in at noon for the noon tour.
840 832|For the 14:00 group, the visitor appeared at 13:52.
815 799|The visitor got here at 13:19. Their tour starts at 13:35.
570 574|Scheduled start 09:30. Arrival 09:34.
960 971|The tour started at 16:00 and the visitor arrived at 16:11.
1065 1052|A visitor arrived at 17:32 for the 17:45 tour.
660 641|The visitor was at the desk at 10:41 for the 11:00 start.
715 722|The group was due to start at 11:55. The visitor arrived at 12:02.
""")

job(5, "Add the track to the cafe playlist? Instrumentals may last up to 4 minutes. Songs with vocals must be under 3 minutes.",
    lambda vocal, seconds: seconds < 180 if vocal else seconds <= 240, """
0 240|The piano instrumental runs exactly four minutes.
1 180|A vocal duet clocks in at 3 minutes flat.
0 205|The trio plays a 3 minute 25 second instrumental.
1 165|A singer leads the band for 2 minutes and 45 seconds.
0 250|This instrumental waltz runs for 4 minutes and 10 seconds.
1 200|The track has backing vocals and lasts 3 minutes 20 seconds.
0 179|A solo guitar instrumental lasts 2 minutes 59 seconds.
1 179|The two voices sing for the full 2 minutes and 59 seconds of this track.
0 241|The instrumental version lasts 4 minutes 1 second.
1 241|This 4 minute 1 second recording includes a sung refrain.
1 171|A 2 minute 51 second song features a choir.
0 215|The jazz instrumental is 3 minutes and 35 seconds long.
""")

job(6, "Renew the tool loan? No one may be waiting. Allow one renewal per loan, or two for club members.",
    lambda waiting, used, member: not waiting and used < 1+member, """
0 0 0|A nonmember has never renewed this sander. The waitlist is empty.
1 0 1|A member asks for a first extension on the rake. Another borrower is waiting.
0 1 1|The ladder has been renewed once by a member. No one is waiting.
0 1 0|Nobody is in line for the saw. The nonmember borrowing it has renewed once.
1 1 1|A member with one renewal so far wants the drill longer. Someone is in line.
0 2 1|No one has requested the mallet. This club member already had two renewals.
0 0 1|The club member's first renewal request is for a plane with no waiting list.
1 0 0|Two people await the spade. This nonmember has used no renewals.
0 1 1|The member requests renewal number two on the shears. The queue is empty.
0 0 0|A nonmember requests a first renewal on the clamps. No other requests are pending.
1 1 0|One borrower awaits the level. The current nonmember has had one extension.
0 2 1|The member wants a third renewal on a wrench that nobody is waiting for.
""")

job(7, "Rotate the planter today? Turn after at least 1 day in direct sun or 3 days in shade. Skip plants in bloom.",
    lambda sun, days, bloom: not bloom and days >= (1 if sun else 3), """
1 1 0|A planter in direct sun was turned yesterday and has no blooms.
0 2 0|The shaded box has no blooms. Its last turn was two days ago.
0 3 1|The shade planter was rotated three days ago. It is in bloom.
1 0 0|The box in direct sun has no flowers open and was turned this morning.
0 3 0|The shaded tub last turned three days ago and has yet to bloom.
1 1 1|Yesterday's turn was for a planter in direct sun. Flowers are open today.
0 0 1|This shaded planter is flowering and has already been turned today.
1 2 0|Two days since the last turn in direct sun, with no flowers open.
0 1 0|A shady planter without blooms got a turn yesterday.
1 2 1|A flowering pot in direct sun was last turned two days ago.
0 4 0|The planter has been in shade for four days since its last turn. It has no blooms.
1 0 1|This blooming box sits in direct sun. It was turned earlier today.
""")

job(8, "Send a picnic cart? Send one for more than 8 baskets or more than 2 coolers, but only if the site has a path.",
    lambda b,c,p: p and (b>8 or c>2), """
8 2 1|The pond has a path. The party brings eight baskets and two coolers.
9 1 1|Nine baskets and a single cooler are going to a lawn with a path.
4 3 0|Four baskets and three coolers are bound for a meadow without a path.
6 4 1|The orchard has a path and expects six baskets plus four coolers.
10 3 0|No path leads to the knoll. The group has ten baskets and three coolers.
8 3 1|A path reaches the gazebo. The order lists eight baskets and three coolers.
9 2 0|The beach has no path. Nine baskets and two coolers await delivery.
3 0 1|Just three baskets and no coolers are headed to a spot with a path.
12 4 1|The grove is on a path and needs twelve baskets and four coolers.
7 2 0|Seven baskets and two coolers are for the clearing with no path.
10 0 1|Ten baskets, no coolers. A path leads to the picnic tables.
6 2 1|A path runs to the terrace. Six baskets and a pair of coolers are ready.
""")

job(9, "Seat the party here? They must sit together, with an aisle seat if requested.",
    lambda n, longest, request, edge: longest>=n and (not request or edge>=n), """
3 3 1 3|Three want an aisle seat among them. Three seats together start at the aisle.
4 3 0 3|Four have no aisle preference. Three seats by the aisle and one separate seat are free.
2 3 1 1|Two request the aisle. One aisle seat stands alone and three middle seats are together.
3 4 0 0|Three have no preference. Four middle seats together are open.
5 5 1 5|Five request the aisle. The only open seats are five together ending at the aisle.
2 2 1 0|A pair wants an aisle seat. Only two seats together in the middle remain.
3 2 0 2|Three have no aisle request. Two separate pairs are available, one by the aisle.
4 4 1 2|Four ask for an aisle. Two together at the aisle and four together in the middle are free.
2 3 0 3|A party of two has no preference. Three seats together by the aisle are available.
5 4 1 4|Five want an aisle. Four adjacent seats at the aisle and one isolated seat remain.
3 4 1 4|Three ask for the aisle. A run of four seats from the aisle is free.
4 3 0 0|Four have no aisle request. The only openings are two separate middle blocks of three.
""")

job(10, "Use this cover photo? Follow the latest editor note. Without notes, use only landscapes.",
    lambda horizontal, latest: latest==1 if latest else horizontal, """
1 0|A wide landscape shot of a pier has no editor notes.
0 1|A portrait shot has a morning note saying skip it and an afternoon note saying use it.
1 2|The landscape image was picked at 09:00 and rejected at 10:00 by the editor.
0 0|A portrait of a clock tower comes with no notes.
0 2|The only editor note on this portrait says to leave it off the cover.
1 1|At noon the editor rejected the landscape. At 15:00 the editor chose it for the cover.
1 2|This landscape has one note, asking to skip it.
0 1|A portrait has just one note from the editor, approving it for the cover.
1 0|The river photo is in landscape format. No editor has commented.
0 2|The editor picked this portrait on Monday and withdrew the pick on Tuesday.
1 1|The landscape has a single note choosing it for the cover.
0 0|The vertical portrait of a door is unmarked and has no notes.
""")

job(11, "Lead with the garden story? Give the newsletter lead to the story with more votes. If tied, pick the shorter story.",
    lambda gv,ov,gw,ow: gv>ov or (gv==ov and gw<ow), """
8 7 180 90|Garden has 8 votes and 180 words. Music has 7 votes and 90 words.
6 6 125 155|Both got 6 votes. Garden is 125 words, crafts 155.
9 10 80 170|The 80-word garden piece got 9 votes. The 170-word fair piece got 10.
12 12 208 205|Each has 12 votes. The lake story is 205 words and the garden story 208.
4 2 99 130|Garden drew 4 votes for 99 words, dance 2 for 130 words.
7 9 215 140|Food has 9 votes at 140 words. Garden has 7 at 215 words.
15 15 200 210|Both have 15 votes. Garden runs 200 words and the trail story 210.
12 11 150 150|Both stories are 150 words. Garden has 12 votes to the parade's 11.
3 3 151 150|The garden article is 151 words, the mural article 150. Each has 3 votes.
11 8 185 140|The 140-word library piece has 8 votes. Garden has 11 votes for 185 words.
9 9 107 130|There were 9 votes apiece. Garden is 107 words and the market piece 130.
5 4 160 175|Garden has 160 words and 5 votes. Chess has 175 words and 4 votes.
""")

job(12, "Award the parade ribbon? The front and back flags must be the same color and the middle flag must be a different color.",
    lambda first,middle,last: first==last and middle!=first, """
1 2 1|From front to back the bike has red, blue and red flags.
2 2 3|The front pair are blue and the rear flag is gold.
3 3 3|Three gold flags run the length of the wagon.
1 2 3|A red flag leads, a blue one follows and a gold one brings up the rear.
2 1 2|Blue flags sit at both ends with a red one between.
3 2 2|The front is gold. The middle and back are both blue.
2 2 2|All three flags on this float are blue.
3 1 3|Gold comes first, red in the middle, then gold again.
1 1 2|Red flags at the front and center are followed by blue.
2 3 1|Blue leads a gold middle flag and a red rear flag.
1 3 1|The wagon has a gold center flag between two red ones.
3 1 1|A gold flag in front is followed by a pair of red flags.
""")

job(13, "Pack the knitting kits now? Each kit needs 2 full skeins and 3 buttons. Leave at least 1 full skein in the shop.",
    lambda n,s,b: s>=2*n+1 and b>=3*n, """
4 9 12|Four kits are due. The shop has 9 full skeins and 12 buttons.
3 6 14|With 6 full skeins and 14 buttons, the order is for three kits.
5 12 14|There are 14 buttons and 12 full skeins for a batch of five.
2 7 6|A pair of kits is on order. Stock is 7 full skeins and 6 buttons.
6 13 17|Six kits are needed. The bins hold 17 buttons and 13 full skeins.
3 7 9|The shop has 9 buttons and 7 full skeins for three kits.
1 2 3|One kit is due. Exactly 2 full skeins and 3 buttons are in stock.
4 11 15|The request is for four kits. We have 15 buttons and 11 full skeins.
5 10 15|Five kits requested, with 10 full skeins and 15 buttons available.
2 5 5|For two kits the shop can count 5 buttons and 5 full skeins.
6 15 21|For six kits we have 15 full skeins plus 21 buttons.
1 4 4|A single kit is needed. The shelf has 4 full skeins and 4 buttons.
""")

job(14, "Replace the towels? Only on request or on day 4. A privacy sign always blocks service.",
    lambda privacy,request,day: not privacy and (request or day==4), """
1 1 4|The guest asks for fresh towels on day 4. The privacy sign is up.
0 0 3|It is day 3. There is no sign and no towel request.
0 1 2|On day 2 the guest asks for towels and leaves the door free of signs.
1 0 4|The privacy sign is out on day 4. No request has come in.
0 0 4|Day 4 arrives with no towel request and no sign.
1 1 1|On day 1 the guest requests towels but displays a privacy sign.
0 0 5|It is the fifth day, with no request or privacy sign.
0 1 4|On the fourth day the guest requests a change. The door has no sign.
1 0 2|The second day brings no request. A privacy sign hangs outside.
1 1 5|On day 5 a towel request arrives while the privacy sign is up.
0 1 3|Day 3, no privacy sign. A note asks for clean towels.
0 0 1|No request on this first day and the door is bare.
""")

job(15, "Need more fair helpers? Count one per open booth and one for the welcome tent if it is open.",
    lambda booths, tent, staff: staff<booths+tent, """
6 1 6|Six booths and the welcome tent are open. Six helpers are on duty.
4 0 4|Four helpers cover four open booths. The welcome tent is shut.
5 1 6|The tent and five booths are open with six helpers available.
7 0 6|The welcome tent is closed. Seven booths are open and six people are helping.
3 1 5|Five helpers are here. Three booths and the welcome tent are open.
4 1 4|Four booths are running alongside the open welcome tent. We have four helpers.
6 0 7|Seven helpers are on hand for six open booths. The tent is closed.
2 0 1|Two booths are open, the tent is shut and only one helper is here.
8 1 8|With the welcome tent in use, eight helpers are here for eight open booths.
3 0 3|Three booths open today and the tent stays shut. Three helpers are present.
7 1 8|Seven open booths plus an open welcome tent have eight helpers on duty.
5 0 5|Five helpers are available. Five booths are open and the welcome tent is not.
""")

job(16, "Recommend this shuttle? It must reach the museum before the pier with no transfers.",
    lambda ordered,change: ordered and not change, """
1 0|One shuttle runs from the park via the museum and the market to the pier.
0 0|The same shuttle serves the pier, then the museum, then ends at the inn.
1 1|Ride to the museum. Switch there to a second shuttle to the pier.
1 0|A single shuttle goes from the museum straight to the pier.
0 1|Start at the pier and change at the park for a ride to the museum.
1 0|After the museum the shuttle stops at the mill and then the pier. Stay aboard.
1 1|From the museum ride to the lake and transfer to reach the pier.
0 0|A direct shuttle starts at the pier and finishes at the museum.
1 0|A single run serves the inn, museum, pier and zoo in that order.
1 1|The museum is first, then the park. A different shuttle covers the final leg to the pier.
0 0|One run serves the pier, the plaza and finally the museum.
1 0|Stay on board from the museum through the gardens to the pier.
""")

job(17, "Include the notice in the club digest? It needs a music or dance tag. A draft tag excludes it even with either tag.",
    lambda music,dance,draft: (music or dance) and not draft, """
1 0 0|The rehearsal notice is tagged music and weekend.
0 1 1|The workshop carries the tags dance, draft and indoor.
0 0 0|The only tags on the fair notice are crafts and weekend.
1 1 0|A joint performance is tagged dance and music.
0 1 0|Dance is the sole tag on the practice listing.
1 1 1|The stage notice has three tags, music, draft and dance.
0 0 1|The market entry has draft and outdoor tags.
1 0 1|The recital listing is marked draft as well as music.
0 1 0|The hall announcement lists indoor, weekend and dance as tags.
1 0 0|The poster has just a music tag.
0 0 0|The concert notice has only the indoor tag.
0 1 0|Outdoor and dance are the tags on the park notice.
""")

job(18, "Shelve as local? Use the author's town for novels, the setting for travel books. Local means Bay or Glen.",
    lambda novel,author,setting: author if novel else setting, """
1 1 0|A novelist from Bay wrote this novel set in Ridge.
0 0 1|This travel book covers Glen. Its author lives in Ford.
1 0 1|A writer in Ridge set a novel in Glen.
0 1 0|A Bay writer's travel book explores Ford.
1 1 1|The novel takes place in Bay. Its author lives in Glen.
0 0 0|A travel book on Ridge comes from an author in Ford.
1 0 0|The novel is set in Ford and its author is based in Ridge.
0 1 1|A Glen author describes Bay in a travel book.
1 1 0|An author in Glen has written a novel about life in Ford.
0 0 1|The travel book features Bay and was written by a Ridge resident.
1 0 1|The author lives in Ford. This novel takes place in Bay.
0 1 0|A travel guide to Ridge is by a writer living in Glen.
""")

job(19, "Reorder envelopes? Count stock plus incoming deliveries minus reserved envelopes. Reorder if that leaves fewer than 20.",
    lambda stock,more,held: stock+more-held<20, """
22 4 6|We have 22 in stock, 4 on the way and 6 reserved.
18 0 0|There are 18 here. None are reserved and no deliveries are due.
30 5 16|Of 30 envelopes on hand, 16 are reserved. Another 5 are coming.
14 12 4|A delivery of 12 is due. The drawer holds 14 and 4 are reserved.
25 0 5|The shop holds 25, with 5 set aside for orders. Nothing is on the way.
20 8 9|Nine are reserved. Twenty are on hand and eight more will arrive.
17 3 1|One envelope is reserved. Current stock is 17 with 3 incoming.
40 0 18|There are 40 on hand, 18 reserved and no deliveries pending.
21 4 8|Four are in transit. The shop has 21 in stock with 8 reserved.
12 8 0|Twelve remain and eight are on the way. There are no reservations.
23 5 10|Stock is 23. Ten are committed to orders and five will arrive.
19 9 3|Of 19 in the drawer, 3 are reserved. Nine are coming.
""")

job(20, "Did Moss win the tile round? Compare each of the three columns separately. Moss needs a higher score in at least two.",
    lambda a,b,c,d,e,f: sum((a>d,b>e,c>f))>=2, """
4 7 1 3 6 9|In column order, Moss scored 4, 7, 1 and Fern scored 3, 6, 9.
9 3 2 1 4 5|Fern scored 1, 4, 5 across the board. Moss scored 9, 3, 2.
5 5 4 5 3 4|The scores in order were Moss 5, 5, 4 and Fern 5, 3, 4.
3 5 7 3 4 6|Moss posted 3, 5, 7 against Fern's 3, 4, 6 in the same order.
8 1 5 7 9 4|Left to right, Fern got 7, 9, 4 and Moss got 8, 1, 5.
2 4 6 3 5 7|Moss scored 2, 4, 6 across the columns. Fern scored 3, 5, 7.
7 7 7 7 7 6|In order Fern had 7, 7, 6. Moss had 7 in every column.
5 6 8 4 3 7|Moss had 5, 6, 8 and Fern had 4, 3, 7 from left to right.
3 8 2 4 8 1|Left to right Moss scored 3, 8, 2 versus 4, 8, 1 for Fern.
1 7 8 9 6 7|Fern had 9, 6, 7 while Moss had 1, 7, 8 in column order.
6 3 5 6 4 5|From the left, Moss had 6, 3, 5. Fern had 6, 4, 5.
8 2 4 7 3 4|Fern got 7, 3, 4 in order. Moss got 8, 2, 4.
""")

job(21, "Give a free pastry now? A card earns one at 8 stamps. Count today's drink order first, one stamp per drink up to 2 today.",
    lambda stamps,drinks: stamps+min(drinks,2)>=8, """
6 2|The cafe card has six stamps before an order for two teas.
5 3|Three coffees are on order. The card starts with five stamps.
7 0|The guest has seven stamps and orders only a sandwich, no drinks.
7 1|The card shows seven stamps before a single lemonade.
6 1|A customer with six existing stamps orders one drink.
4 4|Four stamps are on the card and four drinks are on today's order.
8 0|The card already holds eight stamps. No drinks today.
6 3|The guest orders three drinks and starts with six stamps.
5 2|A card with five stamps accompanies an order for a pair of coffees.
7 2|Two drinks are on order and the card already shows seven stamps.
3 6|Six teas are on the ticket. The card has three stamps so far.
5 1|One juice is ordered with five stamps on the card beforehand.
""")

job(22, "Approve this caption? Require title and year. Name the artist if and only if the work is signed.",
    lambda title,year,signed,name: title and year and signed==name, """
1 1 0 0|An unsigned print has a title and year on the card, with no artist listed.
1 0 1 1|The work is signed. The card names the artist and title but omits the year.
1 1 1 1|A signed sketch has its year, title and artist on the caption.
1 1 0 1|The unsigned mural's card gives the artist, year and title.
0 1 0 0|An unsigned tile has only its year on the label.
1 1 1 0|The painting is signed. Its caption gives a title and year but no name.
1 1 0 0|The label lists only the title and year for an unsigned carving.
0 1 1 1|This signed drawing has a caption with the artist and year alone.
1 0 0 0|The unsigned photo has just a title on its card.
1 1 1 1|The caption for a signed vase shows its title, the artist's name and the year.
0 1 0 1|The piece is unsigned. Its label shows a year and an artist but no title.
1 1 1 0|Only the title and year appear under a signed collage.
""")

job(23, "Tie with ribbon? Use it for odd stem counts or gifts, except for pickups in a vase.",
    lambda n,gift,pickup,vase: (n%2 or gift) and not (pickup and vase), """
7 0 1 0|Seven stems, no gift order. The buyer will collect them without a vase.
8 0 0 1|Eight stems in a vase are for delivery. This is not a gift.
8 1 1 1|The gift has eight stems in a vase and will be picked up.
5 0 0 1|The shop will deliver five stems in a vase. No gift service.
12 1 0 1|A dozen stems in a vase are going out for gift delivery.
9 1 1 1|A customer will collect a gift of nine stems in a vase.
10 1 1 0|A ten-stem gift order is for pickup without a vase.
6 0 1 0|The six stems are for pickup with no vase. The buyer has not ordered a gift.
11 0 1 1|Eleven stems in a vase will be collected. It is not a gift order.
4 1 0 0|The gift desk requests four stems delivered without a vase.
9 0 0 0|Nine stems are for delivery with neither a vase nor gift service.
6 1 1 0|A gift of six stems is being collected without a vase.
""")

job(24, "Queue the request? It must arrive strictly after the set opens and strictly before last call.",
    lambda start,call,request: start<request<call, """
18 22 20|The set opens at 18:00. Last call is 22:00. The song came in at 20:00.
19 21 19|A request came at 19:00 for a set opening at 19:00 with last call at 21:00.
16 19 19|Last call was 19:00 after a 16:00 opening. The request arrived at 19:00.
17 20 16|The song came in at 16:00. Opening is 17:00 and last call is 20:00.
15 18 16|The set opens at 15:00 with last call at 18:00. The request is from 16:00.
18 21 22|A 22:00 request follows an 18:00 opening and a 21:00 last call.
17 22 21|A song request arrived at 21:00. Opening was 17:00 and last call is 22:00.
19 23 22|The set opened at 19:00. A request arrived at 22:00 with last call at 23:00.
16 21 16|The song arrived right at the 16:00 opening. Last call is 21:00.
14 17 15|Last call is 17:00 for the set opening at 14:00. The song came in at 15:00.
18 20 20|The 18:00 set has last call at 20:00, exactly when the song came in.
15 20 17|Received at 17:00 for a set that opens at 15:00 and has last call at 20:00.
""")

job(25, "Pair these market stalls? Numbers must differ by one on the same row. At most one stall may sell food.",
    lambda a,b,same,food: abs(a-b)==1 and same and food<2, """
4 5 1 1|Row A has bread at 4 and pottery at 5. Only bread is food.
3 4 0 0|The craft stalls are row A number 3 and row B number 4. Neither sells food.
8 7 1 2|Two food vendors propose stalls 8 and 7, both in row C.
2 4 1 1|One food vendor and one craft vendor want 2 and 4 in row B.
6 5 1 0|Two nonfood booths in row B are numbered 6 and 5.
9 9 0 1|Food stall 9 in row A wants to pair with nonfood stall 9 in row C.
1 2 1 1|Row C number 1 is a nonfood booth. Row C number 2 sells food.
7 6 0 1|A food vendor has row B number 7 and a nonfood vendor has row C number 6.
10 12 1 0|Two nonfood stalls have spots 10 and 12 along row A.
5 4 1 2|Row B spots 5 and 4 are both food stands.
3 2 1 0|Row A numbers 3 and 2 sell crafts only, no food.
8 9 1 1|A food stall at 8 and a nonfood stall at 9 share row B.
""")

job(26, "Archive the folder? It must be unpinned, with last edit and last view both at least 30 days ago.",
    lambda edit, view, pin: min(edit,view)>=30 and not pin, """
31 30 0|Unpinned. Last edited 31 days ago and viewed 30 days ago.
42 8 0|The folder has no pin. The last view was 8 days ago and the last edit 42 days ago.
60 45 1|Pinned folder, last changed 60 days ago and last viewed 45 days ago.
30 35 0|The last edit was 30 days ago. The last view was 35 days ago. There is no pin.
28 32 0|This unpinned folder was viewed 32 days ago and edited 28 days ago.
30 30 1|Both the latest edit and view were 30 days ago. This folder has a pin.
87 54 0|No pin. The most recent view was 54 days ago and the last edit was 87 days ago.
19 6 0|The folder is unpinned. It was last edited 19 days ago and last viewed 6 days ago.
52 29 0|The last edit was 52 days ago and last view 29 days ago. It is unpinned.
31 60 1|This folder is pinned. The last view was 60 days ago and the last edit 31 days ago.
30 30 0|The folder has no pin. Its last view and edit were both 30 days ago.
41 14 1|The pin is still in place. Last edit 41 days ago, last view 14 days ago.
""")

job(27, "Give the puzzle team a bonus? They need at most 2 hints and a finish under 20 minutes, or a finish under 12 with any hints.",
    lambda hints,mins: (hints<=2 and mins<20) or mins<12, """
2 19|The team finished in 19 minutes with two hints.
3 12|Three hints brought the group to a finish in exactly 12 minutes.
4 11|The puzzle took 11 minutes with four hints.
0 20|They solved it without hints at the 20 minute mark.
1 13|The finish came in 13 minutes after a single hint.
3 18|The group needed 18 minutes and three hints.
0 9|It took nine minutes to finish without any hints.
2 20|The last tile went in at 20 minutes. Two hints were used.
5 10|They finished in ten minutes, having asked for five hints.
2 12|They used two hints and finished in 12 minutes flat.
1 21|With one hint, the puzzle was complete at 21 minutes.
0 18|The team finished in 18 minutes on its own, with no hints.
""")

job(28, "Approve the poster? Title size must be at least twice body size. Subtitle size must be strictly between them.",
    lambda t,s,b: t>=2*b and b<s<t, """
24 18 12|The title is 24 points, the subtitle 18 and the body 12.
22 16 12|A 12 point body sits under a 16 point subtitle and 22 point title.
30 15 15|The heading uses 30 points. Both subtitle and body use 15.
32 28 14|The body is 14 points, with a 32 point title and a 28 point subtitle.
26 26 11|Title and subtitle are each 26 points. The body is 11.
18 12 9|The layout uses a title of 18 points, subtitle of 12 and body of 9.
28 30 12|The subtitle is 30 points above a 12 point body. The title is 28 points.
35 20 18|An 18 point body goes with a 20 point subtitle and a 35 point title.
40 19 16|A 40 point title and 19 point subtitle top 16 point body text.
24 10 11|Body text is 11 points. Title size is 24 points and subtitle size is 10.
34 32 17|The title uses 34 points, the body 17 and the subtitle 32.
20 14 12|This design pairs a 20 point title with a 14 point subtitle and a 12 point body.
""")

job(29, "Stitch this quilt strip? A star must be immediately followed by a moon every time. Other shapes can go anywhere.",
    lambda *shapes: all(s!=1 or shapes[i+1:i+2]==(2,) for i,s in enumerate(shapes)), """
1 2 3 4|The strip starts with a star, then a moon, a leaf and a heart.
3 1 4 2|The pieces run leaf, star, heart, moon in that order.
2 1 2 1|The row reads moon, star, moon, star from left to right.
1 2 1 2|Two repeats of star then moon make up the strip.
4 1 2 3|A heart is followed by a star, then a moon and a leaf.
1 1 2 3|In order there are two stars, a moon and a leaf.
2 3 1 2|A moon and leaf come first, then a star and a moon.
1 2 4 1 3|The order is star, moon, heart, star, leaf.
4 3 2 1|The strip reads heart, leaf, moon, star in that order.
3 1 2 2|First a leaf, then a star and finally two moons.
1 3 2 1 2|Left to right the shapes are star, leaf, moon, star, moon.
2 1 2 4|A moon leads, followed by a star, a moon and a heart.
""")

job(30, "Route the train east? Start as marked. Reverse direction for each on switch. Off switches do nothing.",
    lambda east,on: (east+on)%2, """
1 2|The arrow points east. The first and third switches are on, the middle one off.
0 0|West is marked and all three switches are off.
1 1|The train starts east with only the middle switch on.
0 3|The mark points west. The three switches are all on.
1 0|All three switches are off and the starting mark is east.
0 2|Starting west, the train passes two on switches followed by one off switch.
1 3|The marked direction is east. All three switches are on.
0 1|A west arrow comes before the sequence off, on, off.
1 2|The arrow points east. The switches read on, on, off.
0 1|Only the last of three switches is on. The mark says west.
0 2|West is marked. The switch sequence is off, on, on.
1 1|The arrow shows east and the switches read on, off, off.
""")

job(31, "Fit this rug on a 6 by 9 foot board? Lay it flat with no overhang. A quarter turn is fine, but no diagonals.",
    lambda a,b: min(a,b)<=6 and max(a,b)<=9, """
9 6|The rug measures 9 feet wide and 6 feet long.
7 7|A square sample has sides of 7 feet.
5 10|The runner is 5 feet across and 10 feet long.
6 8|The patterned rug is 6 feet by 8 feet.
8 5|The woven sample spans 8 feet by 5 feet.
4 9|A narrow rug is 4 feet wide and 9 feet long.
10 6|The requested display piece measures 10 feet by 6 feet.
7 8|A striped piece is 7 feet across and 8 feet long.
6 6|This square rug measures 6 feet on a side.
9 7|The mat is 9 feet wide with a length of 7 feet.
9 3|The fringed rug has outer dimensions of 9 feet by 3 feet.
5 5|The sample is a square measuring 5 feet along each edge.
""")

job(32, "Show the banner? Run it from one day before opening through closing day unless a new one is up.",
    lambda opened,closed,today,new: opened-1<=today<=closed and not new, """
5 9 4 0|The show runs May 5 to 9. Today is May 4 and no new banner is up.
12 14 15 0|It is May 15. The event ran May 12 to 14. No replacement is on display.
8 18 13 1|The May 8 to 18 sale is on. Today is May 13 and a new banner is up.
20 25 25 0|Today is May 25, closing day for the May 20 opening. No new banner is up.
10 13 8 0|The event runs May 10 to 13. It is May 8 with no new banner on display.
22 26 21 1|It is May 21. A new banner is up. The program runs May 22 to 26.
3 6 3 0|The sale opens May 3 and closes May 6. Today is May 3. No replacement is up.
15 22 19 0|No new banner is up on May 19. The show runs May 15 through 22.
7 10 10 1|The event runs May 7 to 10. A new banner is on display today, May 10.
16 19 14 0|On May 14 the window has no new banner. The sale runs May 16 to 19.
25 29 26 0|The program runs May 25 to 29. It is May 26 and no new banner is up.
4 11 12 1|A new banner is up today, May 12. The show opened May 4 and closed May 11.
""")

job(33, "Play chess outside? Use the courtyard on dry Saturdays and Sundays, and on other dry days if the hall is booked.",
    lambda dry,weekend,booked: dry and (weekend or booked), """
1 1 0|It is a dry Saturday and the hall is free.
0 0 1|The hall is booked this rainy Monday.
1 0 1|Wednesday is dry. Another group booked the hall.
0 1 1|Rain falls on Sunday while the hall is booked.
1 0 0|The hall is open for use on a dry Thursday.
0 1 0|It is raining this Saturday. The hall is free.
1 1 1|A dry Sunday coincides with a hall booking.
1 0 0|Tuesday is dry and no one has booked the hall.
0 0 0|Rain is falling this Friday. The hall is available.
1 0 1|On a dry Monday a rehearsal has booked the hall.
0 1 1|The hall is reserved for a fair on this rainy Saturday.
1 1 0|This Sunday is dry with no bookings for the hall.
""")

job(34, "Offer this poet a spot? Fill remaining open mic slots in signup order. Skip anyone ahead who has withdrawn.",
    lambda slots,ahead,withdrawn: slots>ahead-withdrawn, """
3 4 2|Three slots remain. Of four poets ahead of this one, two have withdrawn.
2 2 0|Two places are open. Two earlier signups are both still in line.
1 3 3|The last slot is open. All three people ahead have dropped out.
4 6 2|Four slots remain. Six signed up ahead and two of those quit.
2 3 2|There are two openings. Three signed up before this poet, but two withdrew.
1 2 1|One opening remains. One of the two people ahead stepped aside.
5 4 0|Five remain open. Four poets are ahead and none has withdrawn.
3 5 1|One of five earlier poets has left the line. Three spots are open.
2 1 0|One earlier poet is still waiting for one of two open slots.
4 5 2|There are five earlier names, two of them withdrawn. Four openings remain.
1 0 0|This poet heads the line with a single open slot.
2 4 1|Two spots remain and only one of the four poets ahead has withdrawn.
""")

job(35, "Flag an umbrella match? At least two features must agree among color, handle shape and pattern.",
    lambda c,h,p: c+h+p>=2, """
1 1 0|Lost a red hooked umbrella with dots. Found a red hooked one with stripes.
0 1 0|The missing one is blue, straight and plain. The found one is red, straight and dotted.
1 0 1|Reported green with a hook and stripes. Found green with a straight handle and stripes.
0 0 0|Lost yellow, straight and dotted. Found blue, hooked and plain.
0 1 1|The lost one is red, hooked and plain. The one here is green, hooked and plain.
1 0 0|The report says yellow, straight and striped. The umbrella here is yellow, hooked and plain.
1 1 1|Both the report and the found umbrella show blue, hooked and dotted.
0 0 1|Missing green with a straight handle and dots. Found red with a hook and dots.
1 1 0|Lost blue with a straight handle and stripes. Found blue with a straight handle and dots.
0 1 0|Lost green, hooked and striped. Found yellow, hooked and dotted.
1 0 1|Reported red, straight and plain. Found red, hooked and plain.
0 1 1|Missing yellow with a hook and stripes. Found blue with a hook and stripes.
""")

job(36, "Pick this book? Every reader must agree, and paperback or audio must be available.",
    lambda all_agree,paper,audio: all_agree and (paper or audio), """
1 0 1|All readers agreed. There is an audio edition but no paperback.
0 1 1|One reader declined. Both audio and paperback editions are available.
1 0 0|The vote was unanimous in favor. There is neither a paperback nor an audio edition.
0 1 0|Two people voted against it. It is in paperback but has no audio version.
1 1 0|Everyone agreed. The book is out in paperback only.
0 0 1|Only an audio version is available. All but one reader agreed.
0 0 0|The group was split. Neither paperback nor audio is available.
1 1 1|All members agreed to read it. Both paperback and audio are in stock.
0 1 1|A majority agreed but two refused. The book is on offer in both audio and paperback.
1 0 0|All readers are willing. The only edition is hardcover, with no audio or paperback.
0 0 1|Half the circle declined. There is audio but no paperback.
0 1 0|Paperback is available, audio is not. One member will not read it.
""")

job(37, "Use this mural mix? Require exactly 2 cups blue per cup of white. Allow up to 1 extra cup of gray.",
    lambda b,w,g: b==2*w and g<=1, """
4 2 1|The bucket has 4 cups of blue, 2 of white and 1 of gray.
6 3 2|The painter used 3 cups of white, 2 of gray and 6 of blue.
3 2 0|There are 3 cups of blue and 2 of white, with no gray.
8 4 0|Four cups of white went into eight cups of blue. No gray was added.
2 1 1|One cup each of gray and white was mixed with two cups of blue.
4 3 1|The mix contains 3 cups of white, 4 cups of blue and 1 cup of gray.
10 5 1|Ten cups blue, one cup gray and five cups white are mixed together.
5 2 1|A cup of gray was added to 5 cups blue and 2 cups white.
8 4 2|The bucket contains 8 cups blue, 4 cups white and 2 cups gray.
6 3 0|The mix uses 6 cups of blue and 3 cups of white without gray.
2 4 0|Four cups of white are mixed with two cups of blue and no gray.
7 4 1|The artist used one cup gray, four cups white and seven cups blue.
""")

job(38, "Deliver this parcel to the lobby? Use it unless the latest message asks for the desk or locker.",
    lambda latest: latest==0, """
0|The recipient sent no delivery instructions.
0|After first asking for the desk, the recipient wrote to use the lobby instead.
1|The sole message asks for delivery to the front desk.
0|The only note asks for a lobby drop.
0|First the recipient chose a locker, then sent a message asking for the lobby.
2|A morning lobby request was replaced in the afternoon with a locker request.
0|The sole message says any of the three locations is fine.
0|At 09:00 the desk was requested. At 10:00 the recipient withdrew all preferences.
0|One note says the time is flexible. It gives no preference on location.
1|The recipient switched from the locker to the desk in the latest note.
0|One message asked for a locker. A later note gave no preference after all.
0|At noon the request changed from the lobby to the desk, then at 13:00 back to the lobby.
""")

job(39, "Skip as a duplicate? A saved recipe must match both the main ingredient and the cooking method.",
    lambda a,b,c,d,e,f: (a,b) in ((c,d),(e,f)), """
1 1 1 2 2 1|Proposed baked apple. Saved dishes are grilled apple and baked pear.
2 2 2 2 3 1|The new dish is grilled pear. Grilled pear and baked peach are on file.
3 1 3 2 1 1|The proposal is baked peach. Saved recipes are grilled peach and baked apple.
1 2 2 1 1 2|Grilled apple is proposed. The file lists baked pear and grilled apple.
2 1 3 2 1 2|Baked pear is new to review. Both saved dishes are grilled, one peach and one apple.
3 2 3 2 2 2|A grilled peach is proposed. Grilled peach and grilled pear are saved.
1 1 1 1 2 2|The new recipe is baked apple. The file has baked apple and grilled pear.
2 2 2 1 1 2|Consider grilled pear. Earlier recipes are baked pear and grilled apple.
3 1 1 2 3 1|Saved dishes are grilled apple and baked peach. The proposal is baked peach.
1 2 3 2 1 1|The proposed grilled apple joins a review of saved grilled peach and baked apple.
2 1 2 2 3 1|The file holds grilled pear and baked peach. The proposed recipe is baked pear.
3 2 1 1 2 2|Grilled peach is proposed. The two saved recipes are baked apple and grilled pear.
""")

job(40, "Move rehearsal to B? B must be free and either A must be occupied or the director must ask for B.",
    lambda b,a,request: b and (a or request), """
1 1 0|A is in use and B is open. The director has no room preference.
1 0 0|Both rooms are free. The director says either will do.
0 0 1|The director wants B. A is empty but B is in use.
1 0 1|The director picked B and both rooms are available.
0 1 0|Room A hosts a play and B hosts a reading. The director has no preference.
1 1 1|B is vacant and A is taken. The director asks for B.
0 1 1|Both rooms are occupied despite a specific request for B.
1 0 0|A and B are empty. The director asks to keep A.
1 1 0|A hosts a workshop. B is free, and no room request came in.
0 0 0|A is available. A choir has B and the director has made no request.
1 0 1|Neither room is in use. The director explicitly asks to rehearse in B.
1 1 1|Room A is occupied by a cast meeting. B is free and the director asks to use it.
""")

assert groups == list(range(1,41))
assert len(cases) == len(items) == len(answers) == 480
assert len(questions)==40
assert set(answers)=={f"j{i:02}-{j:02}" for i in range(1,41) for j in range(1,13)}
(OUT/"inputs.jsonl").write_text("".join(json.dumps(c, ensure_ascii=True)+"\n" for c in cases), encoding="ascii")
(OUT/"labels.json").write_text(json.dumps(answers,indent=2)+"\n", encoding="ascii")
print(len(groups),len(cases),len(answers),min(lengths),sum(lengths)/len(lengths),max(lengths),sum(130<=n<=190 for n in lengths))
