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
  bad_message: 'Write something, at most 500 characters in each language.', unknown_group: 'That group is no longer there.', other_version: 'It was deleted by another version of the app and can’t be brought back from here.' };
const day = (at) => new Date(at * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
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
  main.replaceChildren(h('h1', {}, 'Groups'), h('form', { onsubmit: async (e) => {
    e.preventDefault();
    password = box.value;
    try { draw(await ask()); } catch (err) { note.textContent = err.message; box.select(); }
  } }, h('label', {}, 'Admin password', box), h('button', { className: 'btn main' }, 'Continue')), note);
  box.focus();
}

function draw(data, message = '') {
  const act = (body, done) => async (e) => {
    const button = e.currentTarget;
    button.disabled = true;
    try { draw(await ask(body), done); } catch (err) { button.disabled = false; alert(err.message); }
  };
  const sum = (g) => g.answers.reduce((n, x) => n + x, 0);
  main.replaceChildren(h('h1', {}, 'Groups'), h('p', { role: 'status' }, message),
    h('p', { className: 'soft small' }, 'Names, answers and rules are encrypted on the phones and can’t be read here. People can tell you the number of their group: it is at the bottom of their settings.'),
    h('p', { className: 'soft' }, `${count(data.groups.length, 'group', 'groups')}, ${count(data.groups.reduce((n, g) => n + g.answers.length, 0), 'member', 'members')}. The database takes ${(data.bytes / 1048576).toFixed(1)} MB. ${data.names.toLocaleString()} names.`),
    h('ul', { className: 'names admin' }, data.groups.map((g) => h('li', {},
      h('div', { className: 'grow' }, h('b', {}, `Group ${g.code}`),
        h('p', { className: 'soft small' }, `${count(g.answers.length, 'member', 'members')}, ${count(sum(g), 'answer', 'answers')}${g.sealed ? '' : ' · Not encrypted yet: waits for its owner to open the new app'}`),
        h('p', { className: 'soft small' }, `Made ${day(g.created)} · last used ${day(g.used)}`)),
      h('button', { type: 'button', className: 'btn', onclick: (e) => {
        if (confirm(`Delete group ${g.code} with ${count(g.answers.length, 'member', 'members')}? It can be brought back for ${data.days} days.`)) act({ delete: g.code }, 'The group is deleted.')(e);
      } }, 'Delete')))),
    data.deleted.length ? h('h2', {}, 'Deleted') : '',
    data.deleted.length ? h('p', { className: 'soft small' }, `Gone for good after ${data.days} days. When a group is brought back, its members go on by themselves the next time they open the app.`) : '',
    h('ul', { className: 'names admin' }, data.deleted.map((g) => h('li', {},
      h('div', { className: 'grow' }, h('b', {}, `Group ${g.code}`), h('p', { className: 'soft small' }, `${count(g.members, 'member', 'members')} · deleted ${day(g.at)}`)),
      h('button', { type: 'button', className: 'btn', onclick: act({ restore: g.id }, 'The group is back.') }, 'Bring back')))),
    messagePart(data.message, act));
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
