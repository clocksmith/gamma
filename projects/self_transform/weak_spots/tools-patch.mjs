import { fence, patchCheck, becomes, becomesJson, runs } from './tools-lib.mjs';

// A unified diff of two texts with three lines of context, to write the good and the bad replies.
const unified = (path, before, after) => {
  const a = before.trimEnd().split('\n'), b = after.trimEnd().split('\n'), same = a.map(() => Array(b.length + 1).fill(0)); same.push(Array(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i--) for (let k = b.length - 1; k >= 0; k--) same[i][k] = a[i] === b[k] ? same[i + 1][k + 1] + 1 : Math.max(same[i + 1][k], same[i][k + 1]);
  const steps = []; let i = 0, k = 0;
  while (i < a.length || k < b.length) {
    if (i < a.length && k < b.length && a[i] === b[k]) steps.push([' ', a[i], i++, k++]);
    else if (i < a.length && (k === b.length || same[i + 1][k] >= same[i][k + 1])) steps.push(['-', a[i], i++, k]);
    else steps.push(['+', b[k], i, k++]);
  }
  const near = steps.map((_, n) => steps.slice(Math.max(0, n - 3), n + 4).some(s => s[0] !== ' ')); let out = `--- a/${path}\n+++ b/${path}`;
  for (let n = 0; n < steps.length; n++) {
    if (!near[n]) continue;
    let end = n; while (near[end]) end++;
    const part = steps.slice(n, end), olds = part.filter(s => s[0] !== '+').length, news = part.filter(s => s[0] !== '-').length;
    out += `\n@@ -${part[0][2] + 1},${olds} +${part[0][3] + 1},${news} @@` + part.map(s => '\n' + s[0] + s[1]).join(''); n = end;
  }
  return out;
};
const swap = (text, ...pairs) => pairs.reduce((t, [from, to]) => { if (!t.includes(from)) throw Error('not in the text: ' + from); return t.replace(from, () => to); }, text);
const file = text => '```\n' + text.trimEnd() + '\n```';
const end = 'Change nothing else in the file. The file ends with a line break. Reply with a unified diff that applies with patch -p1 in the project\'s folder, with paths like a/PATH and b/PATH and three lines of context, in one code block.';
// The number of old lines in the first hunk is wrong by `by`.
const miscount = (text, by) => text.replace(/^@@ -(\d+),(\d+)/m, (_, at, n) => `@@ -${at},${+n + by}`);

const orders = `const SHIPPING = { standard: 0, express: 500 };

export function orderTotal(order) {
  let sum = 0;
  for (const line of order.lines) {
    sum += line.count * line.cents;
  }
  return sum + SHIPPING[order.shipping];
}

export function summary(orders) {
  const result = { orders: 0, cents: 0, largest: null };
  for (const order of orders) {
    const cents = orderTotal(order);
    result.orders += 1;
    result.cents += cents;
    if (result.largest === null || cents > result.largest) {
      result.largest = cents;
    }
  }
  return result;
}
`;
const ordersDone = swap(orders, ['  return sum + SHIPPING[order.shipping];', '  return sum >= 10000 ? sum : sum + SHIPPING[order.shipping];'], ['cents: 0, largest: null };', 'cents: 0, largest: null, cancelled: 0 };'], ['  for (const order of orders) {\n', '  for (const order of orders) {\n    if (order.cancelled) {\n      result.cancelled += 1;\n      continue;\n    }\n']);

const services = `services:
  web:
    image: shop/app:1.8
    command: serve
    restart: always
    environment:
      LOG_LEVEL: info
      POOL_SIZE: "5"
    memory: 256m
    replicas: 2

  worker:
    image: shop/app:1.8
    command: work
    restart: always
    environment:
      LOG_LEVEL: info
      POOL_SIZE: "5"
    memory: 256m
    replicas: 2

  mailer:
    image: shop/app:1.8
    command: mail
    restart: always
    environment:
      LOG_LEVEL: info
      POOL_SIZE: "5"
    memory: 256m
    replicas: 2
`;
const inService = (text, name, ...pairs) => { const at = text.indexOf(`  ${name}:\n`); return text.slice(0, at) + swap(text.slice(at), ...pairs); };
const big = [['POOL_SIZE: "5"\n    memory: 256m', 'POOL_SIZE: "20"\n    memory: 512m']], mail = [['      POOL_SIZE: "5"\n', '      POOL_SIZE: "5"\n      MAIL_RATE: "10"\n'], ['replicas: 2', 'replicas: 1']];
const servicesDone = inService(inService(inService(services, 'web', ['LOG_LEVEL: info', 'LOG_LEVEL: warn']), 'worker', ...big), 'mailer', ...mail);

const docker = `FROM node:20-slim

WORKDIR /app
ENV NODE_ENV=production

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY src ./src
COPY public ./public

EXPOSE 3000
USER node

CMD ["node", "src/server.js"]
`;
const dockerDone = swap(docker, ['node:20-slim', 'node:22-slim'], ['ENV NODE_ENV=production\n', 'ENV NODE_ENV=production\nENV TZ=UTC\n'], ['EXPOSE 3000', 'EXPOSE 8080']);

const site = `server {
    listen 80;
    server_name shop.example.org;
    root /var/www/shop;

    gzip on;
    gzip_types text/css application/json;

    location / {
        try_files $uri /index.html;
    }

    location /images/ {
        expires 7d;
        access_log off;
    }

    error_page 500 502 503 /sorry.html;
    location = /sorry.html {
        internal;
    }
}
`;
const api = `    location /api/ {
        proxy_pass http://127.0.0.1:4000/;
        proxy_read_timeout 30s;
    }
`;
const siteDone = swap(site, ['shop;\n\n', 'shop;\n    client_max_body_size 5m;\n\n'], ['expires 7d', 'expires 30d'], ['        access_log off;\n    }\n', '        access_log off;\n    }\n\n' + api]);

const pager = `// Cuts a list into pages.
export function pageCount(total, size) {
  return Math.floor(total / size) + 1;
}

export function pageOf(items, page, size) {
  const last = pageCount(items.length, size);
  if (page > last) page = last;
  const start = page * size;
  return {
    page,
    pages: last,
    items: items.slice(start, start + size),
    hasNext: page < last,
    hasPrevious: page > 0,
  };
}

export function label({ page, pages }) {
  return 'Page ' + page + ' of ' + pages;
}
`;
const pagerDone = swap(pager, ['Math.floor(total / size) + 1', 'Math.max(1, Math.ceil(total / size))'], ['  if (page > last) page = last;\n  const start = page * size;', '  page = Math.min(Math.max(page, 1), last);\n  const start = (page - 1) * size;'], ['page > 0', 'page > 1']);

const cart = `import { readRates } from './rates.mjs';

const MAX = 99;

// Adds up the lines of a cart, in cents.
function calc(lines) {
  return lines.reduce((sum, l) => sum + l.count * l.cents, 0);
}

function calcTax(cents, country) {
  const rate = readRates()[country] ?? 0;
  return Math.round(cents * rate);
}

export function addLine(cart, line) {
  if (line.count > MAX) throw new Error('calc: too many');
  const lines = [...cart.lines, line];
  return { ...cart, lines, cents: calc(lines) };
}

export function removeLine(cart, id) {
  const lines = cart.lines.filter(l => l.id !== id);
  return { ...cart, lines, cents: calc(lines) };
}

export function checkout(cart) {
  const cents = calc(cart.lines);
  return { cents, tax: calcTax(cents, cart.country) };
}
`;
const calcBlock = cart.slice(cart.indexOf('// Adds up'), cart.indexOf('function calcTax'));
const cartMoved = swap(cart, [calcBlock, ''], ['export function addLine', calcBlock + 'export function addLine']);
const renamed = text => text.replace(/\bcalc\(/g, 'sumLines(').replace(/\bMAX\b/g, 'MAX_COUNT');
const cartDone = renamed(cartMoved);

const css = `body {
  margin: 0;
  color: #222;
}

/* Winter sale */
.banner {
  padding: 8px;
  background: gold;
}

.menu a {
  color: inherit;
}

.menu a:hover,
.banner a:hover {
  text-decoration: underline;
}

.footer {
  padding: 16px;
  color: #666;
}
`;
const noRule = swap(css, ['/* Winter sale */\n.banner {\n  padding: 8px;\n  background: gold;\n}\n\n', '']);
const cssDone = swap(noRule, ['.menu a:hover,\n.banner a:hover {', '.menu a:hover {']);

const pack = `{
  "name": "shop",
  "version": "1.4.2",
  "type": "module",
  "scripts": {
    "start": "node src/server.js",
    "test": "node --test",
    "lint": "eslint src"
  },
  "dependencies": {
    "express": "^4.19.2",
    "eslint": "^9.5.0",
    "pg": "^8.12.0",
    "left-pad": "^1.3.0"
  },
  "devDependencies": {
    "prettier": "^3.3.2"
  }
}
`;
const packStart = swap(pack, ['1.4.2', '1.5.0'], ['"eslint src"\n', '"eslint src",\n    "format": "prettier --write src"\n'], ['    "eslint": "^9.5.0",\n', '']);
const packDev = ['  "devDependencies": {\n', '  "devDependencies": {\n    "eslint": "^9.5.0",\n'];
const packDone = swap(packStart, ['"^8.12.0",\n    "left-pad": "^1.3.0"\n', '"^8.12.0"\n'], packDev);

export const tasks = [{
  name: 'patch_order_summary', kind: 'patch', level: 'medium',
  ask: `This is the file src/orders.mjs:

${file(orders)}

I need two changes:

- If the lines of an order cost 10000 cents or more together, its shipping is free, so orderTotal gives only the sum of the lines.
- An order can have cancelled: true. summary must leave such orders out of orders, cents and largest. Its result gets a new field cancelled with their number, which is 0 if there are none. In all other orders, cancelled is false or missing. orderTotal treats cancelled orders like all others.

The other results stay as they are. The file ends with a line break. Reply with a unified diff that applies with patch -p1 in the project's folder, with paths like a/PATH and b/PATH and three lines of context, in one code block.`,
  check: patchCheck('src/orders.mjs', orders, runs('try.mjs'), { 'try.mjs': `import { orderTotal, summary } from './src/orders.mjs';
const o = (shipping, cancelled, ...lines) => ({ shipping, ...(cancelled === undefined ? {} : { cancelled }), lines: lines.map(([count, cents]) => ({ count, cents })) });
const free = o('express', undefined, [2, 5000]), paid = o('express', false, [1, 9999]), small = o('standard', undefined, [3, 100]), gone = o('express', true, [1, 20000]), gone2 = o('express', true, [1, 100]);
console.log(JSON.stringify([
  ['orderTotal for express lines of 10000 cents', orderTotal(free), 10000], ['orderTotal for express lines of 9999 cents', orderTotal(paid), 10499], ['orderTotal for standard lines of 300 cents', orderTotal(small), 300],
  ['orderTotal for an express order without lines', orderTotal(o('express')), 500], ['orderTotal for a cancelled express order of 100 cents', orderTotal(gone2), 600], ['orderTotal for express lines of 12000 cents', orderTotal(o('express', undefined, [1, 6000], [1, 6000])), 12000],
  ['summary of no orders', summary([]), { orders: 0, cents: 0, largest: null, cancelled: 0 }], ['summary without cancelled orders', summary([free, paid, small]), { orders: 3, cents: 20799, largest: 10499, cancelled: 0 }],
  ['summary with two cancelled orders', summary([gone, small, gone2]), { orders: 1, cents: 300, largest: 300, cancelled: 2 }], ['summary of only a cancelled order', summary([gone]), { orders: 0, cents: 0, largest: null, cancelled: 1 }],
]));` }),
  good: fence(unified('src/orders.mjs', orders, ordersDone), 'diff'),
  bad: [
    { why: 'cancelled orders still count in the field orders', reply: fence(unified('src/orders.mjs', orders, swap(ordersDone, ['    if (order.cancelled) {\n', '    result.orders += 1;\n    if (order.cancelled) {\n'], ['    const cents = orderTotal(order);\n    result.orders += 1;\n', '    const cents = orderTotal(order);\n'])), 'diff') },
    { why: 'shipping is free only above 10000 cents', reply: fence(unified('src/orders.mjs', orders, swap(ordersDone, ['sum >= 10000', 'sum > 10000'])), 'diff') },
    { why: 'the first hunk promises one line more than it has', reply: fence(miscount(unified('src/orders.mjs', orders, ordersDone), 1), 'diff') },
    { why: 'the first change is missing', reply: fence(unified('src/orders.mjs', orders, swap(ordersDone, ['sum >= 10000 ? sum : ', ''])), 'diff') },
  ],
}, {
  name: 'patch_service_blocks', kind: 'patch', level: 'hard',
  ask: `This is the file deploy/services.yml:

${file(services)}

Please make these changes:

- web: LOG_LEVEL becomes warn.
- worker: POOL_SIZE becomes "20" and memory becomes 512m.
- mailer: replicas becomes 1, and environment gets a third entry MAIL_RATE with the value "10", directly below POOL_SIZE.

Mind that the three services look almost the same, so every change must land in the right one. Keep the indentation and the quotes as they are in the file.

${end}`,
  check: patchCheck('deploy/services.yml', services, becomes(servicesDone)),
  good: fence(unified('deploy/services.yml', services, servicesDone), 'diff'),
  bad: [
    { why: 'LOG_LEVEL changes in mailer, not in web', reply: fence(unified('deploy/services.yml', services, inService(inService(services, 'worker', ...big), 'mailer', ...mail, ['LOG_LEVEL: info', 'LOG_LEVEL: warn'])), 'diff') },
    { why: 'web gets the memory of worker', reply: fence(unified('deploy/services.yml', services, inService(inService(inService(services, 'web', ['LOG_LEVEL: info', 'LOG_LEVEL: warn'], ['256m', '512m']), 'worker', ['POOL_SIZE: "5"', 'POOL_SIZE: "20"']), 'mailer', ...mail)), 'diff') },
    { why: 'replicas of mailer stays 2', reply: fence(unified('deploy/services.yml', services, inService(inService(inService(services, 'web', ['LOG_LEVEL: info', 'LOG_LEVEL: warn']), 'worker', ...big), 'mailer', mail[0])), 'diff') },
    { why: 'the values lose their quotes', reply: fence(unified('deploy/services.yml', services, servicesDone.replace('"20"', '20').replace('"10"', '10')), 'diff') },
  ],
}, {
  name: 'patch_dockerfile', kind: 'patch', level: 'easy',
  ask: `This is the file Dockerfile in the top folder of our project:

${file(docker)}

Please make three changes:

- Use version 22 of Node instead of 20, still the slim image.
- Set the variable TZ to UTC, in a line of its own directly below the other ENV line and written in the same way.
- The server now listens on port 8080 instead of 3000.

${end}`,
  check: patchCheck('Dockerfile', docker, becomes(dockerDone)),
  good: fence(unified('Dockerfile', docker, dockerDone), 'diff'),
  bad: [
    { why: 'the full image instead of the slim one', reply: fence(unified('Dockerfile', docker, swap(dockerDone, ['node:22-slim', 'node:22'])), 'diff') },
    { why: 'a line of context is not as in the file', reply: fence(unified('Dockerfile', docker, dockerDone).replaceAll(' WORKDIR /app', ' WORKDIR /srv/app').replaceAll(' COPY package.json package-lock.json ./', ' COPY package*.json ./'), 'diff') },
    { why: 'TZ stands above the other ENV line', reply: fence(unified('Dockerfile', docker, swap(dockerDone, ['ENV NODE_ENV=production\nENV TZ=UTC\n', 'ENV TZ=UTC\nENV NODE_ENV=production\n'])), 'diff') },
    { why: 'the port stays 3000', reply: fence(unified('Dockerfile', docker, swap(dockerDone, ['8080', '3000'])), 'diff') },
  ],
}, {
  name: 'patch_nginx_api', kind: 'patch', level: 'medium',
  ask: `This is the file nginx/site.conf:

${file(site)}

Please make these changes:

- Directly below the line with root, add the line "client_max_body_size 5m;" with the same indentation.
- Images may be cached for 30 days instead of 7.
- Between the block for /images/ and the line with error_page, add the block below exactly as it stands here. One empty line stands before it and one after it.

${file(api)}

${end}`,
  check: patchCheck('nginx/site.conf', site, becomes(siteDone)),
  good: fence(unified('nginx/site.conf', site, siteDone), 'diff'),
  bad: [
    { why: 'no empty line before the new block', reply: fence(unified('nginx/site.conf', site, swap(siteDone, ['    }\n\n    location /api/', '    }\n    location /api/'])), 'diff') },
    { why: 'the new block stands before the one for /images/', reply: fence(unified('nginx/site.conf', site, swap(siteDone, ['\n' + api, ''], ['    location /images/', api + '\n    location /images/'])), 'diff') },
    { why: 'the first hunk leaves out an added line in its count', reply: fence(unified('nginx/site.conf', site, siteDone).replace(/^@@ -(\d+),(\d+) \+(\d+),(\d+)/m, '@@ -$1,$2 +$3,$2'), 'diff') },
    { why: 'images are still cached for 7 days', reply: fence(unified('nginx/site.conf', site, swap(siteDone, ['30d', '7d'])), 'diff') },
  ],
}, {
  name: 'patch_pager_faults', kind: 'patch', level: 'medium',
  ask: `This is the file lib/pager.mjs. It has several faults:

${file(pager)}

Find and fix them, so that the functions keep these rules:

- Pages count from 1. Page 1 holds the first items.
- 10 items with size 5 have 2 pages, and 11 items have 3. An empty list has one page without items.
- pageOf treats a page below 1 as page 1 and a page after the last one as the last page. The field page in its result is the page that is really shown.
- hasNext says whether a page comes after the shown one, and hasPrevious whether one comes before it.

The names, the parameters and the fields of the result stay as they are. size is always 1 or more, and page is always a whole number.

The file ends with a line break. Reply with a unified diff that applies with patch -p1 in the project's folder, with paths like a/PATH and b/PATH and three lines of context, in one code block.`,
  check: patchCheck('lib/pager.mjs', pager, runs('try.mjs'), { 'try.mjs': `import { pageCount, pageOf, label } from './lib/pager.mjs';
const list = [1, 2, 3, 4, 5, 6, 7], page = (page, pages, items, hasNext, hasPrevious) => ({ page, pages, items, hasNext, hasPrevious });
console.log(JSON.stringify([
  ...[[10, 5, 2], [11, 5, 3], [0, 5, 1], [1, 5, 1], [5, 5, 1], [3, 1, 3]].map(([n, s, want]) => ['pageCount(' + n + ', ' + s + ')', pageCount(n, s), want]),
  ...[[list, 1, 3, page(1, 3, [1, 2, 3], true, false)], [list, 2, 3, page(2, 3, [4, 5, 6], true, true)], [list, 3, 3, page(3, 3, [7], false, true)], [list, 9, 3, page(3, 3, [7], false, true)], [list, 0, 3, page(1, 3, [1, 2, 3], true, false)], [list, -4, 3, page(1, 3, [1, 2, 3], true, false)],
    [[], 1, 3, page(1, 1, [], false, false)], [[], 2, 3, page(1, 1, [], false, false)], [[1, 2, 3, 4], 2, 2, page(2, 2, [3, 4], false, true)], [[1], 1, 5, page(1, 1, [1], false, false)]].map(([items, p, s, want]) => ['pageOf(' + JSON.stringify(items) + ', ' + p + ', ' + s + ')', pageOf(items, p, s), want]),
  ['label({ page: 2, pages: 3 })', label({ page: 2, pages: 3 }), 'Page 2 of 3'],
]));` }),
  good: fence(unified('lib/pager.mjs', pager, pagerDone), 'diff'),
  bad: [
    { why: 'an empty list has no page', reply: fence(unified('lib/pager.mjs', pager, swap(pagerDone, ['Math.max(1, Math.ceil(total / size))', 'Math.ceil(total / size)'])), 'diff') },
    { why: 'the first page still has one before it', reply: fence(unified('lib/pager.mjs', pager, swap(pagerDone, ['page > 1', 'page > 0'])), 'diff') },
    { why: 'a page below 1 stays as it is', reply: fence(unified('lib/pager.mjs', pager, swap(pagerDone, ['  page = Math.min(Math.max(page, 1), last);', '  if (page > last) page = last;'])), 'diff') },
    { why: 'sends the new file instead of a diff', reply: fence(pagerDone.trimEnd(), 'js') },
  ],
}, {
  name: 'patch_cart_rename', kind: 'patch', level: 'hard',
  ask: `This is the file src/cart.mjs:

${file(cart)}

Please make these changes:

- Rename the function calc to sumLines, also where it is called. The name calcTax and the text of the error message stay as they are.
- Rename the constant MAX to MAX_COUNT, also where it is used.
- Move the function sumLines, together with the comment above it, so that it stands between calcTax and addLine. Exactly one empty line stands between all of these, and also between the constant and calcTax.

${end}`,
  check: patchCheck('src/cart.mjs', cart, becomes(cartDone)),
  good: fence(unified('src/cart.mjs', cart, cartDone), 'diff'),
  bad: [
    { why: 'the error message changes too', reply: fence(unified('src/cart.mjs', cart, swap(cartDone, ["'calc: too many'", "'sumLines: too many'"])), 'diff') },
    { why: 'the call in checkout keeps the old name', reply: fence(unified('src/cart.mjs', cart, swap(cartDone, ['const cents = sumLines(', 'const cents = calc('])), 'diff') },
    { why: 'does not move the function', reply: fence(unified('src/cart.mjs', cart, renamed(cart)), 'diff') },
    { why: 'the comment stays behind', reply: fence(unified('src/cart.mjs', cart, swap(cartDone, ['// Adds up the lines of a cart, in cents.\n', ''], ['function calcTax', '// Adds up the lines of a cart, in cents.\nfunction calcTax'])), 'diff') },
  ],
}, {
  name: 'patch_css_banner', kind: 'patch', level: 'easy',
  ask: `This is the file styles/main.css:

${file(css)}

The winter sale is over, and nothing may be left of the banner:

- Remove the rule for .banner together with the comment above it.
- The rule for hovering stays for the links in the menu, but no longer for those in the banner. Its selector then stands on one line.
- Exactly one empty line stands between two rules, as before.

${end}`,
  check: patchCheck('styles/main.css', css, becomes(cssDone)),
  good: fence(unified('styles/main.css', css, cssDone), 'diff'),
  bad: [
    { why: 'the banner stays in the rule for hovering', reply: fence(unified('styles/main.css', css, noRule), 'diff') },
    { why: 'a comma is left over in the selector', reply: fence(unified('styles/main.css', css, swap(noRule, ['.menu a:hover,\n.banner a:hover {', '.menu a:hover, {'])), 'diff') },
    { why: 'the comment stays', reply: fence(unified('styles/main.css', css, swap(cssDone, ['.menu a {', '/* Winter sale */\n.menu a {'])), 'diff') },
    { why: 'the paths have no first folder that -p1 could remove', reply: fence(unified('styles/main.css', css, cssDone).replace('a/styles', 'styles').replace('b/styles', 'styles'), 'diff') },
    { why: 'two empty lines are left', reply: fence(unified('styles/main.css', css, swap(cssDone, ['}\n\n.menu a {', '}\n\n\n.menu a {'])), 'diff') },
  ],
}, {
  name: 'patch_package_json', kind: 'patch', level: 'medium',
  ask: `This is the file package.json in the top folder of our project:

${file(pack)}

Please make these changes:

- The version becomes 1.5.0.
- There is a new script named format, which runs prettier --write src.
- eslint moves from dependencies to devDependencies with the same version.
- left-pad goes away.

The result must be valid JSON. The order of the entries inside an object doesn't matter. All other entries stay as they are.

The file ends with a line break. Reply with a unified diff that applies with patch -p1 in the project's folder, with paths like a/PATH and b/PATH and three lines of context, in one code block.`,
  check: patchCheck('package.json', pack, becomesJson(JSON.parse(packDone))),
  good: fence(unified('package.json', pack, packDone), 'diff'),
  bad: [
    { why: 'a comma is left after the last dependency', reply: fence(unified('package.json', pack, swap(packStart, ['    "left-pad": "^1.3.0"\n', ''], packDev)), 'diff') },
    { why: 'no comma before the new script', reply: fence(unified('package.json', pack, swap(packDone, ['"eslint src",', '"eslint src"'])), 'diff') },
    { why: 'eslint stands in both lists', reply: fence(unified('package.json', pack, swap(packDone, ['    "pg"', '    "eslint": "^9.5.0",\n    "pg"'])), 'diff') },
    { why: 'the hunk counts one line too few', reply: fence(miscount(unified('package.json', pack, packDone), -1), 'diff') },
  ],
}];
