// Dates and times under rules that the request gives. The reply ends in one line with the result.
import { ending } from './words-lib.mjs';

const kind = 'dates';
const task = (name, level, ask, how, want, bad) => ({
  name, kind, level, ask, check: ending(want), good: `${how}\n\n${want}`,
  bad: bad.map(([why, line, text]) => ({ why, reply: `${text ?? 'I went through the days one by one.'}\n\n${line}` })),
});

export const tasks = [task('dates_shop_delivery', 'medium', `A customer wants to know when a parcel will come. The order reached our shop on Thursday 22 April 2027 at 16:20. These are our rules:

- Orders that arrive after 15:00 count as if they had arrived on the next working day.
- We need two working days to pack. The day on which the order arrives, or counts as having arrived, is not one of them. At the end of the second packing day the carrier collects the parcel.
- The carrier delivers on the fourth carrier day after the day of collection.
- Our working days are Monday to Friday. Carrier days are Monday to Saturday.
- Friday 30 April and Monday 3 May 2027 are public holidays. Neither we nor the carrier work on them.

On which day does the parcel arrive? You may explain your steps briefly. End your reply with one line in exactly this form:

Delivery: YYYY-MM-DD`,
'The order counts as arrived on Friday 23 April. Packing takes Monday 26 and Tuesday 27 April, and the carrier collects on the 27th. The carrier days after that are Wednesday 28 and Thursday 29 April, Saturday 1 May and Tuesday 4 May.', 'Delivery: 2027-05-04', [
  ['the cut-off at 15:00 is ignored', 'Delivery: 2027-05-01', 'Packing on Friday 23 and Monday 26 April. Carrier days: 27, 28, 29 April and 1 May.'],
  ['no carrier on Saturday', 'Delivery: 2027-05-05', 'Packed on 27 April. Carrier days: 28 and 29 April, 4 and 5 May.'],
  ['one of the two holidays is overlooked', 'Delivery: 2027-05-03', 'Packed on 27 April. Carrier days: 28 and 29 April, 1 and 3 May.'],
]),
task('dates_last_day_at_work', 'hard', `I'm leaving my job and would like to know my last day at work. I started on 1 September 2021. I dated my letter of notice Friday 11 June 2027, and it reached the firm on Monday 14 June 2027. My contract says:

- The notice period begins on the day the letter reaches the firm.
- The notice period is one month for people with less than five full years in the firm on that day, and two months for everybody else.
- A notice period of one month that begins on the 14th runs out on the 14th of the next month, and one of two months on the 14th of the month after that. The employment ends on the last day of the month in which the notice period runs out.
- The yearly leave is 30 days. In the year in which someone leaves, they get one twelfth of it for each full month of employment in that year, counted from 1 January.
- Leave that is left over is taken in one go at the very end, so that the last day of the leave is the last working day of the employment.
- Working days are Monday to Friday, except public holidays. Leave is only counted on working days.

I have already taken 8 days of leave this year. The only public holiday between June and September is Monday 16 August 2027. On which day do I work for the last time?

You may explain your steps briefly. End your reply with one line in exactly this form:

Last day at work: YYYY-MM-DD`,
'You have been there for more than five years, so the notice period is two months and runs out on 14 August. The employment ends on Tuesday 31 August 2027. For eight full months you get 20 days of leave, and 12 of them are left. Counted back from 31 August: 31 and 30 August, 23 to 27 August, 17 to 20 August (the 16th is a holiday) and Friday 13 August.', 'Last day at work: 2027-08-12', [
  ['the public holiday is counted as leave', 'Last day at work: 2027-08-13', 'The last 12 working days before the end on 31 August begin on 16 August.'],
  ['counts the leave in calendar days', 'Last day at work: 2027-08-19', 'You have 12 days of leave left. They run from 20 to 31 August.'],
  ['the leave already taken is forgotten', 'Last day at work: 2027-08-02', 'You have 20 days of leave until the end on 31 August.'],
  ['gives the end of the employment', 'Last day at work: 2027-08-31', 'Two months from 14 June, then to the end of the month.'],
]),
task('dates_call_nairobi', 'easy', `Our team has a video call. It begins on Tuesday 8 June 2027 at 18:30 in Denver and lasts 75 minutes. Joana joins from Lisbon and Wanjiru from Nairobi. On that day the clocks are set like this:

- Denver: UTC-6
- Lisbon: UTC+1
- Nairobi: UTC+3

Wanjiru needs to book a taxi for right after the call. On which date and at what time does the call end in Nairobi?

You may explain your steps briefly. End your reply with one line in exactly this form, with the time on the 24-hour clock:

Nairobi: YYYY-MM-DD HH:MM`,
'The call ends at 19:45 in Denver. Nairobi is nine hours ahead, so it is 04:45 there on the next day.', 'Nairobi: 2027-06-09 04:45', [
  ['the beginning instead of the end', 'Nairobi: 2027-06-09 03:30', 'Nairobi is nine hours ahead of Denver.'],
  ['the date does not change', 'Nairobi: 2027-06-08 04:45', 'The call ends at 19:45 in Denver, nine hours behind Nairobi.'],
  ['subtracts the offsets the wrong way', 'Nairobi: 2027-06-08 22:45', 'The difference is three hours, so 19:45 in Denver is 22:45 in Nairobi.'],
]),
task('dates_choir_rehearsals', 'medium', `Our choir plans its rehearsals from September 2027 on. They follow a simple pattern: each month there is one on the second Tuesday and one on the last Friday.

The hall is closed in the school holidays:

- 18 to 31 October 2027
- 20 December 2027 to 7 January 2028
- 14 to 20 February 2028

The first and the last day of each period belong to it. If a rehearsal falls into a closed period, it is not cancelled. It moves to the first Wednesday after the end of that period.

1 September 2027 is a Wednesday. We number the rehearsals in the order in which they really take place, beginning with 1 for the first one in September 2027. On which date is rehearsal number 8?

You may explain your steps briefly. End your reply with one line in exactly this form:

Rehearsal 8: YYYY-MM-DD`,
'1: 14 September, 2: 24 September, 3: 12 October, 4: 3 November (moved from 29 October), 5: 9 November, 6: 26 November, 7: 14 December. The one of 31 December moves to 12 January, so the regular one on 11 January comes before it.', 'Rehearsal 8: 2028-01-11', [
  ['the moved rehearsal keeps its place in the count', 'Rehearsal 8: 2028-01-12', 'Number 8 would be on 31 December and moves to the first Wednesday after 7 January.'],
  ['the closed period is ignored', 'Rehearsal 8: 2027-12-31', 'Two rehearsals a month, so number 8 is the second one in December.'],
  ['a rehearsal in the holidays is dropped', 'Rehearsal 8: 2028-01-28', 'Without 29 October and 31 December, number 7 is on 11 January and number 8 on 28 January.'],
  ['the wrong year', 'Rehearsal 8: 2027-01-11', 'It is the second Tuesday in January.'],
]),
task('dates_boat_repair', 'medium', `A customer asks when she can collect her wooden boat from our workshop. We begin the repair on Wednesday 5 May 2027 at 15:15. It takes 18 hours of work, and we do nothing else in between.

- We work only during opening hours: Monday to Friday from 8:00 to 12:30 and from 13:30 to 17:00, Saturday from 9:00 to 12:00.
- We are closed on Sundays, and also on Thursday 6 May, a public holiday.
- When the work is done, the varnish has to dry for 4 hours. It dries at any time, also when we are closed.
- After that the boat can be collected, but only during opening hours.

What is the earliest day and time at which she can collect the boat?

You may explain your steps briefly. End your reply with one line in exactly this form, with the time on the 24-hour clock:

Collect: YYYY-MM-DD HH:MM`,
'Wednesday gives 1:45 hours, Friday 8, Saturday 3. That makes 12:45, so 5:15 hours are left for Monday 10 May: 4:30 until 12:30 and 0:45 from 13:30 on. The work is done at 14:15, the varnish is dry at 18:15, and we open again on Tuesday at 8:00.', 'Collect: 2027-05-11 08:00', [
  ['the varnish dries, but the workshop is closed', 'Collect: 2027-05-10 18:15', 'The work is done on Monday at 14:15, plus 4 hours for the varnish.'],
  ['the drying time is forgotten', 'Collect: 2027-05-10 14:15', 'Wednesday 1:45, Friday 8, Saturday 3, Monday 5:15 hours.'],
  ['work on the public holiday', 'Collect: 2027-05-10 08:00', 'Wednesday 1:45, Thursday 8, Friday 8 hours, and the last 15 minutes on Saturday until 9:15. The varnish is dry at 13:15, when we are closed.'],
]),
task('dates_flight_connection', 'hard', `I fly from São Paulo to Tbilisi and change planes in Frankfurt. Please work out when I arrive and how long I'm on the way.

- The first plane leaves São Paulo on Friday 29 October 2027 at 22:50 local time and takes 11 hours 35 minutes to Frankfurt.
- Planes from Frankfurt to Tbilisi leave every day at 04:10 and at 16:20 Frankfurt time and take 4 hours 5 minutes.
- I need at least 75 minutes between landing in Frankfurt and the departure of the next plane. I take the first plane that allows this.
- São Paulo is at UTC-3 and Tbilisi at UTC+4 all the time.
- Frankfurt is at UTC+2 until the night before Sunday 31 October 2027. In that night the clocks go back from 03:00 to 02:00, and from then on Frankfurt is at UTC+1.
- All planes are on time.

I'd like to know the local date and time of my arrival in Tbilisi, and the whole travel time from the departure in São Paulo to the arrival in Tbilisi, with the wait in Frankfurt.

You may explain your steps briefly. End your reply with one line in exactly this form, with the arrival on the 24-hour clock and the travel time in hours and minutes:

Arrival: YYYY-MM-DD HH:MM, travel time: HH:MM`,
'Departure is on Saturday 30 October at 01:50 UTC, landing in Frankfurt at 13:25 UTC, which is 15:25 there. The plane at 16:20 leaves after only 55 minutes. The next one leaves on Sunday at 04:10, now UTC+1, so at 03:10 UTC. It lands at 07:15 UTC, which is 11:15 in Tbilisi. From 01:50 UTC to 07:15 UTC on the next day it is 29 hours 25 minutes.', 'Arrival: 2027-10-31 11:15, travel time: 29:25', [
  ['the change of the clocks is ignored', 'Arrival: 2027-10-31 10:15, travel time: 28:25', 'The plane at 04:10 leaves at 02:10 UTC.'],
  ['takes the plane at 16:20 after only 55 minutes', 'Arrival: 2027-10-30 22:25, travel time: 16:35', 'Landing in Frankfurt at 15:25, next plane at 16:20.'],
  ['the travel time is the difference of the local times', 'Arrival: 2027-10-31 11:15, travel time: 36:25', 'From Friday 22:50 to Sunday 11:15.'],
]),
task('dates_return_window', 'easy', `A customer ordered a lamp in our shop, and the parcel was delivered on Friday 16 July 2027. The customer asks until when the lamp can be sent back. Our terms say:

- A purchase can be sent back within 30 days of delivery. The day after the delivery is day 1.
- If day 30 is a Saturday, a Sunday or a public holiday, the time runs until the end of the next day that is none of these.

Monday 16 August 2027 is a public holiday here. There are no others in July and August.

What is the last day on which the customer can send the lamp back? You may explain your steps briefly. End your reply with one line in exactly this form:

Last day: YYYY-MM-DD`,
'Day 1 is 17 July, so day 30 is 15 August 2027. That is a Sunday, and Monday 16 August is a public holiday. The time therefore runs until Tuesday.', 'Last day: 2027-08-17', [
  ['day 30, although it is a Sunday', 'Last day: 2027-08-15', 'Thirty days after 16 July is 15 August.'],
  ['the public holiday is overlooked', 'Last day: 2027-08-16', 'Day 30 is Sunday 15 August, so the time runs until Monday.'],
  ['counts 30 working days', 'Last day: 2027-08-30', 'Counted from 19 July, without weekends and the holiday, day 30 is Monday 30 August.'],
]),
task('dates_free_weekend', 'medium', `Lea and Timo work in shifts and are looking for a weekend for a hiking trip.

- Lea works four days and then has two days off, over and over. The first of her four working days was Monday 3 May 2027.
- Timo works five days and then has three days off, over and over. The first of his five working days was Friday 7 May 2027.
- Weekends and public holidays make no difference to their shifts, and neither of them takes leave.

They need a Saturday and the Sunday right after it, and both must have both days off. Which is the first such weekend after 7 May 2027?

You may explain your steps briefly. End your reply with one line in exactly this form, with the date of the Saturday:

Saturday: YYYY-MM-DD`,
'Lea is off on 7 and 8 May and then every six days, so her two days off fall on Saturday and Sunday for the first time on 12 and 13 June, and again every 42 days: 24 and 25 July. Timo is off from 12 to 14 May and then every eight days: 13 to 15 June does not cover 12 June, but 23 to 25 July covers both days.', 'Saturday: 2027-07-24', [
  ['the first free weekend of Lea alone', 'Saturday: 2027-06-12', 'Lea is off on 12 and 13 June.'],
  ['the first free weekend of Timo alone', 'Saturday: 2027-05-29', 'Timo is off from 28 to 30 May.'],
  ['the date of the Sunday', 'Saturday: 2027-07-25', 'Both are off on 24 and 25 July.'],
])];
