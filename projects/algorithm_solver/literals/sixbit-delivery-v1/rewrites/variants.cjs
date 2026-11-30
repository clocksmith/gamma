'use strict';
const acorn = require('acorn');
const scope = require('eslint-scope');
const {minify} = require('terser');
const readline = require('node:readline');

const palettes = [
  ['a','b','c','d','e','f','g','h'],
  ['x','y','z','i','j','n','p','q'],
  ['value','key','index','item','input','result','start','end']
];
function analyze(source, sourceType) {
  const ast = acorn.parse(source, {sourceType, ecmaVersion:2022, ranges:true, allowHashBang:true});
  const manager = scope.analyze(ast,{sourceType,ecmaVersion:2022,optimistic:true});
  const paths = new Map(), reserved = new Set(), blocked = new Set();
  let reflective = false;
  function visit(node, path) {
    if (!node || !node.type) return;
    paths.set(node,path);
    if (node.type === 'Identifier') {
      reserved.add(node.name);
      if (['eval','Function','toString','name','stack'].includes(node.name)) reflective = true;
    }
    if (node.type === 'WithStatement') reflective = true;
    if (node.type === 'Property' && node.shorthand) blocked.add(node.key.start);
    for (const [key,value] of Object.entries(node)) {
      if (Array.isArray(value)) value.forEach((n,i)=>visit(n,path+'/'+key+'/'+i));
      else if (value && value.type) visit(value,path+'/'+key);
    }
  }
  visit(ast,'');
  const bindings = manager.scopes.flatMap(s => s.references.map(r=>[
    paths.get(r.identifier),r.resolved ? r.resolved.identifiers.map(i=>paths.get(i)).sort() : 'free '+r.identifier.name
  ]));
  return {manager,blocked,reserved,reflective,signature:JSON.stringify(bindings)};
}
function renamed(source, data, palette) {
  const edits = [];
  for (const s of data.manager.scopes) {
    if (s.type !== 'function' || !s.block.params?.every(p=>p.type==='Identifier')) continue;
    // Reuse names in different scopes. The graph check below rejects any capture.
    const available = palette.filter(p=>!data.reserved.has(p));
    for (const v of s.variables) {
      if (v.defs.length !== 1 || v.defs[0].type !== 'Parameter') continue;
      const nodes = [...v.identifiers, ...v.references.map(r=>r.identifier)];
      if (nodes.some(n=>data.blocked.has(n.start))) continue;
      const alias = available.shift();
      if (!alias) break;
      for (const n of nodes) edits.push([n.start,n.end,alias]);
    }
  }
  let end = source.length, output = '';
  for (const [start,stop,alias] of edits.sort((a,b)=>b[0]-a[0])) {
    if (stop > end) throw Error('overlapping edits');
    output = alias + source.slice(stop,end) + output;
    end = start;
  }
  return source.slice(0,end)+output;
}
async function variants(source) {
  let data, sourceType;
  for (sourceType of ['script','module']) {
    try {data = analyze(source,sourceType); break;} catch {}
  }
  if (!data || data.reflective) return {status:data?'reflective':'unsupported',canonical:source,minified:source,choices:[source]};
  const choices = [source];
  for (const palette of palettes) {
    const result = renamed(source,data,palette);
    const verified = result === source || analyze(result,sourceType).signature === data.signature;
    choices.push(verified ? result : source);
  }
  // Formatting and ordinary lexical mangling only. Preserve names on functions/classes.
  let minified = source, minifierFailed = false;
  try {
    minified = (await minify(source,{module:false,compress:false,mangle:{toplevel:false},
      keep_fnames:true,keep_classnames:true,format:{comments:'some',shebang:true}})).code;
    analyze(minified,sourceType);
  } catch {minified=source; minifierFailed=true;}
  return {status:minifierFailed?'minifier-fallback':'parsed',canonical:choices[1],minified,choices:[...new Set(choices)]};
}
module.exports={variants};
if (require.main === module) (async()=>{
  for await (const row of readline.createInterface({input:process.stdin})) {
    const bytes = Buffer.from(JSON.parse(row),'base64');
    const source = bytes.toString('utf8');
    if (!Buffer.from(source).equals(bytes)) {
      console.log(JSON.stringify({status:'invalid-utf8',identity:true})); continue;
    }
    console.log(JSON.stringify(await variants(source)));
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
