"""Use the original decision and tables. Replace the single-process clock description."""
from contextlib import redirect_stdout
from io import StringIO
from audit_rank import read,HERE,require
import rank_table

def main(q):
    p=q['processes']
    output=StringIO()
    with redirect_stdout(output):rank_table.main(q)
    text=output.getvalue()
    heading='## One CPU run'
    start=text.index('Elapsed ',text.index(heading))
    end=text.index('Maximum cached versus direct',start)
    require(text.count(heading)==1 and p['fit_pins']==14,'format or provenance')
    print(text[:start].replace(heading,'## CPU timing across two processes'),end='')
    print(f"[The first generation batch was rejected](INTERRUPTION.md) after all six fits. "
          f"All {p['fit_pins']} file hashes matched on restart. The first process reached the freeze "
          f"after {p['first_through_fit_s']:.2f} s. The generation process took {p['second_s']:.2f} s. "
          f"Elapsed through completion including the interruption was approximately {q['seconds']:.0f} s. "
          f"Peak recorded RSS through fitting was {p['observed_fit_peak_kib']:,} KiB and the "
          f"generation high-water mark was {p['generation_peak_kib']:,} KiB.")
    print()
    print(text[end:],end='')

if __name__=='__main__':main(read(HERE/'audit.json'))
