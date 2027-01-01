"""web/logic.js on a handful of made-up names, run in Chrome since that is where it lives."""
import json
from common import *
from playwright.sync_api import sync_playwright
series=lambda before,ten,latest:','.join(map(str,[before]*10+[ten]*9+[latest]))
ROWS=[('Aksel','M','hebrew,nordic','Axel',series(5,200,300),''),('Alma','F','','','',series(10,300,400)),('André','M','','',series(20,10,3),''),('Bo','M','','','','','norse'),
      ('Karl-Emil','M','','',series(0,10,15),''),('Kim','U','','',series(50,5,0),series(3,0,4)),('Oscar','M','','',series(100,400,500),'')]
NAMES='\n'.join([json.dumps({'format':1,'version':'x','first':2006,'latest':2025}),*('\t'.join(r) for r in ROWS)])
JS=r"""async (NAMES) => {
const L = await import('/logic.js'); const out = []; const same = (got, want, m) => { const [a, b] = [got, want].map((x) => JSON.stringify(x)); out.push([a === b, m + (a === b ? '' : `: ${a} WANTED ${b}`)]); };
const near = (got, want, by, m) => out.push([Math.abs(got - want) <= by, `${m}: ${got.toFixed(3)}`]);
const names = L.parseNames(NAMES);
const make = (votes = {}, more = {}) => { let i = 0; const g = { names, me: 1, gender: 'boy', reveal: 'after', filters: { standard: [], own: [] }, members: [{ id: 1, nickname: 'Ann', order: 'random', period: 'year' }, { id: 2, nickname: 'Ben', order: 'random', period: 'year' }], votes: new Map(), log: new Map(), ...more };
  for (const [who, list] of Object.entries(votes)) { g.votes.set(Number(who), new Map(Object.entries(list).map(([n, vote]) => [n, { vote, at: ++i * 1000 }]))); for (const [n, v] of g.votes.get(Number(who))) g.log.set(n, [...(g.log.get(n) || []), { id: `${who}${n}`, member: Number(who), name: n, ...v }]); }
  return g; };
const rule = (type, v = {}) => ({ type, on: true, not: false, ...(type === 'births' ? { min: null, max: null, span: 1, count: 'total' } : type === 'length' ? { min: null, max: null } : {}), ...v });
const group = (join, ...rules) => ({ ...L.newGroup(rules), join });
const left = (own, gender = 'boy', standard = []) => { const g = make({}, { gender, filters: { standard, own } }); return L.search(g, { filtered: true }).names.map((n) => n.name); };
const one = (type, v, gender) => left([group('all', rule(type, v))], gender);
const BOYS = ['Aksel', 'André', 'Bo', 'Karl-Emil', 'Kim', 'Oscar']; const but = (...x) => BOYS.filter((n) => !x.includes(n));

same(left([]), BOYS, 'boys and unisex'); same(left([], 'girl'), ['Alma', 'Kim'], 'girls and unisex');
same(one('length', { min: 5, max: 5 }), ['Aksel', 'André', 'Oscar'], 'length'); same(one('starts', { text: 'K, o' }), ['Karl-Emil', 'Kim', 'Oscar'], 'starts'); same(one('ends', { text: 'el' }), ['Aksel'], 'ends');
same(one('contains', { text: 'a i', not: true }), ['Bo'], 'contains neither'); same(one('unisex'), ['Kim'], 'unisex'); same(one('accents'), ['André'], 'accents'); same(one('double'), ['Karl-Emil'], 'double'); same(one('origin', { origins: ['nordic', 'greek'] }), ['Aksel'], 'origin'); same(one('theme', { themes: ['norse', 'bible'] }), ['Bo'], 'theme'); same(one('theme', { themes: ['bible'] }), [], 'no such theme');
same(one('births', { min: 3 }), ['Aksel', 'André', 'Karl-Emil', 'Oscar'], 'births'); same(one('births', { min: 40, max: 50, span: 10 }), ['Kim'], 'births in ten years'); same(one('births', { min: 3, span: 10, count: 'every' }).includes('Kim'), false, 'every year'); same(one('births', { min: 3, span: 10, count: 'some' }).includes('Kim'), true, 'some year');
same(one('births', { max: 10, span: 20, count: 'every' }), ['Bo'], 'at most, every year'); same(one('births', { min: 579, max: 579, span: 1000 }, 'both').includes('Kim'), true, 'both sexes added');
for (const [key, hidden] of Object.entries({ rare: ['Bo'], current: ['Bo', 'Kim'], common: ['Oscar', 'Aksel'], short: ['Karl-Emil'], nordic: but('Aksel'), double: ['Karl-Emil'], accents: ['André'], unisex: ['Kim'] })) same(left([], 'boy', [key]), but(...hidden), `ready-made: ${key}`);
const k = rule('starts', { text: 'k' });
for (const idle of [rule('starts', { text: 'x', on: false }), rule('starts', { text: ' , ' }), rule('births'), rule('length'), rule('origin', { origins: [] }), group('all'), group('all', group('any')), { ...group('all', rule('births')), not: true }, rule('from-a-newer-app', { x: 1 })]) same(['all', 'any', 'one'].map((j) => left([group(j, k, idle)]).join()), Array(3).fill('Karl-Emil,Kim'), `takes no part: ${idle.type}`);

// random trees against plain sets
let seed = 7; const rnd = () => { seed = (Math.imul(seed, 1103515245) + 12345) >>> 0; return (seed >>> 8) / 2 ** 24; };
const leaves = [rule('length', { min: 0, max: 3 }), rule('length', { min: 5, max: 9 }), rule('starts', { text: 'a' }), k, rule('contains', { text: 'r' }), rule('ends', { text: 'l, o' }), rule('births', { min: 3 }), rule('unisex'), rule('accents'), rule('double')]; const alone = leaves.map((l) => left([group('all', l)]));
const build = (depth) => { const not = rnd() < 0.3; let node; let fit; if (!depth || rnd() < 0.3) { const i = Math.floor(rnd() * leaves.length); node = { ...leaves[i] }; fit = alone[i]; } else { const parts = Array.from({ length: 1 + Math.floor(rnd() * 3) }, () => build(depth - 1)); const join = ['all', 'any', 'one'][Math.floor(rnd() * 3)]; node = group(join, ...parts.map((p) => p[0])); fit = BOYS.filter((n) => { const h = parts.filter((p) => p[1].includes(n)).length; return join === 'all' ? h === parts.length : join === 'any' ? h > 0 : h === 1; }); } node.not = not; return [node, not ? BOYS.filter((n) => !fit.includes(n)) : fit]; };
const kinds = new Set(); let wrong = 0; for (let i = 0; i < 500; i++) { const [node, fit] = build(4); if (left([{ ...group('all', node) }]).join() !== fit.join()) wrong++; kinds.add(fit.join()); }
same([wrong, kinds.size > 25], [0, true], '500 random nested expressions');

// expressions as text
const called = [['a', 'C1'], ['b', 'C2'], ['c', 'Kun korte navne'], ['d', 'Kun korte'], ['e', 'salt og peber'], ['f', 'C1'], ['g', 'x (y) "z"'], [false, 'Mig selv'], ['h', 'Ørn']].map(([id, name]) => ({ id, name }));
const W = { and: 'OG', or: 'ELLER', not: 'IKKE', one: 'præcis ét af' };
const show = (n) => (n.not ? '!' : '') + (n.type === 'use' ? n.filter : `${{ all: '&', any: '|', one: '1' }[n.join]}(${n.rules.map(show).join(' ')})`);
const read = (text) => { try { return show({ type: 'group', ...L.readExpression(text, called) }); } catch (e) { if (e.what === undefined) throw e; return `${e.message}: ${e.what}`; } };
for (const [text, want] of [['((C1 AND C2) OR (Ørn OR (C1 #2 AND Kun korte navne)))', '|(&(a b) |(h &(f c)))'], ['c1 og c2 eller ørn', '|(&(a b) h)'], ['C1 | C2 & !Ørn', '|(a &(b !h))'], ['C1|C2&&Ørn', '|(a &(b h))'], ['ikke (C1 eller C2)', '&(!|(a b))'],
  ['NOT NOT C1', '&(a)'], ['  ((C1))  ', '&(a)'], ['C1\n OG\tC2', '&(a b)'], ['kun korte og Kun Korte Navne', '&(d c)'], ['"salt og peber" ELLER »C1«', '|(e a)'], ['“x (y) "z"” OG C1', '&(g a)'], ['præcis ét af (C1 eller C2 og Ørn eller Kun korte)', '1(a &(b h) d)'], ['præcis ét af (C1, C2)', 'operator: , C2'], ['C1, C2', 'operator: , C2'], ['exactly one of (C1 | C2 or Ørn)', '1(a b h)'], ['ikke præcis et af (C1 eller C2)', '&(!1(a b))'], ['', '&()'],
  ['C1 OG', 'missing: C1 OG'], ['OG C1', 'missing: OG'], ['C1 OG ELLER C2', 'missing: C1 OG ELLER'], ['()', 'missing: ('], ['(C1 OG C2', 'unclosed: (C1 OG C2'], ['C1)', 'unopened: C1)'], ['C1 C2', 'operator: C2'], ['(C1 C2)', 'operator: C2'], ['C1 OG Hest', 'unknown: Hest'], ['C12', 'unknown: C12'], ['salt og peber', 'unknown: salt'], ['C1 OG mig selv', 'loop: Mig selv'], ['ikke', 'missing: ikke'], ['præcis ét af C1', 'one: præcis ét af C1'],
  ['('.repeat(40) + 'C1' + ')'.repeat(40), 'big: '], [Array(70).fill('C1').join(' OG '), 'big: '], ['<img src=x>', 'unknown: <img src=x>']]) if (want !== null) same(read(text), want, `reads ${text.slice(0, 50)}`);
{ let odd = 0; let deep = 0; const pick = () => called.filter((x) => x.id)[Math.floor(rnd() * 8)].id;
  const tree = (d) => (!d || rnd() < 0.35 ? { type: 'use', on: true, not: rnd() < 0.3, filter: pick() } : { ...L.newGroup(Array.from({ length: 2 + Math.floor(rnd() * 2) }, () => tree(d - 1))), not: rnd() < 0.3, join: ['all', 'any', 'one'][Math.floor(rnd() * 3)] });
  for (let i = 0; i < 400; i++) { const root = { ...L.newGroup([tree(2), tree(2)]), join: ['all', 'any', 'one'][i % 3] }; const text = L.writeExpression(root, called, W); if (read(text) !== show(root)) { odd++; if (odd < 3) out.push([false, `${text} -> ${read(text)} WANTED ${show(root)}`]); } deep = Math.max(deep, text.length); }
  same([odd, deep > 80], [0, true], '400 expressions survive being written and read again'); }
for (const junk of ['"', '""', '"C1', '!', '&', ',', '(,)', 'C1,C2', '((((', ')(', 'C1 #', '\u0000', '😀 og C1', 'præcis ét af ()', 'præcis ét af (C1']) same(/^(missing|unknown|unclosed|unopened|operator|one|big|loop): |^&\(a\)$/.test(read(junk)), true, `says what is wrong with ${JSON.stringify(junk)}`);

const offers = (before) => { const x = L.suggest(before, called, W); return x && [before.slice(x.from), x.exact, ...x.items]; };
for (const [before, want] of [['', null], ['k', ['k', false, 'Kun korte navne', 'Kun korte']], ['C2 OG kun korte n', ['kun korte n', false, 'Kun korte navne']], ['(nav', ['nav', false, 'Kun korte navne']], ['ør', ['ør', false, 'Ørn']], ['salt', ['salt', false, '"salt og peber"']], ['"salt o', ['"salt o', false, '"salt og peber"']],
  ['C2 o', ['o', false, 'OG']], ['C2 e', ['e', false, 'ELLER']], ['C2', null], ['C2 ', null], ['C2 OG', null], ['C2 or', null], ['C2 OG i', ['i', false, 'IKKE']], ['præ', ['præ', false, 'præcis ét af (']], ['C2 OG pr', ['pr', false, 'præcis ét af (']], ['præcis ét af (C2 eller ø', ['ø', false, 'Ørn']], ['C1', ['C1', true, 'C1 #2']], ['mig', null], ['C2 ør', null], ['hest', null], ['kun korte', ['kun korte', true, 'Kun korte navne']]]) same(offers(before), want, `suggests after ${before}`);

// filters made of other filters
const use = (filter, not = false) => ({ type: 'use', on: true, not, filter }); const own = (id, composite, join, ...rules) => ({ ...group(join, ...rules), id, composite });
const off = (f) => ({ ...f, on: false }); const A = own('a', false, 'all', k); const B = own('b', false, 'any', rule('ends', { text: 'o' }), rule('ends', { text: 'r' }));
const C = own('c', true, 'any', use('a'), group('all', use('b'), use('short')));
same(left([off(A), off(B), C]), ['Bo', 'Karl-Emil', 'Kim', 'Oscar'], 'a or (b and short), of filters that are off themselves'); same(left([off(A), off(B), off(C), own('d', true, 'all', use('c'), use('a', true))]), ['Bo', 'Oscar'], 'on top of another one');
same(left([own('d', true, 'all', use('gone'), use('short'))]), left([], 'boy', ['short']), 'one that is missing takes no part');
const clean = (...o) => L.cleanFilters({ own: o }).own; same(clean(A, B, C), [A, B, C].map((f) => JSON.parse(JSON.stringify(f))).map((f) => clean(f)[0]), 'kept when checked'); same(clean(C)[0].rules[1].rules.map((r) => r.filter), ['b', 'short'], 'with what they use');
same(clean(own('x', false, 'all', k, group('all', k), use('a')))[0].rules.length, 1, 'no parentheses or other filters in a simple one'); same(clean(own('x', true, 'all', k, use('a')))[0].rules, [use('a')].map(({ type, on, not, filter }) => ({ type, on, not, filter })), 'and no conditions in a composite one');
same(clean(A, own('p', true, 'all', use('q')), own('q', true, 'all', group('any', use('p'), use('a'))), own('s', true, 'all', use('s'))).map((f) => f.id), ['a'], 'none that use themselves'); same(clean(A, A).length, 1, 'no id twice'); same(clean({ ...A, id: undefined }, { ...A, id: 'short' })[0].id, 'old0', 'one without an id gets one');
same([L.uses(C, 'short', [A, B, C]), L.uses(own('d', true, 'all', use('c')), 'b', [A, B, C]), L.uses(A, 'b', [A, B, C])], [true, true, false], 'who uses whom');
const g5 = make({ 2: { Aksel: 'no' } }); same(L.draft(g5, { filter: group('all', rule('births', { min: 3 }), group('all', rule('starts', { text: 'a' }), rule('ends', { text: '' }))) }).each, [1, 3, 1, 1, null], 'counts while making a filter');
g5.filters = { standard: ['double'], own: [{ ...group('all', rule('unisex')), on: false }] }; const c = L.count(g5); same([c.remaining, c.standard.double, c.own], [4, 1, [4]], 'counts on the rules page');

// cards
const cards = (g, body) => L.next(g, body).cards.map((x) => x.name);
same(cards(make({ 2: { Bo: 'no' } })).slice().sort(), but('Bo'), 'a no hides the name for all'); same(cards(make({ 1: { Bo: 'yes', Kim: 'maybe' } })).slice().sort(), but('Bo', 'Kim'), 'my own answers are gone');
for (const order of ['random', 'popular', 'alphabet', 'smart']) { const g = make({ 1: { Bo: 'yes' }, 2: { Kim: 'yes' } }); g.members[0].order = order; same(cards(g).slice().sort(), but('Bo'), `every name comes in ${order}`); }
const alone1 = make(); alone1.members.pop(); alone1.members[0].order = 'popular'; { const draws = (period) => Array.from({ length: 4000 }, (_, i) => { const g = make({}, { me: i + 1 }); g.members = [{ id: i + 1, nickname: 'x', order: 'popular', period }]; return cards(g); }); const first = (d, n) => d.filter((x) => x[0] === n).length / d.length;
  const year = draws('year'); near(first(year, 'Oscar'), 500 / 818.2, 0.03, 'popular: chance to come first follows the births'); near(first(year, 'Aksel'), 300 / 818.2, 0.03, 'popular: also for the second'); near(first(year, 'Karl-Emil'), 15 / 818.2, 0.01, 'popular: and a small name'); same([new Set(year.map((x) => x.length)).size, year[0].length], [1, 6], 'popular: every name comes in the end'); const whole = draws('all'); near(first(whole, 'Kim'), 545 / (5100 + 2150 + 545 + 293 + 105 + 12), 0.02, 'popular since the start'); } alone1.members[0].order = 'alphabet'; same(cards(alone1), BOYS, 'alphabetical');
const gaps = Array.from({ length: 4000 }, () => L.mix(Array.from({ length: 200 }, (_, i) => i), [['x', 1]], [], 0, 200, Math.random).indexOf('x')); for (const [w, ch] of [[0, 0.05], [6, 0.14], [12, 0.23]]) near(gaps.filter((x) => x === w).length / gaps.filter((x) => x >= w).length, ch, 0.05, `chance after ${w}`);
near(Array.from({ length: 2000 }, () => L.mix([], [['yes', 3], ['maybe', 1]], [], 0, 12, Math.random)[0]).filter((x) => x === 'yes').length / 2000, 0.75, 0.05, 'yes before maybe'); same(L.mix([1], ['a', 'b'].map((x) => [x, 1]), [8, 9], 0, 9, () => 0.99).slice(-2), [8, 9], 'the parts of others come last');

// splitting the work: a big list, everyone offline
const big = (n, extra = '') => L.parseNames([JSON.stringify({ version: String(n) + extra, first: 2006, latest: 2025 }), ...Array.from({ length: n }, (_, i) => `N${i.toString(36)}${extra}\tM\t\t\t${i % 5 ? '' : Array(20).fill(i % 97).join()}\t`)].join('\n'));
const run = (g, size) => { const got = []; while (got.length < size) { const next = cards(g, {}); if (!next.length) break; for (const n of next) { got.push(n); if (!g.votes.has(g.me)) g.votes.set(g.me, new Map()); g.votes.get(g.me).set(n, { vote: 'no', at: got.length }); } } return got; };
for (const orders of [['random', 'random'], ['popular', 'popular'], ['alphabet', 'alphabet'], ['popular', 'random'], ['smart', 'alphabet']]) {
  const names2 = big(600); const phones = [1, 2].map((me) => { const g = make({}, { names: names2, me }); g.members.forEach((m, i) => { m.order = orders[i]; }); return g; });
  const parts = [1, 2].map((id) => names2.list.filter((n) => L.firstReader(n, phones[0].members) === id).length); const half = Math.min(...parts); const [x, y] = phones.map((g) => run(g, half - half % 12)); same([new Set([...x, ...y]).size, Math.abs(parts[0] - 300) < 45], [x.length + y.length, true], `offline, ${orders.join(' and ')}: nothing twice in ${x.length + y.length} of 600`);
  const [x2, y2] = phones.map((g, i) => run(g, 600 - [x, y][i].length)); same([new Set([...x, ...x2]).size, new Set([...y, ...y2]).size], [600, 600], 'and in the end each could see all');
}
const nn = big(900).list; const two = [{ id: 1 }, { id: 2 }]; const three = [...two, { id: 3 }]; const moved = nn.filter((n) => L.firstReader(n, two) !== L.firstReader(n, three)); same([moved.every((n) => L.firstReader(n, three) === 3), Math.abs(moved.length - 300) < 60], [true, true], 'a third member takes a part from each, and nothing else moves');
{ const names3 = big(600); const g = make({}, { names: names3 }); g.members.forEach((m) => { m.order = 'popular'; }); const b = make({}, { names: names3, me: 2 }); b.members.forEach((m) => { m.order = 'popular'; }); const mine = run(g, 288); const his = run(b, 96); const extra = run(g, 100); const later = run(b, 100); same(extra.filter((n) => later.includes(n)).length, 0, 'when one is through early, it takes the far end of the other part'); }
const styles = L.parseNames([JSON.stringify({ version: 's', first: 1, latest: 1 }), ...['ba', 'do', 'ke', 'li', 'mu', 'no', 'ra', 'su', 'ti', 've'].flatMap((a, _, all) => all.flatMap((b) => ['a', 'o', 'sen', 'lin', 'rik'].map((e) => `${a}${b}${e}\tM\t\t\t\t`)))].join('\n'));
{ const g = make({ 1: {} }, { names: styles }); for (let i = 0; i < 80; i++) { const n = styles.list[Math.floor(rnd() * 500)].name; g.votes.get(1).set(n, { vote: n.endsWith('lin') ? 'yes' : 'no', at: i }); } const pool = styles.list.filter((n) => !g.votes.get(1).has(n.name)); const learned = L.learn(g); const got = Array.from({ length: 50 }, () => L.smart(pool, learned, 12, Math.random)).flat(); const share = got.filter((n) => n.name.endsWith('lin')).length / got.length; same([share > 0.4, share < 0.9], [true, true], `smart learns a style but keeps variety: ${share.toFixed(2)}`); same(L.smart(names.list, L.learn(make()), 12, Math.random).length, 7, 'smart without answers'); }

// lists and who sees what
const kinds2 = (g) => { const l = L.lists(g); return ['matches', 'possible', 'yes', 'maybe', 'no', 'others', 'gone'].map((x) => l[x].map((y) => y.name).join()).join('|') + `|${l.waiting}`; };
const v = { 1: { Bo: 'yes', Kim: 'yes', Oscar: 'yes', Aksel: 'maybe' }, 2: { Bo: 'yes', Kim: 'maybe', Oscar: 'no', André: 'yes', 'Karl-Emil': 'no' } };
same(kinds2(make(v)), 'Bo|Kim||Aksel|Karl-Emil,Oscar|||1', 'lists, answers after answering'); same(kinds2(make(v, { reveal: 'always' })), 'Bo|Kim||Aksel|Karl-Emil,Oscar|André||1', 'lists, always'); same(kinds2(make(v, { reveal: 'never' })), 'Bo|Kim||Aksel|Oscar|||0', 'lists, never');
same([L.isMatch(make(v), 'Bo'), L.isMatch(make(v), 'Kim'), L.isMatch(make({ 1: { Bo: 'yes' } }, { members: make().members.slice(0, 1) }), 'Bo')], [true, false, false], 'matches'); same(L.lists(make({ 1: { Bo: 'maybe' }, 2: { Bo: 'maybe' } })).possible.length, 1, 'two maybes are no match');
const seen2 = (g, name) => [L.history(g, { name }).history.map((e) => e.nickname).join(), L.search(g, { text: name }).names[0].answers.map((a) => a.id).join()]; same(['after', 'always', 'never'].map((reveal) => ['André', 'Bo', 'Karl-Emil'].map((n) => seen2(make(v, { reveal }), n))), [[['', ''], ['Ann,Ben', '1,2'], ['Ben', '2']], [['Ben', '2'], ['Ann,Ben', '1,2'], ['Ben', '2']], [['', ''], ['Ann', '1'], ['', '']]], 'whose answers show');
same(cards(make(v, { reveal: 'always' })).length && L.next(make(v, { reveal: 'always' })).cards[0].answers.map((a) => [a.id, a.vote]), [[2, 'yes']], 'cards show answers when always');
const s = (b) => L.search(make({ 1: { Kim: 'yes' }, 2: { Bo: 'no' } }), b); same([s({ text: ' ANDRE ' }).names[0].name, s({ text: 'k' }).names.map((n) => n.name), s({ open: true }).total, s({}).letters], ['André', ['Karl-Emil', 'Kim', 'Aksel'], 4, { A: 0, B: 2, K: 3, O: 5 }], 'search'); same(['kim', 'alma', 'bo', 'zz'].map((text) => s({ text }).exact), ['U', 'F', 'M', ''], 'exact'); same(['Åse', 'Émile', 'Özil', 'Þór'].map(L.fold), ['åse', 'emile', 'øzil', 'thor'], 'fold');
const p = (g) => { const x = L.progress(g, {}, 90000); return [x.all, x.mine].map((q) => [q.total, q.agreed, q.ruled_out, q.partly, q.untouched, q.my_left]); }; same(p(make({ 1: { Bo: 'no', Oscar: 'yes', Kim: 'yes' }, 2: { Oscar: 'maybe' } }, { filters: { standard: [], own: [group('all', rule('length', { max: 3 }))] } })), [[6, 1, 1, 1, 3, 3], [2, 0, 1, 1, 0, 0]], 'progress');
{ const names4 = big(1000); const now = 1.7e12; const g = make({ 1: {} }, { names: names4 }); g.members.pop(); for (let d = 0; d < 10; d++) for (let i = 0; i < 40; i++) g.votes.get(1).set(names4.list[d * 40 + i].name, { vote: 'no', at: now - d * 864e5 - 60000 - i * 4000 }); const x = L.progress(g, {}, now); same([x.pace, Math.round(x.all.per_day), x.all.my_left, x.all.days.reduce((a, b) => a + b[1], 0)], [4, 40, 600, 400], 'speed'); }
same(L.info(make(), { name: 'Kim' }).ranks, { M: [...Array(10).fill(2), ...Array(9).fill(5), null], F: [...Array(10).fill(2), ...Array(9).fill(null), 2] }, 'ranks'); same(L.scale(make(), { span: 10, count: 'every' }).ranks[0].births, 400, 'scale');

// a new list of names: Bo is gone, Ib is new, Kim is now only for girls
const next2 = L.parseNames([...NAMES.split('\n').filter((l) => !l.startsWith('Bo\t')).map((l) => l.replace('Kim\tU', 'Kim\tF')), 'Ib\tM\t\t\t\t'].join('\n')); const g9 = make({ 1: { Bo: 'yes', Kim: 'yes', Oscar: 'yes' }, 2: { Bo: 'yes', Oscar: 'yes' } }); same(L.changes(g9, next2), { added: 1, removed: 1, lost: 1 }, 'what a new list changes'); g9.names = next2;
same([kinds2(g9), cards(g9).slice().sort()], ['Oscar||||||Bo|0', ['Aksel', 'André', 'Ib', 'Karl-Emil']], 'answers survive, new names come, gone names are set aside'); g9.names = names; same(kinds2(g9), 'Oscar,Bo||Kim|||||0'.replace('Oscar,Bo', L.lists(g9).matches.map((x) => x.name).join()), 'and count again if the name returns'); same(L.lists(g9).matches.length, 2, 'both are matches again');
return out; }"""
names=read(server.Names(P/'data'));srv=serve(names)
with sync_playwright() as p:
    b=chrome(p);g=phone(b,locale="da-DK");g.goto(srv.url);g.wait_for_selector('.logo')
    for good,m in g.evaluate(JS,NAMES): check(good,m)
    # speed with all names, on this computer
    code=start(g,srv.url);ms=g.evaluate("import('/store.js').then(async s=>{const t=performance.now();for(let i=0;i<10;i++) await s.api('next',{skip:[]});return (performance.now()-t)/10})");print(f'choosing 12 cards among all names: {ms:.0f} ms')
    b.close()
print('ERRORS',errs)
