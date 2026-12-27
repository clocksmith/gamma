"""Made-up messages for g1_read.py's practice run, as long as the real prompts. Written by hand here, from no message of the test. usage: g1_practice.py OUT.jsonl"""
import json
from pathlib import Path
import sys

import build
from judge2 import judge

KEYS = ('days', 'channel', 'receipt', 'member', 'handoff', 'used', 'box', 'kind', 'price')
SHOWN = (
    ((12, 'store', True, False, None, False, True, 'tool', 34), 'Hi, I picked up a hand fork in your Elm Street shop twelve days ago for $34 and it is one more than I need. It has never touched soil, the box is still around it and the till slip is in my purse. I am not in the club. My neighbour will drop it off for me.'),
    ((3, 'online', True, True, 'delivery', False, True, 'machine', 210), 'The hedge trimmer I ordered on your website was brought to my door, and I bought it three days ago. I paid $210. Nobody has switched it on. I still have the box it came in and the receipt from the email. I am a club member. The dog dislikes the look of it.'),
    ((30, 'online', False, False, 'pickup', True, False, 'tool', 18), 'A month ago, thirty days to be exact, I ordered a pair of hand shears in the app and collected them at the shop by the station. They cost $18. I used them twice. The box went out with the paper and I cannot find any receipt. I never joined the club. The weather has been awful since.'),
    ((61, 'store', True, True, None, True, True, 'machine', 95), 'My brother and I bought a small tiller at the counter sixty-one days ago. It was $95, we have the receipt and the original box, and we ran it one weekend. We are both members of the club. He thinks it is too loud for the street.'),
    ((9, 'store', False, True, None, True, True, 'tool', 47), 'I got a pruning saw in the store nine days ago and paid $47 for it. I have cut one branch with it. The box is here, the receipt is not, I looked everywhere. My club card is valid until spring. Please reply by text if you can.'),
    ((25, 'store', True, False, None, True, False, 'machine', 140), 'We bought a leaf blower from your shop twenty-five days ago, $140, and we do have the slip. It has been used on the drive. The box is gone, my son made a castle of it. Nobody here is in the club.'),
    ((6, 'online', None, True, 'delivery', False, True, 'tool', 22), 'I ordered a hoe online six days ago and the van brought it to the house. It was $22, it is unused and in its box, and I am in the club. As for the receipt, I honestly do not know whether we have one. It is a nice colour, at least.'),
    ((15, 'store', False, False, None, False, True, 'tool', 60), 'Fifteen days back I bought a spade at your counter for $60. It is as new and in its original box. I have no receipt of any kind, and I am not a member of the club. I would come by on a Saturday morning.'),
    ((40, 'online', True, False, 'pickup', True, True, 'machine', 320), 'Forty days ago I bought a mower through the site for $320 and fetched it from the shop myself. It has mown the lawn three times. I have the receipt as a file and the box in the shed. I am not a club member. It is heavy, so please tell me where to park.'),
    ((20, 'online', True, True, 'delivery', True, False, 'tool', 29), 'My wife ordered a bulb planter in the app twenty days ago, $29, sent to our address. She tried it once in the front bed. We have the receipt, but the product box was thrown away. She is a current member. The tulips can wait.'),
    ((8, 'store', True, None, None, False, False, 'machine', 119), 'Eight days ago I took home a chain saw from your shop. The price was $119 and I hold the receipt. It is unused, though the original box is already gone. I forget whether I ever joined the club, so take that as not known.'),
    ((18, 'online', False, True, 'pickup', False, True, 'machine', 75), 'I have an electric edger here, ordered on the website eighteen days ago and collected at the shop. I paid $75. It has not been used and it is in the box it was sold in. I do not have a receipt. I am in the club, since last year.'),
)
ASKED = (
    'I bought a cordless trimmer online ten days ago and it was delivered to my flat. It cost $130. I have used it once, on the balcony plants. The original box is here, and so is the receipt. I am not a member of the club. The lift is broken this week, so I cannot come before Monday.',
    'A trowel, $16, from your shop on the corner, twenty-two days ago. I have the receipt and I am in the club. I dug two holes with it. The box it came in is lost. My grandmother had the same one for forty years.',
    'Five days ago I ordered a pole saw with a motor in your app, for $185, and went to collect it at the shop. It has never been used, but I threw the product box away. The receipt is in my mail. I am a club member. Do you also sharpen knives?',
    'Good morning. I bought a rake at the counter thirteen days ago and paid $25. I cannot find the receipt. It is unused and I still have its box. I have been in the club since it began. My cousin will bring it.',
)


def main(out):
    solved = ''.join(f'\n\nReceived: {words}\nAnswer: {build.line(judge(dict(zip(KEYS, facts))))}' for facts, words in SHOWN)
    opening = f"{build.BARE}\n\n{(build.HERE/'SHORT.md').read_text().strip()}\n\nSolved messages:{solved}"
    out.write_text(''.join(json.dumps(dict(id=f'made-{n}', messages=[dict(role='user', content=opening + build.MARK + words + build.END)])) + '\n' for n, words in enumerate(ASKED)))


if __name__ == '__main__':
    main(Path(sys.argv.pop(1)))
