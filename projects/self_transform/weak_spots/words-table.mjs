// Messy lists and prose that become clean CSV.
import { fence, table } from './words-lib.mjs';

const kind = 'table';
// Each bad reply is the right CSV with some text replaced.
const task = (name, level, ask, want, numbers, bad) => ({
  name, kind, level, ask, check: table(want, numbers), good: fence(want, 'csv'),
  bad: bad.map(([why, ...swaps]) => ({ why, reply: fence(swaps.reduce((t, [a, b]) => { if (!t.includes(a)) throw Error(`${name}: "${a}" is not there`); return t.replace(a, b); }, want), 'csv') })),
});

export const tasks = [task('table_bike_rentals', 'medium', `This is Saturday's page from the notebook of our bike rental. Please turn it into clean CSV.

- Bike 4, Ferrari, out 9:05, back at quarter to eleven
- No. 7: Lund took it at half past nine for exactly 90 minutes
- Achebe, bike 2, from 10.15, was away for 2 h 20
- the 4 again, this time Pohl, 11:00 to 12:10
- Lund brought no. 7 back in time (see above), nothing broken
- bike 5: Okoro had reserved it for 3 pm but never came
- bike 9, Nakamura, left at 14h00, back after three quarters of an hour
- bike 2 went out again at ten past one with Ferrari, returned 3.40 pm

Header: bike,customer,out,back,minutes

- One row for each rental that really took place.
- "bike" is the number alone, "customer" the surname as written.
- "out" and "back" are times on the 24-hour clock as HH:MM, "minutes" is the whole time in between.
- Sorted by "out", earliest first.

Reply with the CSV only, header first, with commas between the values.`,
`bike,customer,out,back,minutes
4,Ferrari,09:05,10:45,100
7,Lund,09:30,11:00,90
2,Achebe,10:15,12:35,140
4,Pohl,11:00,12:10,70
2,Ferrari,13:10,15:40,150
9,Nakamura,14:00,14:45,45`, ['bike', 'minutes'], [
  ['"quarter to eleven" read as 11:15', ['10:45,100', '11:15,130']],
  ['Okoro, who never came, has a row', ['14:45,45', '14:45,45\n5,Okoro,15:00,15:00,0']],
  ['the last two rows are not sorted', ['2,Ferrari,13:10,15:40,150\n9,Nakamura,14:00,14:45,45', '9,Nakamura,14:00,14:45,45\n2,Ferrari,13:10,15:40,150']],
  ['2 h 20 taken as 2.2 hours', ['12:35,140', '12:27,132']],
]),
task('table_plant_orders', 'hard', `Four customers ordered plants by e-mail. I need one clean list for packing and billing, as CSV. The messages, oldest first:

1. Morgenrot: "Two dozen lavender and one tray of thyme, please."
2. Brandt: "Hello, I'd like 12 sage and 6 thyme."
3. Seeblick: "For our terrace: 5 trays of lavender and a dozen sage."
4. Morgenrot: "Could you make that three trays of thyme instead of one?"
5. Voss: "30 sage and 30 thyme, please."
6. Brandt: "Please add another half dozen sage to my order."
7. Seeblick: "We measured the beds again. One tray of lavender fewer, and no sage at all."
8. Voss: "Did our order of 30 sage and 30 thyme arrive? I never got an answer."

A tray holds 8 plants. One plant costs 3.20 euros for lavender, 2.75 for sage and 2.40 for thyme. If a customer's final order has 24 or more of one plant, that customer gets 10% off for this plant.

Header: plant,customer,count,euros

- One row for each plant and customer with something left to deliver. Plants in small letters, customers as written above.
- "count" is the number of single plants, "euros" the price of the whole row after any discount, with two decimals.
- Sorted by plant from A to Z, and within a plant by count, largest first.

Reply with the CSV only, header first, with commas between the values.`,
`plant,customer,count,euros
lavender,Seeblick,32,92.16
lavender,Morgenrot,24,69.12
sage,Voss,30,74.25
sage,Brandt,18,49.50
thyme,Voss,30,64.80
thyme,Morgenrot,24,51.84
thyme,Brandt,6,14.40`, ['count', 'euros'], [
  ['the three trays are added to the first one', ['Morgenrot,24,51.84', 'Morgenrot,32,69.12']],
  ['the question from Voss is counted as a second order', ['sage,Voss,30,74.25', 'sage,Voss,60,148.50'], ['thyme,Voss,30,64.80', 'thyme,Voss,60,129.60']],
  ['no discount at exactly 24', ['24,69.12', '24,76.80'], ['24,51.84', '24,57.60']],
  ['a row with nothing to deliver', ['sage,Brandt,18,49.50', 'sage,Brandt,18,49.50\nsage,Seeblick,0,0.00']],
]),
task('table_phone_list', 'easy', `Please clean up my phone list so that I can import it. This is what I have:

Karin Holm, 070-174 06 12
Dev Patel (London) +44 7700 900123
Olle Berg: 08-465 004 10
Holm, Karin / +46 70 174 06 12
Tess Moreau 0044 (0)7700 900 456
Sven Falk, 070 174 06 33. Changed in May: the last two digits are now 48, the rest is the same.
Lotta Dahl shares a line with Olle Berg

Numbers without a country code are Swedish. Sweden has the code 46, and the 0 at the beginning falls away behind it. 00 at the beginning means the same as +. A zero in brackets is left out.

Header: last_name,first_name,phone

- One row for each person, even if someone is on the list twice.
- "phone" is the number that is valid now: a plus sign, the country code and then only digits, without spaces.
- Sorted by last name from A to Z.

Reply with the CSV only, header first, with commas between the values.`,
`last_name,first_name,phone
Berg,Olle,+46846500410
Dahl,Lotta,+46846500410
Falk,Sven,+46701740648
Holm,Karin,+46701740612
Moreau,Tess,+447700900456
Patel,Dev,+447700900123`, [], [
  ['the 0 stays behind the country code', ['Berg,Olle,+46846500410', 'Berg,Olle,+460846500410'], ['Dahl,Lotta,+46846500410', 'Dahl,Lotta,+460846500410']],
  ['the old number of Sven Falk', ['+46701740648', '+46701740633']],
  ['Karin Holm twice', ['Moreau,', 'Holm,Karin,+46701740612\nMoreau,']],
  ['Lotta Dahl is missing', ['Dahl,Lotta,+46846500410\n', '']],
]),
task('table_race_results', 'medium', `I noted the finishing times of our club race on the back of an envelope. Please make a results table of it as CSV.

Kim: 1 h 02 min 15 s
Adeola: 62:48, in minutes and seconds
Ruben came in two seconds behind Kim
Wanda: 3,801 seconds by my watch
Petra crossed the line hand in hand with Adeola, so the same time
Igor: 58:59, but he took the short cut through the wood. Disqualified.
Hana: 1:05:02
Leo had a cold and didn't start.
PS: I misread my own writing for Hana. It's 1:05:20.

Header: rank,name,seconds,behind

- Only those who started and were not disqualified get a row.
- "seconds" is the whole time in seconds. "behind" is how many seconds later than the winner someone came in, so 0 for the winner.
- People with the same time share a rank, and the next rank is left out: after 1, 2, 2 comes 4.
- Sorted by rank, and people with the same rank by name from A to Z.

Reply with the CSV only, header first, with commas between the values.`,
`rank,name,seconds,behind
1,Kim,3735,0
2,Ruben,3737,2
3,Adeola,3768,33
3,Petra,3768,33
5,Wanda,3801,66
6,Hana,3920,185`, ['rank', 'seconds', 'behind'], [
  ['the ranks go on without a gap', ['5,Wanda', '4,Wanda'], ['6,Hana', '5,Hana']],
  ['the misread time of Hana', ['3920,185', '3902,167']],
  ['"behind" counts from the person before', ['3801,66', '3801,33'], ['3920,185', '3920,119'], ['Adeola,3768,33', 'Adeola,3768,31'], ['Petra,3768,33', 'Petra,3768,0']],
  ['Petra is missing', ['3,Petra,3768,33\n', '']],
]),
task('table_timber_stock', 'medium', `We counted the boards in our workshop, and everybody wrote in their own way. Please turn the notes into one stock list as CSV.

- Oak: 4 boards, 2.4 m by 20 cm
- 6 pine planks, 8 feet long and 6 inches wide
- Ash, one piece, 1 m 85 long, 14.5 cm wide
- another 3 oak boards, 240 cm x 200 mm
- Beech: five pieces, 36 in x 4 in
- pine, 1,200 x 90 mm, two of them
- 3 more pieces of ash, as wide as the other one but only half as long
- One of the 8-foot pine planks was cracked. It went into the stove after the count.
- A box with about 10 oak offcuts. Nobody measured them, please leave them out.

One inch is 25.4 mm, and one foot is 12 inches. The first measure is always the length.

Header: wood,length_mm,width_mm,pieces

- "wood" in small letters. Lengths and widths in millimetres, rounded to the nearest whole number.
- Boards of the same wood with the same length and width go into one row.
- "pieces" is what we have now.
- Sorted by wood from A to Z, and within one wood by length, longest first.

Reply with the CSV only, header first, with commas between the values.`,
`wood,length_mm,width_mm,pieces
ash,1850,145,1
ash,925,145,3
beech,914,102,5
oak,2400,200,7
pine,2438,152,5
pine,1200,90,2`, ['length_mm', 'width_mm', 'pieces'], [
  ['the oak boards stand in two rows', ['oak,2400,200,7', 'oak,2400,200,4\noak,2400,200,3']],
  ['the burned plank is still counted', ['2438,152,5', '2438,152,6']],
  ['cut off instead of rounded', ['914,102', '914,101']],
  ['a foot taken as 30 cm', ['2438', '2400']],
]),
task('table_trip_expenses', 'hard', `Please turn my notes from a work trip in March 2027 into an expense list as CSV.

- Train to the airport on 3.3., 24.60 euros
- Dinner in London on 4 March, £30.60, plus £3.40 tip on the same receipt
- Taxi on 5 March, £20.40. My colleague Ben gave me half of it back in cash.
- Hotel in London, 4 to 6 March, paid when I left: £238.00
- Flight to New York on 7 March, 396 US dollars
- SIM card for the work phone, bought on the 7th, $33
- Lunch with the client on 8/3, $68
- Museum, also on the 8th, $25. That was private.
- From my card statement, which is written the American way: "03/07/2027 AIRLINE 396.00 USD", "03/10/2027 HOTEL NEW YORK 517.00 USD"
- $22 of the New York hotel bill was the minibar, also private.
- Taxi home on 11 March, 31 euros. The driver had no receipt for me.

Our rules: private costs are not paid. If someone gives you money back, only the rest counts. Without a receipt we pay at most 20 euros for one item. I have receipts for everything except the taxi home.

1 euro is 1.10 US dollars or 0.85 pounds.

Header: date,category,euros

- One row for each expense that the firm pays, no expense twice. Nothing is added up across expenses.
- "date" is the day of payment as YYYY-MM-DD.
- "category" is one of: transport (flights too), hotel, meals, other.
- "euros" is the amount the firm pays, rounded to two decimals.
- Sorted by date, and on the same date by amount, largest first.

Reply with the CSV only, header first, with commas between the values.`,
`date,category,euros
2027-03-03,transport,24.60
2027-03-04,meals,40.00
2027-03-05,transport,12.00
2027-03-06,hotel,280.00
2027-03-07,transport,360.00
2027-03-07,other,30.00
2027-03-08,meals,61.82
2027-03-10,hotel,450.00
2027-03-11,transport,20.00`, ['euros'], [
  ['the flight stands there twice', ['2027-03-07,other', '2027-03-07,transport,360.00\n2027-03-07,other']],
  ['the minibar is in the hotel bill', ['hotel,450.00', 'hotel,470.00']],
  ['the whole taxi without a receipt', ['2027-03-11,transport,20.00', '2027-03-11,transport,31.00']],
  ['the American date read with the day first', ['2027-03-10,hotel,450.00\n2027-03-11,transport,20.00', '2027-03-11,transport,20.00\n2027-10-03,hotel,450.00']],
  ['Ben\'s half is not taken off', ['transport,12.00', 'transport,24.00']],
]),
task('table_book_loans', 'easy', `Our village library still works with slips of paper. Please turn these slips into a CSV list of the books that are out.

- "Salt Roads", Novak, due 3 Sept 2027
- Ito has "The Paper Garden", due 2027-08-30
- 12.09.27: "Blue Hours", Novak
- Grant, "Night Ferry", due on the last day of August
- "Old Maps", Silva, due 1 Sept. Brought back yesterday.
- Ito rang: may keep "The Paper Garden" one week longer
- Silva has now taken "Glass Harbour", due on the same day as "Blue Hours"

All dates are in 2027. A date with points is written day.month.year.

Header: due,title,reader

- One row for each book that is still out.
- "due" is the date that is valid now, as YYYY-MM-DD.
- "title" without quotation marks, "reader" is the surname.
- Sorted by "due", earliest first, and on the same day by title from A to Z.

Reply with the CSV only, header first, with commas between the values.`,
`due,title,reader
2027-08-31,Night Ferry,Grant
2027-09-03,Salt Roads,Novak
2027-09-06,The Paper Garden,Ito
2027-09-12,Blue Hours,Novak
2027-09-12,Glass Harbour,Silva`, [], [
  ['a book that is back', ['2027-09-03', '2027-09-01,Old Maps,Silva\n2027-09-03']],
  ['the week longer is missing', ['2027-08-31,Night Ferry,Grant\n2027-09-03,Salt Roads,Novak\n2027-09-06,The Paper Garden,Ito', '2027-08-30,The Paper Garden,Ito\n2027-08-31,Night Ferry,Grant\n2027-09-03,Salt Roads,Novak']],
  ['August taken to have 30 days', ['2027-08-31', '2027-08-30']],
]),
task('table_weather_log', 'medium', `Our garden club shares the job of reading the thermometer and the rain gauge. Here are the notes for Monday 4 to Sunday 10 October 2027:

Monday: high of 64 F, 0.30 inches of rain
Tuesday: 17.5 degrees, dry all day
Wed: high 59 °F. The wind had knocked over the rain gauge, so nothing to read.
Thursday: 12.4 °C and 1.2 cm of rain
Fri: thermometer battery flat. Rain same as on Monday.
Saturday: 51 Fahrenheit, only a trace of rain
Sunday: 9 degrees, half an inch of rain
Note from Wednesday: yesterday's thermometer had been standing in the sun. The one in the shade said 15.8, please take that.

Degrees without a letter are Celsius. °C = (°F - 32) x 5 / 9. One inch is 25.4 mm. A trace of rain counts as 0.

Header: date,high_c,rain_mm

- One row for each of the seven days, sorted by date.
- "date" as YYYY-MM-DD.
- "high_c" in °C and "rain_mm" in millimetres, both rounded to one decimal.
- If nothing could be measured, the cell stays empty.

Reply with the CSV only, header first, with commas between the values.`,
`date,high_c,rain_mm
2027-10-04,17.8,7.6
2027-10-05,15.8,0.0
2027-10-06,15.0,
2027-10-07,12.4,12.0
2027-10-08,,7.6
2027-10-09,10.6,0.0
2027-10-10,9.0,12.7`, ['high_c', 'rain_mm'], [
  ['0 instead of an empty cell', ['15.0,\n', '15.0,0.0\n']],
  ['the thermometer in the sun', ['15.8', '17.5']],
  ['1.2 cm taken as 1.2 mm', ['12.4,12.0', '12.4,1.2']],
  ['the note is taken for Wednesday', ['2027-10-05,15.8', '2027-10-05,17.5'], ['2027-10-06,15.0', '2027-10-06,15.8']],
])];
