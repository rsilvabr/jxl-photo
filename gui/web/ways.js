"use strict";
// Where the new files go: a new folder beside the photos, or one of jxl-photo's modes 0 to 8 (gui/ways.py).
// One line for each kind of place; a joined switch in it says how far it reaches, its number at the end.
const LINES = [["new"], ["beside", 8, 0], ["sub", 3, 1], ["sibling", 5, 4], ["flat", 2], ["export", 6, 7]];

const Ways = {
  // Whose page it is, and what its ids begin with: the page of the folder lists has its own (lists.js).
  get host() { return Convert; }, own: "",
  mark: "", asks: false, types: false, wrong: null,           // what the user calls the export folders, "": as the menu does; is another name being asked for; is it typed; {mark, key}: a name that can't be, and why
  way: null, open: false, info: null, all: false, out: false,      // way: {n, sub, mark}, or null: the new folder; all: every line of the tree; out: which photos stay out

  reset() { this.way = this.info = this.peeked = this.beside = this.wrong = null; this.open = this.all = this.out = this.touched = this.asks = this.types = false; this.key = this.mark = ""; clearTimeout(this.soon); },
  get marker() { return this.info?.names?.marker || "_EXPORT"; },
  no(n) { return this.info?.bad || this.info?.no?.[n] || (n === 7 && this.info && !Object.keys(this.info.subs).length ? "way.no.sub" : ""); },
  sub() { const auto = this.info?.auto; return auto?.[0] === 7 ? auto[1] : Object.entries(this.info?.subs || {}).sort((a, b) => b[1] - a[1])[0]?.[0] || ""; },

  // What the page has to know of them for this work: once for each choice that can change it.
  async load(loud = false) {
    const q = { task: this.host.task, opts: this.host.opts[this.host.task], ...this.host.asked_for, mark: this.mark }, key = JSON.stringify([q.task, q.mark, q.opts.format, q.kinds.sort(), q.made.sort(), App.photos?.id, App.photos?.turn, App.photos?.done]);
    if (this.key === key) return;
    this.key = key;
    try {
      const r = await post("ways", { ...q, hint: !this.way && !this.touched });
      if (this.key !== key) return;
      this.info = r;
    } catch (e) {
      if (this.key !== key && !loud) return;
      this.key = "";
      if (loud) throw e;
      if (this.mark && /^way\.(mark_|bad_mark)/.test(e.key || "")) { this.mark = ""; if (this.way?.mark) { this.way = null; this.host.refresh(); } return this.load(); }      // (a name from History that is none for these photos)
      return;
    }
    this.host.where();
  },

  // The name by which a plan was made is the one that counts: the menu may have another one by now.
  heard(p) { if (p.marker && this.info?.names && this.info.names.marker !== p.marker) { this.info.names.marker = p.marker; this.key = ""; } },

  // A choice. "All in one folder" needs a folder first, "from one only" a folder of the export folders.
  at(n, sub = "") { return n == null ? null : { n, sub: n === 7 ? sub || this.sub() : "", ...(this.mark && (n === 6 || n === 7) ? { mark: this.mark } : {}) }; },
  async pick(n, sub = "", mark = this.mark) {
    this.touched = true; this.drop();
    if (n === 2 && !this.info?.flat && !await this.folder(true)) return this.host.panel();
    this.mark = mark; this.wrong = null;
    this.way = this.at(n, sub);
    this.out = this.all = false;
    this.host.other_now = null;
    this.host.where(); this.host.refresh();
  },
  // The export folders have another name here: from now on it is that one, and their line is chosen.
  async call(mark) {
    const was = this.mark;
    this.drop(); this.touched = true; this.mark = mark.trim(); this.key = ""; this.wrong = null;
    try { await this.load(true); } catch (e) {
      this.mark = was; this.key = "";
      if (/^way\./.test(e.key || "")) { this.wrong = { mark, key: e.key }; this.types = this.asks = true; } else toast(e);      // said beside the field, which keeps what was typed
      this.load(); this.host.where(); return $(`#${this.own}way-mark`)?.focus({ preventScroll: true });
    }
    this.asks = this.types = false;
    if (this.info?.bad) return this.host.where();
    await this.pick(this.info?.auto?.[0] === 7 ? 7 : 6);
    $("#" + this.own + "way-name")?.focus({ preventScroll: true });
  },
  async folder(first = false) {
    try {
      const r = await post("out", { task: this.host.task, way: 2, title: t("way.pick_flat") });
      if (r.cancelled) return false;
      this.info = { ...this.info, flat: r.out };
      if (!first) this.pick(2);
      return true;
    } catch (e) { toast(e); return false; }
  },

  // The pointer or the keyboard on a line shows what it would do; the choice stays what it is. Only the panel
  // changes by it, never the list, and it is over when the pointer or the focus leaves the list, or comes near the button.
  peek(n, sub = "") {
    clearTimeout(this.soon);
    const same = (n ?? null) === (this.way?.n ?? null) && (n !== 7 || (sub || this.sub()) === this.way.sub);
    if (same || this.slow || n != null && this.no(n) || n === 2 && !this.info?.flat) return this.unpeek();
    this.soon = setTimeout(async () => {
      const at = performance.now(), q = { task: this.host.task, opts: this.host.opts[this.host.task], ...this.host.asked_for, way: this.at(n, sub) };
      const mine = (this.asked = (this.asked || 0) + 1);
      let p; try { p = await post("plan", q); } catch { return; }
      if (performance.now() - at > 1200) this.slow = true;      // many photos on a busy computer: from here on only the choice is shown
      if (mine !== this.asked || p.task !== this.host.task) return;
      this.peeked = p; this.host.paint();
    }, 90);
  },
  drop() { const was = this.peeked; clearTimeout(this.soon); this.asked = (this.asked || 0) + 1; this.peeked = null; return !!was; },      // (an answer that is still on its way comes too late)
  unpeek() { if (this.drop()) this.host.paint(); },

  // --- the words

  num: n => el("i", { class: "mode", "aria-hidden": "true" }, String(n)),
  half(n) {
    const w = this.info?.names || {}, v = n === 5 ? { a: w["5"] || "" } : n === 4 ? { a: w["4"]?.[0] || "", b: w["4"]?.[1] || "" } : {};
    return t(`way.${n}`, v);
  },
  spoken(k, n) { return [t(`way.${k}`), t("way.mode", { n: String(n) }), n === 2 ? "" : this.half(n)].filter(Boolean).join(comma()); },
  // The choice in one sentence: "Inside the export folders, only TIFF16".
  said(way, marker = "") {
    const name = way.mark || ((way.n === 6 || way.n === 7) && marker && marker !== "_EXPORT" ? marker : "");
    const k = LINES.find(l => l.slice(1).includes(way.n))[0];
    return t(`way.${k}`) + (name ? ` (${name})` : "") + (way.n === 2 ? "" : comma() + (way.n === 7 ? t("way.only", { a: way.sub }) : this.half(way.n)));
  },
  left(why, p) { return t(`way.left.${why}${why === "outside" && p.way?.n === 7 ? ".one" : ""}`, { a: p.marker || p.way?.mark || this.marker, b: p.way?.sub }); },

  // --- the place in the page

  draw(box, p) {
    if (!p.way) this.beside = p.out;                         // (its name stays in its line when another one is chosen)
    box.closest(".line").classList.toggle("wide", this.open);
    if (!this.open) return renew(box, this.closed(p));
    renew(box, el("div", { class: "goes", role: "radiogroup", "aria-label": t("cv.where"), onpointerleave: () => this.unpeek(), onfocusout: e => { if (!e.currentTarget.contains(e.relatedTarget)) this.unpeek(); } }, LINES.map(l => this.line(l, p))),
      el("div", { class: "links" }, el("button", { class: "link", id: this.own + "ways-close", onclick: () => { this.open = false; this.unpeek(); this.host.where(); $("#" + this.own + "ways-open")?.focus({ preventScroll: true }); } }, t("way.close")),
        el("small", {}, t("way.more_in_menu")), el("button", { class: "link", id: this.own + "ways-menu", onclick: attempt(() => post("menu")) }, t("way.menu"))));
  },

  closed(p) {
    const h = this.hint(), link = (id, key, f, v) => el("button", { class: "link", id: this.own + id, onclick: attempt(f) }, t(key, v)), w = this.way;
    const more = link("ways-open", "way.others", () => { this.open = true; this.host.where(); $(".way [aria-checked=true]")?.focus({ preventScroll: true }); });
    if (w) return [el("p", { class: "out", id: this.own + "way-said" }, this.said(w, p.marker), this.num(w.n)), w.n === 2 && el("p", { class: "out", title: p.out }, p.out),
      el("div", { class: "links" }, w.n === 2 && link("way-flat", "way.change", () => this.folder()), more)];
    return [el("p", { class: "out", title: p.out }, p.out),
      el("div", { class: "links" }, link("way-change", "way.change", () => this.host.other_folder()), el("small", {}, t(p.out_exists ? "cv.out_there" : "way.new.why"))),
      h, more];
  },

  // One line at the most: as last time, before what the wizard's Auto Mode says of the export folders.
  hint() {
    const h = this.info?.hint;
    if (!h || this.way || this.touched) return null;
    const use = () => this.pick(h.n, h.sub, h.mark || "");
    if (h.k === "folder") return el("small", { class: "hint" }, el("button", { class: "link", id: this.own + "way-hint", title: h.out, onclick: attempt(async () => {
      const x = await post("out", { task: Convert.task, last: true });
      if (x.n === 2) this.info = { ...this.info, flat: x.out };
      this.pick(x.n);
    }) }, t("way.last_folder", { a: h.out })));
    if (h.k === "last") return el("small", { class: "hint" }, el("button", { class: "link", id: this.own + "way-hint", onclick: use }, t("way.last", { a: this.said(h), n: String(h.n) })));
    return el("small", { class: "hint" }, t(h.n === 7 ? "way.auto.only" : "way.auto", { n: h.in, a: this.marker, b: h.sub, of: h.of }) + " " + t("way.auto.rest", { n: h.of - h.in }) + " ", el("button", { class: "link", id: this.own + "way-hint", onclick: use }, t("way.auto.use", { a: this.marker })));
  },

  line([k, ...ns], p) {
    const now = this.way?.n ?? null, on = k === "new" ? now == null : ns.includes(now), can = ns.filter(n => !this.no(n)), why = k !== "new" && !can.length ? this.no(ns[0]) : "";
    const best = k === "export" && this.info?.auto?.[0] === 7 && can.includes(7) ? 7 : can[0], subs = Object.entries(this.info?.subs || {}).sort((a, b) => b[1] - a[1]);
    const look = n => ({ onpointerenter: e => e.pointerType !== "touch" && this.peek(n), onfocus: () => this.peek(n) });
    const radio = el("button", { role: "radio", class: "to", "data-line": k, "aria-checked": on, disabled: !!why, tabindex: on || now === -1 && k === "new" ? 0 : -1, "aria-label": k === "new" ? t("way.new") + comma() + t("way.new.sub") : why ? `${t("way." + k)}${periods()}${t(why)}` : this.spoken(k, on ? now : best),
      ...(why ? {} : look(k === "new" ? null : on ? now : best)), onclick: attempt(() => on ? 0 : this.pick(k === "new" ? null : best)), onkeydown: e => this.arrows(e) },
      el("i", { class: "round" }), el("span", {}, el("b", {}, t("way." + k), k === "flat" && this.num(2)), App.words[`way.${k}.sub`] && el("small", {}, t(`way.${k}.sub`))));
    let more;
    if (why) more = [el("small", {}, t(why)), k === "export" && why.startsWith("way.mark_") && this.called()];
    else if (k === "new") more = [this.beside && el("span", { class: "folder", title: this.beside }, this.beside.split(/[\\/]/).pop() || this.beside), el("button", { class: "link", id: this.own + "way-change", onclick: attempt(() => this.host.other_folder()) }, t("way.change"))];
    else if (k === "flat") more = [this.info?.flat && el("span", { class: "folder", title: this.info.flat }, this.info.flat), el("button", { class: "link", id: this.own + "way-flat", onclick: () => this.folder() }, t(this.info?.flat ? "way.change" : "way.choose"))];
    else more = [el("div", { class: "switch" }, ns.map(n => el("button", { class: n === now ? "on" : n === best && !on ? "first" : "", "data-mode": n, "aria-pressed": n === now, "aria-label": this.spoken(k, n), disabled: !!this.no(n), title: this.no(n) ? t(this.no(n)) : false, ...(this.no(n) ? {} : look(n)), onclick: () => this.pick(n) }, this.half(n), this.num(n)))),
      now === 7 && k === "export" && subs.length > 0 && el("select", { "aria-label": t("way.which"), id: this.own + "way-sub", onchange: e => this.pick(7, e.target.value) }, (subs.some(([s]) => s === this.way.sub) ? subs : [[this.way.sub, 0], ...subs]).map(([s, n]) => el("option", { value: s, selected: s === this.way.sub }, t("way.sub_n", { a: s, n })))), k === "export" && this.called()];
    return el("div", { class: "way" + (on ? " on" : "") + (why ? " off" : "") }, radio, el("div", { class: "c" }, more));
  },

  // What the export folders are called. Where no photo lies in one, that is asked, with the folders that are there to choose from.
  called() {
    const i = this.info, none = i?.in === 0, off = () => this.unpeek(), link = (id, key, f) => el("button", { class: "link", id: this.own + id, onfocus: off, onclick: f }, t(key));      // off: here no line is looked at
    if (i?.in == null) return null;
    if (!none && !this.asks) return el("div", { class: "mark-name" }, el("span", { class: "folder" }, this.marker), link("way-name", "way.mark.other", () => { this.asks = true; this.host.where(); $(`#${this.own}way-mark`)?.focus({ preventScroll: true }); }));
    const list = i.marks || [], typed = this.types || !list.length;
    const ask = typed ? el("input", { type: "text", id: this.own + "way-mark", maxlength: 250, spellcheck: "false", value: this.wrong?.mark || "", placeholder: t("way.mark.type"), "aria-invalid": this.wrong ? true : false, "aria-describedby": this.wrong ? this.own + "way-wrong" : false, "aria-label": t("way.mark.ask"), onfocus: off, onkeydown: e => { if (e.key === "Enter") e.target.blur(); }, onchange: e => { if (e.target.value.trim()) this.call(e.target.value); } }) :
      el("select", { id: this.own + "way-mark", "aria-label": t("way.mark.ask"), onfocus: off, onchange: e => { const v = e.target.value; if (v === ":type") { this.types = true; this.host.where(); $(`#${this.own}way-mark`)?.focus({ preventScroll: true }); } else if (v) this.call(v); } },
        el("option", { value: "", selected: true }, t("way.mark.choose")), list.map(([a, n]) => el("option", { value: a }, t("way.sub_n", { a, n }))), el("option", { value: ":type" }, t("way.mark.typed")));
    return el("div", { class: "mark-name" }, el("small", {}, (none && !String(i.no?.[6] || "").startsWith("way.mark_") ? t("way.mark.none", { a: this.marker }) + gap() : "") + t("way.mark.ask")), ask, this.mark && link("way-mark-usual", "way.mark.usual", () => this.call("")), this.wrong && el("small", { class: "warn", id: this.own + "way-wrong", role: "alert" }, t(this.wrong.key)));
  },

  // The arrows go through the lines and choose, as in any such list; a line that has to ask for a folder first waits for Enter.
  arrows(e) {
    const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const list = e.currentTarget.closest(".goes"), all = $$(".way .to:not(:disabled)", list), next = all[(all.indexOf(e.currentTarget) + step + all.length) % all.length];
    if (next.dataset.line === "flat" && !this.info?.flat) return next.focus();
    next.click();
    $(`.way [data-line=${next.dataset.line}]`, list)?.focus({ preventScroll: false });
  },

  // --- the panel: the folders with their photos and what comes into them

  outside(p) {
    if (!p.left_n) return null;
    const says = p.left.map(l => [l, this.left(l.why, p)]);
    return [el("p", { class: "left-out" }, says.map(([l, s], i) => [i ? " " : "", el("b", {}, t("way.left", { n: l.n })), " " + s + period()]), " ", el("button", { class: "link", id: this.own + "left-which", "aria-expanded": this.out, onclick: () => { this.out = !this.out; this.host.paint(); } }, t(this.out ? "way.left.hide" : "way.left.which"))),
      this.out && el("div", { class: "names" }, el("ul", {}, says.flatMap(([l, s]) => l.items.map(x => el("li", {}, el("b", {}, x.name), x.folder && el("small", {}, x.folder), says.length > 1 && el("span", {}, s))))))];
  },
  // What lies outside of the folders that were opened is never folded away: nobody looks for it there.
  tree(p) {
    const l = p.tree;
    if (!l?.length || !p.todo) return null;
    const most = 6, first = l.length > most ? l.slice(0, most - 1) : l, some = this.all ? l.slice(0, 400) : [...first, ...l.slice(first.length).filter(x => x.out)], cut = s => (s.length > 26 ? s.slice(0, 14).trimEnd() + "…" + s.slice(-11).trimStart() : s);
    return el("div", { class: "tree" }, some.map(x => el("p", { class: x.fresh ? "fresh" : "", title: x.name }, el("span", { "aria-hidden": "true" }, x.in), el("span", { class: "f" }, x.whole ? x.name : cut(x.name)), el("span", { class: "n" }, x.n ? el("span", {}, t("way.photos", { n: x.n })) : null, x.n && x.new ? ", " : "", x.new ? el("u", {}, t("way.fresh", { n: x.new })) : null))),
      l.length > some.length && el("p", {}, "… " + t("way.more_folders", { n: l.length - some.length }) + " "), l.length > most && el("button", { class: "link", id: this.own + "tree-all", onclick: () => { this.all = !this.all; this.host.paint(); } }, t(this.all ? "way.fewer" : "way.all")));
  },
};
on("collection", () => Ways.reset());
$("#cv-panel").addEventListener("pointerenter", () => Ways.unpeek());      // what the button does is what the panel says beside it
