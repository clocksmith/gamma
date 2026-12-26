import { fence, rustCheck } from './tools-lib.mjs';

const r = String.raw, rs = text => fence(text, 'rust');
const end = 'Use only the standard library, edition 2021. Reply with the Rust code only, without a main function, in one code block.';
const settings = ({ split = "line.split_once('=')", count = 'for (i, line) in text.lines().enumerate() {\n        let number = i + 1;\n        let line = line.trim();\n        if line.is_empty() || line.starts_with(\'#\') { continue; }', twice = 'if out.iter().any(|(n, _)| n == name) {\n            return Err(SettingError::Duplicate { line: number, name: name.to_string() });\n        }' } = {}) => rs(`#[derive(Debug, PartialEq)]
pub enum SettingError {
    NoEquals { line: usize },
    BadNumber { line: usize, text: String },
    Duplicate { line: usize, name: String },
}

pub fn parse_settings(text: &str) -> Result<Vec<(String, i64)>, SettingError> {
    let mut out: Vec<(String, i64)> = Vec::new();
    ${count}
        let (name, value) = ${split}.ok_or(SettingError::NoEquals { line: number })?;
        let (name, value) = (name.trim(), value.trim());
        let value: i64 = value.parse().map_err(|_| SettingError::BadNumber { line: number, text: value.to_string() })?;
        ${twice}
        out.push((name.to_string(), value));
    }
    Ok(out)
}`);
const merged = ({ bound = 'T: Ord', better = 'item < smallest', stop = 'continue' } = {}) => rs(`pub fn merge_sorted<${bound}, I: Iterator<Item = T>>(sources: Vec<I>) -> impl Iterator<Item = T> {
    let mut sources: Vec<_> = sources.into_iter().map(|s| s.peekable()).collect();
    std::iter::from_fn(move || {
        let mut best: Option<(usize, &T)> = None;
        for (i, source) in sources.iter_mut().enumerate() {
            let Some(item) = source.peek() else { ${stop} };
            let better = match best { None => true, Some((_, smallest)) => ${better} };
            if better { best = Some((i, item)); }
        }
        let i = best?.0;
        sources[i].next()
    })
}`);
const history = ({ bound = '', push = 'self.past.push_back(old);\n        if self.past.len() > self.limit { self.past.pop_front(); }', set = 'self.future.clear();\n        ' } = {}) => rs(`use std::collections::VecDeque;

pub struct History<T> { past: VecDeque<T>, now: T, future: Vec<T>, limit: usize }

impl<T${bound}> History<T> {
    pub fn new(start: T, limit: usize) -> Self {
        History { past: VecDeque::new(), now: start, future: Vec::new(), limit }
    }
    pub fn current(&self) -> &T { &self.now }
    pub fn set(&mut self, value: T) {
        let old = std::mem::replace(&mut self.now, value);
        ${set}${push}
    }
    pub fn undo(&mut self) -> bool {
        let Some(old) = self.past.pop_back() else { return false };
        self.future.push(std::mem::replace(&mut self.now, old));
        true
    }
    pub fn redo(&mut self) -> bool {
        let Some(next) = self.future.pop() else { return false };
        self.past.push_back(std::mem::replace(&mut self.now, next));
        true
    }
    pub fn into_current(self) -> T { self.now }
}`);
const calc = ({ ops = ['checked_add', 'checked_sub', 'checked_mul', 'checked_neg'], early = false, tail = 'let mut left = self.term()?;\n        while let Some(op @ (b\'+\' | b\'-\')) = self.peek() {\n            self.at += 1;\n            let right = self.term()?;', factor = 'self.factor()' } = {}) => {
  const step = (method, a, b) => method.startsWith('checked') ? `a.${method}(${b}).ok_or(EvalError::Overflow)` : `Ok(a.${method}(${b}))`;
  return rs(`#[derive(Debug, PartialEq)]
pub enum EvalError { Syntax(usize), DivisionByZero, Overflow }

type Value = Result<i64, EvalError>;

struct Parser<'a> { text: &'a [u8], at: usize }

impl<'a> Parser<'a> {
    fn peek(&mut self) -> Option<u8> {
        while self.text.get(self.at) == Some(&b' ') { self.at += 1; }
        self.text.get(self.at).copied()
    }
    // The outer error is the place of a syntax error, the inner one comes from the calculation.
    fn sum(&mut self) -> Result<Value, usize> {
        ${tail}
            left = both(left, right, |a, b| if op == b'+' { ${step(ops[0], 'a', 'b')} } else { ${step(ops[1], 'a', 'b')} });
        }
        Ok(left)
    }
    fn term(&mut self) -> Result<Value, usize> {
        let mut left = self.factor()?;
        while let Some(op @ (b'*' | b'/')) = self.peek() {
            self.at += 1;
            let right = ${factor}?;
            left = both(left, right, |a, b| {
                if op == b'*' { ${step(ops[2], 'a', 'b')} }
                else if b == 0 { Err(EvalError::DivisionByZero) }
                else { a.checked_div(b).ok_or(EvalError::Overflow) }
            });
        }
        Ok(left)
    }
    fn factor(&mut self) -> Result<Value, usize> {
        match self.peek() {
            Some(b'-') => {
                self.at += 1;
                Ok(self.factor()?.and_then(|a| ${step(ops[3], 'a', '')}))
            }
            _ => self.atom(),
        }
    }
    fn atom(&mut self) -> Result<Value, usize> {
        match self.peek() {
            Some(b'(') => {
                self.at += 1;
                let inside = self.sum()?;
                if self.peek() != Some(b')') { return Err(self.at); }
                self.at += 1;
                Ok(inside)
            }
            Some(b'0'..=b'9') => {
                let from = self.at;
                while matches!(self.text.get(self.at), Some(b'0'..=b'9')) { self.at += 1; }
                let digits = std::str::from_utf8(&self.text[from..self.at]).unwrap();
                Ok(digits.parse().map_err(|_| EvalError::Overflow))
            }
            _ => Err(self.at),
        }
    }
}

fn both(a: Value, b: Value, f: impl Fn(i64, i64) -> Value) -> Value { f(a?, b?) }

pub fn eval(text: &str) -> Result<i64, EvalError> {
    let mut p = Parser { text: text.as_bytes(), at: 0 };
    let value = p.sum().map_err(EvalError::Syntax)?;
    ${early ? 'let value = Ok(value?);\n    ' : ''}if p.peek().is_some() { return Err(EvalError::Syntax(p.at)); }
    value
}`);
};
const command = body => rs(`pub fn split_command(line: &str) -> Result<Vec<&str>, usize> {\n${body}\n}`);
const money = body => rs(`use std::fmt;

pub struct Money { pub cents: i64 }

impl fmt::Display for Money {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        ${body}
    }
}`);

export const tasks = [{
  name: 'rust_parse_settings', kind: 'rust', level: 'medium',
  ask: r`Write a parser in Rust for small settings files such as

# sizes
width = 80

depth=-3

This is the interface. Your reply must contain the enum exactly like this and the function:

#[derive(Debug, PartialEq)]
pub enum SettingError {
    NoEquals { line: usize },
    BadNumber { line: usize, text: String },
    Duplicate { line: usize, name: String },
}

pub fn parse_settings(text: &str) -> Result<Vec<(String, i64)>, SettingError>

- The result has the names and values in the order of the text.
- A line holds a name, the first = and a value. Spaces and tabs around the line, the name and the value don't count. Names are never empty.
- Skip empty lines and lines that begin with #, also after spaces. They still count for the line numbers, which start at 1.
- A line without = gives NoEquals.
- If the value isn't a number that parse::<i64>() accepts, the error is BadNumber, with everything after the first = as its text, without the spaces around it.
- A name that already stood on an earlier line gives Duplicate. If its value is bad too, BadNumber goes first.
- Report the first line that has an error.

${end}`,
  check: rustCheck('', r`
    let s = |list: &[(&str, i64)]| -> Result<Vec<(String, i64)>, SettingError> { Ok(list.iter().map(|(n, v)| (n.to_string(), *v)).collect()) };
    t!("the text of the request", parse_settings("# sizes\nwidth = 80\n\ndepth=-3\n"), s(&[("width", 80), ("depth", -3)]));
    t!("an empty text", parse_settings(""), s(&[]));
    t!("only comments", parse_settings("\n  # a = b\n\t\n#"), s(&[]));
    t!("two words in a name", parse_settings("\t line width\t=\t 7  "), s(&[("line width", 7)]));
    t!("a line without =, after a comment and an empty line", parse_settings("# x\n\na = 1\nb\nc = x"), Err(SettingError::NoEquals { line: 4 }));
    t!("a = 1 = 2", parse_settings("a = 1 = 2"), Err(SettingError::BadNumber { line: 1, text: "1 = 2".to_string() }));
    t!("no value", parse_settings("a = 1\nb = "), Err(SettingError::BadNumber { line: 2, text: String::new() }));
    t!("a number too large for i64", parse_settings("a = 9223372036854775808"), Err(SettingError::BadNumber { line: 1, text: "9223372036854775808".to_string() }));
    t!("a name on lines 1 and 3", parse_settings("a = 1\nb = 2\na = 1\nzzz"), Err(SettingError::Duplicate { line: 3, name: "a".to_string() }));
    t!("a second a with a bad value", parse_settings("a = 1\na = x"), Err(SettingError::BadNumber { line: 2, text: "x".to_string() }));`),
  good: settings(),
  bad: [
    { why: 'line numbers leave out skipped lines', reply: settings({ count: 'let kept = text.lines().map(|l| l.trim()).filter(|l| !l.is_empty() && !l.starts_with(\'#\'));\n    for (i, line) in kept.enumerate() {\n        let number = i + 1;' }) },
    { why: 'splits at the last =', reply: settings({ split: "line.rsplit_once('=')" }) },
    { why: 'a later line replaces the value instead of an error', reply: settings({ twice: 'if let Some(old) = out.iter_mut().find(|(n, _)| n == name) { old.1 = value; continue; }' }) },
    { why: 'reports a duplicate before a bad number', reply: rs(r`#[derive(Debug, PartialEq)]
pub enum SettingError {
    NoEquals { line: usize },
    BadNumber { line: usize, text: String },
    Duplicate { line: usize, name: String },
}

pub fn parse_settings(text: &str) -> Result<Vec<(String, i64)>, SettingError> {
    let mut out: Vec<(String, i64)> = Vec::new();
    for (line, content) in (1..).zip(text.lines().map(str::trim)) {
        if content.is_empty() || content.starts_with('#') { continue; }
        let Some((name, value)) = content.split_once('=') else { return Err(SettingError::NoEquals { line }) };
        let (name, value) = (name.trim(), value.trim());
        if out.iter().any(|(n, _)| n == name) { return Err(SettingError::Duplicate { line, name: name.to_string() }); }
        match value.parse() {
            Ok(v) => out.push((name.to_string(), v)),
            Err(_) => return Err(SettingError::BadNumber { line, text: value.to_string() }),
        }
    }
    Ok(out)
}`) },
  ],
}, {
  name: 'rust_merge_sorted', kind: 'rust', level: 'hard',
  ask: `Several log files are each sorted already, and I want to read them as one sorted stream. Write this Rust function with exactly this signature:

pub fn merge_sorted<T: Ord, I: Iterator<Item = T>>(sources: Vec<I>) -> impl Iterator<Item = T>

- Each source gives its items in ascending order. The result gives all items of all sources in ascending order.
- If items are equal, the one from the source that stands earlier in the vector comes first. Equal items of the same source keep their order.
- It must work step by step: a source can be endless, and the result must never have taken more than one item from a source beyond those it has already given out.
- T has no other traits than Ord and what Ord includes, so items can't be cloned or printed.
- Sources can be empty, and so can the vector. The result ends when all sources have ended.

${end}`,
  check: rustCheck('use std::cell::Cell; use std::cmp::Ordering; use std::rc::Rc;', r`
    struct Item(i32, &'static str);
    impl PartialEq for Item { fn eq(&self, o: &Item) -> bool { self.0 == o.0 } }
    impl Eq for Item {}
    impl PartialOrd for Item { fn partial_cmp(&self, o: &Item) -> Option<Ordering> { Some(self.cmp(o)) } }
    impl Ord for Item { fn cmp(&self, o: &Item) -> Ordering { self.0.cmp(&o.0) } }
    let tags = |v: Vec<Vec<Item>>| merge_sorted(v.into_iter().map(|x| x.into_iter()).collect()).map(|i| format!("{}{}", i.0, i.1)).collect::<Vec<_>>().join(" ");
    let numbers = |v: Vec<Vec<i32>>| merge_sorted(v.into_iter().map(|x| x.into_iter()).collect()).collect::<Vec<i32>>();
    t!("[1, 4, 9], [], [2, 3, 10], [5]", numbers(vec![vec![1, 4, 9], vec![], vec![2, 3, 10], vec![5]]), vec![1, 2, 3, 4, 5, 9, 10]);
    t!("no sources", numbers(vec![]), Vec::<i32>::new());
    t!("two empty sources", numbers(vec![vec![], vec![]]), Vec::<i32>::new());
    t!("one source", numbers(vec![vec![-3, -3, 0]]), vec![-3, -3, 0]);
    t!("equal items in three sources", tags(vec![vec![Item(1, "a"), Item(2, "a"), Item(2, "b")], vec![Item(1, "c"), Item(2, "c")], vec![Item(0, "d"), Item(1, "d"), Item(2, "d")]]), "0d 1a 1c 1d 2a 2b 2c 2d");
    let taken: Vec<Rc<Cell<usize>>> = (0..3).map(|_| Rc::new(Cell::new(0))).collect();
    let sources: Vec<Box<dyn Iterator<Item = usize>>> = taken.iter().enumerate().map(|(k, count)| {
      let count = count.clone();
      Box::new((0usize..).map(move |n| { count.set(count.get() + 1); if n > 5000 { panic!("it reads an endless source without stopping") } n * 3 + k })) as Box<dyn Iterator<Item = usize>>
    }).collect();
    eprintln!("@try three endless sources, the first 30 items");
    let mut all = merge_sorted(sources);
    let first: Vec<usize> = all.by_ref().take(30).collect();
    t!("three endless sources, the first 30 items", first, (0..30).collect::<Vec<usize>>());
    t!("items taken from each endless source after 10 of each were given out, at most 11", taken.iter().all(|c| c.get() <= 11), true);
    t!("the next item of the endless sources", all.next(), Some(30));`),
  good: rs(`use std::cmp::Reverse;
use std::collections::BinaryHeap;

pub fn merge_sorted<T: Ord, I: Iterator<Item = T>>(mut sources: Vec<I>) -> impl Iterator<Item = T> {
    let mut heap: BinaryHeap<Reverse<(T, usize)>> = BinaryHeap::with_capacity(sources.len());
    for (i, source) in sources.iter_mut().enumerate() {
        if let Some(item) = source.next() {
            heap.push(Reverse((item, i)));
        }
    }
    std::iter::from_fn(move || {
        let Reverse((item, i)) = heap.pop()?;
        if let Some(next) = sources[i].next() {
            heap.push(Reverse((next, i)));
        }
        Some(item)
    })
}`),
  bad: [
    { why: 'collects everything first, so an endless source never ends', reply: rs(`pub fn merge_sorted<T: Ord, I: Iterator<Item = T>>(sources: Vec<I>) -> impl Iterator<Item = T> {
    let mut all: Vec<T> = sources.into_iter().flatten().collect();
    all.sort();
    all.into_iter()
}`) },
    { why: 'equal items come from the last source first', reply: merged({ better: 'item <= smallest' }) },
    { why: 'needs items that can be cloned', reply: merged({ bound: 'T: Ord + Clone' }) },
    { why: 'ends with the first source that ends', reply: merged({ stop: 'return None' }) },
  ],
}, {
  name: 'rust_longest_line', kind: 'rust', level: 'easy',
  ask: r`Write this Rust function:

pub fn longest_line(text: &str) -> Option<&str>

It returns the longest line of the text, for example to find the width of a window.

- Lines end with \n or \r\n, as for str::lines. The line break is not part of the line.
- The length is the number of characters (char), not of bytes: "äöü" has length 3 and is shorter than "abcd".
- If several lines have the greatest length, return the first of them.
- An empty text has no lines and gives None. A text with only empty lines, such as "\n", gives Some("").
- Spaces count like all other characters.

${end}`,
  check: rustCheck('', r`
    t!("three lines", longest_line("one\nthree\nfour"), Some("three"));
    t!("an empty text", longest_line(""), None);
    t!("only a line break", longest_line("\n"), Some(""));
    t!("äöü and abcd", longest_line("äöü\nabcd\n"), Some("abcd"));
    t!("lines of equal length", longest_line("a\nbb\ncc\ndd\ne"), Some("bb"));
    t!("line breaks with \\r\\n", longest_line("ab\r\nabc\r\nxyz\n"), Some("abc"));
    t!("spaces at the end", longest_line("abc\nab  \n"), Some("ab  "));
    let owned = String::from("x\nlonger"); t!("a String", longest_line(&owned).map(str::len), Some(6));`),
  good: rs(`pub fn longest_line(text: &str) -> Option<&str> {
    let mut best: Option<(&str, usize)> = None;
    for line in text.lines() {
        let length = line.chars().count();
        if best.map_or(true, |(_, most)| length > most) {
            best = Some((line, length));
        }
    }
    best.map(|(line, _)| line)
}`),
  bad: [
    { why: 'max_by_key returns the last of equal lines', reply: rs('pub fn longest_line(text: &str) -> Option<&str> {\n    text.lines().max_by_key(|line| line.chars().count())\n}') },
    { why: 'counts bytes', reply: rs('pub fn longest_line(text: &str) -> Option<&str> {\n    text.lines().rev().max_by_key(|line| line.len())\n}') },
    { why: 'a text with only empty lines gives None', reply: rs('pub fn longest_line(text: &str) -> Option<&str> {\n    let mut best = "";\n    for line in text.lines() {\n        if line.chars().count() > best.chars().count() { best = line; }\n    }\n    if best.is_empty() { None } else { Some(best) }\n}') },
    { why: 'splits at \\n only and keeps \\r', reply: rs(r`pub fn longest_line(text: &str) -> Option<&str> {
    if text.is_empty() { return None; }
    text.split('\n').rev().max_by_key(|line| line.chars().count())
}`) },
  ],
}, {
  name: 'rust_undo_history', kind: 'rust', level: 'medium',
  ask: `Write a Rust struct History<T> for undo and redo in an editor, with exactly these methods in an impl<T> History<T>:

pub fn new(start: T, limit: usize) -> Self
pub fn current(&self) -> &T
pub fn set(&mut self, value: T)
pub fn undo(&mut self) -> bool
pub fn redo(&mut self) -> bool
pub fn into_current(self) -> T

- current gives the present state, which is start at first. set makes value the present state.
- undo goes back to the state before, and redo goes forward again to the state that the last undo left. Both can be called several times in a row. If there is nothing to go to, they change nothing and return false, otherwise they return true.
- After set, there is nothing to redo.
- Besides the present state, the history keeps at most limit older states for undo. If there are more, it forgets the oldest. With limit 0, undo never works.
- into_current gives the present state away.
- T can be any type. It may have no traits at all, not even Clone.

${end}`,
  check: rustCheck('', r`
    struct Plain(i32);
    let mut h = History::new(Plain(0), 3);
    t!("current after new", h.current().0, 0);
    t!("undo after new", h.undo(), false); t!("redo after new", h.redo(), false); t!("current after an undo that did nothing", h.current().0, 0);
    for i in 1..=5 { h.set(Plain(i)); }
    t!("current after five set with limit 3", h.current().0, 5);
    let back: Vec<(bool, i32)> = (0..4).map(|_| (h.undo(), h.current().0)).collect();
    t!("four undo after five set with limit 3", back, vec![(true, 4), (true, 3), (true, 2), (false, 2)]);
    let on: Vec<(bool, i32)> = (0..4).map(|_| (h.redo(), h.current().0)).collect();
    t!("then four redo", on, vec![(true, 3), (true, 4), (true, 5), (false, 5)]);
    t!("undo", h.undo(), true); h.set(Plain(9)); t!("redo after undo and set", h.redo(), false); t!("current after that", h.current().0, 9);
    t!("undo after that", (h.undo(), h.current().0), (true, 4)); t!("a second undo", (h.undo(), h.current().0), (true, 3)); t!("redo", (h.redo(), h.current().0), (true, 4)); t!("a second redo", (h.redo(), h.current().0), (true, 9));
    t!("into_current", h.into_current().0, 9);
    let mut z = History::new(String::from("a"), 0); z.set(String::from("b")); t!("undo with limit 0", z.undo(), false); t!("current with limit 0", z.current().as_str(), "b");
    let mut one = History::new(1, 1); one.set(2); one.set(3); t!("limit 1: undo, undo", (one.undo(), *one.current(), one.undo(), *one.current()), (true, 2, false, 2));`),
  good: history(),
  bad: [
    { why: 'needs Clone', reply: rs(`pub struct History<T> { states: Vec<T>, at: usize, limit: usize }

impl<T: Clone> History<T> {
    pub fn new(start: T, limit: usize) -> Self { History { states: vec![start], at: 0, limit } }
    pub fn current(&self) -> &T { &self.states[self.at] }
    pub fn set(&mut self, value: T) {
        self.states.truncate(self.at + 1);
        self.states.push(value);
        if self.states.len() > self.limit + 1 { self.states.remove(0); }
        self.at = self.states.len() - 1;
    }
    pub fn undo(&mut self) -> bool { if self.at == 0 { return false; } self.at -= 1; true }
    pub fn redo(&mut self) -> bool { if self.at + 1 == self.states.len() { return false; } self.at += 1; true }
    pub fn into_current(self) -> T { self.states[self.at].clone() }
}`) },
    { why: 'old redo states stay after set', reply: history({ set: '' }) },
    { why: 'the present state counts for the limit', reply: history({ push: 'self.past.push_back(old);\n        while self.past.len() + 1 > self.limit && !self.past.is_empty() { self.past.pop_front(); }' }) },
    { why: 'at the limit it forgets the newest state, not the oldest', reply: history({ push: 'if self.past.len() < self.limit { self.past.push_back(old); }' }) },
  ],
}, {
  name: 'rust_split_command', kind: 'rust', level: 'medium',
  ask: r`Write this Rust function, which splits a line of commands into its words without copying them:

pub fn split_command(line: &str) -> Result<Vec<&str>, usize>

For copy "my file.txt" new it gives Ok with the three words copy, my file.txt and new.

- One or more spaces stand between words. Spaces at the start and the end mean nothing. A line without words gives an empty vector.
- A part in double quotes is one word. It can hold spaces and can also be empty. The quotes aren't part of the word.
- A quote opens only at the start of a word, and after the closing quote comes a space or the end of the line. The input never breaks this rule, and there are no quotes inside other words. Backslashes are ordinary characters.
- If a quote isn't closed, return Err with the position of that opening quote in bytes, counted from 0.
- The line can hold any Unicode text. Only the ordinary space separates words.

${end}`,
  check: rustCheck('', r`
    t!("copy \"my file.txt\" new", split_command("copy \"my file.txt\" new"), Ok(vec!["copy", "my file.txt", "new"]));
    t!("an empty line", split_command(""), Ok(vec![]));
    t!("only spaces", split_command("   "), Ok(vec![]));
    t!("several spaces", split_command("  a   bc "), Ok(vec!["a", "bc"]));
    t!("an empty word in quotes", split_command("set \"\" x \"\""), Ok(vec!["set", "", "x", ""]));
    t!("spaces inside quotes", split_command("\"  a  b \" c"), Ok(vec!["  a  b ", "c"]));
    t!("only a quote", split_command("\""), Err(0));
    t!("a quote that is not closed", split_command("say \"a b\" \"c d "), Err(10));
    t!("letters outside ASCII before an open quote", split_command("größe é \"x"), Err(11));
    t!("letters outside ASCII", split_command("zoë \"ü 日本\" a\\b"), Ok(vec!["zoë", "ü 日本", "a\\b"]));
    t!("a tab in a word", split_command("a\tb c"), Ok(vec!["a\tb", "c"]));
    let line = String::from("keep \"this one\""); let words = split_command(&line).unwrap(); t!("words are parts of the line", words[1].as_ptr() as usize - line.as_ptr() as usize, 6);`),
  good: command(`    let mut words = Vec::new();
    let mut at = 0;
    while at < line.len() {
        let rest = &line[at..];
        if rest.starts_with(' ') {
            at += 1;
        } else if let Some(inside) = rest.strip_prefix('"') {
            let end = inside.find('"').ok_or(at)?;
            words.push(&inside[..end]);
            at += end + 2;
        } else {
            let end = rest.find(' ').unwrap_or(rest.len());
            words.push(&rest[..end]);
            at += end;
        }
    }
    Ok(words)`),
  bad: [
    { why: 'loses empty words in quotes', reply: command(`    if line.matches('"').count() % 2 == 1 { return Err(line.rfind('"').unwrap()); }
    let mut words = Vec::new();
    for (i, part) in line.split('"').enumerate() {
        if i % 2 == 1 { words.push(part); } else { words.extend(part.split(' ')); }
    }
    words.retain(|w| !w.is_empty());
    Ok(words)`) },
    { why: 'counts characters instead of bytes', reply: command(`    let mut words = Vec::new();
    let mut rest = line;
    loop {
        rest = rest.trim_start_matches(' ');
        if rest.is_empty() { return Ok(words); }
        if let Some(inside) = rest.strip_prefix('"') {
            let Some(end) = inside.find('"') else { return Err(line.chars().count() - rest.chars().count()) };
            words.push(&inside[..end]);
            rest = &inside[end + 1..];
        } else {
            let end = rest.find(' ').unwrap_or(rest.len());
            words.push(&rest[..end]);
            rest = &rest[end..];
        }
    }`) },
    { why: 'also splits at tabs', reply: command(`    let mut words = Vec::new();
    let mut rest = line.trim_start();
    while !rest.is_empty() {
        if let Some(inside) = rest.strip_prefix('"') {
            let end = inside.find('"').ok_or(line.len() - rest.len())?;
            words.push(&inside[..end]);
            rest = inside[end + 1..].trim_start();
        } else {
            let end = rest.find(char::is_whitespace).unwrap_or(rest.len());
            words.push(&rest[..end]);
            rest = rest[end..].trim_start();
        }
    }
    Ok(words)`) },
    { why: 'takes an open quote to the end of the line', reply: command(`    let mut words = Vec::new();
    let mut rest = line.trim_start_matches(' ');
    while !rest.is_empty() {
        let (word, next) = match rest.strip_prefix('"') {
            Some(inside) => inside.split_once('"').unwrap_or((inside, "")),
            None => rest.split_once(' ').unwrap_or((rest, "")),
        };
        words.push(word);
        rest = next.trim_start_matches(' ');
    }
    Ok(words)`) },
  ],
}, {
  name: 'rust_eval_formula', kind: 'rust', level: 'hard',
  ask: r`Write a Rust function that calculates formulas such as 2 * (3 + 4) - -1 with whole numbers. Your reply must contain this enum exactly and the function:

#[derive(Debug, PartialEq)]
pub enum EvalError { Syntax(usize), DivisionByZero, Overflow }

pub fn eval(text: &str) -> Result<i64, EvalError>

- A formula consists of numbers (one or more digits), + - * /, a minus sign in front of a value, and parentheses. A minus sign can stand before a number, a parenthesis or another minus sign, also after an operator, as in 2*-3. There is no plus sign in front of a value.
- * and / go before + and -. Operators of the same rank are calculated from left to right. / cuts off the fraction towards zero, as in Rust.
- Any number of spaces can stand between the parts, at the start and at the end, but not inside a number.
- Syntax(p) means that the text isn't a formula. p is the byte position, from 0, of the first character other than a space that can't stand where it is. If the text ends too early, p is text.len().
- Overflow means that a number in the text or any result on the way doesn't fit into i64. Dividing by 0 gives DivisionByZero. If both happen, return either.
- If the text isn't a formula, always return Syntax, even if a calculation before that place would fail.

${end}`,
  check: rustCheck('', r`
    for (text, want) in [
      ("2 * (3 + 4) - -1", Ok(15)), ("7", Ok(7)), ("  42  ", Ok(42)), ("10 - 3 - 2", Ok(5)), ("100/10/5", Ok(2)), ("2+3*4-5", Ok(9)), ("-7/2", Ok(-3)), ("7 / -2", Ok(-3)), ("2*-3", Ok(-6)), ("--5", Ok(5)), ("-(2 - 6)*3", Ok(12)), ("((((1))))", Ok(1)), ("8 / 3 * 3", Ok(6)), ("1 - (2 - (3 - 4))", Ok(-2)), ("007", Ok(7)),
      ("9223372036854775807", Ok(i64::MAX)), ("-9223372036854775807 - 1", Ok(i64::MIN)),
      ("", Err(EvalError::Syntax(0))), ("   ", Err(EvalError::Syntax(3))), ("1 +", Err(EvalError::Syntax(3))), ("1 + ", Err(EvalError::Syntax(4))), ("1 + * 2", Err(EvalError::Syntax(4))), ("1 2", Err(EvalError::Syntax(2))), ("(1 + 2", Err(EvalError::Syntax(6))), ("(1 2)", Err(EvalError::Syntax(3))), ("1 + 2)", Err(EvalError::Syntax(5))), ("()", Err(EvalError::Syntax(1))), ("3 x 4", Err(EvalError::Syntax(2))), ("+1", Err(EvalError::Syntax(0))), ("2 + é", Err(EvalError::Syntax(4))), ("1.5", Err(EvalError::Syntax(1))),
      ("1 / 0", Err(EvalError::DivisionByZero)), ("5 / (3 - 3) + 1", Err(EvalError::DivisionByZero)), ("0 / 5", Ok(0)),
      ("9223372036854775808", Err(EvalError::Overflow)), ("9223372036854775807 + 1", Err(EvalError::Overflow)), ("(0 - 9223372036854775807 - 1) / -1", Err(EvalError::Overflow)), ("-(-9223372036854775807 - 1)", Err(EvalError::Overflow)), ("3037000500 * 3037000500", Err(EvalError::Overflow)), ("-9223372036854775807 - 2", Err(EvalError::Overflow)), ("9223372036854775807 + 1 - 1", Err(EvalError::Overflow)),
      ("1 / 0 +", Err(EvalError::Syntax(7))), ("(9223372036854775807 + 1", Err(EvalError::Syntax(24))), ("1 / 0 )", Err(EvalError::Syntax(6))),
    ] { t!(format!("{:?}", text), eval(text), want); }`),
  good: calc(),
  bad: [
    { why: 'overflow wraps round', reply: calc({ ops: ['wrapping_add', 'wrapping_sub', 'wrapping_mul', 'wrapping_neg'] }) },
    { why: 'a failed calculation goes before a syntax error later in the text', reply: calc({ early: true }) },
    { why: 'subtracts from right to left', reply: calc({ tail: 'let mut left = self.term()?;\n        if let Some(op @ (b\'+\' | b\'-\')) = self.peek() {\n            self.at += 1;\n            let right = self.sum()?;' }) },
    { why: 'no minus sign after an operator', reply: calc({ factor: 'self.atom()' }) },
  ],
}, {
  name: 'rust_money_display', kind: 'rust', level: 'easy',
  ask: `Our Rust program stores amounts in cents. I want to print them with {} as an amount with two decimals. Your reply must contain this struct and an implementation of std::fmt::Display for it:

pub struct Money { pub cents: i64 }

Examples: 1250 cents print as 12.50, 7 cents as 0.07, 0 as 0.00, and -1205 as -12.05.

- There are always exactly two digits after the point and at least one before it.
- Below zero, one minus sign stands in front of the amount, also if it is less than one whole unit: -7 cents print as -0.07.
- There are no separators for thousands and no currency sign.
- It must be exact and must work for every i64, the smallest and the largest included.
- Width and similar options in the braces don't matter.

${end}`,
  check: rustCheck('', r`
    for (cents, want) in [(1250, "12.50"), (7, "0.07"), (0, "0.00"), (-1205, "-12.05"), (-7, "-0.07"), (-70, "-0.70"), (100, "1.00"), (-100, "-1.00"), (99, "0.99"), (123456789, "1234567.89"), (9007199254740993, "90071992547409.93"), (i64::MAX, "92233720368547758.07"), (i64::MIN, "-92233720368547758.08")] {
      t!(format!("{} cents", cents), format!("{}", Money { cents }), want);
    }`),
  good: money('let sign = if self.cents < 0 { "-" } else { "" };\n        let cents = self.cents.unsigned_abs();\n        write!(f, "{}{}.{:02}", sign, cents / 100, cents % 100)'),
  bad: [
    { why: 'loses the minus sign of -7 cents', reply: money('write!(f, "{}.{:02}", self.cents / 100, (self.cents % 100).abs())') },
    { why: 'no zero in front of the cents', reply: money('let sign = if self.cents < 0 { "-" } else { "" };\n        let cents = self.cents.unsigned_abs();\n        write!(f, "{}{}.{}", sign, cents / 100, cents % 100)') },
    { why: 'f64 is not exact for large amounts', reply: money('write!(f, "{:.2}", self.cents as f64 / 100.0)') },
    { why: 'abs does not work for the smallest i64', reply: money('let sign = if self.cents < 0 { "-" } else { "" };\n        let cents = self.cents.abs();\n        write!(f, "{}{}.{:02}", sign, cents / 100, cents % 100)') },
  ],
}, {
  name: 'rust_group_by_key', kind: 'rust', level: 'medium',
  ask: `Write this generic Rust function, which sorts items into groups:

pub fn group_by_key<T, K: PartialEq, F: FnMut(&T) -> K>(items: Vec<T>, key: F) -> Vec<(K, Vec<T>)>

For the words ant, bee, asp with their first letter as the key, it gives [('a', ["ant", "asp"]), ('b', ["bee"])].

- key says for each item to which group it belongs. Items with equal keys are in the same group, also if other items stand between them.
- The groups stand in the order in which their first item appears in items. In each group, the items keep their order.
- key is called exactly once for each item, in the order of items.
- K has only PartialEq. It may be a f64, for example, so a HashMap or a sort by key is not possible. T may have no traits at all, not even Clone.
- An empty vector gives an empty vector.
- The input is small, so speed doesn't matter. You can write mut before key.

${end}`,
  check: rustCheck('', r`
    #[derive(PartialEq)] struct Key(u8);
    struct Thing(u8, &'static str);
    t!("ant, bee, asp by first letter", group_by_key(vec!["ant", "bee", "asp"], |w| w.chars().next().unwrap()), vec![('a', vec!["ant", "asp"]), ('b', vec!["bee"])]);
    t!("an empty vector", group_by_key(Vec::<i32>::new(), |x| *x), Vec::<(i32, Vec<i32>)>::new());
    t!("numbers by f64 keys", group_by_key(vec![9, 1, 8, 2, 7], |n| (*n / 5) as f64 + 0.5), vec![(1.5, vec![9, 8, 7]), (0.5, vec![1, 2])]);
    let out: Vec<(u8, String)> = group_by_key(vec![Thing(3, "a"), Thing(1, "b"), Thing(3, "c"), Thing(2, "d"), Thing(1, "e"), Thing(3, "f")], |t| Key(t.0)).into_iter().map(|(k, v)| (k.0, v.iter().map(|t| t.1).collect())).collect();
    t!("items without traits with the keys 3 1 3 2 1 3", out, vec![(3, "acf".to_string()), (1, "be".to_string()), (2, "d".to_string())]);
    let mut seen = Vec::new();
    let groups = group_by_key(vec![5, 3, 5, 4], |n| { seen.push(*n); *n });
    t!("the groups of 5 3 5 4", groups, vec![(5, vec![5, 5]), (3, vec![3]), (4, vec![4])]);
    t!("the items for which key was called", seen, vec![5, 3, 5, 4]);
    t!("one item", group_by_key(vec![String::from("x")], |s| s.len()), vec![(1, vec![String::from("x")])]);`),
  good: rs(`pub fn group_by_key<T, K: PartialEq, F: FnMut(&T) -> K>(items: Vec<T>, mut key: F) -> Vec<(K, Vec<T>)> {
    let mut groups: Vec<(K, Vec<T>)> = Vec::new();
    for item in items {
        let k = key(&item);
        match groups.iter_mut().find(|(other, _)| *other == k) {
            Some((_, group)) => group.push(item),
            None => groups.push((k, vec![item])),
        }
    }
    groups
}`),
  bad: [
    { why: 'only neighbours come into one group', reply: rs(`pub fn group_by_key<T, K: PartialEq, F: FnMut(&T) -> K>(items: Vec<T>, mut key: F) -> Vec<(K, Vec<T>)> {
    let mut groups: Vec<(K, Vec<T>)> = Vec::new();
    for item in items {
        let k = key(&item);
        match groups.last_mut() {
            Some((other, group)) if *other == k => group.push(item),
            _ => groups.push((k, vec![item])),
        }
    }
    groups
}`) },
    { why: 'needs Eq and Hash for the key', reply: rs(`use std::collections::HashMap;
use std::hash::Hash;

pub fn group_by_key<T, K: Eq + Hash + Clone, F: FnMut(&T) -> K>(items: Vec<T>, mut key: F) -> Vec<(K, Vec<T>)> {
    let mut places: HashMap<K, usize> = HashMap::new();
    let mut groups: Vec<(K, Vec<T>)> = Vec::new();
    for item in items {
        let k = key(&item);
        let at = *places.entry(k.clone()).or_insert_with(|| { groups.push((k, Vec::new())); groups.len() - 1 });
        groups[at].1.push(item);
    }
    groups
}`) },
    { why: 'calls key again for the first item of each group', reply: rs(`pub fn group_by_key<T, K: PartialEq, F: FnMut(&T) -> K>(items: Vec<T>, mut key: F) -> Vec<(K, Vec<T>)> {
    let mut groups: Vec<Vec<T>> = Vec::new();
    for item in items {
        let k = key(&item);
        match groups.iter().position(|g| key(&g[0]) == k) {
            Some(i) => groups[i].push(item),
            None => groups.push(vec![item]),
        }
    }
    groups.into_iter().map(|g| (key(&g[0]), g)).collect()
}`) },
    { why: 'does not compile, because it uses the item after it was moved', reply: rs(`pub fn group_by_key<T, K: PartialEq, F: FnMut(&T) -> K>(items: Vec<T>, mut key: F) -> Vec<(K, Vec<T>)> {
    let mut groups: Vec<(K, Vec<T>)> = Vec::new();
    for item in items {
        for (other, group) in groups.iter_mut() {
            if *other == key(&item) { group.push(item); }
        }
        groups.push((key(&item), vec![item]));
    }
    groups
}`) },
  ],
}];
