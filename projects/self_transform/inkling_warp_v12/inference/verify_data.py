"""Replay the exact installs on three real matrices in a private pipe before inference."""
from pathlib import Path
import os,sys,json
import live_menu as menu
import merge12 as delta
from handoff import receive
from checked import independent_tree
from program12 import require,anchors


def main(domain,folder,images):
    arrays=receive(sys.stdin.buffer,json.loads(Path(domain).read_bytes()))
    origin=anchors(arrays)
    charts=json.loads(Path(images).read_bytes())
    lib=os.environ['LIFT']
    packets=menu.menu(Path(folder),images)
    states=menu.states(packets)
    wanted,report=menu.register(arrays,lib,states)
    del report['ns']
    for i,d in report['targets']['U'].items():
        require(d['sha']==charts[i]['U']['sha'] and d['moved']==charts[i]['U']['changed'],'U vs virtual')
    instance=delta.Runner(arrays,lib,wanted)
    for mark in ('Q','','U','','ABC','BC','','A',''):
        instance.move(states[mark])
        require(report['roots'][mark]==independent_tree(arrays)==instance.sha,'verified')
        if mark=='':require(instance.final()==origin,'scalar rollback')
    print(json.dumps(report,sort_keys=True,indent=1,allow_nan=False))


if __name__=='__main__':main(*sys.argv[1:])
