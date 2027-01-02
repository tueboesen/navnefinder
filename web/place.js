// Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
// Where this runs. On the web each server hands out the pages itself, and the browser keeps the login in a cookie the
// pages can't see. In the Android app (android/) the pages come with the app, so the server is somewhere else: its
// address is chosen, and the login is a token kept here. What the browser won't do in there, the app does.
const app = globalThis.NavnefinderAndroid ?? null;
export const inApp = Boolean(app);

const kept = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { if (value) localStorage.setItem(key, value); else localStorage.removeItem(key); } catch { /* not kept */ } },
};
const SERVER = 'navnefinder-server';
const TOKEN = 'navnefinder-token';

/** The address of the server, without a slash at the end; empty when none is chosen yet. */
export const server = () => (inApp ? kept.get(SERVER) || app.server() : location.origin);
export const setServer = (origin) => kept.set(SERVER, origin);
export const host = () => server().replace(/^https?:\/\//, '');
/** Whether it is another server than the app suggests. */
export const ownServer = () => inApp && server() !== app.server();
/** Whoever has a login stays at its server, also when a later version of the app suggests another one. */
function stay() {
  if (!inApp) return;
  if (kept.get(TOKEN)) setServer(server());
  else if (!ownServer()) setServer(null);
}
export function setToken(token) {
  kept.set(TOKEN, token);
  stay();
}
stay();

/** Whether the server may know this phone although nothing is kept here. */
export const mayBeKnown = () => !inApp || Boolean(server() && kept.get(TOKEN));

/** An address as it is typed, as an origin; null when it isn't one. */
export function origin(typed) {
  let url;
  try { url = new URL(/^[a-z]+:\/\//i.test(typed.trim()) ? typed.trim() : `https://${typed.trim()}`); } catch { return null; }
  return /^https?:$/.test(url.protocol) && !url.username && !/[\s%]/.test(url.host) ? url.origin : null;
}
/** The server an invitation link leads to; null for a code alone. */
export const serverOf = (typed) => (/#(invite|start)=/.test(typed) ? origin(typed.trim().split(/[\s#]/).find((x) => /^https?:\/\//i.test(x)) ?? '') : null);

/** The invitation or start link that opened the app, once; empty when there is none. */
export const opened = () => (inApp && /#(invite|start)=/.exec(app.link())?.input) || '';

/** Whether there is a Navnefinder this app can talk to at the address. */
export async function answers(at) {
  try { return (await (await fetch(`${at}/health`, { credentials: 'omit', cache: 'no-store' })).json()).app === 'navnefinder'; } catch { return false; }
}

/** What to add to a request to the server. */
export function request(more = {}) {
  if (!inApp) return more;
  const token = kept.get(TOKEN);
  return { ...more, credentials: 'omit', headers: { ...more.headers, ...(token ? { Authorization: `Bearer ${token}` } : {}) } };
}

/** What the phone is called and which model it is. Only in the app. */
export const device = () => app.device();
export const canShare = inApp || Boolean(navigator.share);
export async function share({ title, text, url = '' }) {
  if (inApp) app.share(title, [text, url].filter(Boolean).join('\n'));
  else await navigator.share(url ? { title, text, url } : { title, text });
}
/** False when it can't be done here. */
export async function copy(text) {
  if (inApp) { app.copy(text); return true; }
  try { await navigator.clipboard.writeText(text); return true; } catch { return false; }
}
/** A small tap to feel; a stronger one for a match. Only in the app, and only if the phone's own settings allow it. */
export const buzz = (strong) => { if (inApp) app.buzz(strong); };
/** Lets the user save a text as a file. */
export function save(name, text, a) {
  if (inApp) { app.save(name, text); return; }
  const url = URL.createObjectURL(new Blob([text], { type: 'application/json' }));
  Object.assign(a, { href: url, download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}
