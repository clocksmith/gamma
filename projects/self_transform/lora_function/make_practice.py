"""Writes the practice prompts of device_answers.py: four each on four openings, the last of them near 1,024 tokens, and two solved examples for quick.py.
Eight more, on lists of 76, 45 and 10 tools, ask for long answers or for sums, and one has a list of 84.

usage: make_practice.py practice_hard.jsonl. Four prompts use its rules. The rest is made up here; nothing comes from a LoRA author's questions.
practice_taught.jsonl has three solved examples on lists of ten other tools. With them the prompts on 45 tools open with 1,741 tokens.
"""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
CLUB = ('Tables of a small book club:\nmembers(id, name, city, joined_year)\nbooks(id, title, author, pages, year)\nloans(id, member_id, book_id, day_out, day_back)\n'
        'day_back is null while a book is still out.\n\nQuestion: ')
QUERIES = ('Write one SQL query that lists the names of the members who have never borrowed a book.',
           'Write one SQL query that gives, for each author, how many of their books are out now. Leave out authors with none.',
           'Write one SQL query that finds the title of the longest book that a member from Oslo has borrowed.',
           'Write one SQL query that lists each city with the average number of loans per member in it, highest first.')
RULES = 'Use only the rule and the item. Work it out in short steps, then give the answer on a line of its own.\n\nQuestion: '
PICKS = 'h1-01', 'h2-04', 'h3-05', 'h4-02'
TOOLS = 'Drill', 'Ladder', 'Rake', 'Saw', 'Tent', 'Pump', 'Lamp', 'Cart', 'Vise', 'Hose', 'Spade', 'Jack'
PLACES = 'north shed', 'south shed', 'east yard', 'mill hall'
SEEK = ('Which tools need repair? Give the line number, the tool and the place of each.',
        'Write a short note of about eighty words to the volunteers about the tools in the mill hall.',
        'How many lines name a ladder, and in which weeks were they checked?',
        'Design one SQL table for this list, and write the insert statements for its first three lines.')
TABLE = ', for a table tools(line, name, place, stock, week, repair).'
LONGER = (('big', 76, 'Write insert statements for lines 41 to 70' + TABLE, 'Write a report of about four hundred words on the state of the tools, place by place.'),
          ('mid', 45, 'Write lines 1 to 20 again as a table with the columns line, tool, place, stock, week and repair.',
           'Write a letter of about three hundred words to the volunteers: which tools need repair, where they are, and what to do with them.',
           'Write lines 21 to 36 as JSON objects with the keys line, tool, place, stock, week and repair.', 'Write insert statements for lines 1 to 12' + TABLE),
          ('far', 84, 'Write insert statements for lines 61 to 80' + TABLE),
          ('small', 10, 'Add up the units in stock at each place. Which place has the most?', 'Write the whole list again, sorted by the week of the check, latest first.'))
SHOWN = (('Write one SQL query that lists all titles by year.', 'SELECT title FROM books ORDER BY year;'),
         ('Write one SQL query that counts the members in Bergen.', "SELECT COUNT(*) FROM members WHERE city = 'Bergen';"))


def shed(count, first=0):
    lines = [f'{n + 1}. {TOOLS[n * 5 % 12]} {chr(65 + n % 7)}{n * 37 % 90 + 10}, {PLACES[n * 3 % 4]}, {n * 11 % 9 + 1} in stock, checked in week {n * 17 % 52 + 1}' + ', needs repair' * (n % 6 == 4)
             for n in range(first, first + count)]
    return 'This is the tool list of a village workshop.\n' + '\n'.join(lines) + '\n\nQuestion: '


def taught():
    """Three solved examples, each on ten tools that no prompt lists. The answers are counted here."""
    for first, asks, solve in ((100, 'Which lines name a tool that needs repair? Give the line numbers only.', lambda n: str(n + 1) if n % 6 == 4 else ''),
                               (110, 'Which lines name a tool in the mill hall? Give the line numbers only.', lambda n: str(n + 1) if PLACES[n * 3 % 4] == 'mill hall' else ''),
                               (120, 'Which tools were checked after week 30? Give the line number and the tool of each.', lambda n: f'{n + 1} {TOOLS[n * 5 % 12]}' if n * 17 % 52 + 1 > 30 else '')):
        yield dict(question=shed(10, first) + asks, thought=None, answer=', '.join(filter(None, map(solve, range(first, first + 10)))))


def main(hard):
    def row(name, words, *system):
        return dict(id=name, messages=[*system, dict(role='user', content=words)])
    careful = dict(role='system', content='You are a careful assistant.')
    rows = [row(f'club-{n + 1}', CLUB + q, careful) for n, q in enumerate(QUERIES)]
    rows += [row('rule-' + i, RULES + hard[i]['rule'] + '\nItem: ' + hard[i]['item']) for i in PICKS]
    rows += [row(f'{name}-{n + 1}', shed(count) + q) for name, count in (('shed', 10), ('long', 45)) for n, q in enumerate(SEEK)]
    rows += [row(f'{name}-{n + 1}', shed(count) + q) for name, count, *asks in LONGER for n, q in enumerate(asks)]
    for name, lines in (('practice_answers.jsonl', rows), ('practice_examples.jsonl', [dict(question=CLUB + q, thought=None, answer=a) for q, a in SHOWN]), ('practice_taught.jsonl', taught())):
        (HERE/name).write_text(''.join(json.dumps(x) + '\n' for x in lines))


if __name__ == '__main__':
    main({r['id']: r for r in map(json.loads, Path(sys.argv[1]).read_text().splitlines())})
