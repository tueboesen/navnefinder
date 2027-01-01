// Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
// QR codes for links up to 180 bytes: byte mode, error correction level M, versions 1 to 9 (ISO 18004).
const TOTAL = [26, 44, 70, 100, 134, 172, 196, 242, 292]; // codewords
const CHECK = [10, 16, 26, 18, 24, 16, 18, 22, 22]; // of them for correction, per block
const BLOCKS = [1, 1, 1, 2, 2, 4, 4, 4, 5];
const ALIGN = [[], [6, 18], [6, 22], [6, 26], [6, 30], [6, 34], [6, 22, 38], [6, 24, 42], [6, 26, 46]];

const times = (a, b) => { // in the field of 256 elements
  let r = 0;
  for (let i = 7; i >= 0; i--) { r = (r << 1) ^ ((r >> 7) * 0x11d); r ^= ((b >> i) & 1) * a; }
  return r;
};
function correction(data, n) {
  const poly = Array(n).fill(0); poly[n - 1] = 1;
  for (let i = 0, root = 1; i < n; i++, root = times(root, 2)) for (let j = 0; j < n; j++) poly[j] = times(poly[j], root) ^ (poly[j + 1] ?? 0);
  const rest = Array(n).fill(0);
  for (const b of data) {
    const f = b ^ rest.shift();
    rest.push(0);
    poly.forEach((c, i) => { rest[i] ^= times(c, f); });
  }
  return rest;
}
const MASKS = [(x, y) => (x + y) % 2, (x, y) => y % 2, (x) => x % 3, (x, y) => (x + y) % 3, (x, y) => (Math.floor(x / 3) + Math.floor(y / 2)) % 2,
  (x, y) => ((x * y) % 2) + ((x * y) % 3), (x, y) => (((x * y) % 2) + ((x * y) % 3)) % 2, (x, y) => (((x + y) % 2) + ((x * y) % 3)) % 2];

/** How hard a pattern is to read: long runs, blocks, things that look like a corner, and imbalance. */
function penalty(m) {
  const n = m.length;
  let score = 0; let dark = 0;
  for (const at of [(i, j) => m[i][j], (i, j) => m[j][i]]) {
    for (let i = 0; i < n; i++) {
      const line = Array.from({ length: n }, (_, j) => at(i, j)).join('');
      for (const run of line.match(/0{5,}|1{5,}/g) ?? []) score += run.length - 2;
      score += 40 * ([...line.matchAll(/(?=10111010000|00001011101)/g)].length);
    }
  }
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    dark += m[y][x];
    if (x && y && m[y][x] === m[y - 1][x] && m[y][x] === m[y][x - 1] && m[y][x] === m[y - 1][x - 1]) score += 3;
  }
  return score + 10 * Math.floor(Math.abs((dark * 20) / (n * n) - 10));
}

/** The squares as rows of 0 and 1, without the white border. */
export function qr(text) {
  const data = [...new TextEncoder().encode(text)];
  const v = TOTAL.findIndex((t, i) => data.length + 2 <= t - CHECK[i] * BLOCKS[i]);
  if (v < 0) throw new Error('too long for a QR code');
  const room = TOTAL[v] - CHECK[v] * BLOCKS[v];
  const bits = [4, data.length >> 4, data.length & 15, ...data.flatMap((b) => [b >> 4, b & 15]), 0]; // half bytes
  const words = Array.from({ length: bits.length / 2 }, (_, i) => bits[2 * i] * 16 + bits[2 * i + 1]);
  for (let i = 0; words.length < room; i++) words.push(i % 2 ? 0x11 : 0xec);
  const short = Math.floor(room / BLOCKS[v]); const long = room % BLOCKS[v];
  const blocks = [];
  for (let i = 0, at = 0; i < BLOCKS[v]; i++) { const size = short + (i >= BLOCKS[v] - long ? 1 : 0); blocks.push(words.slice(at, at + size)); at += size; }
  const checks = blocks.map((b) => correction(b, CHECK[v]));
  const mix = (lists, n) => Array.from({ length: n }, (_, i) => lists.map((l) => l[i])).flat().filter((x) => x !== undefined);
  const stream = [...mix(blocks, short + 1), ...mix(checks, CHECK[v])];

  const n = 21 + 4 * v;
  const m = Array.from({ length: n }, () => Array(n).fill(0));
  const fixed = Array.from({ length: n }, () => Array(n).fill(false));
  const put = (x, y, on) => { if (x >= 0 && y >= 0 && x < n && y < n) { m[y][x] = on ? 1 : 0; fixed[y][x] = true; } };
  for (let i = 0; i < n; i++) { put(6, i, i % 2 === 0); put(i, 6, i % 2 === 0); }
  for (const [cx, cy] of [[3, 3], [n - 4, 3], [3, n - 4]]) for (let y = -4; y <= 4; y++) for (let x = -4; x <= 4; x++) { const d = Math.max(Math.abs(x), Math.abs(y)); put(cx + x, cy + y, d !== 2 && d !== 4); }
  const spots = ALIGN[v]; const last = spots.length - 1;
  spots.forEach((cy, i) => spots.forEach((cx, j) => {
    if ((i === 0 && j === 0) || (i === 0 && j === last) || (i === last && j === 0)) return;
    for (let y = -2; y <= 2; y++) for (let x = -2; x <= 2; x++) put(cx + x, cy + y, Math.max(Math.abs(x), Math.abs(y)) !== 1);
  }));
  if (v >= 6) { // versions 7 and up say which they are
    let rest = v + 1;
    for (let i = 0; i < 12; i++) rest = (rest << 1) ^ ((rest >> 11) * 0x1f25);
    const info = ((v + 1) << 12) | rest;
    for (let i = 0; i < 18; i++) { const a = n - 11 + (i % 3); const b = Math.floor(i / 3); put(a, b, (info >> i) & 1); put(b, a, (info >> i) & 1); }
  }
  const format = (mask) => {
    let rest = mask; // level M is 00
    for (let i = 0; i < 10; i++) rest = (rest << 1) ^ ((rest >> 9) * 0x537);
    const f = ((mask << 10) | rest) ^ 0x5412;
    const bit = (i) => (f >> i) & 1;
    for (let i = 0; i <= 5; i++) put(8, i, bit(i));
    put(8, 7, bit(6)); put(8, 8, bit(7)); put(7, 8, bit(8));
    for (let i = 9; i < 15; i++) put(14 - i, 8, bit(i));
    for (let i = 0; i < 8; i++) put(n - 1 - i, 8, bit(i));
    for (let i = 8; i < 15; i++) put(8, n - 15 + i, bit(i));
    put(8, n - 8, 1);
  };
  format(0);
  let i = 0;
  for (let right = n - 1; right >= 1; right -= 2) {
    if (right === 6) right = 5;
    for (let step = 0; step < n; step++) for (const x of [right, right - 1]) {
      const y = ((right + 1) & 2) === 0 ? n - 1 - step : step;
      if (!fixed[y][x] && i < stream.length * 8) { m[y][x] = (stream[i >> 3] >> (7 - (i & 7))) & 1; i++; }
    }
  }
  const turn = (mask) => { for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (!fixed[y][x] && MASKS[mask](x, y) === 0) m[y][x] ^= 1; };
  const scores = MASKS.map((_, k) => { format(k); turn(k); const score = penalty(m); turn(k); return score; });
  const best = scores.indexOf(Math.min(...scores));
  format(best); turn(best);
  return m;
}
