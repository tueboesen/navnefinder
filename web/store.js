// Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
// The group on this phone: kept in IndexedDB, worked on in memory, and synchronised with the server
// when there is a connection. An answer is saved here before anything is sent, and nothing here is
// ever deleted because of what the server says, only when you leave the group yourself. (What belongs
// to somebody who was taken out of the group goes. So does all of it on a phone logged out from another.)
//
// What is sent is sealed first, with the group's key (crypto.js). Here on the phone it is readable.
import * as crypt from './crypto.js';
import * as logic from './logic.js';
import * as place from './place.js';

const PROTOCOL = 2; // of /api/sync; raise it together with the server's
const BACKUP = 2; // format of the file; 1 had only one's own answers
const EVERY = 30000; // ms between looks at the server while the app is open
const SOON = 1000; // ms from an answer until it is sent, so that quick ones go together
const AT_ONCE = 500; // answers in one request
const GROUPS = ['gender', 'reveal', 'filters']; // the settings that are the group's

// Each step brings the phone's database from one version to the next. Never change a step that has
// been released; add one.
const STEPS = [
  (db) => { db.createObjectStore('kv'); db.createObjectStore('answers', { keyPath: ['member', 'id'] }); },
];

let db = null; // null when the browser won't let us keep anything
// {me, key, state, digest, since, last, lost, synced}. state is as the server sent it, but opened; key is
// the group's. lost: why this phone is no longer in the group: 'unknown', 'removed', or 'locked' when the
// group was sealed by the owner's phone and this one needs a new link.
let session = null;
let bring = []; // in a group that goes on from another: [[member, id, sealed answer]] of the others, until the server has them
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
function write({ kv = {}, answers = [], clear = false, gone = [] }) {
  if (kv.session?.lost === 'removed') keepKey(null);
  else if (kv.session?.key ?? kv.session?.trying) keepKey(kv.session.key ?? kv.session.trying);
  if (!db) return Promise.resolve(false);
  return new Promise((resolve) => {
    const done = (saved) => { status.saved = saved; if (!saved) emit('status'); resolve(saved); };
    try {
      const tx = db.transaction(['kv', 'answers'], 'readwrite', { durability: 'strict' });
      if (clear) tx.objectStore('answers').clear();
      const { session: mine, ...rest } = kv;
      if (mine && !clear) { // another tab may have gone to another group, or got the key
        const kept = tx.objectStore('kv').get('session');
        kept.onsuccess = () => {
          const there = kept.result;
          if (there?.me && mine.me && there.me !== mine.me) return;
          const key = mine.key || mine.lost === 'removed' ? mine.key : there?.key;
          tx.objectStore('kv').put(key === mine.key ? mine : { ...mine, key }, 'session');
        };
      } else if ('session' in kv) rest.session = mine;
      for (const [key, value] of Object.entries(rest)) value === undefined ? tx.objectStore('kv').delete(key) : tx.objectStore('kv').put(value, key);
      for (const member of gone) tx.objectStore('answers').delete(IDBKeyRange.bound([member], [member, []]));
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

const one = (key) => new Promise((resolve, reject) => {
  const request = db.transaction('kv').objectStore('kv').get(key);
  request.onsuccess = () => resolve(request.result);
  request.onerror = () => reject(request.error);
});

// The key is also kept beside the database: if the browser throws only that away, everything can be had
// back from the server.
const KEY = 'faellesnavn-key';
function keepKey(key) { try { if (key) localStorage.setItem(KEY, key); else localStorage.removeItem(KEY); } catch { /* private window */ } }
function keptKey() { try { return localStorage.getItem(KEY); } catch { return null; } }
let opening = null;
/** The group's key, ready for use. */
function groupKey() {
  if (opening?.of !== session.key) opening = { of: session.key, key: crypt.readKey(session.key) };
  return opening.key;
}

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
    bring = kv.bring || [];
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
  // Somebody who is invited counts from the day they join. Those who came along from another group have answers already.
  const people = state.members.map((m) => ({ id: m.id, nickname: m.nickname, joined: m.joined, until: m.until, may_invite: m.may_invite, invited_by: m.invited_by,
    order: (m.id === session.me ? setting(m.settings, 'order') : m.settings.order?.[0]) ?? 'random',
    period: (m.id === session.me ? setting(m.settings, 'period') : m.settings.period?.[0]) ?? 'year' }));
  const members = people.filter((m) => m.joined !== null || votes.get(m.id)?.size);
  const mine = members.find((m) => m.id === session.me);
  const present = new Set(members.map((m) => m.id)); // answers of people who left don't count
  return { me: session.me, owner: state.owner, members, people, devices: state.devices || [], recovery: Boolean(state.recovery), nickname: mine.nickname, order: mine.order, period: mine.period,
    gender: setting(state.settings, 'gender', 'both'), reveal: setting(state.settings, 'reveal', 'after'),
    filters: setting(state.settings, 'filters', { standard: [], own: [] }),
    names, log, votes: new Map([...votes].filter(([id]) => present.has(id))) };
}
/** The same in the shape the pages want: plain data about me and the group. */
export function me() {
  const g = group();
  const mine = g?.people.find((m) => m.id === g.me);
  return g && names && { id: g.me, code: session.state.code, people: g.people, devices: g.devices, recovery: g.recovery, may_invite: g.owner === g.me || Boolean(mine.may_invite), nickname: g.nickname, gender: g.gender, reveal: g.reveal, owner: g.owner, members: g.members,
    filters: { order: g.order, period: g.period, ...g.filters }, years: [names.first, names.latest], longest: names.longest, updated: names.updated, lost: session.lost || null };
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
  if (path in remote) return remote[path](body);
  return post(path, body);
}

async function post(path, body, more = {}) {
  if (!place.server()) throw new Error('need_server');
  let res;
  // who this tab thinks it is: another one may have gone to another group
  const who = session?.me && !['create', 'invitation', 'accept'].includes(path) ? { me: session.me } : {};
  body = { v: PROTOCOL, ...who, ...body };
  try {
    res = await fetch(`${place.server()}/api/${path}`, place.request({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), ...more }));
  } catch { throw new Error('offline'); }
  const data = await res.json().catch(() => ({ error: res.status >= 500 ? 'offline' : 'other' }));
  if (!res.ok) throw new Error(data.error);
  const { token, ...rest } = data; // only the app gets one
  if (token) place.setToken(token);
  return rest;
}

// ---------- entering and leaving ----------

const nickname = (typed) => {
  const name = logic.cleanNickname(typed);
  if (!name || String(typed).trim().length > 30) throw new Error('bad_nickname');
  return name;
};
/** What kind of phone this is, for the list of one's own. */
function device() {
  const agent = navigator.userAgent;
  if (place.inApp) return 'Android, app';
  const kind = /iPhone/.exec(agent) || /iPad/.exec(agent) || /Android/.exec(agent) || /Windows/.exec(agent) || /Macintosh/.exec(agent) || /Linux/.exec(agent);
  const browser = /Edg|Firefox|FxiOS|SamsungBrowser|CriOS|Chrome|Safari/.exec(agent);
  return [kind?.[0].replace('Macintosh', 'Mac') ?? '', { Edg: 'Edge', FxiOS: 'Firefox', SamsungBrowser: 'Samsung', CriOS: 'Chrome' }[browser?.[0]] ?? browser?.[0] ?? ''].filter(Boolean).join(', ');
}
const sealName = (key, name) => crypt.seal(key, 'nickname', name, 128);
const sealSetting = (key, member, name, value) => crypt.seal(key, GROUPS.includes(name) ? `group ${name}` : `member ${member} ${name}`, value, name === 'filters' ? 1024 : 64);
const sealAnswer = (key, member, a) => crypt.seal(key, `answer ${member} ${a.id}`, [a.name, a.vote, a.at], 48); // the longest name takes 43

/** Logs this phone in, by starting a group or with an invitation. Answers already here come along. */
async function enter(path, body, key, moving = {}) {
  while (running) await running; // a late reply to the one from before must not hit this one
  moved = true;
  try { await move(path, body, key, moving); } finally { moved = false; }
  await sync(true);
  if (!session.state) throw new Error(status.error || 'offline');
  await fetchNames();
  navigator.storage?.persist?.().catch(() => {}); // ask the browser not to clean us away
  channel?.postMessage('changed');
  return me();
}
async function move(path, body, key, moving) {
  const { me: member, ...more } = await post(path, body);
  const mine = (moving.answers ?? []).map((a) => ({ ...a, member, sent: 0 }));
  pending = moving.pending ?? {};
  session = { me: member, key, state: null, digest: null, since: 0, last: null, lost: null, start: body.start };
  log = new Map(); votes = new Map(); ids = new Set();
  // the others' answers are here at once, and go to the server with the next synchronisation
  const others = moving.others?.(more.others) ?? [];
  remember([...mine, ...others]);
  const ready = await crypt.readKey(key);
  bring = await Promise.all(others.map(async (a) => [a.member, a.id, await sealAnswer(ready, a.member, a)]));
  await write({ clear: true, kv: { session, pending, bring }, answers: [...mine, ...others] });
}
/** Whether my answers can't get to the server as it is, so that they come along to another group. */
const stuck = () => Boolean(session && (session.lost || status.error === 'not_sealed_yet'));
/** Before this phone goes to another group, the server must have everything. */
async function finish() {
  if (!crypt.available()) throw new Error('insecure');
  if (!session || session.lost) return;
  await sync(true);
  if (stuck()) return;
  if (status.waiting || bring.length) throw new Error('offline');
}

/** Starts a group. people: others who come along, [{nickname, answers}], who get their invitations later. */
async function create({ nickname: typed, gender, reveal, start, filters, order, period, answers, people = [] }) {
  await finish();
  // it was made the last time, and only the synchronising after it went wrong
  if (start && session?.start === start && !stuck()) { await fetchNames(); return me(); }
  const raw = crypt.newKey();
  const key = await crypt.readKey(raw);
  const at = Math.floor(now());
  const settings = {};
  for (const [name, value] of Object.entries({ gender, reveal, filters })) if (value) settings[name] = [await sealSetting(key, null, name, value), at];
  const own = answers ?? (stuck() ? myAnswers() : []);
  const old = stuck() && !filters ? group() : null;
  const body = { nickname: await sealName(key, nickname(typed)), device: await crypt.seal(key, 'device', device(), 64), settings, start,
    others: await Promise.all(people.map((p) => sealName(key, nickname(p.nickname)))) };
  const wishes = { filters: old?.filters, order: order ?? old?.order, period: period ?? old?.period };
  return enter('create', body, raw, { answers: own,
    pending: Object.fromEntries(Object.entries(wishes).filter(([, v]) => v).map(([k, v]) => [k, [v, at]])),
    others: (members) => members.flatMap((member, i) => people[i].answers.map((a) => ({ ...a, member, sent: 1 }))) });
}
const myAnswers = () => [...log.values()].flat().filter((a) => a.member === session.me);

/** Makes a secret that lets a phone in: {secret, link}. kind: join, device or recovery. */
let recovery = null; // {me, secret} of a code the server may or may not have heard of
async function invite({ kind, member, nickname: typed, may_invite: may }) {
  if (bring.length) { // who joins must find their answers there
    await sync(true);
    if (bring.length) throw new Error('offline');
  }
  const key = await groupKey();
  if (typed !== undefined) {
    typed = nickname(typed);
    if (session.state.members.some((m) => m.nickname.toLowerCase() === typed.toLowerCase())) throw new Error('nickname_taken');
  }
  const again = kind === 'recovery' && recovery?.me === session.me;
  const secret = again ? recovery.secret : crypt.newSecret();
  if (kind === 'recovery') recovery = { me: session.me, secret };
  const { proof, key: lock } = await crypt.fromSecret(secret);
  const made = post('invite', { kind, proof, lock: await crypt.seal(lock, 'key', session.key, 64), member, may_invite: may,
    ...(typed === undefined ? {} : { nickname: await sealName(key, typed) }) });
  // the old code may be dead and the new one not seen: a new try makes the same
  await made.catch((e) => { throw kind === 'recovery' && e.message === 'offline' ? new Error('recovery_unsure') : e; });
  if (kind === 'recovery') recovery = null;
  await sync(true);
  return { secret: crypt.showSecret(secret), link: `${place.server()}/#invite=${secret}` };
}

/** Who a link or code is for: {kind, nickname, by, same: it is for who this phone already was}. */
async function look({ secret: typed }) {
  if (!crypt.available()) throw new Error('insecure');
  const secret = crypt.findSecret(typed);
  if (!secret) throw new Error('bad_invitation');
  const { proof, key: lock } = await crypt.fromSecret(secret);
  const found = await post('invitation', { proof });
  const raw = await crypt.unseal(lock, 'key', found.lock);
  const key = await crypt.readKey(raw);
  const open = (name) => name && crypt.unseal(key, 'nickname', name).then(logic.cleanNickname);
  return { kind: found.kind, proof, raw, member: found.member, nickname: await open(found.nickname), by: found.by ? await open(found.by).catch(() => null) : null,
    here: Boolean(session && !session.lost && session.key === raw && session.me === found.member) };
}
/** Uses what look() found. Answers given on this phone as the same person come along, and so do those
 *  of a phone that had lost its group. */
async function accept(found) {
  const isSame = () => Boolean(session && session.me === found.member && (session.lost || session.key === found.raw));
  if (!isSame()) await finish();
  const same = isSame();
  const key = await crypt.readKey(found.raw);
  return enter('accept', { proof: found.proof, device: await crypt.seal(key, 'device', device(), 64) }, found.raw, { answers: same || stuck() ? myAnswers() : [], pending: same ? pending : {} });
}

const thenSync = (path) => async (body) => { await post(path, body); await sync(true); return me(); };
/** What takes a connection. */
const remote = { create, invite, look, accept, leave, remove: thenSync('remove'), logout: thenSync('logout'),
  async member({ nickname: typed, ...body }) {
    if (typed !== undefined) body.nickname = await sealName(await groupKey(), nickname(typed));
    return thenSync('member')(body);
  } };

/** Without a group on the phone the browser may still be logged in: when it threw our data away.
 *  True when that brought the group back. */
export async function resume() {
  if (!place.mayBeKnown()) return false;
  if (!crypt.available()) return false;
  session = { me: null, key: keptKey(), state: null, digest: null, since: 0, last: null, lost: null };
  await sync(true);
  if (session?.state && !session.lost) { await fetchNames(); return true; }
  const { error } = status;
  session = null;
  status.error = null;
  await write({ clear: true, kv: { session: undefined } });
  if (error && !ENDED.includes(error)) throw new Error(error);
  return false;
}
export const has = () => Boolean(session);

async function leave({ owner } = {}) {
  // a phone the server no longer knows can leave too
  await post('leave', { owner }).catch((e) => { if (!ENDED.includes(e.message)) throw e; });
  await forget();
  return {};
}
async function forget() {
  session = null; pending = {}; bring = [];
  keepKey(null);
  place.setToken(null);
  log = new Map(); votes = new Map(); ids = new Set();
  count();
  await write({ clear: true, kv: { session: undefined, pending: undefined, bring: undefined } });
  channel?.postMessage('left');
}

// ---------- synchronising ----------

let timer;
let running = null;
let moved = false; // on the way into a group
const ENDED = ['no_session', 'removed', 'logged_out'];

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
  if (moved) return Promise.resolve();
  if (running) return byHand ? running.then(() => sync(true)) : running;
  // a group the administrator has deleted may come back, so opening the app asks again
  if (!session || (session.lost && !(session.lost === 'unknown' && (byHand || opened))) || (!byHand && (!allowed() || left() > 0))) return Promise.resolve();
  const who = session.me;
  status.busy = true;
  emit('status');
  running = (async () => {
    try {
      while (await exchange()); // until both have everything
      status.error = null;
      opened = false;
    } catch (e) {
      status.error = e.message;
      if (ENDED.includes(e.message) && session?.me === who) await ended(e.message);
      if (e.message === 'other_session' && session?.me === who) await elsewhere();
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

/** The browser is logged in as somebody else: another tab has gone to another group. */
async function elsewhere() {
  const who = session.me;
  await new Promise((go) => setTimeout(go, 1500)); // it may still be saving
  const there = db && await one('session').catch(() => null);
  if (there?.me !== who) location.reload(); else if (session?.me === who) await ended('no_session');
}

/** The server no longer lets this phone in. My own answers stay, unless I logged it out myself. */
async function ended(why) {
  if (!session.state) return; // resume() tells the page
  if (why === 'logged_out') { await forget(); location.reload(); return; }
  session.lost = why === 'removed' ? 'removed' : 'unknown';
  const gone = why === 'removed' ? drop((m) => m === session.me) : [];
  if (why === 'removed' && session.state) {
    session.key = null;
    Object.assign(session.state, { owner: session.me, members: session.state.members.filter((m) => m.id === session.me), devices: [] });
  }
  await write({ kv: { session }, gone });
  emit('change', { answers: [], settings: true });
}
/** Takes the answers of everybody else out of memory; returns whose those were. */
function drop(stays) {
  const gone = new Set();
  for (const [name, list] of log) {
    const left = list.filter((a) => stays(a.member) || (gone.add(a.member), ids.delete(`${a.member} ${a.id}`), false));
    if (left.length) log.set(name, left); else log.delete(name);
  }
  for (const member of gone) votes.delete(member);
  return [...gone];
}

/** Opens what the server sent about the group. Throws when the key is another. */
async function openState(sent, key) {
  const settings = async (stored, member) => Object.fromEntries((await Promise.all(Object.entries(stored).map(async ([name, [value, at]]) => {
    try { return [name, [logic.cleanSetting[name](await crypt.unseal(key, GROUPS.includes(name) ? `group ${name}` : `member ${member} ${name}`, value)), at]]; } catch { return null; }
  }))).filter((pair) => pair && pair[1][0] !== undefined));
  const mine = sent.members.find((m) => m.id === session.me) ?? sent.members[0];
  await crypt.unseal(key, 'nickname', mine.nickname); // fails when this phone has another group's key
  return { ...sent, settings: await settings(sent.settings),
    members: await Promise.all(sent.members.map(async (m) => ({ ...m, settings: await settings(m.settings, m.id),
      nickname: logic.cleanNickname(await crypt.unseal(key, 'nickname', m.nickname).catch(() => '')) || '?' }))),
    devices: await Promise.all(sent.devices.map(async (d) => ({ ...d, device: d.device ? String(await crypt.unseal(key, 'device', d.device).catch(() => '')) : '' }))) };
}

/** The group is from before everything was sealed, and this is its owner's phone: seals all of it. */
const sealGroup = () => (navigator.locks ? navigator.locks.request('faellesnavn-seal', sealNow) : sealNow()); // one tab at a time
async function sealNow() {
  const asked = session;
  const there = db && await one('session').catch(() => null);
  if (session !== asked) return;
  if (there?.me === session.me && there.key && !session.key) { // another tab has done it
    session.key = there.key;
    delete session.trying;
    return;
  }
  // Kept before it is sent: if the reply got lost, nobody would have the key. With a key already, the
  // server has gone back to a copy from before.
  const raw = session.key || (session.trying = there?.trying ?? session.trying ?? crypt.newKey());
  if (!await write({ kv: { session } }) && keptKey() !== raw) throw new Error('not_saved');
  const key = await crypt.readKey(raw);
  const { state } = session;
  const set = { ...pending };
  const present = new Set(state.members.map((m) => m.id));
  const answers = [...log.values()].flat().filter((a) => present.has(a.member));
  const choices = async (stored, member, names) => Object.fromEntries(await Promise.all(Object.entries({ ...stored, ...(member && member !== session.me ? {} : Object.fromEntries(Object.entries(set).filter(([k]) => names(k)))) })
    .map(async ([name, [value, at]]) => [name, [await sealSetting(key, member, name, value), at]])));
  await post('seal', { device: await crypt.seal(key, 'device', device(), 64), settings: await choices(state.settings, null, (k) => GROUPS.includes(k)),
    members: await Promise.all(state.members.map(async (m) => ({ id: m.id, nickname: await sealName(key, m.nickname), settings: await choices(m.settings, m.id, (k) => !GROUPS.includes(k)) }))),
    answers: await Promise.all(answers.map(async (a) => [a.member, a.id, await sealAnswer(key, a.member, a)])) });
  if (session !== asked) return;
  const sent = answers.filter((a) => a.member === session.me && !a.sent);
  for (const a of sent) a.sent = 1;
  for (const [name, pair] of Object.entries(set)) if (pending[name]?.[1] === pair[1]) delete pending[name];
  delete session.trying;
  Object.assign(session, { key: raw, digest: null, sealedNow: state.members.length > 1 });
  await write({ kv: { session, pending }, answers: sent });
  emit('message');
}

/** One request; true when there is more to do at once. */
async function exchange() {
  if (bring.length && session.key) {
    const asked = session;
    await post('bring', { answers: bring.slice(0, AT_ONCE) }).catch((e) => { if (e.message !== 'owner_only') throw e; });
    if (session !== asked) return false;
    bring = bring.slice(AT_ONCE);
    await write({ kv: { bring } });
    return true;
  }
  const key = session.key && await groupKey();
  const waiting = key ? unsent() : [];
  const batch = waiting.slice(0, AT_ONCE);
  const set = key && session.me ? { ...pending } : {};
  const asked = session;
  const body = { since: session.since, last: session.last, state: session.digest,
    answers: await Promise.all(batch.map(async (a) => [a.id, await sealAnswer(key, session.me, a)])),
    set: Object.fromEntries(await Promise.all(Object.entries(set).map(async ([name, [value, at]]) => [name, [await sealSetting(key, session.me, name, value), at]]))) };
  const sent = Date.now();
  const data = await post('sync', body, { keepalive: document.hidden && batch.length < 250 && !set.filters });
  if (session !== asked) return false; // left meanwhile
  session.me ??= data.me;
  let { state } = data;
  const readable = !(state ?? session.state)?.sealed && (Boolean(state) || session.state?.sealed === false || !key);
  if (!readable && !key && session.trying) { // sealed here, but the reply got lost? Or by another phone of mine
    const raw = session.trying;
    const opens = await crypt.readKey(raw).then((k) => openState(state, k)).then(() => true, () => false);
    if (session !== asked) return false;
    delete session.trying;
    if (opens) {
      Object.assign(session, { key: raw, sealedNow: state.members.length > 1 });
      await write({ kv: { session } });
      emit('message');
      return true;
    }
  }
  if (!readable) {
    try { if (state) state = await openState(state, key); } catch { // sealed by the owner's phone: mine needs a link
      if (!session.state) throw new Error('no_session');
      session.lost = 'locked';
      await write({ kv: { session } });
      emit('change', { answers: [], settings: true });
      emit('message');
      return false;
    }
  } else if (state) state.members.forEach((m) => { m.nickname = logic.cleanNickname(m.nickname) || '?'; });
  // Only a clock that is clearly wrong is corrected; a slow reply looks like a small error.
  const off = Math.round(data.now - (sent + Date.now()) / 2);
  skew = Math.abs(off) > 2000 ? off : 0;
  // a readable group takes nothing in until it is sealed
  if (!readable) for (const a of batch) a.sent = 1;
  let save = readable ? [] : batch;
  if (data.reset && !readable) { // the server lost something: give it all of mine again
    const mine = [...log.values()].flat().filter((a) => a.member === session.me && !batch.includes(a));
    mine.forEach((a) => { a.sent = 0; });
    save = [...batch, ...mine];
  }
  const opened = await Promise.all(data.changes.map(async ([id, member, value]) => {
    try {
      const answer = logic.cleanAnswer(readable ? JSON.parse(value) : await crypt.unseal(key, `answer ${member} ${id}`, value));
      return answer && { id, member, name: answer[0], vote: answer[1], at: answer[2], sent: 1 };
    } catch { return null; } // broken or made up: as if it wasn't there
  }));
  const fresh = remember(opened.filter(Boolean));
  if (!readable) for (const [name, pair] of Object.entries(set)) if (pending[name]?.[1] === pair[1]) delete pending[name];
  const before = session.state;
  if (state) Object.assign(session, { state, digest: data.digest });
  // those who left, or were taken out, take their answers with them
  const present = new Set(session.state.members.map((m) => m.id));
  const gone = drop((m) => present.has(m));
  const told = session.message?.id;
  Object.assign(session, { lost: null, since: data.rev, last: data.last, synced: Date.now(), message: data.message ?? null });
  const known = new Set(before?.devices?.map((d) => d.id));
  if (state && known.size && state.devices.some((d) => !known.has(d.id))) { session.newDevice = true; emit('message'); }
  await write({ kv: { session, pending }, answers: [...save, ...fresh].filter((a) => present.has(a.member)), gone });
  if (fresh.length || state) { emit('change', { answers: fresh, settings: Boolean(state), joined: state && before ? state.members.filter((m) => m.joined && before.members.some((b) => b.id === m.id && b.joined === null)).map((m) => m.nickname) : [] }); channel?.postMessage('changed'); }
  if (told !== session.message?.id) emit('message');
  if (readable && !data.more && !data.reset) {
    if (session.state.owner !== session.me) throw new Error('not_sealed_yet'); // my answers wait here until then
    if (!crypt.available()) throw new Error('insecure');
    await sealGroup();
    return true;
  }
  served = data.data;
  if (names && names.version !== served) fetchNames().catch(() => {});
  return data.more || data.reset || waiting.length > batch.length;
}

// ---------- the names ----------

let served = null; // the version of the names the server has
async function file(name) {
  const wanted = name === 'names' ? served : names?.version;
  const version = wanted ? `?v=${wanted}` : ''; // so that no proxy answers with the ones from before
  const get = async (at, options) => {
    let res;
    try { res = await fetch(`${at}/data/${name}${at !== '' || !place.inApp ? version : ''}`, options); } catch { throw new Error('offline'); }
    if (!res.ok) throw new Error('offline');
    return res.text();
  };
  if (place.inApp) { // the app brings its own, which are used when they are the same
    const own = await get('').catch(() => null);
    if (own && (!wanted || JSON.parse(own.slice(0, own.indexOf('\n'))).version === wanted)) return own;
  }
  return get(place.server(), place.request());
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
export const getStatus = () => ({ ...status, ...options, synced: session?.synced ?? null, lost: session?.lost || null });
/** What the page should tell: the owner's phone has sealed the group, or I have a new device. */
export const notice = () => (session?.lost === 'locked' ? 'locked' : session?.sealedNow ? 'sealed' : session?.newDevice ? 'new_device' : null);
export function seen() {
  delete session.sealedNow; delete session.newDevice;
  write({ kv: { session } });
}
export function setOptions(chosen) {
  options = { ...options, ...chosen };
  write({ kv: { options } });
  plan(0);
}

/** The whole group as it is on this phone, with everybody's answers. */
export function snapshot() {
  const g = group();
  const byMember = new Map(g.people.map((m) => [m.id, []]));
  for (const a of [...log.values()].flat().sort(newer)) byMember.get(a.member)?.push([a.id, a.name, a.vote, a.at]);
  return { app: 'faellesnavn', format: BACKUP, made: new Date().toISOString(), me: g.me, owner: g.owner, gender: g.gender, reveal: g.reveal, filters: g.filters,
    members: g.people.map((m) => ({ id: m.id, nickname: m.nickname, order: m.order, period: m.period, answers: byMember.get(m.id) })) };
}
export const backup = () => JSON.stringify(snapshot());

/** A saved group from a file, checked; also the kind from before, with only one person in it. */
export function readBackup(text) {
  let data;
  try { data = JSON.parse(text); } catch { throw new Error('bad_backup'); }
  if (data?.app !== 'faellesnavn') throw new Error('bad_backup');
  if (data.format > BACKUP) throw new Error('update');
  if (data.format === 1) data.members = [{ id: 1, nickname: data.nickname, order: data.order, period: data.period, answers: data.answers }];
  if (!Array.isArray(data.members) || !data.members.length || data.members.length > 10) throw new Error('bad_backup');
  const answers = (list) => (Array.isArray(list) ? list : []).filter((a) => Array.isArray(a) && /^[\w-]{8,40}$/.test(a[0]) && logic.cleanAnswer(a.slice(1)))
    .map(([id, name, vote, at]) => ({ id, name, vote, at: Math.min(at, Math.floor(now())) }));
  const value = (key, from, otherwise) => logic.cleanSetting[key](from[key]) ?? otherwise;
  return { made: data.made, me: data.format === 1 ? 1 : data.me, gender: value('gender', data, 'both'), reveal: value('reveal', data, 'after'), filters: logic.cleanFilters(data.filters),
    members: data.members.map((m) => ({ id: m.id, nickname: logic.cleanNickname(m.nickname) || '?', order: value('order', m), period: value('period', m), answers: answers(m.answers) })) };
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
