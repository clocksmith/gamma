import { fence, typesCheck } from './tools-lib.mjs';

const ts = text => fence(text, 'ts'), yes = x => [x, true], no = x => [x, false];
const equal = (name, a, b) => yes(`const ${name}: Same_<${a}, ${b}> = true;`);
const end = 'It is for TypeScript 6.0 in strict mode, without other packages. Helper types are fine. Reply with the TypeScript code only, in one code block.';

export const tasks = [{
  name: 'types_leaf_paths', kind: 'types', level: 'medium',
  ask: `Write a TypeScript type LeafPaths<T> for our settings. T is an object type or an interface, and LeafPaths<T> is the union of the paths to all its values, with dots between the names. For

interface Settings { db: { host: string; ports: number[] }; debug: boolean }

LeafPaths<Settings> must be "db.host" | "db.ports" | "debug".

- A property that holds a nested object doesn't appear itself, only the values inside it. Objects can be nested up to six levels deep.
- An array of any kind is one value, also a readonly array, a tuple or an array of objects. No path leads into it.
- All other values are strings, numbers, booleans, null or unions of these, such as string | null.
- All properties are required, no object is empty, and the names are strings without dots.

${end}`,
  check: typesCheck('interface S1_ { db: { host: string; ports: number[] }; debug: boolean } type S2_ = { a: { b: { c: { d: { e: { f: number; g: string | null } } } } }; list: { id: number }[]; ro: readonly string[]; pair: [number, { x: 1 }]; mode: "on" | "off" }; interface S3_ { only: null }', [
    equal('t1_', 'LeafPaths<S1_>', '"db.host" | "db.ports" | "debug"'),
    equal('t2_', 'LeafPaths<S2_>', '"a.b.c.d.e.f" | "a.b.c.d.e.g" | "list" | "ro" | "pair" | "mode"'),
    equal('t3_', 'LeafPaths<S3_>', '"only"'),
    equal('t4_', 'LeafPaths<{ x: { y: boolean }; z: { y: number; w: S1_ } }>', '"x.y" | "z.y" | "z.w.db.host" | "z.w.db.ports" | "z.w.debug"'),
    yes('const p1_: LeafPaths<S1_>[] = ["db.host", "db.ports", "debug"];'),
    no('const p2_: LeafPaths<S1_> = "db";'), no('const p3_: LeafPaths<S1_> = "db.ports.length";'), no('const p4_: LeafPaths<S1_> = "host";'), no('const p5_: LeafPaths<S1_> = "debug.db";'),
  ]),
  good: ts('type LeafPaths<T> = {\n  [K in keyof T & string]: T[K] extends readonly unknown[] ? K\n    : T[K] extends object ? `${K}.${LeafPaths<T[K]>}`\n    : K;\n}[keyof T & string];'),
  bad: [
    { why: 'nested objects appear themselves too', reply: ts('type LeafPaths<T> = {\n  [K in keyof T & string]: T[K] extends readonly unknown[] ? K\n    : T[K] extends object ? K | `${K}.${LeafPaths<T[K]>}`\n    : K;\n}[keyof T & string];') },
    { why: 'goes into arrays', reply: ts('type LeafPaths<T> = {\n  [K in keyof T & string]: T[K] extends object ? `${K}.${LeafPaths<T[K]>}` : K;\n}[keyof T & string];') },
    { why: 'does not take interfaces', reply: ts('type LeafPaths<T extends Record<string, unknown>> = {\n  [K in keyof T & string]: T[K] extends readonly unknown[] ? K\n    : T[K] extends Record<string, unknown> ? `${K}.${LeafPaths<T[K]>}`\n    : K;\n}[keyof T & string];') },
    { why: 'only two levels', reply: ts('type LeafPaths<T> = {\n  [K in keyof T & string]: T[K] extends readonly unknown[] ? K\n    : T[K] extends object ? `${K}.${keyof T[K] & string}`\n    : K;\n}[keyof T & string];') },
  ],
}, {
  name: 'types_route_params', kind: 'types', level: 'hard',
  ask: `Our router describes paths with strings like "/users/{id:int}/files/{name}". Write a TypeScript type RouteParams<S> that turns such a string literal type into the object type of its parameters. For this path it is { id: number; name: string }.

- A parameter stands in braces: a name, maybe a colon and a kind, and maybe a question mark right before the closing brace. Examples: {name}, {id:int}, {page:int?}, {q?}.
- The kind int means number and bool means boolean. Without a kind, the parameter is a string. There are no other kinds.
- With the question mark, the property is optional. The question mark is not part of the name.
- A path can have any number of parameters up to ten, also several between two slashes, as in "/map/{x:int},{y:int}". No name appears twice.
- Outside of the braces, the path can have any characters but braces, also colons and question marks.
- For a path without parameters, the result is an object type without any keys, to which {} can be assigned.

${end}`,
  check: typesCheck('type R_<S extends string> = Flat_<RouteParams<S>>;', [
    equal('t1_', 'R_<"/users/{id:int}/files/{name}">', '{ id: number; name: string }'),
    equal('t2_', 'R_<"/list/{page:int?}">', '{ page?: number }'),
    equal('t3_', 'R_<"/map/{x:int},{y:int}/{dark:bool?}/{q?}">', '{ x: number; y: number; dark?: boolean; q?: string }'),
    equal('t4_', 'keyof RouteParams<"/about">', 'never'), equal('t5_', 'keyof RouteParams<"">', 'never'),
    equal('t6_', 'R_<"{a}/{b}/{c}/{d:bool}/{e}/{f}/{g}/{h}/{i}/{j:int}">', '{ a: string; b: string; c: string; d: boolean; e: string; f: string; g: string; h: string; i: string; j: number }'),
    equal('t7_', 'R_<"/at:12/is?/{who}?x:int">', '{ who: string }'),
    yes('const v1_: RouteParams<"/about"> = {};'), yes('const v2_: RouteParams<"/f/{on:bool}/{n:int?}"> = { on: true };'),
    no('const v3_: RouteParams<"/f/{on:bool}/{n:int?}"> = { n: 1 };'), no('const v4_: RouteParams<"/f/{id:int}"> = { id: "1" };'), no('const v5_: RouteParams<"/f/{id}"> = { id: 1 };'),
  ]),
  good: ts('type ValueOf<P> = P extends `${string}:int` ? number : P extends `${string}:bool` ? boolean : string;\ntype NameOf<P extends string> = P extends `${infer N}:${string}` ? N : P;\ntype Param<P extends string> = P extends `${infer Q}?`\n  ? { [K in NameOf<Q>]?: ValueOf<Q> }\n  : { [K in NameOf<P>]: ValueOf<P> };\ntype RouteParams<S extends string> =\n  S extends `${string}{${infer P}}${infer Rest}` ? Param<P> & RouteParams<Rest> : {};'),
  bad: [
    { why: 'only the first parameter', reply: ts('type ValueOf<P> = P extends `${string}:int` ? number : P extends `${string}:bool` ? boolean : string;\ntype NameOf<P extends string> = P extends `${infer N}:${string}` ? N : P;\ntype Param<P extends string> = P extends `${infer Q}?` ? { [K in NameOf<Q>]?: ValueOf<Q> } : { [K in NameOf<P>]: ValueOf<P> };\ntype RouteParams<S extends string> = S extends `${string}{${infer P}}${string}` ? Param<P> : {};') },
    { why: 'the kind with a question mark is not recognised, and the property is required', reply: ts('type Kinds = { int: number; bool: boolean };\ntype Param<P extends string> = P extends `${infer N}:${infer K}`\n  ? { [X in N]: K extends keyof Kinds ? Kinds[K] : string }\n  : { [X in P]: string };\ntype RouteParams<S extends string> =\n  S extends `${string}{${infer P}}${infer Rest}` ? Param<P> & RouteParams<Rest> : {};') },
    { why: 'splits at slashes, so it misses two parameters between two slashes', reply: ts('type Kind<K> = K extends "int" ? number : K extends "bool" ? boolean : string;\ntype Param<P extends string> =\n  P extends `{${infer N}:${infer K}?}` ? { [X in N]?: Kind<K> }\n  : P extends `{${infer N}?}` ? { [X in N]?: string }\n  : P extends `{${infer N}:${infer K}}` ? { [X in N]: Kind<K> }\n  : P extends `{${infer N}}` ? { [X in N]: string }\n  : {};\ntype RouteParams<S extends string> =\n  S extends `${infer Head}/${infer Rest}` ? Param<Head> & RouteParams<Rest> : Param<S>;') },
    { why: 'a path without parameters gives an object with any key', reply: ts('type ValueOf<P> = P extends `${string}:int` ? number : P extends `${string}:bool` ? boolean : string;\ntype NameOf<P extends string> = P extends `${infer N}:${string}` ? N : P;\ntype Param<P extends string> = P extends `${infer Q}?` ? { [K in NameOf<Q>]?: ValueOf<Q> } : { [K in NameOf<P>]: ValueOf<P> };\ntype RouteParams<S extends string> =\n  S extends `${string}{${infer P}}${infer Rest}` ? Param<P> & RouteParams<Rest> : Record<string, never>;') },
  ],
}, {
  name: 'types_with_required', kind: 'types', level: 'easy',
  ask: `In our code many properties of a user are optional, but some functions need a few of them. For

interface User { id: number; mail?: string; phone?: string | null; city?: string }

I want to write WithRequired<User, "mail" | "phone">. Write the generic TypeScript type WithRequired<T, K>.

- It has all properties of T. Those named in K must be there, and undefined is not allowed for them. If null was allowed, it stays allowed, as for phone.
- The other properties stay as they are, so city is still optional.
- K is one name of a property of T or a union of several. Any other name is a compile error.
- A property that is already required in T can be named too and stays required.

${end}`,
  check: typesCheck('interface U_ { id: number; mail?: string; phone?: string | null; city?: string } declare const u_: WithRequired<U_, "mail" | "phone">;', [
    yes('const a1_: WithRequired<U_, "mail" | "phone"> = { id: 1, mail: "m", phone: null };'), yes('const a2_: WithRequired<U_, "mail"> = { id: 1, mail: "m", city: "c", phone: undefined };'), yes('const a3_: WithRequired<U_, "id"> = { id: 1 };'),
    yes('const s1_: string = u_.mail;'), yes('const s2_: string | null = u_.phone;'), yes('const s3_: U_ = u_;'), yes('const s4_: number = u_.id;'), equal('s5_', '(typeof u_)["city"]', 'string | undefined'),
    no('const b1_: WithRequired<U_, "mail" | "phone"> = { id: 1, mail: "m" };'), no('const b2_: WithRequired<U_, "mail"> = { id: 1 };'), no('const b3_: WithRequired<U_, "mail"> = { mail: "m" };'), no('const b4_: WithRequired<U_, "mail"> = { id: 1, mail: undefined };'),
    no('const b5_: WithRequired<U_, "mail"> = { id: 1, mail: "m", city: 5 };'), no('type b6_ = WithRequired<U_, "fax">;'), no('const b7_: WithRequired<U_, "id"> = {};'),
  ]),
  good: ts('type WithRequired<T, K extends keyof T> = T & { [P in K]-?: T[P] };'),
  bad: [
    { why: 'without -? the properties stay optional', reply: ts('type WithRequired<T, K extends keyof T> = T & { [P in K]: T[P] };') },
    { why: 'makes all properties required', reply: ts('type WithRequired<T, K extends keyof T> = Required<T> & Pick<T, K>;') },
    { why: 'also forbids null', reply: ts('type WithRequired<T, K extends keyof T> = T & { [P in K]-?: NonNullable<T[P]> };') },
    { why: 'takes any name for K', reply: ts('type WithRequired<T, K extends PropertyKey> = Omit<T, K> & Required<Pick<T, Extract<keyof T, K>>>;') },
    { why: 'loses the other properties', reply: ts('type WithRequired<T, K extends keyof T> = Required<Pick<T, K>>;') },
  ],
}, {
  name: 'types_exactly_one', kind: 'types', level: 'medium',
  ask: `A search in our API takes one criterion, never two. All criteria stand in one interface:

interface Criteria { mail: string; phone: number; name: string }

Write a generic TypeScript type ExactlyOne<T>, so that ExactlyOne<Criteria> accepts { mail: "a@b.c" }, { phone: 5 } or { name: "Ida" } and nothing else.

- An object with none of the properties is a compile error, and so is one with two or more, also if it was stored in a variable first.
- The property that is there must have its type from T.
- A property that T doesn't have is a compile error in an object literal.
- T is any object type whose properties are all required, with two or more of them. Whether another property may be there with the value undefined doesn't matter to me.

${end}`,
  check: typesCheck('interface C_ { mail: string; phone: number; name: string } const both_ = { mail: "a", phone: 5 }; const all_ = { mail: "a", phone: 5, name: "n" }; declare const none_: {}; const one_ = { phone: 7 };', [
    yes('const a1_: ExactlyOne<C_> = { mail: "a@b.c" };'), yes('const a2_: ExactlyOne<C_> = { phone: 5 };'), yes('const a3_: ExactlyOne<C_> = { name: "Ida" };'), yes('const a4_: ExactlyOne<C_> = one_;'), yes('const a5_: ExactlyOne<{ x: boolean; y: string[] }>[] = [{ x: false }, { y: [] }];'),
    no('const b1_: ExactlyOne<C_> = {};'), no('const b2_: ExactlyOne<C_> = { mail: "a", phone: 5 };'), no('const b3_: ExactlyOne<C_> = both_;'), no('const b4_: ExactlyOne<C_> = all_;'), no('const b5_: ExactlyOne<C_> = { mail: 5 };'), no('const b6_: ExactlyOne<C_> = { fax: "1" };'), no('const b7_: ExactlyOne<C_> = none_;'), no('const b8_: ExactlyOne<{ x: boolean; y: string[] }> = { x: true, y: [] };'), no('const b9_: ExactlyOne<C_> = { mail: "a", fax: 1 };'),
  ]),
  good: ts('type ExactlyOne<T> = {\n  [K in keyof T]: { [P in K]: T[P] } & { [P in Exclude<keyof T, K>]?: never };\n}[keyof T];'),
  bad: [
    { why: 'a plain union also accepts two properties', reply: ts('type ExactlyOne<T> = { [K in keyof T]: Pick<T, K> }[keyof T];') },
    { why: 'at least one, not exactly one', reply: ts('type ExactlyOne<T> = { [K in keyof T]: Pick<T, K> & Partial<Omit<T, K>> }[keyof T];') },
    { why: 'also accepts an empty object', reply: ts('type ExactlyOne<T> = {\n  [K in keyof T]: { [P in K]?: T[P] } & { [P in Exclude<keyof T, K>]?: never };\n}[keyof T];') },
    { why: 'the value can have the type of any property', reply: ts('type ExactlyOne<T> = {\n  [K in keyof T]: { [P in K]: T[keyof T] } & { [P in Exclude<keyof T, K>]?: never };\n}[keyof T];') },
  ],
}, {
  name: 'types_promisified', kind: 'types', level: 'medium',
  ask: `An old library has functions that take a callback as their last parameter:

type ReadPart = (path: string, size: number, done: (error: Error | null, result: string) => void) => void;
type Remove = (path: string, done: (error: Error | null) => void) => void;

Write a TypeScript type Promisified<F> that gives the type of the same function with a promise instead of the callback:

- Promisified<ReadPart> is (path: string, size: number) => Promise<string>
- Promisified<Remove> is (path: string) => Promise<void>

The rules:

- F is always a function type whose last parameter is a required callback. There can be any number of other parameters before it, also none, and all are required.
- The callback has one of the two forms above: an error and a result of any type, or only an error. Without a result, the promise is Promise<void>.
- What F itself returns doesn't matter. It isn't always void.
- The other parameters keep their types and their order.

${end}`,
  check: typesCheck('type E_ = Error | null; declare const f1_: Promisified<(path: string, size: number, done: (error: E_, result: string) => void) => void>; declare const f2_: Promisified<(path: string, done: (error: E_) => void) => void>; declare const f3_: Promisified<(done: (error: E_, result: number[] | null) => void) => number>; declare const f4_: Promisified<(a: number, b: string, c: boolean, d: { x: 1 }, done: (error: E_, result: { ok: boolean }) => void) => Promise<string>>; type Got_<F extends (...a: any[]) => any> = ReturnType<F> extends Promise<infer R> ? R : "no promise";', [
    equal('t1_', 'Got_<typeof f1_>', 'string'), equal('t2_', 'Got_<typeof f2_>', 'void'), equal('t3_', 'Got_<typeof f3_>', 'number[] | null'), equal('t4_', 'Flat_<Got_<typeof f4_>>', '{ ok: boolean }'),
    equal('t5_', 'Parameters<typeof f1_>["length"]', '2'), equal('t6_', 'Parameters<typeof f1_>[0]', 'string'), equal('t7_', 'Parameters<typeof f1_>[1]', 'number'), equal('t8_', 'Parameters<typeof f3_>["length"]', '0'), equal('t9_', 'Parameters<typeof f4_>["length"]', '4'),
    yes('const r1_: Promise<string> = f1_("a", 1);'), yes('const r2_: Promise<void> = f2_("a");'), yes('const r3_: Promise<number[] | null> = f3_();'), yes('f4_(1, "b", true, { x: 1 });'),
    no('f1_("a");'), no('f1_("a", "b");'), no('f1_("a", 1, () => {});'), no('f2_();'), no('f3_(1);'), no('f4_("b", 1, true, { x: 1 });'), no('const r4_: Promise<number> = f1_("a", 1);'),
  ]),
  good: ts('type ResultOf<C> = C extends (...args: infer P) => any ? (P extends [any, infer R] ? R : void) : never;\ntype Promisified<F extends (...args: any[]) => any> =\n  Parameters<F> extends [...infer A, infer C] ? (...args: A) => Promise<ResultOf<C>> : never;'),
  bad: [
    { why: 'a callback without a result gives Promise<unknown>', reply: ts('type Promisified<F extends (...args: any[]) => any> =\n  Parameters<F> extends [...infer A, (error: any, result: infer R) => any] ? (...args: A) => Promise<R> : never;') },
    { why: 'keeps the callback as a parameter', reply: ts('type LastOf<P extends any[]> = P extends [...any[], infer C] ? C : never;\ntype Promisified<F extends (...args: any[]) => any> =\n  (...args: Parameters<F>) => Promise<LastOf<Parameters<F>> extends (...a: infer P) => any ? (P extends [any, infer R] ? R : void) : never>;') },
    { why: 'only for two parameters before the callback', reply: ts('type Promisified<F> = F extends (a: infer A, b: infer B, done: (error: any, result: infer R) => void) => any\n  ? (a: A, b: B) => Promise<R>\n  : F extends (a: infer A, done: (error: any) => void) => any ? (a: A) => Promise<void> : never;') },
    { why: 'only for functions that return void', reply: ts('type ResultOf<C> = C extends (...args: infer P) => any ? (P extends [any, infer R] ? R : void) : never;\ntype Promisified<F> = F extends (...args: [...infer A, infer C]) => void\n  ? ReturnType<F extends (...a: any[]) => any ? F : never> extends void ? (...args: A) => Promise<ResultOf<C>> : never\n  : never;') },
  ],
}, {
  name: 'types_camel_keys', kind: 'types', level: 'hard',
  ask: `Our server sends JSON with names like user_id, and a function in the client changes all names to camel case. Write the TypeScript type CamelKeys<T> for its result. For

interface Reply { user_id: number; last_login_at?: Date; home_address: { zip_code: string } | null; open_orders: { order_id: number }[] }

CamelKeys<Reply> must be

{ userId: number; lastLoginAt?: Date; homeAddress: { zipCode: string } | null; openOrders: { orderId: number }[] }

- In every name, each underscore goes away and the letter after it becomes a capital. Names consist of lower case letters and underscores, with a letter at the start and the end and never two underscores in a row.
- This holds at every depth: in nested objects, in the objects of arrays (also arrays of arrays), and where the type is a union with null.
- Optional properties stay optional, and readonly properties stay readonly.
- Strings, numbers, booleans, null, Date and unions of these stay as they are. String literal types such as "in_stock" don't change either.
- There are no functions, tuples or readonly arrays in T.

${end}`,
  check: typesCheck('interface A_ { user_id: number; last_login_at?: Date; home_address: { zip_code: string } | null; open_orders: { order_id: number }[] } type C_<T> = Flat_<CamelKeys<T>>;', [
    equal('t1_', 'C_<A_>', 'Flat_<{ userId: number; lastLoginAt?: Date; homeAddress: { zipCode: string } | null; openOrders: { orderId: number }[] }>'),
    equal('t2_', 'C_<{ a_b_c_d: string; plain: boolean }>', '{ aBCD: string; plain: boolean }'),
    equal('t3_', 'C_<{ readonly item_id: number; readonly stock_state?: "in_stock" | "sold_out" }>', '{ readonly itemId: number; readonly stockState?: "in_stock" | "sold_out" }'),
    equal('t4_', 'C_<{ seat_rows: { seat_no: number }[][]; tag_names: string[]; x_y: { deep_er: { deep_est: { is_it: null }[] } } }>', '{ seatRows: { seatNo: number }[][]; tagNames: string[]; xY: { deepEr: { deepEst: { isIt: null }[] } } }'),
    equal('t5_', 'CamelKeys<{ at_day: Date | null }>["atDay"]', 'Date | null'),
    yes('const v1_: CamelKeys<A_> = { userId: 1, homeAddress: null, openOrders: [{ orderId: 2 }] };'), yes('const v2_: CamelKeys<A_> = { userId: 1, lastLoginAt: new Date(0), homeAddress: { zipCode: "z" }, openOrders: [] };'),
    no('const v3_: CamelKeys<A_> = { userId: 1, homeAddress: { zip_code: "z" }, openOrders: [] };'), no('const v4_: CamelKeys<A_> = { userId: 1, homeAddress: null, openOrders: [{ order_id: 2 }] };'), no('const v5_: CamelKeys<A_> = { userId: 1, homeAddress: null };'),
  ]),
  good: ts('type Camel<S extends string> = S extends `${infer A}_${infer B}` ? `${A}${Capitalize<Camel<B>>}` : S;\ntype CamelKeys<T> =\n  T extends Date ? T\n  : T extends (infer I)[] ? CamelKeys<I>[]\n  : T extends object ? { [K in keyof T as K extends string ? Camel<K> : K]: CamelKeys<T[K]> }\n  : T;'),
  bad: [
    { why: 'only the first underscore of a name', reply: ts('type Camel<S extends string> = S extends `${infer A}_${infer B}` ? `${A}${Capitalize<B>}` : S;\ntype CamelKeys<T> =\n  T extends Date ? T\n  : T extends (infer I)[] ? CamelKeys<I>[]\n  : T extends object ? { [K in keyof T as K extends string ? Camel<K> : K]: CamelKeys<T[K]> }\n  : T;') },
    { why: 'arrays keep their old names', reply: ts('type Camel<S extends string> = S extends `${infer A}_${infer B}` ? `${A}${Capitalize<Camel<B>>}` : S;\ntype CamelKeys<T> =\n  T extends Date | unknown[] ? T\n  : T extends object ? { [K in keyof T as K extends string ? Camel<K> : K]: CamelKeys<T[K]> }\n  : T;') },
    { why: 'optional properties become required', reply: ts('type Camel<S extends string> = S extends `${infer A}_${infer B}` ? `${A}${Capitalize<Camel<B>>}` : S;\ntype CamelKeys<T> =\n  T extends Date ? T\n  : T extends (infer I)[] ? CamelKeys<I>[]\n  : T extends object ? { [K in keyof T as K extends string ? Camel<K> : K]-?: CamelKeys<T[K]> }\n  : T;') },
    { why: 'takes a Date apart like an object', reply: ts('type Camel<S extends string> = S extends `${infer A}_${infer B}` ? `${A}${Capitalize<Camel<B>>}` : S;\ntype CamelKeys<T> =\n  T extends (infer I)[] ? CamelKeys<I>[]\n  : T extends object ? { [K in keyof T as K extends string ? Camel<K> : K]: CamelKeys<T[K]> }\n  : T;') },
    { why: 'does not go into an object that can also be null', reply: ts('type Camel<S extends string> = S extends `${infer A}_${infer B}` ? `${A}${Capitalize<Camel<B>>}` : S;\ntype CamelKeys<T> =\n  [T] extends [Date] ? T\n  : [T] extends [(infer I)[]] ? CamelKeys<I>[]\n  : [T] extends [object] ? { [K in keyof T as K extends string ? Camel<K> : K]: CamelKeys<T[K]> }\n  : T;') },
  ],
}, {
  name: 'types_nullable_keys', kind: 'types', level: 'easy',
  ask: `For a form I need to know which properties of a type can be null. Write a TypeScript type NullableKeys<T> that is the union of their names. For

interface User { id: number; nick: string | null; phone?: string | null; mail?: string }

NullableKeys<User> must be "nick" | "phone".

- A property counts if null is one of its possible values, also if null is the only one.
- An optional property without null, such as mail, doesn't count, and neither does one whose type only includes undefined.
- undefined must not be part of the result.
- If no property can be null, the result is never.
- No property has the type any or unknown.

${end}`,
  check: typesCheck('interface U_ { id: number; nick: string | null; phone?: string | null; mail?: string }', [
    equal('t1_', 'NullableKeys<U_>', '"nick" | "phone"'), equal('t2_', 'NullableKeys<{ a: number; b?: string; c: string | undefined }>', 'never'), equal('t3_', 'NullableKeys<{ gone: null; x: undefined | null; y: { z: null }; w: null[] }>', '"gone" | "x"'), equal('t4_', 'NullableKeys<{ readonly r?: 0 | null; f: () => null; b: boolean | null }>', '"r" | "b"'), equal('t5_', 'NullableKeys<{}>', 'never'),
    yes('const k1_: NullableKeys<U_>[] = ["nick", "phone"];'), no('const k2_: NullableKeys<U_> = "mail";'), no('const k3_: NullableKeys<U_> = undefined;'),
  ]),
  good: ts('type NullableKeys<T> = { [K in keyof T]-?: null extends T[K] ? K : never }[keyof T];'),
  bad: [
    { why: 'undefined gets into the result through optional properties', reply: ts('type NullableKeys<T> = { [K in keyof T]: null extends T[K] ? K : never }[keyof T];') },
    { why: 'only properties that are nothing but null', reply: ts('type NullableKeys<T> = { [K in keyof T]-?: T[K] extends null ? K : never }[keyof T];') },
    { why: 'optional properties count too', reply: ts('type NullableKeys<T> = { [K in keyof T]-?: T[K] extends NonNullable<T[K]> ? never : K }[keyof T];') },
  ],
}, {
  name: 'types_match_cases', kind: 'types', level: 'medium',
  ask: `We often have unions whose members differ in one property:

type Shape = { kind: "circle"; r: number } | { kind: "square"; side: number };

Write a generic TypeScript type Cases<U, K, R>. U is the union, K the name of the property that tells its members apart, and R a result type. Cases<Shape, "kind", number> is the type of an object such as

{ circle: s => 3 * s.r * s.r, square: s => s.side * s.side }

- The object has one function for each value of the property K, under that value as its name. All of them are required, and in an object literal no other names are allowed.
- Each function takes one parameter, the members of U with that value and no others, and returns R.
- The property K is a single string literal in every member. If several members have the same value, the function gets the union of them.
- A K that isn't a property of all members is a compile error.

${end}`,
  check: typesCheck('type S_ = { kind: "circle"; r: number } | { kind: "square"; side: number }; type M_ = { type: "add"; text: string } | { type: "drop"; id: number } | { type: "drop"; all: true } | { type: "stop" }; type P_<F> = F extends (a: infer A) => any ? A : "no function";', [
    yes('const a1_: Cases<S_, "kind", number> = { circle: s => 3 * s.r * s.r, square: s => s.side * s.side };'), yes('const a2_: Cases<M_, "type", string> = { add: m => m.text, drop: m => "id" in m ? String(m.id) : "all", stop: () => "" };'),
    equal('t1_', 'P_<Cases<S_, "kind", number>["circle"]>', '{ kind: "circle"; r: number }'), equal('t2_', 'P_<Cases<M_, "type", void>["drop"]>', '{ type: "drop"; id: number } | { type: "drop"; all: true }'), equal('t3_', 'keyof Cases<M_, "type", void>', '"add" | "drop" | "stop"'), equal('t4_', 'ReturnType<Cases<S_, "kind", boolean | null>["square"]>', 'boolean | null'), equal('t5_', 'P_<Cases<{ op: "one"; n: 1 }, "op", 1>["one"]>', '{ op: "one"; n: 1 }'),
    no('const b1_: Cases<S_, "kind", number> = { circle: s => s.r };'), no('const b2_: Cases<S_, "kind", number> = { circle: s => s.r, square: s => s.side, line: () => 1 };'), no('const b3_: Cases<S_, "kind", number> = { circle: s => s.side, square: s => s.side };'), no('const b4_: Cases<S_, "kind", number> = { circle: s => "r", square: s => s.side };'), no('type b5_ = Cases<S_, "size", number>;'), no('type b6_ = Cases<S_, "r", number>;'),
  ]),
  good: ts('type Cases<U extends Record<K, string>, K extends string, R> = {\n  [V in U[K]]: (member: Extract<U, Record<K, V>>) => R;\n};'),
  bad: [
    { why: 'every function gets the whole union', reply: ts('type Cases<U, K extends keyof U, R> = {\n  [V in U[K] & string]: (member: U) => R;\n};') },
    { why: 'cases can be missing', reply: ts('type Cases<U, K extends keyof U, R> = {\n  [V in U[K] & string]?: (member: Extract<U, { [P in K]: V }>) => R;\n};') },
    { why: 'accepts every name', reply: ts('type Cases<U, K extends keyof U, R> = Record<string, (member: Extract<U, { [P in K]: U[K] }>) => R>;') },
    { why: 'takes a K that the members do not have', reply: ts('type Cases<U, K extends string, R> = {\n  [M in U as M extends Record<K, infer V extends string> ? V : never]: (member: M) => R;\n};') },
  ],
}];
