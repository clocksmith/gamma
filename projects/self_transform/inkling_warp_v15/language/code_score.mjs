import {readFileSync} from 'node:fs';
import {ordinary,guard} from './ordinary.mjs';
import {revised} from './clauses.mjs';
const requests=JSON.parse(readFileSync(new URL('requests.json',import.meta.url)));
const target=JSON.parse(readFileSync(new URL('author.json',import.meta.url)));
const out=[];
for (const [i,{text,id}] of requests.entries()){
  const h=(i>>1)%4;
  for(const [d,name] of ['Harbor','Studio'].entries()){
    const args=[text,name,h<2?'unit':'full',h%2?'cloud':'local'];
    const start=performance.now(),first=ordinary(...args),t=performance.now(),next=revised(...args);
    const end=performance.now();
    out.push({id,i,h,d,first,next,gate:guard(text,name),hasReference:/\b[A-Z]+-\d+\b/.test(text),
       expected:target[i].truth[4*d+h],firstMs:t-start,revisedMs:end-t});
  }
}
console.log(JSON.stringify(out));
