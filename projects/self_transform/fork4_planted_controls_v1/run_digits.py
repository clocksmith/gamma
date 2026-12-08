"""Run digits units for the fork4 planted-control study: python3 run_digits.py CONFIG.json OUT.jsonl [WORKERS]"""
import json
import sys
from multiprocessing import Pool
from fork4 import run_unit
from digits_setting import Digits

CFG = None
SET = None


def _init(cfg):
    global CFG, SET
    CFG = cfg
    SET = Digits(cfg['score_split'])


def _one(seed):
    import os
    os.environ.setdefault('OMP_NUM_THREADS', '1')
    import digits_setting as ds
    ds.ORACLE = CFG.get("oracle", ds.ORACLE); ds.ORACLE_CONST = CFG.get("oracle_const", ds.ORACLE_CONST); ds.ORACLE_STEPS = CFG.get("oracle_steps", ds.ORACLE_STEPS)
    return run_unit(SET, seed, CFG["P"], CFG["A"], CFG["conditions"])


def main():
    cfg = json.load(open(sys.argv[1]))
    seeds = list(range(cfg['seed_start'], cfg['seed_start'] + cfg['units']))
    if len(sys.argv) > 3:
        cfg['workers'] = int(sys.argv[3])
    with Pool(cfg.get('workers', 1), initializer=_init, initargs=(cfg,)) as pool, open(sys.argv[2], 'x') as out:
        for rec in pool.imap(_one, seeds, chunksize=4):
            out.write(json.dumps(rec) + '\n')


if __name__ == '__main__':
    main()
