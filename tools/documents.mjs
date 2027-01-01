// Lossless JSON Lines for querying one source at a time. No filesystem paths
// are opened from document data. Rendering only writes to caller-owned stdout.
import {createHash} from 'node:crypto';
import {existsSync,readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const cells = line => line.slice(1, -1).split(/(?<!\\)\|/u);
const row = line => /^\|.*\|$/u.test(line);
const divider = line => row(line) && cells(line).every(x => /^\s*:?-{1,}:?\s*$/u.test(x));

export function encode(bytes, alias = false) {
  const source = bytes.toString('utf8');
  if (!Buffer.from(source).equals(bytes)) throw Error('Expected UTF-8 input');
  const lines = source.match(/[^\n\r]*(?:\r\n|\n|\r)|[^\r\n]+$/gu) ?? [];
  const eol = lines[0]?.match(/[\n\r]+$/u)?.[0] || '\n';
  const records = [{type:'document',version:1,sha256:digest(bytes),eol}];
  let fence, front = false, table = false;
  const parts = lines.map(raw => raw.replace(/[\r\n]+$/u, ''));
  function classify(line, index) {
    if (alias) return {type:'alias',target:line};
    if (fence) {
      if (fence.test(line)) {
        fence = null;
        return {type:'endCode',marker:line};
      }
      return {type:'code',text:line};
    }
    if (line === '---' && (index === 0 || front)) {
      front = !front;
      return {type:front ? 'startMetadata' : 'endMetadata'};
    }
    if (front) {
      const field = /^([^:\s][^:]*):([ \t]*)(.*)$/u.exec(line);
      if (field) return {type:'metadata',key:field[1],space:field[2],value:field[3]};
    }
    const code = /^(\s*)(`{3,}|~{3,})(.*)$/u.exec(line);
    if (code) {
      fence = new RegExp('^\\s*' + code[2][0] + '{' + code[2].length + ',}\\s*$');
      return {type:'startCode',indent:code[1],marker:code[2],language:code[3]};
    }
    if (row(line)) {
      if (divider(parts[index+1] || '')) {
        table = true;
        return {type:'columns',cells:cells(line)};
      }
      if (table) return {type:divider(line) ? 'alignment' : 'row',cells:cells(line)};
    }
    table = false;
    if (!line) return {type:'break'};
    const heading = /^(#{1,6})([ \t]+)(.*)$/u.exec(line);
    if (heading) return {type:'heading',level:heading[1].length,space:heading[2],title:heading[3]};
    const item = /^(\s*)([-*+]|\d+[.)])([ \t]+)(?:\[([ xX])\]([ \t]+))?(.*)$/u.exec(line);
    if (item) return {type:'item',indent:item[1],marker:item[2],space:item[3],
      ...(item[4] ? {check:item[4],gap:item[5]} : {}),text:item[6]};
    const property = /^([\w][\w ./()-]{0,62}):([ \t]+)(.+)$/u.exec(line);
    if (property) return {type:'field',key:property[1],space:property[2],value:property[3]};
    return {type:'text',text:line};
  }
  for (const [i, raw] of lines.entries()) {
    const record = classify(parts[i], i);
    const end = raw.slice(parts[i].length);
    if (end !== eol) record.eol = end;
    records.push(record);
  }
  return records.map(r => JSON.stringify(r)).join('\n') + '\n';
}

function render(r) {
  switch (r.type) {
    case 'alias': return r.target;
    case 'text': case 'code': return r.text;
    case 'heading': return '#'.repeat(r.level) + r.space + r.title;
    case 'startCode': return r.indent + r.marker + r.language;
    case 'endCode': return r.marker;
    case 'break': return '';
    case 'columns': case 'alignment': case 'row': return '|' + r.cells.join('|') + '|';
    case 'startMetadata': case 'endMetadata': return '---';
    case 'metadata': case 'field': return r.key + ':' + r.space + r.value;
    case 'item': return r.indent + r.marker + r.space + (r.check ? '['+r.check+']'+r.gap : '') + r.text;
    default: throw Error('Unknown record type: '+r.type);
  }
}

export function decode(jsonl) {
  const [header,...rows] = jsonl.replace(/\n$/u,'').split('\n').map(line => JSON.parse(line));
  if (header?.type !== 'document' || header.version !== 1) throw Error('Unknown document format');
  const bytes = Buffer.from(rows.map(r => render(r) + (r.eol ?? header.eol)).join(''));
  if (digest(bytes) !== header.sha256) throw Error('Document checksum mismatch');
  if (encode(bytes, rows[0]?.type === 'alias') !== jsonl) throw Error('Noncanonical document records');
  return bytes;
}

export function readDocument(file) {
  if (file.endsWith('.md') && !existsSync(file)) file = file.slice(0,-3) + '.doc.jsonl';
  const bytes = readFileSync(file);
  return file.endsWith('.doc.jsonl') ? decode(bytes.toString('utf8')) : bytes;
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const [command,file] = process.argv.slice(2);
  if (!file || !['encode','decode','check'].includes(command))
    throw Error('Usage: node tools/documents.mjs encode|decode|check FILE');
  if (command === 'encode') process.stdout.write(encode(readFileSync(file === '-' ? 0 : file)));
  else {
    const restored = command === 'check' ? decode(readFileSync(file,'utf8')) : readDocument(file);
    if (command === 'decode') process.stdout.write(restored);
  }
}
