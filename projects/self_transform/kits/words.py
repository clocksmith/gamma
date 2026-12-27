"""How customers write. Two sets of wordings with no sentence in common: A for solved cases, solvers and any later training, B for the test alone.

A message is one FRAME, filled with the machine as the customer names it, its serial number, the trouble, and, where one is told, an option and an aside.
"""
JOBS = 'fuser', 'drum', 'rollers', 'belt', 'waste', 'hinge', 'power', 'fan'  # what a kit replaces
OPTIONS = 'tray', 'stapler', 'fax', 'cabinet'  # what may be fitted to a machine

A = dict(
    frame=['Hello, we have a {machine} here, serial number {serial}. {trouble} {option}{aside}Which kit do I need?',
           'Hi, {trouble} The machine is a {machine} and the serial is {serial}. {option}{aside}Please tell me the kit number.',
           '{trouble} {option}It is our {machine}, serial {serial}. {aside}What do I order?',
           'Kit wanted for a {machine}. Serial number: {serial}. {trouble} {option}{aside}Thank you!',
           'Good morning. {aside}Our {machine} (serial {serial}) needs a repair kit. {trouble} {option}Which one fits?'],
    fuser=['The fuser has to be replaced.', 'The toner rubs off when you touch the page.', 'Prints smear as if the toner was never fixed to the paper.', 'We need a new fuser unit.'],
    drum=['The drum is worn out.', 'There is a black spot that repeats down every page.', 'It needs a new drum.', 'The same faint mark comes back every few centimetres on the page.'],
    rollers=['The feed rollers are worn.', 'It no longer picks up paper from the tray.', 'It pulls in three sheets at once.', 'We need new pickup rollers.'],
    belt=['The transfer belt is torn.', 'The colours are printed next to each other and not on top of each other.', 'It needs a new transfer belt.', 'Red and blue are shifted against the black text.'],
    waste=['The waste toner box is full.', 'It says that the waste toner container must be changed.', 'We need a new waste toner box.', 'The bottle that collects old toner is full.'],
    hinge=['The hinge of the lid is broken.', 'The scanner lid does not stay open any more.', 'We need a new lid hinge.', 'The cover over the scanner glass falls down by itself.'],
    power=['The power supply is dead.', 'It does not switch on at all.', 'We need a new power supply.', 'There is no light on the display and nothing happens when I press the button.'],
    fan=['The fan is broken.', 'It gets too hot and stops with a temperature warning.', 'We need a new fan.', 'The cooling fan rattles loudly.'],
    tray=(['It has the second paper tray.', 'The extra paper tray is fitted.'], ['It does not have the second paper tray.', 'No extra paper tray is fitted.']),
    stapler=(['It has the stapler unit.', 'The stapler is fitted.'], ['It does not have the stapler unit.', 'No stapler is fitted.']),
    fax=(['It has the fax card.', 'The fax card is fitted.'], ['It does not have the fax card.', 'No fax card is fitted.']),
    cabinet=(['It stands on the cabinet.', 'The cabinet is fitted.'], ['It does not stand on the cabinet.', 'No cabinet is fitted.']),
    aside=['We bought it in {year}.', 'My customer number is {number}.', 'We also have a {other}, but that one works.', 'The last repair was order {number}.'])

B = dict(
    frame=['{machine}, s/n {serial}. {trouble} {option}{aside}Can you send whatever fixes this?',
           'Our office manager asked me to write to you. {trouble} {aside}I looked at the plate on the back: {machine}, no. {serial}. {option}What is the right set of parts?',
           "I'm trying to get the {machine} in our copy room going again. {trouble} {option}The sticker reads {serial}. {aside}Which number do I put on the order form?",
           '{aside}{trouble} {option}Would be great to know what to buy. It is number {serial}, a {machine}.',
           "Need parts by Friday if possible. It's the {machine} with number {serial}. {option}{trouble} {aside}"],
    fuser=['You can wipe the letters straight off the sheet with a finger.', 'Everything comes out looking fine, but the print flakes off when I fold the letter.', 'Our technician says the part that melts the powder onto the paper is finished.', 'The fuser gave up yesterday.'],
    drum=['A little smudge comes back down the sheet, once for every turn of the shiny green cylinder.', 'Our technician looked and says the drum has a scratch.', 'Each page has the same grey dot several times, because the shiny green cylinder has a nick.', 'The light-sensitive cylinder is scratched, I was told.'],
    rollers=['It just clicks and claims to be empty, though there is a full stack in it.', 'I have to push every sheet in by hand or it will not take it.', 'It keeps swallowing several pages together and then jams.', 'The little rubber wheels that grab the sheets have gone smooth.'],
    belt=['Photos look as if you need 3D glasses.', 'Yellow sits a few millimetres left of where it belongs.', 'The wide black band that carries the picture across has a rip in it.', 'Every colour has slipped a bit, so logos have coloured edges.'],
    waste=['It refuses to go on until I empty the thing where the leftover powder goes.', 'A message says the used toner has nowhere to go.', 'The leftover powder container is up to the brim.', 'It wants a fresh collector for spent toner.'],
    hinge=['The flap on top slams shut on my fingers whenever I copy a book.', 'I have to hold up the top with one hand while I lay a page on the glass.', 'Something snapped where the top cover is attached, and now it hangs crooked.', 'The top cover came off on one side when I lifted it.'],
    power=['Totally dead since the thunderstorm, and the socket is fine.', 'I press the button and get nothing, no sound and no lamp.', 'It went off with a bang in the middle of a job and has been dark since.', 'It will not start, even with another cable.'],
    fan=['After ten pages it tells me to let it cool down.', 'It howls like a hair dryer, and the air at the back no longer moves.', 'The casing gets so warm that it shuts itself down.', 'There is a grinding noise from the vent at the back.'],
    tray=(['There is an additional drawer for paper under it.', 'Ours came with the double paper drawer.'], ['It only has the one paper drawer.', 'We never got the additional drawer for paper.']),
    stapler=(['Ours can staple.', 'The part that puts staples in is attached on the side.'], ['Ours was sold without the part that staples.', 'We did not take the add-on that puts staples in.']),
    fax=(['We can send faxes with it.', 'It is plugged into the phone line for faxes.'], ['Nobody ever put a fax into ours.', 'Ours is the one without fax.']),
    cabinet=(['It sits on the matching base with doors.', 'We have the cupboard that goes underneath it.'], ['It sits on an ordinary table, without the matching base.', 'We did not buy the cupboard that goes underneath.']),
    aside=['It has been with us since {year}.', 'You have us on file as {number}.', 'The {other} next to it is fine, by the way.', 'Your colleague helped me under ticket {number} last time.'])
