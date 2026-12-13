from pathlib import Path
s=Path('compact.mjs').read_text().replace('arrays,pin,kind)','arrays,pin,kind,targetId,competitorId)').replace('LE(1,28)','LE(targetId,28)').replace('LE(90,32)','LE(competitorId,32)')
Path('decision-codec.mjs').write_text(s)
s=Path('dev.mjs').read_text().split('const packets=')[0].replace('dev.mjs','decision.mjs')
Path('decision.mjs').write_text(s+Path('decision.js').read_text()+'\n}finally{await session?.close();await gpu.close()}\n')
Path('run-decision.sh').write_text(Path('run.sh').read_text().replace('profile|dev|blind','decision'))
