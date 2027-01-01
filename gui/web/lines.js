"use strict";
// The lines of the folder lists. A card of Sync with more than one folder opens
// and shows them: which folder, what is different in it, and its state. The
// states are the server's (lines.py); here are only the words for them. A line
// keeps its element, its place and its height while its state changes.
const Lines = {
  shells: new Map(),                                          // preset -> its card, built once
  left: false,                                                // only what is left
  shut: { at: 0, names: new Set() }, moved: 0, near: "",      // of this run: closed by hand, scrolled by hand, the line last shown

  many: p => p.rows.length > 1,
  get any() { return Today.s.presets.some(this.many); },
  // While a run goes on, and until its end is put away, the states are the run's.
  get live() { return Now.shown; },

  // --- open and closed. The user's word is kept; a step that begins opens by itself.

  isOpen(p) {
    if (!this.many(p)) return false;
    const r = this.live && Go.r, i = r ? r.steps.findIndex(s => s.name === p.name) : -1;
    if (r && this.shut.at === r.at && this.shut.names.has(p.name)) return false;
    return (App.state.settings.open || []).includes(p.name) || i >= 0 && i <= (r.far ?? r.i) && (Go.begun(r) || !r.done);
  },
  toggle(name) {
    const p = Today.by.get(name), was = this.isOpen(p), at = this.live ? Go.r.at : 0, set = App.state.settings;
    if (this.shut.at !== at) this.shut = { at, names: new Set() };
    this.shut.names[was ? "add" : "delete"](name);
    set.open = (set.open || []).filter(n => n !== name).concat(was ? [] : [name]);
    post("settings", { open: set.open }).catch(() => 0);
    Today.render();
  },

  // --- one line, in words

  // What each switch is for, with what is known of it: a line; in a list that a program
  // writes an event, with all the lines it has now. {key, src: its folder, xs: its lines, ..}
  known: new WeakMap(),
  of(p) {
    const had = this.known.get(p.lines || p), live = !!this.live, by = new Map();
    if (had?.live === live && had.lang === App.lang) return had.out;
    (p.lines || []).forEach(x => { const k = x.unit || x.key; by.has(k) || by.set(k, []); by.get(k).push({ ...x, row: p.rows[x.n - 1] }); });      // (they stand in the order in which they run)
    const uniq = (xs, k) => { const m = new Map(xs.flatMap(x => x[k] || []).map(o => [JSON.stringify(o), o])); return m.size ? [...m.values()] : undefined; };
    const out = [...by].map(([key, xs]) => {
      const u = p.units?.[key] || {}, { row, off } = xs[0];
      return { key, row, xs, n: xs[0].n, src: u.src || row.src, event: xs[0].unit ? this.holds(xs) : "", s: this.sum(xs.map(x => live && x.now || x.was)), quick: live ? null : this.quicks(xs.map(x => x.quick)),
        off: !!off, fresh: xs.some(x => x.new), dry: uniq(xs, "dry"), bare: uniq(xs, "bare"), fixed: !!u.fixed, why: off && (u.with || u.was) ? { with: u.with, was: u.was } : null };
    });
    this.known.set(p.lines || p, { live, lang: App.lang, out });
    return out;
  },
  // What of an event the list names now.
  holds(xs) {
    const n = xs.filter(x => this.PHOTO.test(x.row.src)).length, m = xs.length - n;
    return m === 1 && !n ? t("sw.whole_folder") : [m && t("sw.folders", { n: m }), n && t("sw.photos", { n })].filter(Boolean).join(comma());
  },
  // The states of the lines of one event as one, in the same words: the first of
  // these that one of them has, with the numbers of all.
  RANK: ["check", "work", "wait", "later", "stopped", "lost", "word", "gone", "look", "changed", "stale", "unknown", "never", "notbegun", "todo", "made", "through", "none", "idle", "empty", "off", "menu"],
  sum(all) {
    if (all.length < 2) return all[0];
    const s = { ...all.reduce((a, b) => (this.RANK.indexOf(b.s) < this.RANK.indexOf(a.s) ? b : a)) }, at = all.map(x => x.at).filter(Boolean);
    if (s.s === "check" || s.s === "work") return { s: s.s, a: all.filter(x => !["check", "work", "wait", "later"].includes(x.s)).length, n: all.length };
    for (const k of ["todo", "over", "same", "need"]) s[k] = all.reduce((a, x) => a + (x[k] || 0), 0);
    if (s.s === "through") s.a = all.reduce((a, x) => a + (x.a || 0), 0);
    return { ...s, at: at.length ? Math.min(...at) : undefined, ran: all.every(x => x.ran || x.s === "made"), fresh: all.every(x => x.fresh), recipe: all.some(x => x.recipe), after: all.find(x => x.after)?.after };
  },
  quicks(all) {
    if (all.length < 2) return all[0];
    const told = all.filter(x => x?.s === "told"), n = k => told.reduce((a, x) => a + (x[k] || 0), 0);
    return all.find(x => x && x.s !== "told") || (told.length ? { s: "told", at: Math.min(...told.map(x => x.at)), n: n("n"), new: n("new"), again: n("again"), dim: n("dim"), links: n("links"), part: told.length < all.length || told.some(x => x.part), after: told.find(x => x.after)?.after } : null);
  },
  done: s => ["none", "made", "empty", "idle"].includes(s.s) && !s.after,

  // {text, tick, look: its action is to look at the step, bad, at: a step is at it, x: how far}
  say(s) {
    const made = () => (s.todo && s.over >= s.todo ? t("ln.remade", { n: s.todo }) : [s.todo && t("ln.made", { n: s.todo }), s.over && t("ln.over", { n: s.over })].filter(Boolean).join(comma())), need = s.need && t("today.needs", { n: s.need });
    const and = (...a) => a.filter(Boolean).join(comma()), more = s.after ? t("today.and_after", { a: s.after }) : "";
    switch (s.s) {
      // A look by the scripts counts what there is to make, not how much of it is
      // there already. Only when the toolkit does tell them apart does the page.
      case "todo": { const fresh = Math.max(0, s.todo - s.over); return { text: (s.over ? [fresh && t("ln.new", { n: fresh }), t(s.recipe ? "ln.redo" : "ln.again", { n: s.over })].filter(Boolean).join(comma()) : t("today.n_todo", { n: s.todo })) + more, some: true, tip: !s.over && t("ln.todo_tip") }; }
      case "none": return s.after ? { text: t("today.later", { a: s.after }) } : { text: t("ln.none"), tick: s.ran };
      case "empty": return { text: s.after ? t("today.later", { a: s.after }) : t("ln.empty") };
      case "made": return { text: made() + more, tick: !s.after && s.ran !== false };
      case "look": return { text: s.ran ? [made(), need].filter(Boolean).join(comma()) || t("today.look_some") : [s.todo && t("today.n_todo", { n: s.todo }), need].filter(Boolean).join(comma()) || t("today.look_some"), bad: true };
      case "gone": return s.after ? { text: t("today.later", { a: s.after }) } : { text: t("ln.gone"), bad: true, look: true };
      case "word": return { text: and(upper(rowWord({ state: s.w })), s.todo && made(), need), bad: true, look: true };
      case "stopped": return { text: and(s.n ? t("ln.stopped", { a: num(s.a), n: s.n }) : t("ln.stopped0"), need), bad: true, look: !s.ran };
      case "never": return { text: t(s.fresh ? "ln.fresh" : "ln.never"), look: true };
      case "changed": case "stale": case "unknown": return { text: t("ln." + s.s), look: true };
      case "lost": return { text: t("ln.lost"), bad: true, look: true };
      case "idle": return { text: t("today.nothing.any") };
      case "notbegun": return { text: upper(t("end.not_run")) };
      case "off": return { text: t("ln.off") };
      case "menu": return { text: t("ln.menu") };
      case "later": return { text: t("ln.later") };
      case "check": return { text: s.n ? t("ln.check", { a: num(s.a), n: s.n }) : t("now.checking"), at: true, x: 0 };
      case "work": return { text: t(s.kind === "passed" ? "ln.passed" : "ln.work", { a: num(s.a), n: s.n }), at: true, x: s.a / s.n };
      case "through": return { text: [s.a ? t("ln.through", { n: s.a }) : t("ln.through0"), need].filter(Boolean).join(comma()), tip: t("ln.through_tip"), bad: !!need };
      default: return { text: t("today.queued") };
    }
  },
  words(s) { const v = this.say(s); return v.text + (s.at ? " · " + when(s.at) : ""); },

  // --- its name, and what is different in it

  // A folder by what is new in it: what all of the list begin with stands once above them.
  path(row) {
    const [a, i, , j] = marked(row);
    return i > 1 && j > 0 ? a.slice(0, i) : a.filter((x, n) => x || n < 2);
  },
  // A path without the folder that is the last one of every event.
  parts(src) { const a = src.split("\\"), m = Today.s.presets.flatMap(p => p.rows).find(r => r.marker)?.marker.toLowerCase(); return a.length > 2 && a.at(-1).toLowerCase() === m ? a.slice(0, -1) : a; },
  // The names of all that is in a list, by its folder: {at: folder -> path, root: how many
  // folders all begin with}. (Worked out once for a list: 300 lines ask for it one by one.)
  named: new WeakMap(),
  names(p) {
    if (this.named.has(p.rows)) return this.named.get(p.rows);
    const at = new Map(), all = [];
    for (const x of this.of(p)) { const a = x.event ? this.parts(x.src) : this.path(x.row); all.push(a); at.set(x.src, a); for (const y of x.xs) at.set(y.row.src, a); }
    const same = (x, i) => all.every(a => i < a.length - 1 && a[i].toLowerCase() === x.toLowerCase());
    let n = 0;
    while (all.length && n < all[0].length && same(all[0][n], n)) n++;
    const v = { at, root: all.length && all[0].slice(0, n).join("") ? n : 0, first: all[0] || [] };
    this.named.set(p.rows, v);
    return v;
  },
  name(p, src) { const v = this.names(p), a = v.at.get(src); return a ? a.slice(v.root) : null; },
  // The folder at work, in a few words: inside an export folder the event's
  // name, the start of it, and the folder behind it.
  called(l) {
    const p = Today.by.get(l.name), all = this.parts(l.folder), a = p && this.name(p, l.folder) || all.slice(Math.max(all.length - 2, /^[a-z]:$/i.test(all[0]) && all.length > 1 ? 1 : 0));      // (never the drive's letter alone before it)
    return a.slice(-2).map(s => (s.length > 26 ? s.slice(0, 25).trimEnd() + "…" : s)).join("\\") || l.folder;
  },
  PHOTO: /\.(jxl|jpe?g|jfif|jpe|png|tiff?)$/i,
  FACTS: ["way", "size", "sharpen", "icc"],
  fact(row, k) { return k === "way" ? wayOf(row) : row[k] === "none" ? "" : row[k] || ""; },
  shared(p, k) { const v = this.fact(p.rows[0] || {}, k); return p.rows.every(r => this.fact(r, k) === v) ? v : null; },
  fine(k, v) {
    if (k === "way") return v;
    if (k === "sharpen") return t("ln.sharp_" + (v || "none"));
    if (k === "icc") return v ? tail(v) : t("ln.icc_own");
    const m = /^(\w+):(.+)$/.exec(v || "");
    return !m ? t("ln.full") : m[1] === "long" ? t("what.px", { n: m[2] }) : m[1] === "percent" ? num(+m[2]) + "%" : t("ln.short", { n: m[2] });
  },
  differs(p, row, ks) { return ks.map(k => this.fine(k, this.fact(row, k))).filter(Boolean).join(comma()); },

  // --- the elements

  // The card of a preset: today's button and, where its list has more than one
  // folder, a second one that opens it.
  shell(p) {
    let c = this.shells.get(p.name);
    if (!c) {
      const name = p.name;
      c = { box: el("div", { class: "pcard", "data-card": name }), head: Today.card(p), by: new Map() };
      c.more = el("button", { class: "opens", "data-open": name, onclick: () => this.toggle(name) }, el("span"), el("i", { "aria-hidden": "true" }));
      c.only = el("button", { class: "link only-left", "data-left": name, onclick: () => { this.left = !this.left; Today.render(); } });
      // The switch for all of it, and for what its list gets later.
      c.all = Switch.box(() => { const q = Today.by.get(name); Switch.set({ name, keys: null, on: !!(q.off || q.all_off) }); });
      c.seen = See.button(() => [name, null, name]); c.seen.tabIndex = 0; c.seen.dataset.tip = "see.all";
      c.bar = el("div", { class: "opener" }, c.all, c.more, c.only, c.seen);
      // Of one folder and no list: the folder, its photos, and for a routine made here the switch of all of it.
      const seen = See.button(() => [name, null, name]), open = this.opener(() => ({ what: "line", name, key: this.of(Today.by.get(name))[0].key }));
      seen.tabIndex = open.tabIndex = 0;
      c.sw = Switch.box(() => { const q = Today.by.get(name); Switch.set({ name, keys: null, on: !!q.all_off }); });
      c.one = el("div", { class: "opener one" }, c.sw, el("span", { class: "out" }), seen, open);
      c.keep = el("p", { class: "keep" }, el("span"), " ", el("button", { class: "link", "data-keep": name, onclick: () => Switch.set({ name, keys: Switch.kept(Today.by.get(name)).map(k => k.key), on: true }) }));
      c.facts = el("p", { class: "common" }, el("span")); c.back = el("button", { class: "link", "data-back": name, onclick: () => Order.send({ of: "lines", name }) }); c.list = el("ul", { class: "ln", onkeydown: e => this.keys(e, c.list), onfocusin: e => this.stop(c.list, e.target) }); c.hid = el("p", { class: "hid", role: "status" });
      c.list.id = "ln-" + ++this.count; c.more.setAttribute("aria-controls", c.list.id);
      c.in = el("div", { class: "folders" }, c.facts, c.list, c.hid);
      this.shells.set(name, c);
    }
    return c;
  },
  count: 0,

  card(p, wide) {
    const c = this.shell(p), many = this.many(p), one = p.rows.length === 1, open = this.isOpen(p), left = this.live ? [] : Switch.kept(p), parts = [c.head, many && c.bar, one && c.one, left.length && c.keep, open && c.in].filter(Boolean);
    c.box.className = ["pcard", many && "many", one && "lone", (wide || open) && "wide", open && "open"].filter(Boolean).join(" ");
    sync(c.head, Today.card(p));
    if (parts.length !== c.box.children.length || parts.some((x, i) => c.box.children[i] !== x)) c.box.replaceChildren(...parts);
    if (left.length) {
      put(c.keep.firstChild, t("sw.kept", { n: left.length })); c.keep.firstChild.title = left.map(k => k.src).join("\n");
      put(c.keep.lastChild, t("qk.on")); c.keep.lastChild.disabled = Switch.locked; c.keep.lastChild.setAttribute("aria-label", `${t("qk.on")}: ${p.name}${comma()}${left.map(k => k.src).join(comma())}`);
    }
    if (one) {
      const at = p.rows[0].src;
      put($("span", c.one), tail(at.replace(/\\+$/, "")) || at); $("span", c.one).title = at;
      for (const [b, key] of [[c.one.children[2], "see.tip"], [c.one.children[3], "ln.open_folder"]]) b.setAttribute("aria-label", `${t(key)}: ${p.name}`);
      c.sw.hidden = !(p.made && Switch.can(p));
      if (!c.sw.hidden) Switch.put(c.sw, !p.all_off, p.name, t("sw.all_tip"));
    }
    if (!many) return;
    const n = this.of(p).length, says = [t("ln.folders", { n }), p.off && t("sw.off_here", { n: p.off })].filter(Boolean).join(" · ");
    put(c.more.firstChild, says); c.more.classList.toggle("warn", !!p.off);
    c.more.setAttribute("aria-expanded", open); c.more.setAttribute("aria-label", `${p.name}: ${says}`);
    c.all.hidden = !Switch.can(p); c.seen.setAttribute("aria-label", `${t("see.all")}: ${p.name}`);
    if (!c.all.hidden) Switch.put(c.all, p.off >= n || p.all_off ? false : p.off ? "mixed" : true, t("sw.all_of", { a: p.name }), t("sw.all_tip"));
    c.only.hidden = !open; put(c.only, t("ln.left")); c.only.setAttribute("aria-pressed", this.left);
    if (open) this.fill(c, p);
  },

  fill(c, p) {
    const all = this.of(p), { root, first } = this.names(p), events = all.some(x => x.event), differ = this.FACTS.filter(k => !(events && k === "way") && this.shared(p, k) == null), sharp = this.shared(p, "sharpen"), by = p.first || p.list?.by;
    const hand = !this.live && Order.o.lines.includes(p.name), moves = !this.live && Switch.can(p) && !!p.list && all.length > 1;
    if (hand !== (c.back.parentNode === c.facts)) hand ? c.facts.append(c.back) : c.back.remove();
    put(c.back, t("or.back_list")); c.back.disabled = Switch.locked;
    c.list.classList.toggle("moves", moves);
    put(c.facts.firstChild, [root && t("ln.in", { a: first.slice(0, root).join("\\") + "\\" }), sharp && this.fine("sharpen", sharp), by && p.list?.at && t("ln.list_by", { a: by, d: when(p.list.at) }), p.fixed && Switch.can(p) && t(Switch.fixed(p)), hand && t("or.hand")].filter(Boolean).join("  ·  "));
    c.list.classList.toggle("plain-names", !differ.length && !events); c.list.classList.toggle("can", Switch.can(p)); c.list.setAttribute("aria-label", p.name);
    const seen = new Set(), want = [];
    let hidden = 0;
    for (const x of all) {
      let li = c.by.get(x.key);
      if (!li) c.by.set(x.key, li = this.make(p.name, x.key));
      seen.add(x.key); this.show(li, p, x, differ);
      if (this.left && !x.off && this.done(x.s) && !Quick.finds(x.quick)) hidden++; else want.push(li);
    }
    for (const k of c.by.keys()) if (!seen.has(k)) c.by.delete(k);
    if (want.length !== c.list.children.length || want.some((li, i) => c.list.children[i] !== li)) {
      // The keyboard goes on to the next line when its own is hidden.
      const at = document.activeElement?.closest(".ln") === c.list ? all.findIndex(x => x.key === document.activeElement.closest("li").dataset.key) : -1, b = document.activeElement;
      c.list.replaceChildren(...want);
      if (at >= 0) (want.includes(b.closest("li")) ? b : want.find(li => all.findIndex(x => x.key === li.dataset.key) > at)?.lastChild || want.at(-1)?.lastChild || c.only).focus({ preventScroll: true });
    }
    if (want.length && !$("[tabindex='0']", c.list)) this.stop(c.list, this.first(want[0]));
    c.hid.hidden = !hidden; put(c.hid, hidden ? t("ln.hidden", { n: hidden }) : "");
  },

  first: li => (li.firstChild.hidden ? li.lastChild : li.firstChild),
  // One stop for Tab in a list; the arrows go from line to line, and from its
  // switch to its action, its folder and back.
  stop(ul, b) {
    if (!b.matches("button") || b.tabIndex === 0) return;
    for (const x of $$("[tabindex='0']", ul)) x.tabIndex = -1;
    b.tabIndex = 0;
  },
  keys(e, ul) {
    if (e.altKey) { if (ul.classList.contains("moves")) Order.key(e, "lines", ul.closest("[data-card]").dataset.card); return; }
    const li = e.target.closest("li"), all = [...ul.children], at = all.indexOf(li), k = e.key;
    if (!li) return;
    const some = $$("button:not(:disabled):not([hidden])", li), to = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: all.length - 1 }[k];
    if (to == null && k !== "ArrowLeft" && k !== "ArrowRight") return;
    e.preventDefault();
    if (to == null) (k === "ArrowLeft" ? some[0] : some.at(-1)).focus();
    else if (all[to]) (e.target.matches(".sw") ? this.first(all[to]) : !e.target.matches(".ico") && $(".st button:not(:disabled)", all[to]) || all[to].lastChild).focus();
  },

  opener(of) {
    const b = el("button", { class: "ico", tabindex: -1, "data-tip": "ln.open_folder", onclick: attempt(() => post("reveal", of())) });
    b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3.500 18.500v-13h6l2 2.500h9v10.500z"/></svg>';
    return b;
  },
  make(name, key) {
    const open = this.opener(() => ({ what: "line", name, key })), see = See.button(() => [name, [key], this.titled(name, key)]);
    const sw = Switch.box(() => { const p = Today.by.get(name), x = p && this.of(p).find(y => y.key === key); if (x) Switch.set({ name, keys: [key], on: x.off }); });
    sw.tabIndex = -1;
    return el("li", { "data-key": key, "data-mv": key }, sw, el("span", { class: "nm" }), el("span", { class: "df" }), el("span", { class: "st" }), see, Order.grip("lines", name, "", -1), open);
  },
  // What a unit is called in a sentence.
  titled(name, key) { const p = Today.by.get(name), x = p && this.of(p).find(y => y.key === key); return x ? this.called({ name, folder: x.src }) : name; },
  // Only what is new in a line is written: 300 of them are nothing then.
  show(li, p, x, differ) {
    const a = this.name(p, x.src), what = [x.event, this.differs(p, x.row, differ)].filter(Boolean).join(comma()), id = [App.lang, x.src, a.join("\\"), what].join("|");
    if (li.dataset.id !== id) {
      li.dataset.id = id;
      const [, nm, df] = li.children;
      // Of a long name the end is cut, never the folders around it.
      nm.replaceChildren(...a.map((s, i) => el("span", { class: s.length > 14 ? "long" : "" }, (i ? "\\" : "") + s))); nm.title = x.xs.map(y => y.row.src).slice(0, 20).join("\n");
      df.textContent = what; df.title = what;
      $(".grip", li).setAttribute("aria-label", t("or.move", { a: a.join("\\") }));
      li.lastChild.setAttribute("aria-label", t("ln.open_folder") + ": " + a.join("\\")); $(".see", li).setAttribute("aria-label", t("see.tip") + ": " + a.join("\\"));
    }
    const can = Switch.can(p) && !(x.fixed && (!x.off || !p.to_come)), sw = li.firstChild, why = x.why && Switch.why(p.name, x.src, x.why);
    sw.hidden = !can; $(".grip", li).disabled = Switch.locked;
    if (can) Switch.put(sw, !x.off, `${p.name} ${a.join("\\")}`, why || "");
    // One that is off says so, and what the dates found in it. During a run, and
    // at its end, the run's own word stands.
    const aside = x.off && (!this.live || ["off", "wait", "later"].includes(x.s.s)), cold = !x.off && (x.dry || x.bare);
    const how = t("ln.off"), v = aside ? { text: how } : this.say(x.s), off = Today.s.busy || !!Today.s.other || Convert.busy || Quick.on || !!p.why.length || !!p.asks, state = JSON.stringify([App.lang, x.s, x.off, x.fresh, x.dry, x.bare, why, x.quick, x.quick && when(x.quick.at), off, this.live, x.s.at && when(x.s.at)]);
    if (li.dataset.state === state) return;
    li.dataset.state = state;
    const found = aside ? Quick.count(x.quick || {}) : "", fast = aside ? null : Quick.line(x.s, x.quick), over = fast && !fast.add, at = over ? fast.at : aside ? 0 : x.s.at;
    const fresh = x.fresh && !(x.s.s === "never" && x.s.fresh && !aside) ? comma() + t("sw.new") : "";
    const text = (!fast ? v.text : over ? fast.text : v.text + comma() + t("qk.card", { x: fast.text })) + (found ? comma() + t("qk.card", { x: found }) : "") + fresh;
    const cool = cold ? Switch.warns((x.dry || []).map(o => ({ off: o, kind: "dry", names: [p.name] })).concat((x.bare || []).map(o => ({ off: o, kind: "bare", names: [p.name] })))) : [];
    li.className = [x.off && "off", v.at && "at", (over ? fast.bad : v.bad) && "bad", (fast ? fast.some : v.some) && "some", x.s.s === "wait" && "wait"].filter(Boolean).join(" ");
    const st = li.children[3], whole = cool.map(w => w + "\n").join("") + (aside ? (why || how) + "\n" : "") + (fast ? text + (over ? " · " + when(at) : "") + "\n" : "") + (over ? "" : this.words(x.s)) + (x.s.why ? "\n" + x.s.why : "") + (v.tip ? "\n" + v.tip : ""), names = p.name;
    st.title = whole;
    fill(st, v.tick && !fast && !x.dry && tick(), el("b", {}, text), cold && el("em", {}, t("sw.cold", { a: listed([...new Set((x.dry || x.bare).map(o => o[0]))]) })), aside && why && el("em", {}, why), v.look && !this.live && el("button", { class: "link", tabindex: -1, disabled: off, onclick: () => Today.look([names])(), "aria-label": t("today.look_one", { a: names }) }, t("ln.see")),
      at && el("small", {}, over && fast.some ? t("qk.by_date", { d: when(at) }) : when(at)), v.at && el("i", { class: "mini", "aria-hidden": "true" }, el("u", { style: `width:${v.x * 100}%` })));
  },

  // --- the whole page of cards

  // While it works the cards stand one below the other, as the server has them:
  // in the order of the steps. The one that begins opens under those that are done.
  draw(box) {
    const s = Today.s, column = this.live && this.any, groups = column ? s.presets.map(p => [p]) : Today.chains();
    const sig = JSON.stringify([column, groups.map(c => c.map(p => [p.name, this.isOpen(p)]))]);
    for (const n of this.shells.keys()) if (!Today.by.has(n)) this.shells.delete(n);
    if (box.dataset.sig !== sig || !box.children.length) {
      box.dataset.sig = sig; box.classList.toggle("column", column);
      box.replaceChildren(...groups.map(c => el("div", { class: "chain", role: "group" }, c.flatMap((p, n) => [n ? arrow(this.isOpen(p) || this.isOpen(c[n - 1])) : null, this.shell(p).box]))));
    }
    for (const p of s.presets) this.card(p, column);
    this.follow();
  },

  // The line at work comes into view, as long as nobody has scrolled in this run.
  follow() {
    if (!this.live || !Today.s.busy) { this.near = ""; return; }
    if (App.screen !== "today") return;
    const r = Go.r, name = r.steps[r.i].name, c = this.shells.get(name), li = c && this.isOpen(Today.by.get(name)) && $("li.at", c.list);
    if (!li || this.near === r.at + name + li.dataset.key) return;
    this.near = r.at + name + li.dataset.key;
    if (this.moved !== r.at) li.scrollIntoView({ block: "nearest" });
  },
};
const put = (e, text) => { if (e.textContent !== text) e.textContent = text; };
// The same look: the element stays, and with it the keyboard and the pointer.
function sync(old, fresh) {
  if (old === fresh || old.outerHTML === fresh.outerHTML) return;
  for (const a of [...old.attributes]) if (!fresh.hasAttribute(a.name)) old.removeAttribute(a.name);
  for (const a of fresh.attributes) if (old.getAttribute(a.name) !== a.value) old.setAttribute(a.name, a.value);
  old.replaceChildren(...fresh.childNodes);
}
{
  const box = $("#td"), hand = () => { if (Lines.live) Lines.moved = Go.r.at; };
  for (const e of ["wheel", "touchmove"]) box.addEventListener(e, hand, { passive: true });
  addEventListener("resize", () => { Lines.near = ""; if (App.screen === "today" && Today.s?.presets.length) Lines.follow(); });
  box.addEventListener("pointerdown", e => { if (e.target === box) hand(); });                // its scroll bar
  box.addEventListener("keydown", e => { if (["PageUp", "PageDown", "Home", "End", "ArrowUp", "ArrowDown"].includes(e.key) || e.key === " " && !e.target.matches("button")) hand(); });
}
