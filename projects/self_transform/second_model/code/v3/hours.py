"""The rule's one number, and what the second answers cost, from G1's published counts. usage: python3 hours.py"""
AHEAD = 45  # how many more wrong answers the 304 most doubtful must hold, by the new score, than by the strongest rival. power.py gives the reason

WRITTEN, ALONE, ASKED, TOGETHER, HOURS, DATABASES, ANSWERS = 37203, 21581, 27991, 43795, 4.4, 36, 1217  # error_signals/RESULT.md and evidence/development.json
STEP, SHARED, LOAD = .17, .024, 360  # seconds for a token written or read alone, for one read together, and to check and load the model (a guess)
THOUGHT = 296  # tokens of a thought and its query, SQL round 1


def hours(steps, shared):
    return (steps*STEP + shared*SHARED + LOAD)/3600


def main():
    g1 = hours(WRITTEN + ALONE + ASKED, TOGETHER)
    print(f"G1's round: {g1:.1f} hours by these speeds, {HOURS} measured. So the next lines may be a little high.")
    second = hours(WRITTEN + ALONE, TOGETHER)
    print(f'A second answer to each of the {ANSWERS} without the Yes or No: {second:.1f} hours. With it: {g1:.1f}. A second and a third: {hours(2*(WRITTEN + ALONE), 2*TOGETHER):.1f}')
    print(f'The practice round, 16 questions on 4 databases, every answer read twice: {hours(16*48, 4*1217 + 16*(1217 + 48))*60:.0f} minutes')
    each = (WRITTEN + ALONE)/ANSWERS
    thought = ALONE/ANSWERS + THOUGHT
    print(f'One second answer: {each:.0f} tokens. One thought: {thought:.0f}, {thought/each:.1f} times as many, so {hours(thought*ANSWERS, TOGETHER):.0f} hours for all.')
    print(f"For the price of all second answers Inkling could think about {(WRITTEN + ALONE)/thought:.0f} requests. A further Yes or No costs {ASKED/ANSWERS:.0f} tokens, so two of them cost {2*ASKED/ANSWERS:.0f}.")


if __name__ == '__main__':
    main()
