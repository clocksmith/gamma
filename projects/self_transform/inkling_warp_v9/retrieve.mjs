import {retrieval} from './fit.mjs';
import fs from 'node:fs';
const rows=JSON.parse(fs.readFileSync('dev.json'));
const support=rows.filter(v=>v.part==='fit');
const data=process.argv[2]?JSON.parse(fs.readFileSync(process.argv[2])):rows.filter(v=>v.part==='dev');
console.log(JSON.stringify(data.map(v=>retrieval(v,support)),null,2));
