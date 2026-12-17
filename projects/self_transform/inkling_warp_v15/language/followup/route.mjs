import {readFileSync} from 'node:fs';
import {performance} from 'node:perf_hooks';
const begin=performance.now();
const {ordinary}=await import('../ordinary.mjs');
const {revised}=await import('../clauses.mjs');
const load=performance.now()-begin;
const cases=JSON.parse(readFileSync(process.argv[2]));
const rows=[];
for(const [i,q] of cases.entries()){
  for(const [d,desk] of ['Harbor','Studio'].entries()){
    for(const [h,p] of [['unit','local'],['unit','cloud'],['full','local'],['full','cloud']].entries()){
      const args=[q.text,desk,...p], j=d*4+h;
      const r={id:q.id,j};
      for(const fn of (i+j)%2?[ordinary,revised]:[revised,ordinary]){
        const t=performance.now();
        r[fn.name]=fn(...args);
        r[fn.name+'Ms']=performance.now()-t;
      }
      rows.push(r);
    }
  }
}
console.log(JSON.stringify({load,rows,wall:performance.now()-begin,version:process.version}));
