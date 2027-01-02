// Copyright (C) 2026-2027 Tue Boesen. SPDX-License-Identifier: AGPL-3.0-or-later
// Which design, and light or dark. Runs before the page is drawn, so it never changes colour on the way in.
// The choices stay on this phone. The colours are at the top of style.css.
{
  const root = document.documentElement;
  const night = matchMedia('(prefers-color-scheme: dark)');
  const CHOICES = { look: ['tape', 'clean', 'soft'], light: ['auto', 'light', 'dark'] };
  const get = (key) => {
    let chosen = null;
    try { chosen = localStorage.getItem(key); } catch { /* private window */ }
    return CHOICES[key].includes(chosen) ? chosen : CHOICES[key][0];
  };
  const hex = (rgb) => `#${rgb.match(/\d+/g).slice(0, 3).map((n) => Number(n).toString(16).padStart(2, '0')).join('')}`;
  let told = '';
  /** Gives the bars of the phone, above and below the page, the same colours as the page. */
  const paint = () => {
    root.classList.remove('opening');
    const nav = document.getElementById('nav');
    const [top, below] = [document.body, nav?.hidden === false ? nav : document.body].map((el) => hex(getComputedStyle(el).backgroundColor));
    if (told === top + below) return;
    told = top + below;
    document.querySelector('meta[name=theme-color]')?.setAttribute('content', top);
    globalThis.NavnefinderAndroid?.bars(top, below);
  };
  // somebody who has a group is on the way to the cards, which may have another colour
  try { if (location.pathname === '/' && localStorage.getItem('navnefinder-key')) root.classList.add('opening'); } catch { /* private window */ }
  const apply = () => {
    root.dataset.look = get('look');
    root.toggleAttribute('data-dark', get('light') === 'dark' || (get('light') === 'auto' && night.matches));
    if (told) paint();
  };
  night.addEventListener('change', apply);
  apply();
  globalThis.look = { CHOICES, get, paint, set(key, value) { try { localStorage.setItem(key, value); } catch { /* until it is closed */ } apply(); } };
}
