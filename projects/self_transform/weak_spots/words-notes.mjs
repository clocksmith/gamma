// Messy notes, threads and minutes whose final state is asked for as JSON.
import { facts, fence } from './words-lib.mjs';

const kind = 'notes';
const task = (name, level, ask, want, bad, sets) => ({
  name, kind, level, ask, check: facts(want, sets), good: fence(JSON.stringify(want, null, 2), 'json'),
  bad: bad.map(([why, change]) => ({ why, reply: fence(JSON.stringify({ ...want, ...change }, null, 2), 'json') })),
});

export const tasks = [task('notes_team_day', 'medium', `These are my running minutes for our team day. I need the final state as JSON for the booking tool. The year is 2027.

Wed 2 June. Present: Ines, Tomasz, Priya, Kofi.
- Date: Thursday 24 June.
- Place: the boat house on the lake, rent 480 euros. Ines books it.
- 24 people according to the survey, the four of us included.
- Lunch from the caterer at 18 euros a head. Tomasz places the order.
- Priya looks after the bus. It should leave the office at 8:30.

Mon 7 June.
- The boat house is taken on the 24th. The owner offers the Friday of the same week at the same rent. Everybody is fine with that.
- Kofi: two of the 24 have left the company since the survey. One new colleague starts on 14 June and is coming along.
- Tomasz is on leave from tomorrow, so Kofi takes over the lunch.

Thu 10 June.
- The bus company can only do 9:15. Priya finds that too late and will ask another firm.
- The caterer's 18 euros turn out to be without drinks. With drinks it is 21. We take it with drinks.
- Ines asks if we should move to the barn in case of bad weather. No, the boat house has a roof.

Mon 14 June.
- The second bus firm has confirmed 8:45. Booked.
- Marta from accounts has to cancel, nobody takes the free place.
- The grill at the boat house is broken, so the owner takes 50 euros off the rent.

Use exactly these keys:
- "date": the day of the event, as YYYY-MM-DD
- "place": "boat house" or "barn"
- "people": the number of people who come, as a number
- "rent_euros": the rent we pay, as a number
- "lunch_total_euros": the lunch for everybody who comes, as a number
- "lunch_ordered_by": first name
- "bus_leaves": the time as HH:MM

Reply with the JSON object only.`,
{ date: '2027-06-25', place: 'boat house', people: 22, rent_euros: 430, lunch_total_euros: 462, lunch_ordered_by: 'Kofi', bus_leaves: '08:45' }, [
  ['the first date', { date: '2027-06-24' }],
  ['Marta is still counted', { people: 23, lunch_total_euros: 483 }],
  ['the lunch without drinks', { lunch_total_euros: 396 }],
  ['Tomasz still orders the lunch', { lunch_ordered_by: 'Tomasz' }],
]),
task('notes_flat_handover', 'hard', `Here is my e-mail thread with my landlady about the handover of my flat. Please pull out how things stand after the last mail, as JSON. All dates are in 2027.

Dana, 3 March: Hello Ruth, can we do the handover on Monday 29 March at 10:00? I have three keys to the front door and one to the cellar. My deposit was 1,450 euros.

Ruth, 4 March: Hello Dana, the painter works in the flat that Monday until noon. Let's meet two hours after that. The deposit was 1,400 euros, please look at the contract. The other 50 were for the bike stand. Those you get back in cash at the handover. The deposit I transfer a week later.

Dana, 9 March: You're right, I found the contract. By the way, one of the three front door keys turned out to be for my sister's shed, so it is one fewer. And could I leave the kitchen shelves to the next tenant for 80 euros?

Ruth, 11 March: Mr Vale, who moves in after you, would take the shelves but offers 60. If you agree, I add that to my transfer and collect it from him.

Dana, 12 March: Agreed. My sister has the cellar key at the moment. She'll post it to you, so I'll only bring the front door keys.

Ruth, 22 March: The painter is ill and comes one day later than planned, at the same hours. Our appointment moves with him. Also, I saw yesterday that a window handle is broken. The new one costs 35 euros, which I'll take off the transfer.

Dana, 23 March: The new day is fine, but I'm at work until three. Would half past three do?

Ruth, 24 March: Half past three is good. Forget the window handle, my insurance pays for it. The cellar key came in the post this morning.

Use exactly these keys:
- "handover": day and time of the handover, as YYYY-MM-DD HH:MM
- "painter_day": the day the painter comes, as YYYY-MM-DD
- "keys_to_bring": how many keys Dana brings to the handover, as a number
- "cash_euros": what Dana gets in cash at the handover, as a number
- "transfer_euros": what Ruth transfers to Dana in all, as a number
- "cellar_key_with": first name of the person who has the cellar key now
- "shelves_go_to": surname of the person who gets the shelves

Reply with the JSON object only.`,
{ handover: '2027-03-30 15:30', painter_day: '2027-03-30', keys_to_bring: 2, cash_euros: 50, transfer_euros: 1460, cellar_key_with: 'Ruth', shelves_go_to: 'Vale' }, [
  ['the window handle is still taken off', { transfer_euros: 1425 }],
  ['the day before the painter fell ill', { handover: '2027-03-29 15:30', painter_day: '2027-03-29' }],
  ['the key to the shed is counted', { keys_to_bring: 3 }],
  ['the cash is in the transfer as well', { transfer_euros: 1510 }],
  ['the cellar key is still with the sister', { cellar_key_with: 'sister' }],
]),
task('notes_school_fair', 'easy', `Please read the messages from our parents' group and give me the final plan for our stall as JSON.

Lena: The school fair is on Saturday 15 May 2027, the stalls open at 11:00. Who brings what?
Omar: Two apple cakes from me.
Bea: I'll bring 10 litres of lemonade.
Jun: And I'll make 40 muffins.
Lena: Great! I'll bring the table and the cash box.
Omar: Bad news, our oven is broken. No cakes from me, but I'll bring paper plates and napkins.
Pia: Then I'll take over Omar's cakes. Same number, but with plums.
Lena: The school has just moved the opening to 10:30. Please let us all be there 45 minutes before that to set up.
Jun: 40 won't be enough. I'll make it 60.
Bea: Does anybody need my lemonade? The school sells drinks itself.
Lena: Good point, then we don't offer any drinks. Bea, could you bring the cash box instead? Then I only have to carry the table.
Bea: Will do.
Lena: If it rains, we're in the gym. If it stays dry, we're in the yard.
Lena, Friday evening: The caretaker has decided, all the stalls are in the gym. See you tomorrow!

Use exactly these keys:
- "opens": when the stalls open, as HH:MM
- "set_up_from": when everybody should be there, as HH:MM
- "place": "gym" or "yard"
- "muffins": a number
- "cakes": a number
- "cakes_from": first name
- "cash_box_from": first name
- "litres_of_lemonade": what we bring in the end, a number

Reply with the JSON object only.`,
{ opens: '10:30', set_up_from: '09:45', place: 'gym', muffins: 60, cakes: 2, cakes_from: 'Pia', cash_box_from: 'Bea', litres_of_lemonade: 0 }, [
  ['counts back from the old opening time', { set_up_from: '10:15' }],
  ['Lena still has the cash box', { cash_box_from: 'Lena' }],
  ['adds 60 muffins to the 40', { muffins: 100 }],
  ['the lemonade is still in', { litres_of_lemonade: 10 }],
]),
task('notes_print_order', 'medium', `These are our phone notes on print order 2231 for the Harbour Choir. I have to write the job sheet and need what is valid now, as JSON. All dates are in 2027.

12 April, Nils: Programme booklet for the summer concert, 16 pages, 600 copies, glossy paper. Cover in colour, inside black. They collect it on 7 May.
13 April, Nils: Price agreed: 1.20 euros a copy from 500 copies on, 1.40 below that. Proofs go to Mrs Adeyemi.
15 April, Rosa: Mrs Adeyemi rang. Glossy paper shines too much under the stage lights, they want matt. Also four more pages for the song texts. I said the prices per copy stay as they are.
19 April, Rosa: The choir's treasurer rang. 600 is too many, 450 will do.
20 April, Nils: Told the treasurer that 450 copies cost more in total than 500 would. The treasurer laughed and took 500.
22 April, Rosa: Mrs Adeyemi is away from tomorrow until after the concert. Mr Lindqvist gets the proofs from now on. He would like the inside in colour as well. I told him the extra price, he'll think about it.
26 April, Nils: Mr Lindqvist says colour inside is too dear, it stays as it was. But they don't want to collect the booklets any more. We deliver to the church office, one day before the day they wanted to collect. That costs 15 euros on top.
28 April, Rosa: Proof approved. Printing starts on Friday.

Use exactly these keys:
- "pages": a number
- "copies": a number
- "paper": "glossy" or "matt"
- "inside": "black" or "colour"
- "handover": "delivery" or "collection"
- "handover_day": the day of the delivery or collection, as YYYY-MM-DD
- "proofs_to": surname only
- "total_euros": the price of the whole order with everything that comes on top, as a number

Reply with the JSON object only.`,
{ pages: 20, copies: 500, paper: 'matt', inside: 'black', handover: 'delivery', handover_day: '2027-05-06', proofs_to: 'Lindqvist', total_euros: 615 }, [
  ['450 copies', { copies: 450, total_euros: 645 }],
  ['the delivery is missing in the total', { total_euros: 600 }],
  ['the day of the collection', { handover_day: '2027-05-07' }],
  ['colour inside, which was only asked about', { inside: 'colour' }],
  ['four pages instead of four more', { pages: 4 }],
]),
task('notes_outage_chat', 'medium', `This is the chat of our on-call team from the night of Sunday 9 May 2027. I need the facts for the incident report, as JSON, the way the team saw them at the end.

03:12 Ada: Alarm. The checkout of the shop returns errors.
03:15 Ada: My first guess is the payment provider, but their status page is green.
03:21 Ben: I'm here. The search is broken too, so it's more than the checkout.
03:30 Ben: The disk of db-2 is full. That's what the checkout trips over.
03:41 Ada: I've cleared the old logs there. The checkout has been working again since 03:39.
03:48 Ben: The search is still down.
03:55 Caro: Morning. The search doesn't use that database at all, so the disk can't be the reason.
04:02 Caro: Found it: the certificate of the search server ran out.
04:10 Caro: New certificate is in, the search answers.
04:12 Ada: Looking at the graphs, the checkout errors began at 02:57 already. The alarm came late.
04:20 Ben: A correction from me: the full disk was the one of db-3. I misread the name. Ada cleaned up the right machine.
04:31 Ada: Did we lose orders?
04:40 Caro: The log has 37 failed orders. 9 of those are our own test orders, they don't count.
04:52 Ben: Who writes the report? I could do it by Wednesday.
04:53 Ada: That's too late, it has to be there on Tuesday. I'll write it.
04:58 Caro: Ada, you're on holiday from tomorrow. I'll take it, same deadline.
04:59 Ada: Oh, right. Thanks!

Use exactly these keys:
- "checkout_down_from": as HH:MM
- "checkout_up_from": as HH:MM
- "checkout_down_minutes": the time between these two, as a number
- "full_disk_on": the name of the machine
- "search_cause": "payment provider", "disk" or "certificate"
- "customer_orders_failed": a number
- "report_by": first name
- "report_due": as YYYY-MM-DD

Reply with the JSON object only.`,
{ checkout_down_from: '02:57', checkout_up_from: '03:39', checkout_down_minutes: 42, full_disk_on: 'db-3', search_cause: 'certificate', customer_orders_failed: 28, report_by: 'Caro', report_due: '2027-05-11' }, [
  ['counts from the alarm', { checkout_down_from: '03:12', checkout_down_minutes: 27 }],
  ['the machine that Ben misread', { full_disk_on: 'db-2' }],
  ['counts the test orders', { customer_orders_failed: 37 }],
  ['Ada still writes the report', { report_by: 'Ada' }],
]),
task('notes_film_shoot', 'hard', `I join the crew of a short film tomorrow and got this thread. Please work out the valid shooting plan as JSON. The shoot is in the week from Monday 14 to Friday 18 June 2027.

1 June, Hal (director): Scene 1 beach, Monday. Scene 2 kitchen, Tuesday. Scene 3 ferry, Wednesday. Scene 4 beach, Thursday. Scene 5 car park, Friday. We start at 07:00 every day. Mira plays in scenes 1, 2 and 4, Joon in 2, 3 and 5, Old Sam only in 3.
3 June, Hal: The ferry company can only give us Thursday, so scenes 3 and 4 swap their days.
4 June, Edda (locations): The tide is wrong on Monday, a beach scene won't work then. On Wednesday it's fine. The kitchen is free all week. The car park we can have on Monday or Friday.
5 June, Hal: Then scene 5 moves to Monday, and scene 1 joins scene 4, it's the same beach anyway. Friday becomes our spare day.
8 June, Hal: Mira can't work on Tuesday. The kitchen moves to the spare day.
9 June, Edda: The car park rang. There is a market on Monday after all, only Friday is left.
9 June, Hal: All right, then we shoot scene 5 on Friday too, right after the kitchen. So we don't shoot on Monday and Tuesday at all, and the crew travels on Tuesday.
10 June, Hal: On the beach day we start at 05:30 because of the light. The other days stay as they were. Old Sam is ill. We don't look for anybody new, Joon speaks those lines as well.
11 June, Edda: Careful, the old plan says Sandby for the beach. We're at Norrvik.

Use exactly these keys:
- "scene_days": an object with the keys "1" to "5", each with the day of that scene as YYYY-MM-DD
- "first_start": the start time on the first shooting day, as HH:MM
- "last_start": the start time on the last shooting day, as HH:MM
- "mira_days": a list of the days on which Mira plays, as YYYY-MM-DD, earliest first
- "scene_3_cast": a list of the names of all who play in scene 3
- "beach": the name of the place

Reply with the JSON object only.`,
{ scene_days: { 1: '2027-06-16', 2: '2027-06-18', 3: '2027-06-17', 4: '2027-06-16', 5: '2027-06-18' }, first_start: '05:30', last_start: '07:00', mira_days: ['2027-06-16', '2027-06-18'], scene_3_cast: ['Joon'], beach: 'Norrvik' }, [
  ['scene 5 on Monday', { scene_days: { 1: '2027-06-16', 2: '2027-06-18', 3: '2027-06-17', 4: '2027-06-16', 5: '2027-06-14' }, first_start: '07:00' }],
  ['Old Sam is still in scene 3', { scene_3_cast: ['Joon', 'Old Sam'] }],
  ['the start of the old plan on the beach day', { first_start: '07:00' }],
  ['the kitchen is still on Tuesday', { scene_days: { 1: '2027-06-16', 2: '2027-06-15', 3: '2027-06-17', 4: '2027-06-16', 5: '2027-06-18' }, mira_days: ['2027-06-15', '2027-06-16'] }],
], ['scene_3_cast']),
task('notes_garage_van', 'easy', `Below are our workshop notes on Mr Haddad's blue van. I'm writing the bill and need the final state as JSON.

Mon 8:10 Mr Haddad brings the van. The brakes squeal. Would like it back on Wednesday.
Mon 11:00 Front brake pads are worn out, front discs still fine, rear brakes all right. Pads cost 90 euros, labour 120.
Mon 11:30 Rang him, he agrees. He also wants his winter tyres fitted and will bring them over.
Tue 9:00 Looked again with the wheels off. I was wrong about the discs, the left front one has a crack. Front discs are only sold as a pair, 140 euros the pair. No extra labour.
Tue 9:20 Rang him, he agrees to the discs. Forget the tyres, he can't find them.
Tue 15:00 The discs won't arrive before tomorrow evening. So the van is ready on Thursday at noon at the earliest.
Tue 15:10 Mr Haddad is away from tomorrow, his wife will collect the van.
Wed 14:00 The discs came early. Fitted them with the new pads, test drive fine.
Wed 14:20 Rang Mrs Haddad. She can't come today, she'll be here tomorrow when we open at 8:00.
Wed 14:30 The boss says: 10 euros off the bill because they had to wait.

Use exactly these keys:
- "new_parts": a list with those of these parts that we fitted: "front pads", "rear pads", "front discs", "rear discs", "winter tyres"
- "bill_euros": what they have to pay in the end, as a number
- "collected_by": "Mr Haddad" or "Mrs Haddad"
- "collection_day": the English name of the weekday
- "collection_time": as HH:MM

Reply with the JSON object only.`,
{ new_parts: ['front pads', 'front discs'], bill_euros: 340, collected_by: 'Mrs Haddad', collection_day: 'Thursday', collection_time: '08:00' }, [
  ['the 10 euros are not taken off', { bill_euros: 350 }],
  ['the discs are missing', { new_parts: ['front pads'], bill_euros: 200 }],
  ['the time from before the discs came', { collection_time: '12:00' }],
  ['the day on which the van was ready', { collection_day: 'Wednesday' }],
], ['new_parts']),
task('notes_garden_club', 'medium', `I keep the website of our allotment club. Please turn these minutes into JSON with what is valid now.

Minutes of the yearly meeting, 6 March 2027
1. Cash. The club starts the year with 3,200 euros.
2. Yearly fee. The board would like to raise it from 60 to 75 euros. Mr Brandt moves 70 instead. Vote on 70: 19 for, 14 against. With that, the board's proposal is off the table. The new fee applies from 2028 on.
3. Water pump. There are two offers, Keller for 850 euros and Novak for 790. The meeting picks Novak.
4. Fence. The repair would cost about 600 euros. Put off until next year.
5. Summer party. 300 euros are set aside. 20 for, 13 against.
6. Elections. Mr Brandt stays in the chair. Ms Okafor doesn't stand as treasurer again. Ms Lind gets 17 votes, Mr Perez 16. Ms Lind accepts.
7. Any other business. Ms Okafor points out that Novak's price is without fitting, which would be another 120 euros. Keller's price includes it. The meeting takes back its decision under item 3 and gives the job to Keller.

Added on 15 March
Ms Lind has written that she can't take up the office for reasons of health. Under our rules the person with the next most votes moves up. Mr Perez has agreed. The brewery gives 100 euros towards the summer party, so the club itself has to set aside only the rest.

Use exactly these keys:
- "fee_2027_euros": a number
- "fee_2028_euros": a number
- "pump_firm": the name of the firm
- "pump_euros": what the pump costs with fitting, a number
- "party_euros": what the club itself sets aside for the party, a number
- "cash_left_euros": the cash at the start of the year minus the club's own money for the pump and the party, a number
- "chair": surname only
- "treasurer": surname only

Reply with the JSON object only.`,
{ fee_2027_euros: 60, fee_2028_euros: 70, pump_firm: 'Keller', pump_euros: 850, party_euros: 200, cash_left_euros: 2150, chair: 'Brandt', treasurer: 'Perez' }, [
  ['the new fee already in 2027', { fee_2027_euros: 70 }],
  ['Novak still builds the pump', { pump_firm: 'Novak', pump_euros: 910, cash_left_euros: 2090 }],
  ['Ms Lind is still treasurer', { treasurer: 'Lind' }],
  ['the party without the money from the brewery', { party_euros: 300, cash_left_euros: 2050 }],
])];
