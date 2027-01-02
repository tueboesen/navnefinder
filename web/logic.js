// Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
// What the app knows and works out by itself: names, filters, orders, lists and progress. Nothing
// here touches the page, the network or the database, so it can be tested on its own.
//
// Most functions take the group as `g`:
//   names     from parseNames
//   me        my member id; members: [{id, nickname, order, period}], oldest first
//   gender, reveal, filters
//   votes     Map: member id -> Map: name -> {vote, at in ms}, the answers that count now
//   log       Map: name -> [{id, member, name, vote, at}], every answer
// Answers are kept by name. An answer to a name that is no longer approved stays there, and counts
// again if the name comes back.

export const ORIGINS = ['nordic', 'germanic', 'hebrew', 'greek', 'latin', 'romance', 'celtic', 'slavic', 'baltic', 'albanian', 'greenlandic', 'arabic', 'persian', 'turkic', 'indian', 'eastasian', 'african'];
export const THEMES = ['norse', 'classical', 'bible', 'celtic', 'hindu'];
export const GENDERS = { boy: 'MU', girl: 'FU', both: 'MFU' };
export const BATCH = 12;
const PAGE = 50; // names per page in the search
export const PERIODS = { year: 1, ten: 10, all: 1000 };
const RARE = 0.1; // babies a year a name counts as when the numbers are too small to be published

// Names someone else already said yes or maybe to: only those can become a match. The chance that
// the next card is one of them starts at CHANCE and rises by CHANCE_STEP for every other name shown
// since the last one.
const CHANCE = 0.05; const CHANCE_STEP = 0.015; const CHANCE_MAX = 0.6;
const LIKED = { yes: 3, maybe: 1 }; // a yes is this much likelier to be picked than a maybe

// The smart order: this share of the cards comes from the names that score best, the rest are
// random. The share grows with the number of names liked: half of SMART_MAX at SMART_HALF names.
const SMART_MAX = 0.8; const SMART_HALF = 8; const SMART_POOL = 100;

// ---------- names ----------

const PLAIN = /^[a-zæøå\- ]*$/;
const VOWELS = /[aeiouyæøåäöüáéíóúýàèìòùâêîôûëïãõė]+/g;

/** Text without accents, so that andre finds André; æ, ø and å stay letters of their own. */
export function fold(text) {
  return text.toLowerCase().replace(/[åäöðþ]/g, (c) => ({ å: '\u0001', ä: 'æ', ö: 'ø', ð: 'd', þ: 'th' })[c])
    .normalize('NFD').replace(/\p{M}/gu, '').replace(/\u0001/g, 'å');
}

/** FNV-1a: the same number on every phone, so all of them split the names alike. */
function hash(text) {
  let x = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) x = Math.imul(x ^ text.charCodeAt(i), 0x01000193);
  return x >>> 0;
}
function scramble(x) {
  x = Math.imul(x ^ (x >>> 16), 0x85ebca6b);
  x = Math.imul(x ^ (x >>> 13), 0xc2b2ae35);
  return (x ^ (x >>> 16)) >>> 0;
}

/** The file from the server: a line of JSON, then name, gender, origins, base,
 *  births, the myths it is known from, how many live with it, and 1 if an AI suggested the origin. */
export function parseNames(text) {
  const [head, ...lines] = text.split('\n');
  const { version, first, latest, updated, living } = JSON.parse(head);
  const counts = (csv) => (csv ? csv.split(',').map(Number) : null);
  const list = lines.map((line, i) => {
    const [name, gender, origins, of, M, F, themes, men, women, unsourced] = line.split('\t');
    return { i, name, gender, low: name.toLowerCase(), folded: fold(name), hash: hash(name),
      origins: origins ? origins.split(',') : [], themes: themes ? themes.split(',') : [], of, M: counts(M), F: counts(F), men: counts(men), women: counts(women), unsourced: unsourced === '1' };
  });
  return { version, first, latest, updated, living: living?.length ? living : null, list, cache: new Map(), index: new Map(list.map((n) => [n.name, n])),
    longest: list.reduce((most, n) => Math.max(most, n.name.length), 0) };
}

/** Babies in each of the latest years, for the sexes the group looks for. */
function birthsOf(n, gender, span) {
  const boys = gender !== 'girl' && n.M ? n.M.slice(-span) : null;
  const girls = gender !== 'boy' && n.F ? n.F.slice(-span) : null;
  return boys && girls ? boys.map((b, i) => b + girls[i]) : boys || girls || [0];
}
const sum = (numbers) => numbers.reduce((a, b) => a + b, 0);
const total = (n, gender, span) => sum(birthsOf(n, gender, span));

/** Keeps the result of slow work on the names for as long as they stay the same. */
function kept(names, key, work) {
  if (!names.cache.has(key)) {
    if (names.cache.size > 400) names.cache.clear();
    names.cache.set(key, work());
  }
  return names.cache.get(key);
}

// ---------- filters ----------
//
// {"standard": [ready-made filters in use], "own": [groups]}: a name must fit all that are on.
// A group is {type: 'group', join, rules, on, not, name}. Joins: all is AND, any is OR, one is exactly
// one; not is the complement. Own filters are groups with an id, of two kinds:
// - simple: the rules are conditions, all or any of them. No groups inside.
// - composite (composite: true): the rules are other filters, {type: 'use', filter: a ready-made one or
//   an id, not}, and groups of them, which are parentheses. It follows when a filter it uses is changed.
// A rule that is off, not filled in, or of a kind this version doesn't know, takes no part.
// The latest year is the latest in the names, so filters move along when new numbers come.

const rule = (type, values = {}) => ({ type, on: true, not: false, ...values });
export const STANDARD = {
  rare: rule('births', { span: 1000, count: 'total', min: 4, max: null }),
  current: rule('births', { span: 1, count: 'total', min: 3, max: null }),
  common: rule('births', { span: 1, count: 'total', min: null, max: 100 }),
  short: rule('length', { min: null, max: 5 }),
  nordic: rule('origin', { origins: ['nordic'] }),
  double: rule('double', { not: true }),
  accents: rule('accents', { not: true }),
  unisex: rule('unisex', { not: true }),
};
export const newGroup = (rules = []) => ({ type: 'group', on: true, not: false, name: '', join: 'all', rules });
export const newFilter = (composite) => ({ ...newGroup(), composite, id: Array.from(crypto.getRandomValues(new Uint8Array(8)), (b) => b.toString(16).padStart(2, '0')).join('') });
/** The filters used directly in one. */
export const usedIn = (node) => (node.type === 'use' ? [node.filter] : (node.rules || []).flatMap(usedIn));
/** Whether a filter uses another one, directly or through others. */
export const uses = (filter, id, own, seen = new Set()) => usedIn(filter).some((x) => x === id
  || (!seen.has(x) && seen.add(x) && own.some((f) => f.id === x && uses(f, id, own, seen))));
const inUse = (filters) => newGroup([...filters.standard.map((k) => STANDARD[k]).filter(Boolean), ...filters.own]);
export const parts = (text) => text.toLowerCase().split(/[\s,]+/).filter(Boolean);

/** A function telling whether a name fits the rule, or null while it isn't filled in. */
function test(r, gender) {
  if (r.type === 'births' || r.type === 'length') {
    if (r.min === null && r.max === null) return null;
    const low = r.min ?? 0;
    const high = r.max ?? Infinity;
    const within = (x) => low <= x && x <= high;
    if (r.type === 'length') return (n) => within(n.name.length);
    if (r.count === 'every') return (n) => birthsOf(n, gender, r.span).every(within);
    if (r.count === 'some') return (n) => birthsOf(n, gender, r.span).some(within);
    return (n) => within(total(n, gender, r.span));
  }
  if (['starts', 'ends', 'contains'].includes(r.type)) {
    const wanted = parts(r.text);
    const method = { starts: 'startsWith', ends: 'endsWith', contains: 'includes' }[r.type];
    return wanted.length ? (n) => wanted.some((p) => n.low[method](p)) : null;
  }
  if (r.type === 'origin') return r.origins.length ? (n) => n.origins.some((o) => r.origins.includes(o)) : null;
  if (r.type === 'theme') return r.themes.length ? (n) => n.themes.some((x) => r.themes.includes(x)) : null;
  if (r.type === 'unisex') return (n) => n.gender === 'U';
  if (r.type === 'accents') return (n) => !PLAIN.test(n.low);
  if (r.type === 'double') return (n) => /[- ]/.test(n.name);
  return null;
}

/** Which names fit a rule or group, as one 0 or 1 per name, or null while it isn't filled in.
 *  own are the filters it may use; seen collects the result of every node, in the order they are written. */
export function fits(names, node, gender, own = [], seen = null) {
  const at = seen?.push(null) - 1;
  let bits;
  if (node.type === 'group') {
    const inside = node.rules.map((r) => [r, fits(names, r, gender, own, seen)]).filter(([r, b]) => r.on && b).map(([, b]) => b);
    if (!inside.length) bits = null;
    else if (inside.length === 1) [bits] = inside;
    else {
      const need = { all: (h) => h === inside.length, any: (h) => h > 0, one: (h) => h === 1 }[node.join];
      bits = Uint8Array.from(names.list, (_, i) => need(inside.reduce((h, b) => h + b[i], 0)));
    }
  } else if (node.type === 'use') {
    const used = STANDARD[node.filter] || own.find((f) => f.id === node.filter);
    bits = used ? fits(names, used, gender, own) : null;
  } else {
    const { on, not, ...what } = node;
    bits = kept(names, `fits ${gender} ${JSON.stringify(what)}`, () => {
      const f = test(node, gender);
      return f && Uint8Array.from(names.list, (n) => f(n));
    });
  }
  if (bits && node.not) bits = bits.map((b) => 1 - b);
  if (seen) seen[at] = bits;
  return bits;
}

const NONE = { standard: [], own: [] };
function filtered(g, filters = g.filters) {
  const ofGender = kept(g.names, `gender ${g.gender}`, () => Uint8Array.from(g.names.list, (n) => GENDERS[g.gender].includes(n.gender)));
  const bits = fits(g.names, inUse(filters), g.gender, filters.own);
  return bits ? ofGender.map((b, i) => b & bits[i]) : ofGender;
}
/** The names I can still be shown: not answered by me, and not turned down by anyone. */
function open(g, filters = g.filters) {
  const bits = filtered(g, filters).slice();
  for (const [member, votes] of g.votes) {
    for (const [name, { vote }] of votes) {
      if (member === g.me || vote === 'no') { const n = g.names.index.get(name); if (n) bits[n.i] = 0; }
    }
  }
  return bits;
}
const listOf = (g, bits) => g.names.list.filter((n) => bits[n.i]);
const both = (a, b) => a.reduce((count, x, i) => count + (x & b[i]), 0);

/** How many names there are in all. Of the unanswered ones: how many the filters leave, and how many each filter hides. */
export function count(g) {
  const unanswered = open(g, NONE);
  const hides = (node) => { const b = fits(g.names, node, g.gender, g.filters.own); return b ? both(unanswered, b.map((x) => 1 - x)) : 0; };
  return { total: sum(filtered(g, NONE)), left: sum(unanswered), remaining: sum(open(g)), standard: Object.fromEntries(Object.entries(STANDARD).map(([k, r]) => [k, hides(r)])), own: g.filters.own.map(hides) };
}
/** How many names a filter being made leaves, and each rule and group in it on its own. */
export function draft(g, { filter }) {
  const seen = [];
  const unanswered = open(g, NONE);
  fits(g.names, filter, g.gender, g.filters.own, seen);
  return { each: seen.map((b) => b && both(b, unanswered)) };
}

/** What is a high and a low number? The births of some ranks, and how many names have any. */
export function scale(g, { span, count: how }) {
  return kept(g.names, `scale ${g.gender} ${span} ${how}`, () => {
    const measure = { total: sum, every: (b) => Math.min(...b), some: (b) => Math.max(...b) }[how];
    const ranked = g.names.list.filter((n) => n.M || n.F).map((n) => ({ births: measure(birthsOf(n, g.gender, span)), name: n.name }))
      .filter((x) => x.births).sort((a, b) => b.births - a.births);
    return { used: ranked.length, ranks: [1, 10, 50, 100, 250, 500, 1000, 2000].filter((r) => r <= ranked.length).map((rank) => ({ rank, ...ranked[rank - 1] })) };
  });
}

// ---------- expressions as text ----------
//
// "(Short names AND NOT mine) OR (a OR b)". Words in both languages, and & | !. AND binds tighter than OR. A name that
// could be read as something else is written in quotes. names: [{id, name}], a filter that can't be used here has no id.

const word = { and: /^(?:(?:og|and)(?![\p{L}\p{N}])|&&?)/iu, or: /^(?:(?:eller|or)(?![\p{L}\p{N}])|\|\|?)/iu, not: /^(?:(?:ikke|not)(?![\p{L}\p{N}])|!)/iu,
  one: /^(?:præcis (?:ét|et|én|en) af|exactly one of)(?![\p{L}\p{N}])/iu };
const CONFUSING = /[()"“”„»«&|!]|(^|\s)(og|eller|ikke|and|or|not|præcis|exactly)(\s|$)/i;
const QUOTES = '"“”„»«';

/** Filters with the same name get a number, so that the text always says which is meant. */
function named(names) {
  const seen = new Map();
  return names.map(({ id, name }) => {
    const plain = name.replace(/\s+/g, ' ').trim();
    const times = (seen.get(plain.toLowerCase()) || 0) + 1;
    seen.set(plain.toLowerCase(), times);
    return { id, name: times > 1 ? `${plain} #${times}` : plain };
  });
}
/** Each filter as it is written in an expression: [{id, text}]. */
export const written = (names) => named(names).map(({ id, name }) => ({ id, text: CONFUSING.test(name) ? `"${name}"` : name }));

export function writeExpression(root, names, words) {
  const text = new Map(written(names).map((n) => [n.id, n.text]));
  const write = (node, outermost) => {
    let out;
    let single = true;
    if (node.type === 'use') out = text.get(node.filter);
    else {
      const inside = (node.rules || []).map((r) => write(r, false)).filter(Boolean);
      if (!inside.length) return '';
      if (inside.length === 1) [out] = inside;
      else if (node.join === 'one') out = `${words.one} (${inside.join(` ${words.or} `)})`;
      else { out = inside.join(` ${node.join === 'all' ? words.and : words.or} `); single = false; }
      if (node.not && inside.length === 1) { out = `(${out})`; }
    }
    if (!out) return '';
    if (!single && (!outermost || node.not)) out = `(${out})`;
    return node.not ? `${words.not} ${out}` : out;
  };
  return write(root, true);
}

/** The join and rules of a typed expression. Throws an Error whose message says what is wrong, with `what`, the text it is about. */
export function readExpression(typed, names) {
  const text = typed.replace(/\s+/g, ' ').trim();
  const known = named(names).sort((a, b) => b.name.length - a.name.length);
  let at = 0;
  let size = 0;
  const wrong = (message, what = '') => { throw Object.assign(new Error(message), { what: what.trim().slice(0, 40) }); };
  const space = () => { while (text[at] === ' ') at++; };
  const eat = (kind) => {
    space();
    const found = text.slice(at).match(word[kind]);
    if (found) at += found[0].length;
    return !!found;
  };
  const sign = (c) => { space(); if (text[at] !== c) return false; at++; return true; };
  const starts = (name, from) => text.slice(from, from + name.length).toLowerCase() === name.toLowerCase();
  const rest = () => text.slice(at).split(/[()]| (?:og|eller|and|or|&&?|\|\|?) /i)[0] || text.slice(at);

  function filter() {
    const quoted = QUOTES.includes(text[at]);
    const from = at + (quoted ? 1 : 0);
    const found = known.find(({ name }) => starts(name, from) && (quoted ? QUOTES.includes(text[from + name.length] || ' ') : !CONFUSING.test(name) && !/^[\p{L}\p{N}]/u.test(text.slice(from + name.length))));
    if (!found) wrong('unknown', quoted ? text.slice(from).split(/["“”„»«]/)[0] : rest());
    if (!found.id) wrong('loop', found.name);
    at = from + found.name.length + (quoted ? 1 : 0);
    return { type: 'use', on: true, not: false, filter: found.id };
  }
  const closed = (open) => { if (!sign(')')) { if (at >= text.length) wrong('unclosed', text.slice(open)); wrong('operator', rest()); } };
  function part(depth) {
    if (++size > 2 * MAX_NODES || depth > MAX_DEPTH * 4) wrong('big');
    space();
    const before = text.slice(0, at);
    if (at >= text.length || text[at] === ')') wrong('missing', before.slice(-25));
    if (eat('not')) { const node = part(depth + 1); return { ...node, not: !node.not }; }
    const start = at;
    if (eat('one')) {
      const open = at;
      if (!sign('(')) wrong('one', text.slice(start));
      const rules = [];
      do rules.push(both(depth + 1)); while (eat('or'));
      closed(open + 1);
      return rules.length > 1 ? { ...newGroup(rules), join: 'one' } : rules[0];
    }
    if (sign('(')) { const node = either(depth + 1); closed(start); return node; }
    for (const kind of ['and', 'or']) if (eat(kind)) wrong('missing', text.slice(0, at).slice(-25));
    return filter();
  }
  const chain = (next, kind, join) => (depth) => {
    const rules = [next(depth)];
    while (eat(kind)) rules.push(next(depth));
    return rules.length > 1 ? { ...newGroup(rules), join } : rules[0];
  };
  const both = chain(part, 'and', 'all');
  const either = chain(both, 'or', 'any');

  if (!text) return { join: 'all', rules: [] };
  const node = either(0);
  space();
  if (text[at] === ')') wrong('unopened', text.slice(0, at + 1).slice(-25));
  if (at < text.length) wrong('operator', rest());
  const root = node.type === 'group' && !node.not ? node : newGroup([node]);
  const depth = (n) => (n.rules ? 1 + Math.max(...n.rules.map(depth)) : 0);
  const nodes = (n) => 1 + (n.rules || []).reduce((total, r) => total + nodes(r), 0);
  if (nodes(root) - 1 > MAX_NODES || depth(root) > MAX_DEPTH) wrong('big');
  return { join: root.join, rules: root.rules };
}

/** What the word before the cursor could become: {from: where it starts, items: [texts], exact: it may be finished as it is}.
 *  After a filter only and/or fit, elsewhere filters, not and exactly one of. Null when nothing is begun or nothing fits. */
export function suggest(before, names, words) {
  const plain = named(names);
  const filters = written(names).map((w, i) => ({ ...w, name: plain[i].name.toLowerCase() })).filter((f) => f.id);
  const starts = [...before.matchAll(/(?:^|[\s()"“”„»«&|!])(?=[^\s()"“”„»«&|!])/g)].map((m) => m.index + m[0].length);
  for (const from of starts) { // the longest text that begins something
    const typed = before.slice(from).replace(/\s+/g, ' ').toLowerCase();
    const quoted = from > 0 && QUOTES.includes(before[from - 1]);
    const ahead = before.slice(0, quoted ? from - 1 : from).trimEnd();
    const filterFits = quoted || !ahead || /(?:[(!&|]|(?:^|[\s)])(?:og|eller|ikke|and|or|not))$/i.test(ahead);
    const all = [...(filterFits ? filters : []), ...(quoted ? [] : filterFits ? [words.not, `${words.one} (`] : [words.and, words.or]).map((text) => ({ text, name: text.toLowerCase() }))];
    const exact = all.some((x) => x.name === typed.trim()) || (!quoted && Object.values(word).some((w) => typed.trim().replace(w, '') === ''));
    const items = all.filter((x) => x.name !== typed.trim() && (x.name.startsWith(typed) || x.name.includes(` ${typed}`)))
      .sort((x, y) => y.name.startsWith(typed) - x.name.startsWith(typed)).map((x) => x.text);
    if (items.length) return { from: quoted ? from - 1 : from, items, exact };
    if (exact) return null;
  }
  return null;
}

// ---------- which name comes next ----------
//
// Every name has a first reader in the group, worked out from the name and the member ids alone, so
// all phones agree without talking to each other. Each member goes through their own part first, in
// the order they like. Two phones that are offline therefore never show the same names until one is
// through its part, and by then what is left is mostly to confirm what the others liked. After
// that come the names the others haven't got to, from the far end of their order.
// When someone joins, they take over a part from each of the others, and the rest stays as it was.

export function firstReader(n, members) {
  let best = members[0];
  let most = -1;
  for (const m of members) {
    const score = scramble(n.hash ^ Math.imul(m.id, 0x9e3779b1));
    if (score > most) { most = score; best = m; }
  }
  return best.id;
}

/** The names in the order this member goes through them, as far as that can be known. */
function inOrder(list, g, member) {
  const salt = Math.imul(member.id + 1, 0x5bd1e995);
  const chance = new Map(list.map((n) => [n, scramble(n.hash ^ salt)]));
  if (member.order === 'alphabet') return list.slice().sort((a, b) => a.i - b.i);
  if (member.order === 'popular') {
    const span = PERIODS[member.period] || 1;
    // A draw where a name given to twice as many babies is twice as likely to come next. The draw is
    // fixed for each member and name, so the other phones know it too.
    const years = Math.min(span, g.names.latest - g.names.first + 1);
    const turn = new Map(list.map((n) => [n, -Math.log((chance.get(n) + 0.5) / 2 ** 32)
      / ((n.M || n.F ? total(n, g.gender, span) : 0) + RARE * years)]));
    return list.slice().sort((a, b) => turn.get(a) - turn.get(b));
  }
  return list.slice().sort((a, b) => chance.get(a) - chance.get(b));
}

function features(n) {
  n.features ??= (() => {
    const { low } = n;
    const groups = low.match(VOWELS) || [];
    const births = sum(n.M || []) + sum(n.F || []);
    return [`start ${low[0]}`, `start ${low.slice(0, 2)}`, `end ${low.slice(-1)}`, `end ${low.slice(-2)}`, `end ${low.slice(-3)}`,
      `length ${Math.min(low.length, 10)}`, `syllables ${Math.min(groups.length, 5)}`, `vowels ${groups.slice(-2).map((v) => v[0]).join(' ')}`,
      `popularity ${Math.floor(Math.log10(births + 1) * 2)}`, n.gender === 'U' && 'unisex', /[- ]/.test(low) && 'double', !PLAIN.test(low) && 'accent',
      ...n.origins.map((o) => `origin ${o}`)].filter(Boolean);
  })();
  return n.features;
}

/** Feature weights from the answers of the whole group, and how much was liked. A weight is how much
 *  likelier than usual a yes is with that feature; caution holds back on few answers. */
export function learn(g, caution = 5) {
  const good = new Map(); const bad = new Map();
  let liked = 0; let disliked = 0;
  for (const votes of g.votes.values()) {
    for (const [name, { vote }] of votes) {
      const n = g.names.index.get(name);
      if (!n) continue;
      const value = { yes: 1, maybe: 0.5, no: 1 }[vote];
      if (vote === 'no') disliked++; else liked += value;
      const into = vote === 'no' ? bad : good;
      for (const f of features(n)) into.set(f, (into.get(f) || 0) + value);
    }
  }
  const usual = (liked + 1) / (liked + disliked + 2);
  const base = Math.log(usual / (1 - usual));
  const weights = new Map([...new Set([...good.keys(), ...bad.keys()])].map((f) => [f,
    Math.log(((good.get(f) || 0) + caution * usual) / ((bad.get(f) || 0) + caution * (1 - usual))) - base]));
  return { weights, liked };
}

function sample(list, size, random) {
  const pool = list.slice();
  const out = [];
  while (out.length < size && pool.length) {
    const at = Math.floor(random() * pool.length);
    out.push(pool[at]);
    pool[at] = pool.at(-1);
    pool.pop();
  }
  return out;
}

/** Mostly names like the ones the group liked, and some at random. */
export function smart(list, { weights, liked }, size, random) {
  const share = SMART_MAX * liked / (liked + SMART_HALF);
  const scored = list.map((n) => [features(n).reduce((s, f) => s + (weights.get(f) || 0), 0), n]).sort((a, b) => b[0] - a[0]);
  const wanted = Array.from({ length: size }, random).filter((x) => x < share).length;
  const chosen = new Set(sample(scored.slice(0, SMART_POOL).map(([, n]) => n), wanted, random));
  const more = (pool, size) => sample(pool.filter((n) => !chosen.has(n)), size, random).forEach((n) => chosen.add(n));
  more(list.filter((n) => n.M || n.F), Math.floor((size - chosen.size) / 2)); // half of the rest are names in real use
  more(list, size - chosen.size);
  return sample([...chosen], size, random);
}

/** Puts names others like between my own. liked is [[name, weight]], since is how many cards ago the
 *  last one was. The names left over for others come when both have run out. */
export function mix(own, liked, rest, since, size, random) {
  own = own.slice(); liked = liked.slice(); rest = rest.slice();
  const cards = [];
  while (cards.length < size && (own.length || liked.length || rest.length)) {
    const chance = own.length ? Math.min(CHANCE_MAX, CHANCE + CHANCE_STEP * since) : 1;
    if (liked.length && random() < chance) {
      let at = random() * liked.reduce((s, [, w]) => s + w, 0);
      const i = Math.max(0, liked.findIndex(([, w]) => (at -= w) < 0));
      cards.push(liked.splice(i, 1)[0][0]);
      since = 0;
    } else {
      cards.push(own.length ? own.shift() : rest.shift());
      since++;
    }
  }
  return cards;
}

/** The next cards. skip holds the names the page already has, in the order they are shown. */
export function next(g, { skip = [] } = {}, random = Math.random, size = BATCH) {
  const candidates = listOf(g, open(g));
  const liking = new Map();
  for (const [member, votes] of g.votes) {
    if (member !== g.me) for (const [name, { vote }] of votes) if (LIKED[vote]) liking.set(name, (liking.get(name) || 0) + LIKED[vote]);
  }
  const mine = [...(g.votes.get(g.me) || [])].sort((a, b) => b[1].at - a[1].at).map(([name]) => name);
  const shown = [...skip.slice().reverse(), ...mine];
  const last = shown.findIndex((name) => liking.has(name));
  const taken = new Set(skip);
  const fresh = candidates.filter((n) => !taken.has(n.name));
  const liked = fresh.filter((n) => liking.has(n.name));
  const byReader = new Map(g.members.map((m) => [m.id, []]));
  for (const n of fresh) if (!liking.has(n.name)) byReader.get(firstReader(n, g.members)).push(n);

  const my = g.members.find((m) => m.id === g.me);
  const mineFirst = byReader.get(g.me);
  const others = g.members.filter((m) => m.id !== g.me);
  let cards;
  const rest = () => { // the others' parts from the end, taking turns between them
    const lists = others.map((m) => inOrder(byReader.get(m.id), g, m).reverse());
    return Array.from({ length: size }, (_, i) => lists.map((l) => l[i])).flat().filter(Boolean);
  };
  const spare = mineFirst.length < size ? rest() : [];
  if (my.order === 'alphabet') { // strictly: names others like come in their turn
    cards = [...inOrder([...mineFirst, ...liked], g, my), ...spare].slice(0, size);
  } else {
    const own = my.order === 'smart' ? smart(mineFirst, learn(g), size, random) : inOrder(mineFirst, g, my).slice(0, size);
    cards = mix(own, liked.map((n) => [n, liking.get(n.name)]), spare, last < 0 ? shown.length : last, size, random);
  }
  return { remaining: candidates.length, cards: cards.map((n) => ({ ...cardOf(g, n), origins: n.origins, of: n.of, series: yearly(n, g.gender), ...(g.reveal === 'always' ? { answers: answersTo(g, n.name) } : {}) })) };
}

/** Babies each year, of the sexes the group looks for. */
function yearly(n, gender) {
  const [one, other] = ['M', 'F'].filter((sex) => n[sex] && gender !== { M: 'girl', F: 'boy' }[sex]).map((sex) => n[sex]);
  return one ? Array.from(one, (v, i) => v + (other?.[i] ?? 0)) : [];
}

const cardOf = (g, n) => ({ name: n.name, gender: n.gender, latest: total(n, g.gender, 1), total: total(n, g.gender, 1000) });

// ---------- answers ----------

const answersTo = (g, name) => g.members.filter((m) => g.votes.get(m.id)?.has(name)).map((m) => ({ id: m.id, ...g.votes.get(m.id).get(name) }));

export const isMatch = (g, name) => g.members.length > 1 && g.members.every((m) => g.votes.get(m.id)?.get(name)?.vote === 'yes');

/** Whether the group's setting lets me see all answers to a name. */
function visible(g, name) {
  if (g.reveal !== 'after') return g.reveal === 'always';
  return g.votes.get(g.me)?.has(name) || answersTo(g, name).some((a) => a.vote === 'no');
}
const shownTo = (g, name) => answersTo(g, name).filter((a) => a.id === g.me || visible(g, name));

/** Every answer given to one name, as far as the group's setting lets me see. */
export function history(g, { name }) {
  const who = new Map(g.members.map((m) => [m.id, m.nickname]));
  return { history: (g.log.get(name) || []).filter((e) => who.has(e.member) && (e.member === g.me || visible(g, name)))
    .sort((a, b) => a.at - b.at || (a.id < b.id ? -1 : 1)).map((e) => ({ id: e.member, nickname: who.get(e.member), vote: e.vote, at: e.at })) };
}

/** Names in alphabetical order, or those with some text in them: the exact name first, then names
 *  starting with it, then the rest. */
export function search(g, { text = '', filtered: withFilters = false, open: unanswered = false, start = 0 }) {
  const filters = withFilters ? g.filters : NONE;
  let found = listOf(g, unanswered ? open(g, filters) : filtered(g, filters));
  const wanted = fold(text.split(/\s+/).filter(Boolean).join(' ').slice(0, 40));
  const out = {};
  if (wanted) {
    const rank = (n) => (n.folded === wanted ? 0 : n.folded.startsWith(wanted) ? 1 : 2);
    found = found.filter((n) => n.folded.includes(wanted)).sort((a, b) => rank(a) - rank(b) || a.i - b.i);
    out.hidden = !found.some((n) => n.folded === wanted) && filtered(g, NONE).some((fits, i) => fits && g.names.list[i].folded === wanted);
    out.exact = [...new Set(g.names.list.filter((n) => n.folded === wanted).map((n) => n.gender))].sort().join('');
  } else {
    out.letters = {};
    found.forEach((n, i) => { out.letters[n.folded[0].toUpperCase()] ??= i; });
  }
  return { ...out, total: found.length, names: found.slice(start, start + PAGE).map((n) => ({ ...cardOf(g, n),
    mine: g.votes.get(g.me)?.get(n.name)?.vote || null, answers: shownTo(g, n.name) })) };
}

/** Names by outcome, newest first. gone: liked, but no longer on the list of approved names. */
export function lists(g) {
  const out = { matches: [], possible: [], yes: [], maybe: [], no: [], others: [], gone: [] };
  let waiting = 0;
  const everything = [...new Set(g.members.flatMap((m) => [...(g.votes.get(m.id)?.keys() || [])]))]
    .map((name) => ({ name, answers: answersTo(g, name) }))
    .map((x) => ({ ...x, at: Math.max(...x.answers.map((a) => a.at)) })).sort((a, b) => b.at - a.at || (a.name < b.name ? -1 : 1));
  for (const { name, answers } of everything) {
    const n = g.names.index.get(name);
    const mine = g.votes.get(g.me)?.get(name)?.vote;
    const given = new Set(answers.map((a) => a.vote));
    const shown = g.reveal === 'never' ? answers.filter((a) => a.id === g.me) : answers;
    if (g.reveal === 'never' && !mine) continue;
    if (!n) {
      if (!given.has('no') && (mine || g.reveal === 'always')) out.gone.push({ name, answers: shown });
      continue;
    }
    if (!GENDERS[g.gender].includes(n.gender)) continue;
    const card = { ...cardOf(g, n), answers: shown };
    if (given.has('no')) out.no.push(card);
    else if (!mine) { waiting++; if (g.reveal === 'always') out.others.push(card); }
    else if (g.members.length > 1 && answers.length === g.members.length) out[given.size === 1 && mine === 'yes' ? 'matches' : 'possible'].push(card);
    else out[mine].push(card);
  }
  return { ...out, waiting, voted: Object.fromEntries(g.members.map((m) => [m.id, g.votes.get(m.id)?.size || 0])) };
}

/** How far the group is through all names, and through those the filters leave. A name is settled
 *  when someone said no or everyone has answered. zone is minutes to add to UTC. */
export function progress(g, { zone = 0 } = {}, now = Date.now()) {
  const gaps = []; // seconds per name while swiping: breaks of over a minute are not swiping
  for (const votes of g.votes.values()) {
    const times = [...votes.values()].map((v) => v.at / 1000).sort((a, b) => a - b);
    for (let i = 1; i < times.length; i++) if (times[i] - times[i - 1] <= 60) gaps.push(times[i] - times[i - 1]);
  }
  const dayOf = (at) => Math.floor((at + zone * 60000) / 86400000);
  const answered = new Set(g.members.flatMap((m) => [...(g.votes.get(m.id)?.keys() || [])]));
  const through = (pool) => {
    const settled = [];
    let partly = 0; let agreed = 0; let waiting = 0;
    for (const name of answered) {
      const n = g.names.index.get(name);
      if (!n || !pool[n.i]) continue;
      const given = answersTo(g, name);
      const noes = given.filter((a) => a.vote === 'no').map((a) => a.at);
      if (noes.length) settled.push(Math.min(...noes));
      else if (given.length === g.members.length) { settled.push(Math.max(...given.map((a) => a.at))); agreed++; } else {
        partly++;
        if (g.votes.get(g.me)?.has(name)) waiting++;
      }
    }
    const all = sum(pool);
    const first = settled.reduce((a, b) => Math.min(a, b), now);
    const days = Math.min(7, Math.max(1, (now - first) / 86400000));
    const perDay = new Map();
    for (const at of settled) perDay.set(dayOf(at), (perDay.get(dayOf(at)) || 0) + 1);
    return { total: all, agreed, ruled_out: settled.length - agreed, partly, untouched: all - settled.length - partly, my_left: all - settled.length - waiting,
      per_day: settled.length >= 20 ? settled.filter((at) => at > now - 7 * 86400000).length / days : null, today: dayOf(now), days: [...perDay].sort((a, b) => a[0] - b[0]) };
  };
  return { pace: gaps.length >= 20 ? Math.max(sum(gaps) / gaps.length, 0.5) : null, all: through(filtered(g, NONE)), mine: through(filtered(g)) };
}

/** Everything about one name but the text. The rank is the place among the boys' or girls' names of
 *  the year; names with equally many share it, and it is null with fewer than 3. */
export function info(g, { name }) {
  const { names } = g;
  const n = names.index.get(name);
  if (!n) return { name, origins: [], of: '', births: {}, ranks: {}, years: [names.first, names.latest], gone: true };
  const byYear = (sex) => kept(names, `years ${sex}`, () => Array.from({ length: names.latest - names.first + 1 },
    (_, y) => Float64Array.from(names.list.filter((x) => x[sex]), (x) => x[sex][y]).sort()));
  const above = (sorted, value) => { // how many are higher, by halving
    let low = 0; let high = sorted.length;
    while (low < high) { const mid = (low + high) >> 1; if (sorted[mid] > value) high = mid; else low = mid + 1; }
    return sorted.length - low;
  };
  const sexes = ['M', 'F'].filter((sex) => n[sex]);
  // everyone in Denmark with the name, the latest year we have; 1 stands for 1 or 2
  const living = names.living && { year: names.living.at(-1), M: n.men?.at(-1) ?? 0, F: n.women?.at(-1) ?? 0 };
  return { name, living, origins: n.origins, unsourced: n.unsourced, of: n.of, of_known: names.index.has(n.of), years: [names.first, names.latest], births: Object.fromEntries(sexes.map((s) => [s, n[s]])),
    ranks: Object.fromEntries(sexes.map((s) => [s, n[s].map((b, y) => (b ? above(byYear(s)[y], b) + 1 : null))])) };
}

/** What a new list of names means for the group: names to answer, and liked names that are gone. */
export function changes(g, names) {
  const wanted = (n) => GENDERS[g.gender].includes(n.gender);
  const liked = new Set(g.members.flatMap((m) => [...(g.votes.get(m.id) || [])].filter(([, v]) => v.vote !== 'no').map(([name]) => name)));
  return { added: names.list.filter((n) => wanted(n) && !(g.names.index.has(n.name) && wanted(g.names.index.get(n.name)))).length,
    removed: g.names.list.filter((n) => wanted(n) && !names.index.has(n.name)).length,
    lost: [...liked].filter((name) => g.names.index.has(name) && !names.index.has(name)).length };
}

// ---------- checking what other phones sent ----------
//
// The server can't read it, so it can't check it either. What is unknown or makes no sense is left out.

const MAX_NODES = 60; const MAX_DEPTH = 8; const MAX_OWN = 30;
const whole = (value, highest) => (Number.isInteger(value) && value >= 0 && value <= highest ? value : null);
const allowed = (value, known) => known.filter((x) => Array.isArray(value) && value.includes(x));

function cleanRule(raw) {
  let rule;
  if (raw?.type === 'births') {
    rule = { min: whole(raw.min, 1e7), max: whole(raw.max, 1e7), span: [1, 5, 10, 20, 1000].includes(raw.span) ? raw.span : 1,
      count: ['every', 'some'].includes(raw.count) ? raw.count : 'total' };
  } else if (raw?.type === 'length') rule = { min: whole(raw.min, 99), max: whole(raw.max, 99) };
  else if (['starts', 'ends', 'contains'].includes(raw?.type)) {
    const text = typeof raw.text === 'string' ? raw.text : '';
    rule = { text: text.toLowerCase().split(/[\s,]+/).filter(Boolean).slice(0, 20).map((w) => w.slice(0, 20)).join(', ') };
  } else if (raw?.type === 'origin') rule = { origins: allowed(raw.origins, ORIGINS) };
  else if (raw?.type === 'theme') rule = { themes: allowed(raw.themes, THEMES) };
  else if (['unisex', 'accents', 'double'].includes(raw?.type)) rule = {};
  else return null;
  return { type: raw.type, on: raw.on !== false, not: raw.not === true, ...rule };
}
function cleanGroup(raw, budget = { left: MAX_NODES }, depth = 0) {
  const { composite } = budget;
  const rules = [];
  for (const item of Array.isArray(raw?.rules) ? raw.rules.slice(0, MAX_NODES) : []) {
    if (budget.left <= 0) break;
    const inside = item?.type === 'group';
    if (inside && depth >= MAX_DEPTH) continue;
    budget.left--;
    const rule = !composite ? cleanRule(item) : inside ? cleanGroup(item, budget, depth + 1)
      : item?.type === 'use' && typeof item.filter === 'string' ? { type: 'use', on: true, not: item.not === true, filter: item.filter.slice(0, 16) } : null;
    if (rule) rules.push(rule);
  }
  return { type: 'group', on: raw?.on !== false, not: raw?.not === true, name: typeof raw?.name === 'string' ? raw.name.split(/\s+/).filter(Boolean).join(' ').slice(0, 40) : '',
    join: ['any', 'one'].includes(raw?.join) ? raw.join : 'all', rules };
}
function cleanOwn(raw) {
  const own = [];
  (Array.isArray(raw) ? raw.slice(0, MAX_OWN) : []).forEach((item, i) => {
    const composite = item?.composite === true;
    const filter = { ...cleanGroup(item, { left: MAX_NODES, composite }), composite, id: typeof item?.id === 'string' && /^[a-z0-9]{1,16}$/.test(item.id) ? item.id : `old${i}` };
    if (filter.rules.length && !STANDARD[filter.id] && !own.some((f) => f.id === filter.id)) own.push(filter);
  });
  // one that uses itself in the end can't be worked out
  const round = own.filter((f) => uses(f, f.id, own)).map((f) => f.id);
  return own.filter((f) => !round.includes(f.id));
}
export const cleanFilters = (raw) => ({ standard: allowed(raw?.standard, Object.keys(STANDARD)), own: cleanOwn(raw?.own) });

const oneOf = (...known) => (value) => (known.includes(value) ? value : undefined);
/** The value of a setting, or undefined when it can't be one. */
export const cleanSetting = { gender: oneOf('boy', 'girl', 'both'), reveal: oneOf('after', 'always', 'never'),
  order: oneOf('random', 'popular', 'alphabet', 'smart'), period: oneOf('year', 'ten', 'all'), filters: cleanFilters };
export const cleanNickname = (raw) => (typeof raw === 'string' ? raw.split(/\s+/).filter(Boolean).join(' ').slice(0, 30) : '');
/** [name, vote, at], or null. */
export const cleanAnswer = (raw) => (Array.isArray(raw) && typeof raw[0] === 'string' && raw[0].length <= 60
  && ['yes', 'maybe', 'no', null].includes(raw[1]) && Number.isSafeInteger(raw[2]) ? raw : null);
