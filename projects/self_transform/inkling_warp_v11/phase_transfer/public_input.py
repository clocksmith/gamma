"""Build the runner input stream. Omit all assessment labels and all contributor IDs."""
import json
from pathlib import Path
import sys
import draw


def public_input(file):
    sets,pin=draw.load(Path(file))
    draw.require(pin==json.loads(Path('PANEL.json').read_bytes()))
    result={'metadata':pin}
    for split,s in sets.items():
        result[split]=[[i,None if split=='assess' else label,text] for i,label,text,_ in s]
    return result


if __name__=='__main__':
    json.dump(public_input(sys.argv[1]),sys.stdout,ensure_ascii=True,separators=(',',':'))
