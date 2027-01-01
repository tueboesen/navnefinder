// Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
// What the server must not be able to read is sealed here, on the phone, with the browser's own
// cryptography (AES-256-GCM).
//
// A group has one random key. It travels in invitations: each has a secret of its own, made here and
// put in the link after the #, which browsers don't send. From the secret come a key that locks the
// group's key, and a proof. The server keeps the locked key and a hash of the proof, so it can tell
// whether an invitation is good without being able to open it. 26 characters of 31 are 128 bits.
// The recovery code is such a secret too.
//
// Everything is sealed for a purpose (who and what it is about), so the server can't pass one
// answer off as another, and filled up to a fixed size, so the length doesn't tell which name it is.

const ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'; // no 0/O, 1/I/L
const LENGTH = 26;

const bytes = (text) => new TextEncoder().encode(text);
function b64(buffer) {
  let text = '';
  for (const b of new Uint8Array(buffer)) text += String.fromCharCode(b);
  return btoa(text).replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '');
}
const unb64 = (text) => Uint8Array.from(atob(text.replaceAll('-', '+').replaceAll('_', '/')), (c) => c.charCodeAt(0));

/** Browsers only offer cryptography on pages that came over HTTPS (or from the same machine). */
export const available = () => Boolean(globalThis.crypto?.subtle);

export function newSecret() {
  let code = '';
  while (code.length < LENGTH) {
    for (const b of crypto.getRandomValues(new Uint8Array(32))) if (b < 248 && code.length < LENGTH) code += ALPHABET[b % 31]; // 248 = 8 x 31
  }
  return code;
}
/** The secret in what was typed or pasted: a whole link, or the secret with or without dashes. */
export function findSecret(typed) {
  const text = String(typed).trim();
  const found = (/#invite=([\w-]+)/.exec(text)?.[1] ?? text).toUpperCase().replace(/[^A-Z0-9]/g, '');
  return found.length === LENGTH && [...found].every((c) => ALPHABET.includes(c)) ? found : null;
}
export const showSecret = (secret) => secret.match(/.{1,4}/g).join('-');

export const newKey = () => b64(crypto.getRandomValues(new Uint8Array(32)));
export const readKey = (text) => crypto.subtle.importKey('raw', unb64(text), 'AES-GCM', false, ['encrypt', 'decrypt']);

/** What a secret is good for: {proof, key: for the lock of the group's key}. */
export async function fromSecret(secret) {
  const base = await crypto.subtle.importKey('raw', bytes(secret), 'HKDF', false, ['deriveBits']);
  const part = (info) => crypto.subtle.deriveBits({ name: 'HKDF', hash: 'SHA-256', salt: new Uint8Array(), info: bytes(`navnefinder ${info}`) }, base, 256);
  const [lock, proof] = await Promise.all([part('lock'), part('proof')]);
  return { proof: b64(proof), key: await readKey(b64(lock)) };
}

/** value as JSON, filled up with spaces to a multiple of size bytes, sealed for the purpose. */
export async function seal(key, purpose, value, size) {
  const json = bytes(JSON.stringify(value));
  const filled = new Uint8Array(Math.ceil(json.length / size) * size).fill(32);
  filled.set(json);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const sealed = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: bytes(purpose) }, key, filled));
  const all = new Uint8Array(12 + sealed.length);
  all.set(iv);
  all.set(sealed, 12);
  return b64(all);
}
/** Fails when the key or the purpose is another, or a single bit was changed. */
export async function unseal(key, purpose, text) {
  const all = unb64(text);
  const json = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: all.slice(0, 12), additionalData: bytes(purpose) }, key, all.slice(12));
  return JSON.parse(new TextDecoder().decode(json));
}
