// Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
// The administrator's page. The password is only kept here, until the page is closed or reloaded.
const main = document.getElementById('main');
let password = '';

function h(tag, props = {}, ...children) {
  const el = Object.assign(document.createElement(tag), props);
  el.append(...children.flat().filter((c) => c || c === 0));
  return el;
}
const ERRORS = { wrong_password: 'The password is wrong.', slow_down: 'Too many wrong passwords. Wait ten minutes.',
  bad_message: 'Write something, at most 500 characters in each language.', bad_number: 'Choose a whole number from 0 to 100,000.', unknown_group: 'That group is no longer there.', other_version: 'It was deleted by another version of the app and can’t be brought back from here.' };
const day = (at) => new Date(at * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }).replace(/ /g, '\u00a0');
const count = (n, one, many) => `${n.toLocaleString()} ${n === 1 ? one : many}`;

async function ask(body = {}) {
  let res;
  try {
    res = await fetch('/admin/api', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ password, ...body }) });
  } catch { throw new Error('No connection.'); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(ERRORS[data.error] || `Something went wrong (${res.status}).`);
  return data;
}

function login(problem = '') {
  const box = h('input', { type: 'password', required: true, autocomplete: 'current-password' });
  const note = h('p', { role: 'alert' }, problem);
  main.replaceChildren(h('h1', {}, 'Admin'), h('form', { onsubmit: async (e) => {
    e.preventDefault();
    password = box.value;
    try { draw(await ask()); } catch (err) { note.textContent = err.message; box.select(); }
  } }, h('label', {}, 'Admin password', box), h('button', { className: 'btn main' }, 'Continue')), note);
  box.focus();
}

// what stays when the page is drawn again
let tab = 'overview';
let wanted = ''; // part of a Group ID
let order = 'used';
const PAGES = { overview: 'Overview', groups: 'Groups', codes: 'Codes', message: 'Message' };

function draw(data, message = '') {
  const place = main.scrollTop;
  const act = (body, done) => async (e) => {
    const button = e.currentTarget;
    button.disabled = true;
    try { draw(await ask(body), done); } catch (err) { button.disabled = false; alert(err.message); }
  };
  const parts = { overview: () => [people(data), usage(data), namesPart(data.names)], groups: () => groupsPart(data, act),
    codes: () => startParts(data, act), message: () => [messagePart(data.message, act)] };
  main.replaceChildren(h('div', { className: 'head' }, h('h1', {}, 'Admin'), h('button', { type: 'button', className: 'btn', onclick: act({}, '') }, 'Refresh')),
    h('div', { className: 'seg pages', role: 'group', ariaLabel: 'Pages' }, Object.entries(PAGES).map(([key, label]) => h('button', { type: 'button', ariaPressed: key === tab, onclick: () => {
      tab = key;
      draw(data);
      main.scrollTop = 0;
      main.querySelector('.pages [aria-pressed=true]').focus();
    } }, label))),
    h('p', { role: 'status', className: 'said', hidden: !message }, message),
    ...parts[tab]());
  main.scrollTop = place;
  document.getElementById('new-code')?.scrollIntoView({ block: 'center' });
}

const tile = (label, value, more) => h('div', { className: 'tile' }, h('span', { className: 'soft small' }, label), h('b', {}, value), h('span', { className: 'soft small' }, more));
const plain = (n) => n.toLocaleString();
const within = (days) => (at) => at > Date.now() / 1000 - days * 86400;

function people({ groups }) {
  const members = groups.reduce((n, g) => n + g.answers.length, 0);
  return h('section', { id: 'people' }, h('h2', {}, 'Groups'), h('div', { className: 'tiles' },
    tile('Groups', plain(groups.length), `${plain(groups.filter((g) => within(7)(g.created)).length)} new in 7 days`),
    tile('In use', plain(groups.filter((g) => within(7)(g.used)).length), 'opened in the last 7 days'),
    tile('Members', plain(members), groups.length ? `${(members / groups.length).toLocaleString(undefined, { maximumFractionDigits: 1 })} in a group` : '')));
}

// ---------- groups ----------

const answers = (g) => g.answers.reduce((n, x) => n + x, 0);
const ORDERS = { used: ['Last used', (a, b) => b.used - a.used], unused: ['Unused the longest', (a, b) => a.used - b.used], made: ['Newest', (a, b) => b.created - a.created],
  answers: ['Most answers', (a, b) => answers(b) - answers(a)], members: ['Most members', (a, b) => b.answers.length - a.answers.length], bytes: ['Most space', (a, b) => b.bytes - a.bytes] };
const AT_ONCE = 25;

function groupsPart(data, act) {
  const sure = (question, body, done) => (e) => { if (confirm(question)) act(body, done)(e); };
  const button = (label, onclick) => h('button', { type: 'button', className: 'btn', onclick }, label);
  const row = (g) => h('li', {},
    h('div', { className: 'grow' }, h('b', {}, g.code),
      h('p', { className: 'soft small' }, `${count(g.answers.length, 'member', 'members')}, ${count(answers(g), 'answer', 'answers')}, ${size(g.bytes)}`),
      h('p', { className: 'soft small' }, `Used ${day(g.used)} · made ${day(g.created)}`)),
    button('Delete', sure(`Delete group ${g.code} with ${count(g.answers.length, 'member', 'members')}? It can be brought back for ${data.days} days.`, { delete: g.code }, 'The group is deleted.')));
  const gone = (g) => h('li', {},
    h('div', { className: 'grow' }, h('b', {}, g.code), h('p', { className: 'soft small' }, `${count(g.members, 'member', 'members')} · deleted ${day(g.at)}`)),
    h('div', { className: 'acts' }, button('Bring back', act({ restore: g.id }, 'The group is back.')),
      button('Delete for good', sure(`Delete group ${g.code} for good? It can’t be undone.`, { forget: g.id }, 'The group is gone for good.'))));
  const found = h('p', { className: 'soft', role: 'status' });
  const list = h('ul', { className: 'names admin' });
  const deleted = h('div', { id: 'deleted' });
  let shown = AT_ONCE;
  const show = () => {
    const key = wanted.toUpperCase().replace(/[^A-Z0-9]/g, '');
    const match = (g) => g.code.includes(key);
    const hits = data.groups.filter(match).sort(ORDERS[order][1]);
    const old = data.deleted.filter(match);
    found.textContent = key ? `${plain(hits.length)} of ${count(data.groups.length, 'group', 'groups')}${old.length ? `, and ${plain(old.length)} deleted` : ''}` : count(hits.length, 'group', 'groups');
    list.replaceChildren(...hits.slice(0, shown).map(row), ...(hits.length > shown ? [h('li', {}, button(`Show more (${plain(hits.length - shown)})`, () => { shown += AT_ONCE * 4; show(); }))] : []));
    deleted.replaceChildren(...(old.length ? [h('h2', {}, 'Deleted'),
      h('p', { className: 'soft small' }, `Gone for good after ${data.days} days. When a group is brought back, its members go on by themselves the next time they open the app.`),
      h('ul', { className: 'names admin' }, old.map(gone))] : []));
  };
  const search = h('input', { type: 'search', value: wanted, placeholder: 'Such as ABCD2345', autocomplete: 'off', spellcheck: false, oninput: () => { wanted = search.value; shown = AT_ONCE; show(); } });
  const sort = h('select', { onchange: () => { order = sort.value; shown = AT_ONCE; show(); } }, Object.entries(ORDERS).map(([key, [label]]) => h('option', { value: key, selected: key === order }, label)));
  show();
  return [h('section', { id: 'groups' }, h('h2', {}, 'Groups'),
    h('p', { className: 'soft small' }, 'Names, answers and rules are encrypted on the phones and can’t be read here. People find their Group ID at the bottom of their settings.'),
    h('div', { className: 'find' }, h('label', {}, 'Find a Group ID', search), h('label', {}, 'Sort by', sort)), found, list, deleted)];
}

// ---------- the names ----------

const namesPart = ({ count: n, updated, latest, living }) => h('section', { id: 'names' }, h('h2', {}, 'The names'),
  h('p', {}, `${plain(n)} names. ${updated ? `The same as the official list on ${day(Date.parse(updated) / 1000)}. ` : ''}Births until ${latest}${living ? `, people living in ${living}` : ''}.`),
  h('p', { className: 'soft small' }, 'New names come with a new version of the server. The phones then fetch them by themselves, also in the Android app.'));

// ---------- starting groups ----------

function startParts(data, act) {
  const { total, used, held, left } = data.places;
  if (!data.start_codes) return [h('h2', {}, 'Start codes'), h('p', { className: 'soft' }, 'Anyone can start a group here. Set START_CODES=on to require a code.')];
  const places = h('input', { type: 'number', min: 0, max: 100000, step: 1, required: true, value: total });
  const note = h('input', { type: 'text', maxLength: 60, placeholder: 'Optional', autocomplete: 'off' });
  const now = Date.now() / 1000;
  const submit = (body, done) => (e) => { e.preventDefault(); act(body(), done)({ currentTarget: e.submitter ?? e.target.querySelector('button') }); };
  const copy = (label, text) => h('button', { type: 'button', className: 'btn', onclick: async (e) => {
    const button = e.currentTarget;
    try { await navigator.clipboard.writeText(text); button.textContent = 'Copied'; } catch { prompt(label, text); }
  } }, label);
  const link = data.new_start && `${location.origin}/#start=${data.new_start.code}`;
  return [
    h('section', { id: 'early' }, h('h2', {}, 'Early access'),
      h('p', { className: 'soft small' }, 'Anyone can take a free place when they start a group, without a code from you. At most 3 a day from the same address. Set it to 0 to close the signup.'),
      h('p', {}, h('b', {}, `${left.toLocaleString()} of ${total.toLocaleString()} places left.`), ` ${used.toLocaleString()} used, ${held.toLocaleString()} reserved for up to 7 days.`),
      h('form', { className: 'line', onsubmit: submit(() => ({ places: places.valueAsNumber }), 'The number of places is saved.') }, h('label', {}, 'Places', places), h('button', { className: 'btn main' }, 'Save')),
      held ? h('button', { type: 'button', className: 'btn', onclick: (e) => {
        if (confirm(`Cancel ${count(held, 'reserved code', 'reserved codes')}? Whoever got one and hasn’t used it must get another.`)) act({ cancel: 'free' }, 'The reserved places are free again.')(e);
      } }, 'Free the reserved places') : ''),
    h('section', { id: 'starts' }, h('h2', {}, 'Personal start codes'),
      h('p', { className: 'soft small' }, 'Each starts one group, within 30 days. They don’t take a free place. Keep the note short: the server can read it. It isn’t kept which group a code was used for.'),
      h('form', { className: 'line', onsubmit: submit(() => ({ start: note.value }), 'The code is made.') }, h('label', {}, 'Who it is for', note), h('button', { className: 'btn main' }, 'New start code')),
      link ? h('div', { id: 'new-code', className: 'panel' }, h('p', {}, h('b', { className: 'code' }, data.new_start.code)), h('p', { className: 'small' }, link),
        h('p', { className: 'soft small' }, 'Send it now: it is only shown this once.'), copy('Copy the link', link), copy('Copy the code', data.new_start.code)) : '',
      h('ul', { className: 'names admin' }, data.starts.map((c) => h('li', {},
        h('div', { className: 'grow' }, h('b', {}, c.note || 'No note'),
          h('p', { className: 'soft small' }, `Made ${day(c.made)} · ${c.used ? 'used' : c.expires > now ? `unused, works until ${day(c.expires)}` : 'expired'}`)),
        !c.used && c.expires > now ? h('button', { type: 'button', className: 'btn', onclick: (e) => {
          if (confirm(`Cancel the code${c.note ? ` for ${c.note}` : ''}?`)) act({ cancel: c.id }, 'The code is cancelled.')(e);
        } }, 'Cancel') : '')))),
  ];
}

// ---------- traffic and storage ----------

const size = (n) => { // 1000s, as for disks and data plans
  const unit = n < 1e3 ? 0 : n < 1e6 ? 1 : n < 1e9 ? 2 : 3;
  const value = n / 1000 ** unit;
  return `${value.toLocaleString(undefined, { maximumFractionDigits: unit && value < 100 ? 1 : 0 })} ${['B', 'kB', 'MB', 'GB'][unit]}`;
};
const KINDS = { pages: 'The app itself', names: 'The list of names', sync: 'Synchronising', groups: 'Starting, inviting, joining', admin: 'This page', other: 'Unknown addresses' };
const SHOWN = 30;
let measure = 'sent';

function usage(data) {
  const last = Date.parse(`${data.today}T12:00:00Z`);
  const days = Array.from({ length: SHOWN }, (_, i) => new Date(last - (SHOWN - 1 - i) * 86400000).toISOString().slice(0, 10));
  const rows = data.traffic.filter(([at]) => at >= days[0]).map(([at, kind, requests, received, sent, failed]) => ({ at, kind, requests, received, sent, failed }));
  const sum = (key, where = () => true) => rows.filter(where).reduce((n, x) => n + x[key], 0);
  const stored = new Map(data.sizes.map(([at, bytes, groups]) => [at, { bytes, groups }]));
  const MEASURES = { sent: ['Sent', size, (d) => sum('sent', (x) => x.at === d)], received: ['Received', size, (d) => sum('received', (x) => x.at === d)],
    requests: ['Requests', plain, (d) => sum('requests', (x) => x.at === d)], groups: ['Groups', plain, (d) => stored.get(d)?.groups ?? null], stored: ['Database', size, (d) => stored.get(d)?.bytes ?? null] };
  const today = (x) => x.at === data.today;
  const failed = sum('failed');
  const holder = h('div', {});
  const show = () => { const [label, format, value] = MEASURES[measure]; holder.replaceChildren(chart(label, days, days.map(value), format)); };
  const cells = (tag, list) => h('tr', {}, list.map((x, i) => h(i ? tag : 'th', i ? {} : { scope: tag === 'th' ? 'col' : 'row' }, x)));
  const table = (head, body) => h('div', { className: 'wide' }, h('table', {}, h('thead', {}, cells('th', head)), h('tbody', {}, body.map((x) => cells('td', x)))));
  const el = h('section', { id: 'usage' }, h('h2', {}, 'Traffic and storage'),
    h('div', { className: 'tiles' },
      tile('Sent today', size(sum('sent', today)), `${size(sum('sent'))} in 30 days`),
      tile('Received today', size(sum('received', today)), `${size(sum('received'))} in 30 days`),
      tile('Requests today', plain(sum('requests', today)), `${plain(sum('requests'))} in 30 days`),
      tile('Database', size(data.bytes), `${data.bytes < data.most / 100 ? 'less than 1' : Math.round(data.bytes / data.most * 100)}% of its limit of ${size(data.most)}`),
      tile('Old copies and deleted groups', size(data.copies), 'deleted by themselves in time'),
      tile('Free on the disk', size(data.disk), 'shared with everything else on it')),
    data.bytes > data.most * 0.8 ? h('p', { role: 'alert' }, '⚠ The database is almost full. At its limit no new groups can be started. Delete groups, or raise MAX_DATABASE_MB.') : '',
    failed ? h('p', { role: 'alert' }, `⚠ ${count(failed, 'request', 'requests')} failed on the server in the last 30 days. The server’s log says why.`) : '',
    h('div', { className: 'seg four', role: 'group', ariaLabel: 'What the chart shows' }, Object.entries(MEASURES).filter(([key]) => key !== 'received').map(([key, [label]]) => h('button', { type: 'button', ariaPressed: key === measure, onclick: (e) => {
      measure = key;
      for (const b of e.currentTarget.parentNode.children) b.ariaPressed = b === e.currentTarget;
      show();
    } }, label))),
    holder,
    h('details', {}, h('summary', {}, 'What it was for, last 30 days'), table(['', 'Requests', 'Received', 'Sent'], Object.entries(KINDS).map(([kind, label]) => {
      const mine = (x) => x.kind === kind;
      return [label, plain(sum('requests', mine)), size(sum('received', mine)), size(sum('sent', mine))];
    }))),
    h('details', {}, h('summary', {}, 'Day by day'), table(['', ...Object.values(MEASURES).map(([label]) => label)], days.toReversed().map((d) => [short(d), ...Object.values(MEASURES).map(([, format, value]) => (value(d) === null ? '–' : format(value(d))))]))),
    h('p', { className: 'soft small' }, 'Counted by the app itself, as sums per day and never per person. Contents only, compressed as they are sent. What a proxy in front answers by itself isn’t included.'));
  show();
  return el;
}
const short = (d) => new Date(`${d}T12:00:00Z`).toLocaleDateString(undefined, { day: 'numeric', month: 'short', timeZone: 'UTC' }).replace(/ /g, '\u00a0');

/** One column a day. Pointing at one, or the arrow keys, tells its number. */
function chart(label, days, values, format) {
  const top = Math.max(...values, 0);
  const peak = values.indexOf(top);
  const note = h('p', { className: 'small', ariaLive: 'polite' });
  const bars = values.map((v) => {
    const bar = h('i', {});
    bar.style.height = top && v ? `${Math.max(v / top * 100, 1.5)}%` : '0';
    return h('span', {}, bar);
  });
  let at = -1;
  const pick = (i) => {
    at = Math.max(-1, Math.min(days.length - 1, i));
    bars.forEach((b, n) => b.classList.toggle('on', n === at));
    note.textContent = at < 0 ? (top ? `Most: ${format(top)} on ${short(days[peak])}` : 'Nothing yet') : `${short(days[at])}: ${values[at] === null ? 'not measured' : format(values[at])}`;
  };
  const plot = h('div', { className: 'plot', tabIndex: 0, role: 'group', ariaLabel: `${label} per day, last ${days.length} days. Use the arrow keys.`,
    onpointermove: (e) => { const box = plot.getBoundingClientRect(); pick(Math.floor((e.clientX - box.left) / box.width * days.length)); }, onpointerleave: () => pick(-1), onblur: () => pick(-1),
    onkeydown: (e) => { const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (step) { e.preventDefault(); pick(at < 0 ? days.length - 1 : Math.max(0, at + step)); } } }, bars);
  pick(-1);
  return h('div', { className: 'chart' }, note, plot, h('div', { className: 'axis soft small' }, h('span', {}, short(days[0])), h('span', {}, short(days.at(-1)))));
}

/** One message at a time, shown in the app until each person taps it away. */
function messagePart(now, act) {
  const box = (lang) => h('textarea', { rows: 3, maxLength: 500, lang, value: now?.[lang] || '' });
  const da = box('da'); const en = box('en');
  return h('section', {}, h('h2', {}, 'Message to everyone'),
    h('p', { className: 'soft small' }, now ? `Shown since ${day(now.at)}, until each person taps OK. People who join later see it too, so take it away when it is no longer true.`
      : 'Shown in the app the next time each phone synchronises, until the person taps OK. With only one language, everyone sees that one.'),
    h('label', {}, 'Danish', da), h('label', {}, 'English', en),
    h('button', { type: 'button', className: 'btn main', onclick: (e) => {
      if (confirm('Show this to everyone in every group?')) act({ message: { da: da.value, en: en.value } }, 'The message is out.')(e);
    } }, now ? 'Replace the message' : 'Send the message'),
    now ? h('button', { type: 'button', className: 'btn', onclick: act({ message: null }, 'The message is gone.') }, 'Take it away') : '');
}

login();
