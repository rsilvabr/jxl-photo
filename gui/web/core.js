"use strict";
// Shared by every screen: the server, the words, small helpers.
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const TOKEN = document.documentElement.dataset.token;
const calm = matchMedia("(prefers-reduced-motion: reduce)");

const App = { lang: "en", words: {}, state: null, photos: null, kinds: null, screen: "", handlers: {} };

async function post(path, body = {}) {
  const r = await fetch("/api/" + path, {
    method: "POST", headers: { "X-Token": TOKEN, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    let e = {};
    try { e = await r.json(); } catch { /* an empty refusal */ }
    const x = new Error(e.error || "err.internal");
    x.key = e.error || "err.internal"; x.detail = e.detail || "";
    throw x;
  }
  return r.headers.get("Content-Type").startsWith("application/json") ? r.json() : r.arrayBuffer();
}
const get = async path => (await fetch("/api/" + path, { headers: { "X-Token": TOKEN } })).json();
const thumb = id => `/api/thumb?id=${encodeURIComponent(id)}&t=${TOKEN}`;

// Where a line of Japanese may not end: between a number and its counter, in "4〜5", in the middle of 切り替え or 書き出し.
// And where it may, though Latin follows: after 、 (\u200b).
const KEPT = /もう一度|はい、|だけ|そのため|そのもの|その間|として|方法/g;                    // (words the browser breaks in two)
const whole = s => s.replace(KEPT, w => [...w].join("\u2060")).replace(/(\d|\}) (?=[\u3040-\u9fff])/g, "$1\u00a0").replace(/([A-Za-z]) (?=[はがをにのでともへや])/g, "$1\u00a0").replace(/ \/ /g, "\u00a0/\u00a0").replace(/(\d)〜(?=\d)/g, "$1\u2060〜\u2060").replace(/([\u4e00-\u9fff][いえきけしちびみめり])(?=[込出分切合始戻換替残比直終返違])/g, "$1\u2060").replace(/、(?=[\w{])/g, "、\u200b");
// --- words by key, with {n: 3} for the numbers in them; key + ".one" is used for n = 1 when it exists
function t(key, v = {}) {
  const w = App.words, k = App.made && w[key + ".plain"] ? key + ".plain" : key;       // all of Sync was made in this window (today.js): then no word of the scripts is said
  let s = (v.n === 1 && w[k + ".one"]) || w[k];
  if (s === undefined) return key;
  if (App.lang === "ja" && !s.ja && s === w[k + ".one"]) s = w[k] || s;      // Japanese has no word of its own for a single one
  s = App.lang === "ja" && s.ja ? whole(s.ja) : s[App.lang] || s.en;
  // (in Japanese the space after a {t} is for Latin: "15 秒かかりました", "Masters は")
  return s.replace(/\{(\w+)\}(\u00a0?)/g, (_, k, gap) => { const x = typeof v[k] === "number" ? num(v[k]) : String(v[k] ?? ""); return x + (/[\u3040-\u9fff]$/.test(x) ? "" : gap); });
}
// What is said of the TIFFs the encoder takes for film scans. d: the distance it gives them, whatever is chosen here: 0,
// a number of the user's own jxl-photo settings, or null, not known; then nothing is promised. guess: one of them has no
// sign of a scan but only none of a camera (gui/probe.py: kinds), so it is "treated as", never "is".
// chosen: that distance was chosen in Convert, for this window (more.js).
const scansOf = items => { const mine = Convert.opts.masters?.scan ?? null, l = items.filter(i => i.treat === "scan"), d = new Set(l.map(i => mine ?? i.scan_d ?? null)); return { n: l.length, guess: l.some(i => i.guess), d: d.size === 1 ? [...d][0] : null, chosen: mine != null }; };
// Up to MASTER the JXL of a TIFF is called a master, above it a copy; only up to FREES does Free up space take the TIFF (gui/convert.py: MASTERS, FREES).
const MASTER = 0.3, FREES = 0.1;
const keepsSays = d => t(d > MASTER ? "cv.not_archive" : d > FREES ? "cv.archive_near" : d ? "cv.archive" : "cv.lossless");
// The name of a conversion (gui/convert.py: above_any).
const taskName = r => t(r.task === "masters" && r.above_any ? "mk.copies" : "task." + r.task);
// When several photos fail for no fault of their own (gui/faulty.py).
const faulty = x => (x ? el("p", { class: "note mine faulty" }, t(x.n ? "res.faulty" : "res.faulty_twice", x)) : null);
const scanSays = (key, { n, guess, d, chosen }) => t(key + (guess ? "_q" : ""), { n, e: d == null ? period() : t(key + (d ? (chosen ? ".mine" : ".at") : ".free"), { n, d: exactly(d) }) });
// The colours of photos (gui/colours.py): counted as the server counts them, the greys apart, whatever their profile is called.
function coloursOf(items) {
  const names = new Map(), c = { none: 0, grey: 0, unknown: 0, reading: 0 };
  for (const i of items) {
    const k = i.grey ? "grey" : i.colour == null ? "reading" : i.colour === "" ? "none" : i.colour === "?" ? "unknown" : "";
    if (k) c[k]++; else names.set(i.colour, (names.get(i.colour) || 0) + 1);
  }
  return { names: [...names].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)), ...c };
}
const REST = ["grey", "none", "unknown", "reading"];
// "31 ProPhoto, 16 sRGB, 2 without a profile": three names at the most. Photos that are all alike need no number.
function coloursSay(c, rest = REST) {
  const more = rest.filter(k => c[k]), few = c.names.slice(0, 3), others = c.names.slice(3).reduce((a, x) => a + x[1], 0);
  if (c.names.length + more.length === 1) return c.names.length ? c.names[0][0] : t(`col.all.${more[0]}`);
  return [...few.map(([a, n]) => t("col.count", { a, n })), others && t("col.others", { n: others }), ...more.map(k => t("col." + k, { n: c[k] }))].filter(Boolean).join(comma());
}
const LOCALES = { en: "en-US", pt: "pt-BR", ja: "ja-JP" }, locale = () => LOCALES[App.lang] || LOCALES.en;
// What stands between two pieces of a sentence, and between two sentences: Japanese has its own, and no space after a full stop. (A colon is ": " there too.)
const marks = (ja, other) => () => (App.lang === "ja" ? ja : other);
const comma = marks("、\u200b", ", "), gap = marks("", " "), period = marks("。", "."), periods = marks("。", ". "), ended = s => (App.lang === "ja" ? s : s + ".");      // ended: a few words that are no sentence
const exactly = d => d.toLocaleString(locale(), { maximumFractionDigits: 4 });      // (a distance as it was given)
const shapes = {};                                           // making one takes longer than using it a thousand times
const num = (x, d = 0) => (shapes[locale() + d] ??= new Intl.NumberFormat(locale(), { maximumFractionDigits: d, minimumFractionDigits: d })).format(x);
const dist = d => d.toLocaleString(locale(), { maximumFractionDigits: 2 });
function bytes(b) {
  const u = ["KB", "MB", "GB", "TB"];
  let i = 0, x = b / 1024;
  while (x >= 1000 && i < 3) { x /= 1024; i++; }
  return `${num(x, i === 0 || x >= 100 ? 0 : x >= 10 && i < 2 ? 0 : 1)}\u00a0${u[i]}`;
}
function duration(s) {
  s = Math.max(1, Math.round(s));
  if (s < 60) return t("time.s", { n: s });
  if (s < 3600) return t("time.m", { n: Math.round(s / 60) });
  return t("time.h", { h: Math.floor(s / 3600), m: Math.round(s % 3600 / 60) });
}

// The numbers a user types. The server does the same again (convert.py).
const MAX_D = 25, LONG = [320, 20000];
// fine: a master of a TIFF, by a libjxl that goes down to 0.01 (programs.js). A small distance never becomes 0: "without loss" is another wish.
const cleanDistance = (x, fine = false) => { const d = Math.round(x * 100) / 100, least = fine ? 0.01 : 0.05; return d < 0.01 ? 0 : Math.min(MAX_D, Math.max(least, d)); };
const cleanLong = n => Math.min(LONG[1], Math.max(LONG[0], Math.round(n)));
// Somebody's own sharpening is one value with its three numbers, "own_RADIUS_AMOUNT_THRESHOLD" (gui/engine.py: sharpening, SHARP).
const SHARP = [[0.3, 10, 2], [1, 300, 0], [0, 50, 0]], SHARP_IS = { screen: [0.8, 60, 0], print: [3.24, 77, 0] };      // what the other two are, to begin with (the scripts' SHARPEN_PRESETS)
const ownSharp = l => "own_" + l.map((x, n) => { const [least, most, k] = SHARP[n]; return Math.min(most, Math.max(least, Math.round(x * 10 ** k) / 10 ** k)); }).join("_");
const sharpOf = v => (v?.startsWith("own_") ? v.split("_").slice(1).map(Number) : null);
const typed = s => { const x = String(s).normalize("NFKC").trim().replace(/[,。、]/, "."); return /^\d*\.?\d+$|^\d+\.$/.test(x) ? +x : NaN; };

// "today at 15:12", "yesterday at 9:05", "12 Dec at 22:14"; seconds since 1970
function when(s) {
  const d = new Date(s * 1000), day = x => new Date(x.getFullYear(), x.getMonth(), x.getDate());
  const ago = Math.round((day(new Date()) - day(d)) / 864e5), h = d.toLocaleTimeString(locale(), { hour: "numeric", minute: "2-digit" });
  const old = new Date().getFullYear() !== d.getFullYear();
  return t("when.at", { d: ago === 0 ? t("when.today") : ago === 1 ? t("when.yesterday") : d.toLocaleDateString(locale(), { day: "numeric", month: "short", ...(old ? { year: "numeric" } : {}) }), h });
}
const programName = () => ["JXL Photo", App.state?.version].filter(Boolean).join(" ");
const upper = s => s.charAt(0).toUpperCase() + s.slice(1);

function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) hears(e, k.slice(2), v);
    else if (typeof v === "boolean" && k.startsWith("aria-")) e.setAttribute(k, v);      // "true" or "false": an empty one says nothing
    else if (v === true) e.setAttribute(k, "");
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...kids.flat(9).filter(x => x != null && x !== false));
  return e;
}

// What an element does on an event is looked up when it comes: renew() can give it something else to do.
function hears(e, type, f) {
  if (!e.does) e.does = {};
  if (!(type in e.does)) e.addEventListener(type, ev => e.does[type]?.(ev));
  e.does[type] = f;                                          // (null: nothing any more; it is never listened to twice)
}

// The same as fill(), for a box somebody may be pointing at: what is there already stays
// the same element and only says something else. A button that is held down while the box
// changes is still the one that is let go, and no focus moves by itself.
const known = e => e.id || e.dataset?.line || e.dataset?.mode || e.dataset?.how || "";
const alike = (a, b) => a.nodeName === b.nodeName && (a.nodeType !== 1 || known(a) === known(b) && a.classList[0] === b.classList[0]);
function renew(box, ...kids) {
  const all = () => $$("button, input, select, summary", box), at = all().indexOf(document.activeElement);
  into(box, kids.flat(9).filter(x => x != null && x !== false && x !== 0).map(x => (x instanceof Node ? x : document.createTextNode(x))));
  if (at >= 0 && !box.contains(document.activeElement)) all()[at]?.focus({ preventScroll: true });
}
function into(box, kids) {
  const was = [...box.childNodes], now = [];
  let from = 0;
  for (const x of kids) {
    const at = was.findIndex((e, n) => n >= from && alike(e, x));
    if (at < 0) { now.push(x); continue; }
    become(was[at], x);
    now.push(was[at]);
    from = at + 1;
  }
  if (now.length === was.length && now.every((e, n) => e === was[n])) return;
  for (const e of was) if (!now.includes(e)) box.removeChild(e);
  now.forEach((e, n) => { if (box.childNodes[n] !== e) box.insertBefore(e, box.childNodes[n] || null); });      // (one that stays where it is is not moved: that would take the focus from it)
}
function become(e, x) {
  if (e.nodeType !== 1) { if (e.nodeValue !== x.nodeValue) e.nodeValue = x.nodeValue; return; }
  const list = e.nodeName === "DETAILS" && e.firstElementChild?.textContent === x.firstElementChild?.textContent, keep = name => list && name === "open";      // the same list, which somebody opened or closed
  for (const { name } of [...e.attributes]) if (!x.hasAttribute(name) && !keep(name)) e.removeAttribute(name);
  for (const { name, value } of [...x.attributes]) if (e.getAttribute(name) !== value && !keep(name)) e.setAttribute(name, value);
  for (const k of Object.keys(e.does || {})) if (!x.does?.[k]) e.does[k] = null;
  for (const [k, f] of Object.entries(x.does || {})) hears(e, k, f);
  const chosen = x.nodeName === "SELECT" ? x.value : null;
  into(e, [...x.childNodes]);
  if (chosen !== null) e.value = chosen;
}

// A box is made anew after each choice; the keyboard stays on the same control in it.
function fill(box, ...kids) {
  const all = () => $$("button, input, select, summary", box), at = all().indexOf(document.activeElement);
  box.replaceChildren(...kids.flat(9).filter(x => x != null && x !== false && x !== 0));
  if (at >= 0) all()[at]?.focus({ preventScroll: true });
}
// The folders in which lies what was made from other photos here (gui/results.py: names).
const madeIn = x => listed([...x.a, ...(x.beside ? [t("says.made.beside")] : [])]);
const listed = a => (App.lang === "ja" ? a.join(comma()) : new Intl.ListFormat(locale(), { type: "conjunction" }).format(a));

function applyWords() {
  document.documentElement.lang = { pt: "pt-BR", ja: "ja" }[App.lang] || "en";
  for (const e of $$("[data-s]")) e.textContent = t(e.dataset.s);
}

let toastTimer;
function toast(e) {
  const box = $("#toast");
  $("p", box).textContent = typeof e === "string" ? e : t(e.key || "err.internal") + (e.detail ? ` (${e.detail})` : "");
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (box.hidden = true), 9000);
}
$("#toast button").addEventListener("click", () => ($("#toast").hidden = true));
const attempt = f => async (...a) => { try { return await f(...a); } catch (e) { if (!e.key) console.error(e); toast(e); } };

const on = (type, f) => (App.handlers[type] ??= []).push(f);
const emit = (type, ev) => { for (const f of App.handlers[type] || []) f(ev); };

// It listens before it asks how things are, and keeps what it hears until the page stands (hear): what happened in
// between was lost before, and a small folder, read that quickly, looked unfinished for ever.
let early = [];
function listen() {
  const s = new EventSource("/api/events?t=" + TOKEN);
  s.onmessage = m => { const ev = JSON.parse(m.data); if (early) early.push(ev); else emit(ev.t, ev); };
  return new Promise(ok => { s.onopen = s.onerror = ok; });
}
function hear() {
  const all = early; early = null;
  for (const ev of all) try { emit(ev.t, ev); } catch (e) { console.error(e); }
}

// Enter that only takes what the Japanese input proposes is not yet the end of typing.
addEventListener("keydown", e => { if (e.isComposing) e.stopImmediatePropagation(); }, true);

// The pages. Each one says of itself what main.js has to know, all of it optional:
//   start()       once, before anything is known   begin(state)  once, with the server's first answer
//   show(from)    it comes to the front            leave(to)     it goes
//   words()       another language was chosen: what is not a data-s is written anew
//   keys(e)       a key no field has taken         escape()      that key, also out of a field
//   drop(names)   files were dropped while it is in front; without it they are photos to open (photos.js)
const Pages = {};
const page = (id, its) => { Pages[id] = its; };

function press(group, attr, value) {
  for (const b of $$("button", group)) {
    const is = b.dataset[attr] === String(value);
    b.classList.toggle("on", is);
    b.setAttribute(b.getAttribute("role") === "radio" ? "aria-checked" : "aria-pressed", is);
  }
}

// --- tooltips, from data-tip
{
  const tip = $("#tip");
  let timer;
  const show = e => {
    const b = e.target.closest?.("[data-tip]");
    if (!b) return hide();                                   // a button that was just switched off never says "out"
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (!b.isConnected || !b.offsetParent) return;
      tip.textContent = t(b.dataset.tip);
      tip.hidden = false;
      const r = b.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
      tip.style.left = Math.min(innerWidth - w - 8, Math.max(8, r.left + r.width / 2 - w / 2)) + "px";
      tip.style.top = (r.top - h - 8 > 4 ? r.top - h - 8 : r.bottom + 8) + "px";
    }, 450);
  };
  const hide = () => { clearTimeout(timer); tip.hidden = true; };
  addEventListener("pointerover", show); addEventListener("focusin", e => { if (e.target.matches?.(":focus-visible")) show(e); });
  addEventListener("pointerout", hide); addEventListener("focusout", hide); addEventListener("pointerdown", hide, true);
}
