// Parse only the tool declarations in a fixed Git tree. No Reploid module runs.
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
const cwd = resolve(process.argv[2] || '.'),
  rev = '5ebabeb901091d5a8d2732bb0c283b563eb1f76d';
const req = createRequire(cwd + '/package.json'),
  { parse } = req('@babel/parser');
const paths = {};
function source(f) {
  const body = execFileSync('git', ['show', rev + ':' + f], { cwd });
  paths[f] = createHash('sha256').update(body).digest('hex');
  return body.toString('utf8');
}
function declarations(f) {
  const tree = parse(source(f), {
    sourceType: 'module',
    plugins: ['importAttributes'],
  });
  return Object.fromEntries(
    tree.program.body
      .flatMap((x) => (x.declaration || x).declarations || [])
      .map((d) => [d.id.name, d.init]),
  );
}
function literal(x, env = {}) {
  if (x.type === 'ObjectExpression')
    return Object.fromEntries(
      x.properties.map((p) => [
        p.key.name || p.key.value,
        literal(p.value, env),
      ]),
    );
  if (x.type === 'ArrayExpression')
    return x.elements.map((v) => literal(v, env));
  if (x.type === 'Identifier') return literal(env[x.name], env);
  if (x.type === 'CallExpression' && x.callee.name === 'structuredClone')
    return fileSchemas[x.arguments[0].property.name];
  assert(
    [
      'BooleanLiteral',
      'StringLiteral',
      'NumericLiteral',
      'NullLiteral',
    ].includes(x.type),
    x.type,
  );
  return x.value;
}
const manifest = declarations('shared/config/tool-surfaces.js');
const getList = (x) => literal(manifest[x].arguments[0]);
const tree = manifest.TOOL_SURFACES.arguments[0].properties;
const names = getList('REPLOID_TOOL_SURFACE_IDS').flatMap((name) =>
  literal(tree.find((p) => p.key.name === name).value.arguments[0]),
);
const fileSchemas = JSON.parse(source('self/config/file-tool-schemas.json'));
const inferred = {};
const catalog = names.map((name) => {
  const env = declarations(
    name === 'CreateTool'
      ? 'self/core/create-tool.js'
      : 'self/tools/' + name + '.js',
  );
  const x = Object.fromEntries(
    env.tool.properties
      .filter((p) =>
        [
          'name',
          'description',
          'inputSchema',
          'readOnly',
          'capabilities',
        ].includes(p.key.name),
      )
      .map((p) => [p.key.name, literal(p.value, env)]),
  );
  assert.equal(x.name.toLowerCase(), name.toLowerCase());
  if (!x.inputSchema) {
    const body = parse(source('self/tools/' + name + '.js'), {
      sourceType: 'module',
    }).program.body;
    const call = body.find(
      (x) => x.type === 'FunctionDeclaration' && x.id.name === 'call',
    );
    const args = call.body.body
      .flatMap((t) => t.declarations || [])
      .find((d) => d.init?.name === 'args');
    inferred[name] = args.id.properties.map((t) => t.key.name);
  }
  return x;
});
assert.equal(names.length, 18);
process.stdout.write(
  JSON.stringify({
    rev,
    catalog,
    paths,
    inferred,
    parser: req('@babel/parser/package.json').version,
  }),
);
