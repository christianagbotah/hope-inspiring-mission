/* Offline interaction regression for the public parent-child nav.
   Uses browser-like event targets, no network, no external dependencies. */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const script = fs.readFileSync(path.join(root, 'himsite/static/js/site.js'), 'utf8');
const css = fs.readFileSync(path.join(root, 'himsite/static/css/site.css'), 'utf8');

function target(name) {
  const listeners = {};
  return {
    name,
    listeners,
    addEventListener(type, callback) {
      (listeners[type] ||= []).push(callback);
    },
    emit(type, props = {}) {
      const event = {
        type, pointerType: props.pointerType || '',
        detail: props.detail || 0, key: props.key,
        target: props.target || this, prevented: false,
        preventDefault() { this.prevented = true; },
      };
      for (const callback of listeners[type] || []) callback(event);
      return event;
    },
  };
}

function fixture(desktopHover) {
  const doc = target('document');
  const nav = target('nav');
  const toggle = target('hamburger');
  const header = target('header');
  const links = [target('child-link')];
  const summaries = [target('about-summary'), target('work-summary')];
  const dropdowns = [target('about'), target('work')];
  let expanded = false;
  nav.classList = {
    contains(k) { return k === 'is-open' && expanded; },
    toggle(k) { assert.equal(k, 'is-open'); expanded = !expanded; return expanded; },
    remove(k) { assert.equal(k, 'is-open'); expanded = false; },
  };
  toggle.attributes = {};
  toggle.setAttribute = (key, value) => { toggle.attributes[key] = value; };
  toggle.contains = elem => elem === toggle;
  toggle.focus = () => { doc.activeElement = toggle; };
  nav.contains = elem => [nav, ...dropdowns, ...summaries, ...links].includes(elem);
  nav.querySelectorAll = q => {
    if (q === 'details.nav-dropdown') return dropdowns;
    if (q === 'a') return links;
    throw new Error('unexpected selector: ' + q);
  };
  dropdowns.forEach((d, i) => {
    d.open = false;
    d.querySelector = q => q === 'summary' ? summaries[i] : null;
    summaries[i].focus = () => { doc.activeElement = summaries[i]; };
  });
  const mediaQueries = [];
  const win = {
    matchMedia(query) {
      mediaQueries.push(query);
      return { matches: desktopHover };
    },
    scrollY: 0, addEventListener() {},
  };
  doc.querySelector = q => q === '.menu-toggle' ? toggle : null;
  doc.getElementById = id =>
    id === 'main-navigation' ? nav : id === 'site-header' ? header : null;
  const context = { document: doc, window: win };
  vm.runInNewContext(script, context, { filename: 'site.js' });
  assert.ok(mediaQueries[0].includes('hover: hover'));
  assert.ok(mediaQueries[0].includes('pointer: fine'));
  assert.ok(mediaQueries[0].includes('min-width: 981px'));
  const pointerClick = i => {
    summaries[i].emit('pointerdown', { pointerType: 'mouse' });
    const event = summaries[i].emit('click', { detail: 1 });
    if (!event.prevented) dropdowns[i].open = !dropdowns[i].open;
    return event;
  };
  return { doc, nav, toggle, dropdowns, summaries, links, pointerClick };
}

{
  const f = fixture(true);
  const [about, work] = f.dropdowns;
  assert.equal(about.open, false);
  about.emit('pointerenter', { pointerType: 'mouse' });
  assert.equal(about.open, true, 'mouse hover opens the About dropdown');
  f.pointerClick(0);
  assert.equal(about.open, true, 'mouse click does not collapse hovered dropdown');
  work.emit('pointerenter', { pointerType: 'mouse' });
  assert.equal(about.open, false, 'hovering a different menu closes the previous one');
  assert.equal(work.open, true);
  work.emit('pointerleave', { pointerType: 'mouse' });
  assert.equal(work.open, false, 'leaving the menu closes the dropdown');
  about.emit('pointerenter', { pointerType: 'touch' });
  assert.equal(about.open, false, 'touch pointerenter is ignored');
  f.summaries[0].emit('click', { detail: 0 });
  about.open = true; // native details click on keyboard
  f.doc.emit('keydown', { key: 'Escape' });
  assert.equal(about.open, false, 'Escape closes keyboard-opened dropdown');
  assert.equal(f.doc.activeElement, f.summaries[0], 'focus returns to summary');
  work.emit('pointerenter', { pointerType: 'mouse' });
  f.doc.emit('click', { target: target('outside') });
  assert.equal(work.open, false, 'clicking outside closes open dropdowns');
}
{
  const f = fixture(false);
  const [about] = f.dropdowns;
  about.emit('pointerenter', { pointerType: 'mouse' });
  assert.equal(about.open, false, 'mobile/coarse layout cannot hover-open');
  const click = f.pointerClick(0);
  assert.equal(click.prevented, false, 'mobile native summary click is preserved');
  assert.equal(about.open, true, 'mobile tap expands the dropdown');
  f.toggle.emit('click');
  assert.equal(f.nav.classList.contains('is-open'), true);
  f.links[0].emit('click');
  assert.equal(about.open, false);
  assert.equal(f.nav.classList.contains('is-open'), false);
}
{
  assert.match(css, /@media\s*\(min-width:981px\)[\s\S]*?\.nav-list\{gap:18px\}/);
  assert.match(css, /@media\s*\(min-width:981px\) and \(max-width:1100px\)[\s\S]*?\.nav-list\{gap:14px\}/);
  assert.match(css, /@media\s*\(min-width:1351px\)[\s\S]*?\.nav-list\{gap:28px\}/);
  assert.match(css, /@media\(max-width:980px\)[\s\S]*?\.nav-dropdown\[open\]>.sub-menu\{display:block\}/);
}
console.log('PASS: desktop hover/exit, sibling closing, Escape, pointer gating, mobile tap and responsive spacing.');
