"""New diagnostic figures are read from frozen experiment records."""
from pathlib import Path
import json

def audit_values():
    root = Path('../inkling_warp_v9')
    def read(stem):
        return json.loads((root / (stem+'.json')).read_text())
    item = read('audit')
    cpu = item['cpu']
    trial = read('switch/hardware')['summary']
    screen = read('screen')
    calib = read('calibration')
    assert screen['scores']['q']['correct']==13 and screen['recoverable']==[]
    assert screen['scores']['retrieve']['correct']==15
    assert all(not calib[arm]['raw']['changed_from_base'] for arm in ['translation','rotation','sine','sineOnly','two'])
    assert all(calib[arm]['calibrated']['correct']==16 for arm in ['translation','sine','two'])
    assert calib['q']['calibrated']['correct']==15
    assert trial['n']==trial['under20']==100
    quads = read('quads/verdict')
    assert not quads['screen']['pass']
    fp, q, trained = [quads['arms'][k] for k in ('fp','q','rank1')]
    assert fp == q and q['complete_quads'] == trained['complete_quads']
    assert q['correct'] == 56 and trained['correct'] == 54
    lines = []
    for r in read("basis/joint"):
        task = "Missing information" if r["task"] == "missing" else "Deadline"
        entries = [f"{100*r[k]:.2f}" for k in ("input_capture","output_capture","projected_outer_energy")]
        lines.append(" & ".join([str(r["site"]), task, *entries]) + chr(92)*2)
    return dict(
        energyRows="\n".join(lines),
        quadBase=q['correct'], quadTrained=trained['correct'], quadGroups=q['complete_quads'],
        fullMargin=f"{cpu['linear_activation']:+.3f}",
        narrowMargin=f"{cpu['selected_equal_norm']:+.3f}",
        restMargin=f"{cpu['remainder']:+.3f}",
        channelEnergy=f"{item['captured']*100:.2f}",
        relativeChange=f"{100*item['relative']['sine vs translation']['feature']:.2f}",
        swMedian=f"{trial['median']:.2f}",
        swP99=f"{trial['p99']:.2f}",
        swMax=f"{trial['max']:.2f}",
    )
