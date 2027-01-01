// Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
// The group on this phone: kept in IndexedDB, worked on in memory, and synchronised with the server
// when there is a connection. An answer is saved here before anything is sent, and nothing here is
// ever deleted because of what the server says, only when you leave the group yourself.
import * as logic from './logic.js';

const PROTOCOL = 1; // of /api/sync; raise it together with the server's
const BACKUP = 1; // format of the backup file
const EVERY = 30000; // ms between looks at the server while the app is open
const SOON = 1000; // ms from an answer until it is sent, so that quick ones go together
const AT_ONCE = 500; // answers in one request

// Each step brings the phone's database from one version to the next. Never change a step that has
// been released; add one.
const STEPS = [
  (db) => { db.createObjectStore('kv'); db.createObjectStore('answers', { keyPath: ['member', 'id'] }); },
];

let db = null; // null when the browser won't let us keep anything
let session = null; // {me, code, state, digest, since, last, lost, synced}; state is as the server sent it
let pending = {}; // settings changed here and not yet accepted: {key: [value, at]}
// every: minutes between automatic synchronisations, 0 at once, null never. names: when it is not 0,
// synchronise after that many answered names instead, and when the app is opened.
let options = { every: 0, names: 0, wifi: false };
let opened = true; // the app was opened, or came back into view, and hasn't synchronised since
let names = null;
let texts = null; // Map: name -> {language: [text, link]}
let more = null; // Map: name -> {figures, people}
let log = new Map(); // name -> [{id, member, name, vote, at, sent}]
let votes = new Map(); // member -> Map: name -> {vote, at, id}
let ids = new Set();
let skew = 0; // the server's clock minus ours
const status = { waiting: 0, answered: 0, busy: false, error: null, saved: true };
const events = new EventTarget();

export const on = (type, listener) => events.addEventListener(type, (e) => listener(e.detail));
const emit = (type, detail) => events.dispatchEvent(new CustomEvent(type, { detail }));

// ---------- the phone's database ----------

function openDb() {
  return new Promise((resolve) => {
    let request;
    try { request = indexedDB.open('faellesnavn', STEPS.length); } catch { resolve(null); return; }
    request.onupgradeneeded = (e) => STEPS.slice(e.oldVersion).forEach((step) => step(request.result, request.transaction));
    request.onsuccess = () => {
      // a newer app in another tab needs the database to itself
      request.result.onversionchange = () => { request.result.close(); location.reload(); };
      resolve(request.result);
    };
    request.onerror = () => resolve(null);
  });
}

/** Writes in one go: all of it or nothing. kv: {key: value}, undefined deletes. */
function write({ kv = {}, answers = [], clear = false }) {
  if (!db) return Promise.resolve(false);
  return new Promise((resolve) => {
    const done = (saved) => { status.saved = saved; if (!saved) emit('status'); resolve(saved); };
    try {
      const tx = db.transaction(['kv', 'answers'], 'readwrite', { durability: 'strict' });
      if (clear) tx.objectStore('answers').clear();
      for (const [key, value] of Object.entries(kv)) value === undefined ? tx.objectStore('kv').delete(key) : tx.objectStore('kv').put(value, key);
      for (const answer of answers) tx.objectStore('answers').put(answer);
      tx.oncomplete = () => done(true);
      tx.onabort = () => done(false);
    } catch { done(false); }
  });
}
const all = (store, method = 'getAll') => new Promise((resolve, reject) => {
  const request = db.transaction(store).objectStore(store)[method]();
  request.onsuccess = () => resolve(request.result);
  request.onerror = () => reject(request.error);
});

/** Reads everything back when the app starts. True when there is a group here. */
export async function load() {
  db ??= await openDb();
  if (db) {
    const [keys, values, answers] = await Promise.all([all('kv', 'getAllKeys'), all('kv'), all('answers')]);
    const kv = Object.fromEntries(keys.map((k, i) => [k, values[i]]));
    // an answer given while this was being read is kept too
    const mine = kv.session?.me === session?.me ? unsent() : [];
    session = kv.session || null;
    pending = kv.pending || {};
    const { mode, ...chosen } = kv.options || {}; // the first version kept one word: auto, wifi or manual
    options = { ...options, ...(mode ? { every: mode === 'manual' ? null : 0, wifi: mode === 'wifi' } : {}), ...chosen };
    if (kv.names && names?.version !== JSON.parse(kv.names.slice(0, kv.names.indexOf('\n'))).version) names = logic.parseNames(kv.names);
    log = new Map(); votes = new Map(); ids = new Set();
    remember(answers);
    remember(mine);
  }
  count();
  // ask the browser not to clear this when the phone is short of space
  if (session) navigator.storage?.persisted?.().then((kept) => kept || navigator.storage.persist()).catch(() => {});
  return Boolean(session);
}

/** Puts answers into memory; returns those that were new. For each member and name the newest
 *  answer counts, on every phone the same. */
function remember(answers) {
  return answers.filter((a) => {
    const known = log.get(a.name) || [];
    if (ids.has(`${a.member} ${a.id}`)) {
      if (a.sent) known.filter((k) => k.id === a.id && k.member === a.member).forEach((k) => { k.sent = 1; });
      return false;
    }
    ids.add(`${a.member} ${a.id}`);
    log.set(a.name, [...known, a]);
    settle(a.member, a.name);
    return true;
  });
}
const newer = (a, b) => a.at - b.at || (a.id < b.id ? -1 : 1);
function settle(member, name) {
  const last = log.get(name).filter((a) => a.member === member).sort(newer).at(-1);
  if (!votes.has(member)) votes.set(member, new Map());
  if (last?.vote) votes.get(member).set(name, { vote: last.vote, at: last.at }); else votes.get(member).delete(name);
}
const unsent = () => [...log.values()].flat().filter((a) => !a.sent && a.member === session?.me).sort(newer);
function count() {
  const mine = session ? unsent() : [];
  status.waiting = mine.length + Object.keys(pending).length;
  status.answered = new Set(mine.map((a) => a.name)).size;
}

// ---------- the group as the pages see it ----------

const now = () => Date.now() + skew;
const setting = (stored, key, fallback) => (pending[key] ?? stored?.[key])?.[0] ?? fallback;

/** The group with my own unsent changes in it. */
export function group() {
  if (!session?.state) return null;
  const { state } = session;
  const members = state.members.map((m) => ({ id: m.id, nickname: m.nickname,
    order: (m.id === session.me ? setting(m.settings, 'order') : m.settings.order?.[0]) ?? 'random',
    period: (m.id === session.me ? setting(m.settings, 'period') : m.settings.period?.[0]) ?? 'year' }));
  const mine = members.find((m) => m.id === session.me);
  const present = new Set(members.map((m) => m.id)); // answers of people who left don't count
  return { me: session.me, code: state.code, owner: state.owner, members, nickname: mine.nickname, order: mine.order, period: mine.period,
    gender: setting(state.settings, 'gender', 'both'), reveal: setting(state.settings, 'reveal', 'after'),
    filters: setting(state.settings, 'filters', { standard: [], own: [] }),
    names, log, votes: new Map([...votes].filter(([id]) => present.has(id))) };
}
/** The same in the shape the pages want: plain data about me and the group. */
export function me() {
  const g = group();
  return g && names && { id: g.me, code: g.code, nickname: g.nickname, gender: g.gender, reveal: g.reveal, owner: g.owner, members: g.members,
    filters: { order: g.order, period: g.period, ...g.filters }, years: [names.first, names.latest], longest: names.longest, updated: names.updated, lost: Boolean(session.lost) };
}

function change(settings) {
  const g = group();
  for (const [key, value] of Object.entries(settings)) {
    const old = session.state.settings[key] || session.state.members.find((m) => m.id === g.me).settings[key];
    if (JSON.stringify(value) !== JSON.stringify(g[key])) pending[key] = [value, Math.max(now(), (pending[key] ?? old)?.[1] + 1 || 0)];
  }
  changedHere({ kv: { pending } });
}

async function changedHere(what) {
  const saved = write(what);
  count();
  emit('status');
  plan(SOON);
  await saved;
  channel?.postMessage('changed');
}

const newId = () => Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, '0')).join('');

export const matched = (name) => logic.isMatch(group(), name);

/** What the pages can ask for. All of it works without a connection. */
const local = {
  me,
  next: (g, body) => ({ ...logic.next(g, body), members: g.members }), search: logic.search, history: logic.history, count: logic.count, draft: logic.draft, scale: logic.scale,
  lists: (g) => ({ ...logic.lists(g), members: g.members }),
  progress: (g, body) => logic.progress(g, body, now()),
  async info(g, body) {
    await loadTexts();
    return { ...logic.info(g, body), text: texts?.get(body.name) || {}, ...more?.get(body.name), waiting: !texts };
  },
  async vote(g, { name, vote }) {
    const mine = (log.get(name) || []).filter((a) => a.member === session.me).sort(newer).at(-1);
    const answer = { id: newId(), member: session.me, name, vote, at: Math.max(now(), (mine?.at ?? 0) + 1), sent: 0 };
    remember([answer]);
    await changedHere({ answers: [answer] });
    return { match: vote === 'yes' && logic.isMatch(group(), name) };
  },
  filters(g, { order, period, standard, own }) {
    if (own.length > 30 || JSON.stringify({ standard, own }).length > 50000) throw new Error('too_many_filters'); // as on the server
    change({ order, period, ...(g.owner === g.me ? { filters: { standard, own } } : {}) });
    return { filters: me().filters, remaining: logic.count(group()).remaining };
  },
  group(g, { gender, reveal }) {
    if (reveal && g.owner !== g.me) throw new Error('owner_only');
    change({ ...(gender ? { gender } : {}), ...(reveal ? { reveal } : {}) });
    return me();
  },
};

export async function api(path, body = {}) {
  if (path in local) {
    if (!session) throw new Error('no_session');
    if (!names) await fetchNames();
    return local[path](group(), body);
  }
  if (path === 'create' || path === 'join') return enter(path, body);
  if (path === 'code') {
    await post('code', {});
    await sync(true); // brings the new code to this phone
    return me();
  }
  if (path === 'leave') return leave();
  return post(path, body);
}

async function post(path, body, more = {}) {
  let res;
  try {
    res = await fetch(`/api/${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), ...more });
  } catch { throw new Error('offline'); }
  const data = await res.json().catch(() => ({ error: res.status >= 500 ? 'offline' : 'other' }));
  if (!res.ok) throw new Error(data.error);
  return data;
}

// ---------- entering and leaving ----------

/** Starts or joins a group. If the server had lost the old group, my answers come along. */
async function enter(path, body) {
  if (session && !session.lost) {
    await sync(true); // the old group must have everything before we move on
    if (status.waiting) throw new Error('offline');
  }
  const code = session?.lost ? session.code : null;
  const { me: member } = await post(path, body);
  const mine = code ? [...log.values()].flat().filter((a) => a.member === session.me).map((a) => ({ ...a, member, sent: 0 })) : [];
  const old = code && path === 'create' ? group() : null;
  if (old) pending = { filters: [old.filters, now()], order: [old.order, now()], period: [old.period, now()] }; else pending = {};
  session = { me: member, code: null, state: null, digest: null, since: 0, last: null, lost: false };
  log = new Map(); votes = new Map(); ids = new Set();
  remember(mine);
  await write({ clear: true, kv: { session, pending }, answers: mine });
  await sync(true);
  if (!session.state) throw new Error(status.error || 'offline');
  await fetchNames();
  navigator.storage?.persist?.().catch(() => {}); // ask the browser not to clean us away
  channel?.postMessage('changed');
  return me();
}

/** Without a group on the phone the browser may still be logged in: after an app update, or when it
 *  threw our data away. True when that brought the group back. */
export async function resume() {
  session = { me: null, code: null, state: null, digest: null, since: 0, last: null, lost: false };
  await sync(true);
  if (session.state) { await fetchNames(); return true; }
  const { error } = status;
  session = null;
  status.error = null;
  await write({ clear: true, kv: { session: undefined } });
  if (error !== 'no_session') throw new Error(error || 'offline');
  return false;
}
export const has = () => Boolean(session);

async function leave() {
  await post('leave', {});
  await forget();
  return {};
}
async function forget() {
  session = null; pending = {};
  log = new Map(); votes = new Map(); ids = new Set();
  count();
  await write({ clear: true, kv: { session: undefined, pending: undefined } });
  channel?.postMessage('left');
}

// ---------- synchronising ----------

let timer;
let running = null;

/** Whether to use the connection there is without being asked to. */
function allowed() {
  if (options.every === null) return false;
  const type = navigator.connection?.type;
  return !options.wifi || !type || type === 'wifi' || type === 'ethernet';
}
export const canTellWifi = () => Boolean(navigator.connection && 'type' in navigator.connection);

/** How long until the next automatic one may start, with the interval that was chosen. */
function left() {
  if (options.names) return opened || status.answered >= options.names || Object.keys(pending).length ? 0 : Infinity;
  const every = options.every * 60000;
  const age = Date.now() - (session?.synced ?? 0);
  return age < 0 ? 0 : Math.max(0, every - age); // the clock may have been set back
}
function plan(wait) {
  clearTimeout(timer);
  if (allowed() && left() < Infinity) timer = setTimeout(() => sync(), Math.max(wait, left()));
}

/** Sends what is new here and fetches what is new there. By hand it also runs when set to wait. */
export function sync(byHand = false) {
  if (running) return byHand ? running.then(() => sync(true)) : running;
  if (!session || session.lost || (!byHand && (!allowed() || left() > 0))) return Promise.resolve();
  status.busy = true;
  emit('status');
  running = (async () => {
    try {
      while (await exchange()); // until both have everything
      status.error = null;
      opened = false;
    } catch (e) {
      status.error = e.message;
      if (e.message === 'no_session') { session.lost = true; await write({ kv: { session } }); emit('change', { answers: [], settings: true }); }
      if (e.message === 'update') navigator.serviceWorker?.getRegistration().then((r) => r?.update()).catch(() => {});
    } finally {
      status.busy = false;
      running = null;
      count();
      emit('status');
      if (session && !session.lost && !document.hidden) plan(status.waiting && !status.error ? SOON : EVERY);
    }
  })();
  return running;
}

/** One request; true when there is more to do at once. */
async function exchange() {
  const waiting = unsent();
  const batch = waiting.slice(0, AT_ONCE);
  const set = { ...pending };
  const asked = session;
  const sent = Date.now();
  const data = await post('sync', { v: PROTOCOL, since: session.since, last: session.last, state: session.digest,
    answers: batch.map((a) => [a.id, a.name, a.vote, a.at]), set }, { keepalive: document.hidden && batch.length < 400 });
  if (session !== asked) return false; // left meanwhile
  session.me ??= data.me;
  // Only a clock that is clearly wrong is corrected; a slow reply looks like a small error.
  const off = Math.round(data.now - (sent + Date.now()) / 2);
  skew = Math.abs(off) > 2000 ? off : 0;
  for (const a of batch) a.sent = 1;
  let save = batch;
  if (data.reset) { // the server lost something: give it all of mine again
    const mine = [...log.values()].flat().filter((a) => a.member === session.me && !batch.includes(a));
    mine.forEach((a) => { a.sent = 0; });
    save = [...batch, ...mine];
  }
  const fresh = remember(data.changes.map(([id, member, name, vote, at]) => ({ id, member, name, vote, at, sent: 1 })));
  for (const [key, pair] of Object.entries(set)) if (pending[key]?.[1] === pair[1]) delete pending[key];
  if (data.state) Object.assign(session, { state: data.state, digest: data.digest, code: data.state.code });
  const told = session.message?.id;
  Object.assign(session, { since: data.rev, last: data.last, synced: Date.now(), message: data.message ?? null });
  await write({ kv: { session, pending }, answers: [...save, ...fresh] });
  if (fresh.length || data.state) { emit('change', { answers: fresh, settings: Boolean(data.state) }); channel?.postMessage('changed'); }
  if (told !== session.message?.id) emit('message');
  if (names && names.version !== data.data) fetchNames().catch(() => {});
  return data.more || data.reset || waiting.length > batch.length;
}

// ---------- the names ----------

async function file(name) {
  let res;
  try { res = await fetch(`/data/${name}`); } catch { throw new Error('offline'); }
  if (!res.ok) throw new Error('offline');
  return res.text();
}

/** Fetches the list of names, the first time and when the server has a new one. Answers stay; the
 *  page is told how many names came and went. */
let fetching = null;
function fetchNames() {
  fetching ??= (async () => {
    const text = await file('names');
    const fresh = logic.parseNames(text);
    const old = names;
    if (old?.version === fresh.version) return;
    const changes = old && session?.state ? logic.changes(group(), fresh) : null;
    const news = changes && Object.values(changes).some(Boolean) ? changes : null; // not for a new date
    names = fresh;
    await write({ kv: { names: text } });
    if (old) { emit('change', { answers: [], settings: true, news }); channel?.postMessage('changed'); }
    if (allowed()) loadTexts(true).catch(() => {});
  })().finally(() => { fetching = null; });
  return fetching;
}

/** The texts about origins are larger and only needed when a name is opened. */
let reading = null;
function loadTexts(renew = false) {
  if (texts && !renew) return Promise.resolve();
  reading ??= (async () => {
    const stored = db && await new Promise((resolve) => {
      const request = db.transaction('kv').objectStore('kv').get('texts');
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => resolve(null);
    });
    const parse = (text) => {
      const [head, ...lines] = text.split('\n');
      const rows = lines.filter(Boolean).map((l) => JSON.parse(l));
      more = new Map(rows.filter((r) => r[2]).map((r) => [r[0], r[2]]));
      return [JSON.parse(head).version, new Map(rows)];
    };
    let version = null;
    if (stored) [version, texts] = parse(stored);
    if (version !== names?.version) {
      try {
        const text = await file('texts');
        [, texts] = parse(text);
        await write({ kv: { texts: text } });
      } catch { /* the old ones, or none until there is a connection */ }
    }
  })().finally(() => { reading = null; });
  return reading;
}

// ---------- options and backup ----------

/** What the server's administrator has to say to everyone: {id, at, da, en}, or null. */
export const message = () => session?.message ?? null;
export const getStatus = () => ({ ...status, ...options, synced: session?.synced ?? null, lost: Boolean(session?.lost) });
export function setOptions(chosen) {
  options = { ...options, ...chosen };
  write({ kv: { options } });
  plan(0);
}

/** All my own answers with their history, and the filters, as text for a file. */
export function backup() {
  const g = group();
  return JSON.stringify({ app: 'faellesnavn', format: BACKUP, made: new Date().toISOString(), group: g.code, nickname: g.nickname, gender: g.gender,
    order: g.order, period: g.period, filters: g.filters,
    answers: [...log.values()].flat().filter((a) => a.member === g.me).sort(newer).map((a) => [a.id, a.name, a.vote, a.at]) });
}
/** Adds the answers in a backup file to mine; the newest answer to a name counts. Returns how many
 *  were not here already. The filters are used if the group is mine and has none yet. */
export async function restore(text) {
  let data;
  try { data = JSON.parse(text); } catch { throw new Error('bad_backup'); }
  if (data?.app !== 'faellesnavn' || !Array.isArray(data.answers)) throw new Error('bad_backup');
  if (data.format > BACKUP) throw new Error('update');
  const good = data.answers.filter((a) => Array.isArray(a) && /^[\w-]{8,40}$/.test(a[0]) && typeof a[1] === 'string' && ['yes', 'maybe', 'no', null].includes(a[2]) && Number.isInteger(a[3]));
  const fresh = remember(good.map(([id, name, vote, at]) => ({ id, member: session.me, name, vote, at: Math.min(at, Math.floor(now())), sent: 0 })));
  await changedHere({ answers: fresh });
  const g = group();
  if (g.owner === g.me && !g.filters.standard.length && !g.filters.own.length && Array.isArray(data.filters?.standard) && Array.isArray(data.filters.own)) change({ filters: data.filters });
  emit('change', { answers: [], settings: true });
  return fresh.length;
}

// ---------- when to synchronise ----------

const channel = 'BroadcastChannel' in window ? new BroadcastChannel('faellesnavn') : null;
channel?.addEventListener('message', async (e) => { // another tab saved something
  if (e.data === 'left') { location.reload(); return; }
  if (running) await running;
  const before = session?.me;
  await load();
  if (session?.me !== before) location.reload(); else if (session) emit('change', { answers: [], settings: true });
});
window.addEventListener('online', () => plan(0));
navigator.connection?.addEventListener?.('change', () => plan(0));
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) opened = true;
  if (!document.hidden) { if (left() > 0) plan(0); else sync(); } else if (status.waiting) sync(); // also on the way out, if something is waiting
  if (!document.hidden) navigator.serviceWorker?.getRegistration().then((r) => r?.update()).catch(() => {});
});
