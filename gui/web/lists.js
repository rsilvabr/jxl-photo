"use strict";
// Folder lists: several folders, each in its own way (gui/lists.py). The server keeps what is
// being made and knows the folders; the page has a number for each line. The six lines of an open
// folder, its tree and what stays out are drawn by Convert's own code (ways.js), for this host.
const LONGS = [0, 2048, 3072, 4096];

const Lists = {
  s: null, view: "", pick: 0, open: 0, rows: new Map(), find: "", few: false, naming: false, ticked: new Set(), many: null, last: 0, sure2: false, other: "", extra: false, chosen: "", sure: "",

  get d() { return this.s?.draft; },
  get all() { return (Today.s?.presets || []).filter(p => p.list && !p.made); },
  // The table of the lists, or the one that is being made.
  get table() { return this.view === "table" || this.view !== "edit" && !this.d?.lines.length && this.all.length > 0; },
  line(id) { return this.d?.lines.find(x => x.id === id); },
  // What is known of a line beside its count (rows: id -> {of: for which state of it, r}): of the one looked at, and of the open one.
  get row() { return this.rows.get(this.pick)?.r; },

  send: (b, then) => attempt(async () => { const s = await post("lists", b); Lists.set(s); then?.(s); }),
  set(s) {
    const was = this.s;
    this.s = s;
    if (was?.doing === "saving" && !s.doing && s.saved) {
      this.view = "table"; this.pick = this.open = 0; this.rows.clear(); this.chosen = s.saved.name;
      if (s.saved.look && App.screen === "lists") { Today.pick = s.saved.name; go("today"); }
    }
    if (was?.draft?.id !== s.draft?.id) { this.rows.clear(); this.ticked.clear(); LsWays.drop(); this.open = this.pick = 0; this.extra = this.few = false; this.find = ""; }      // another list: nothing of the one before is said of it
    if (!this.line(this.open)) this.open = 0;
    for (const id of this.ticked) if (!this.line(id) || this.d.mode === "view") this.ticked.delete(id);
    if (!this.ticked.size) this.many = null;
    if (was?.doing === "opening" && !s.doing && s.draft) { this.view = "edit"; this.open = 0; this.pick = s.draft.lines[0]?.id || 0; this.rows.clear(); this.find = ""; this.few = false; }
    if (!this.line(this.pick)) this.pick = this.d?.lines[0]?.id || 0;
    if (App.screen !== "lists") return;
    this.render(); this.ask(); this.askMany();
  },
  // The page of one list, from anywhere.
  go(name) { go("lists"); return this.send({ do: "open", name })(); },
  // What the ticked lines have in common.
  askMany() {
    const ids = [...this.ticked], of = JSON.stringify([ids, this.d?.sign, this.d?.lines.filter(x => this.ticked.has(x.id)).map(x => [x.n, x.s])]);
    if (!ids.length || this.many?.of === of) return;
    const y = this.many = { of, r: this.many?.r };
    post("lists_many", { ids }).then(r => { if (this.many === y) { y.r = r; this.panel(); } }, () => { y.of = ""; });
  },
  tick(id, on, range) {
    const l = this.shown, a = l.indexOf(this.last), b = l.indexOf(id);
    for (const i of range && a >= 0 && b >= 0 ? l.slice(Math.min(a, b), Math.max(a, b) + 1) : [id]) this.ticked[on ? "add" : "delete"](i);
    this.last = id; LsWays.drop();
    if (!this.ticked.size) this.many = null;
    this.askMany(); this.panel();
  },

  // What the panel says is of the line under the pointer, or the last one that was.
  at(id) {
    if (this.pick === id) return;
    this.pick = id;
    clearTimeout(this.soon);
    this.soon = setTimeout(() => { LsWays.drop(); LsWays.all = LsWays.out = false; this.ask(); this.panel(); }, 90);
  },
  ask() {
    for (const id of new Set([this.pick, this.open])) {
      const x = this.line(id), of = JSON.stringify([x, this.d?.task, this.d?.sign, this.d?.seen]);
      if (!x || this.rows.get(id)?.of === of) continue;
      const y = { of, r: this.rows.get(id)?.r };              // (what was said before stays until the answer is there)
      this.rows.set(id, y);
      post("lists_row", { id }).then(r => { if (this.rows.get(id) === y) { y.r = r; this.panel(); } }, () => { y.of = ""; });
    }
  },

  // --- as the host of the ways (ways.js)
  panel() { this.where(); this.paint(); },
  where() { if (App.screen === "lists" && !this.table) this.draw(); },
  other_folder() { return this.send({ do: "to", ids: LsWays.ids, title: t("ls.to.title") })(); },

  // --- the page

  render() {
    if (!this.s) return;
    this.draw(); this.paint();
  },
  draw() {
    const box = $("#ls"), s = this.s;
    if (this.table) return renew(box, this.lists(s));
    if (s.can === false) return renew(box, el("h1", {}, t("ls.title")), el("p", { class: "note mine", id: "ls-old" }, t("ls.why.old", { a: s.folder })));
    if (!this.d) { renew(box, el("h1", {}, t("ls.new.title")), el("p", { class: "note busy" }, el("i", { class: "spin" }))); return s.doing ? null : this.begin(); }      // (what was kept is being read: it comes by itself)
    const d = this.d;
    renew(box, this.all.length ? el("button", { class: "link crumb", id: "ls-back", onclick: () => { this.view = "table"; this.render(); } }, "‹ " + t("ls.back")) : null,
      d.lines.length || d.base ? el("header", {}, this.called(d)) : el("header", {}, el("div", {}, el("h1", {}, t("ls.new.title")), el("p", { class: "sub" }, t("ls.what")))),
      this.whoseIs(d), d.lines.length || d.base ? this.menuSays(d) : null,
      this.ticked.size ? this.bar(d) : [this.recipe(d), d.lines.length ? this.tools(d) : d.mode !== "view" && this.solo()], this.said(s), d.lines.length > 0 && this.groups(d));
  },
  begin() { if (!this.beginning) { this.beginning = true; post("lists", { do: "begin" }).then(s => { this.beginning = false; this.set(s); }, e => { this.beginning = false; toast(e); }); } },

  called(d) {
    const take = e => { this.naming = false; const name = e.target.value.trim(); name === d.name ? this.draw() : this.send({ do: "name", name })(); };
    return el("div", { class: "called" }, this.naming ? el("input", { type: "text", id: "ls-name", maxlength: 40, value: d.name, "aria-label": t("ls.name"), onkeydown: e => { if (e.key === "Enter") e.target.blur(); if (e.key === "Escape") { e.target.value = d.name; e.target.blur(); } }, onchange: null, onblur: take }) : el("h1", {}, d.name),
      !this.naming && ["new", "like"].includes(d.mode) && el("button", { class: "link", id: "ls-rename", disabled: !!this.s.doing, onclick: () => { this.naming = true; this.draw(); $("#ls-name")?.select(); } }, t("ls.name")),
      d.free ? el("p", { class: "sub", id: "ls-taken" }, t("ls.name.taken", { a: d.name, b: d.free })) : null);
  },

  // What the menu has set and the photos of this list will go by; of one that was opened, what its preset holds besides.
  menuSays(d) {
    const p = d.base && Today.s?.presets.find(x => x.name === d.base.preset);
    return p?.also ? Said.preset(p, "ls") : Said.works("ls-menu", [d.task]);
  },
  // Of a list that was opened: whose it is, what the page has no word for, and what the file is like.
  whoseIs(d) {
    const b = d.base, off = !!this.s.doing, link = (id, key, f) => el("button", { class: "link", id, disabled: off, onclick: f }, t(key));
    const fresh = d.fresh && el("p", { class: "note mine", id: "ls-fresh-on" }, t("ls.fresh.on", { a: d.fresh }));
    if (d.restored) return [fresh, el("p", { class: "note mine", id: "ls-restored" }, t("ls.restored") + " ", this.asked_twice("ls-throw", "ls.throw", "ls.throw.sure", {}, () => this.send({ do: "drop_draft" })()))];
    if (!b) return fresh || null;
    const form = { semicolon: ";", tab: "Tab" }[b.form], bad = !["ok", "old"].includes(b.form), says = [];
    if (d.mode === "view") says.push(b.long && !b.locked.length ? t("ls.too_long") : t(b.locked.length ? b.locked[0] === "dry_run" ? "ls.why.dry_run" : "ls.why.locked" : b.by ? "ls.by_program" : "ls.read_only", { a: b.by }));
    if (d.mode === "change" && !b.ours) says.push(t("ls.yours", { n: b.also.length, a: listed(b.also) }));
    if (d.mode === "like") says.push(t("ls.like", { a: b.preset }));
    if (d.mode !== "like" && b.also.length && b.ours) says.push(t("ls.shared", { a: listed(b.also) }));
    if (b.differ.length) says.push(t("ls.differ"));
    if (b.kept.length) says.push(t("ls.kept"));
    return [says.length > 0 && el("p", { class: "note mine", id: "ls-whose", title: b.kept.join(comma()) || false }, says.join(gap())),
      bad && d.mode !== "like" && el("p", { class: "note mine", id: "ls-form" }, (form ? t("ls.why.separator", { a: form }) : t(b.form === "empty" ? "ls.form.empty" : "ls.form.other")) + " ", !b.locked.length && b.form !== "empty" && link("ls-mend", "ls.why.separator.mend", this.send({ do: b.ours ? "change" : "like" })))];
  },

  // The lines that are ticked, changed as one.
  bar(d) {
    const r = this.many?.r, off = !!this.s.doing, link = (id, key, f, v) => el("button", { class: "link", id, disabled: off, onclick: f }, t(key, v)), all = d.lines.length;
    return [el("div", { class: "bar", id: "ls-bar" }, el("b", { role: "status" }, t("ls.chosen", { n: this.ticked.size })), this.ticked.size < all && link("ls-tick-all", "ls.chosen.all", () => { for (const x of d.lines) this.ticked.add(x.id); this.askMany(); this.panel(); }, { n: all }),
        link("ls-out-many", "ls.out", this.send({ do: "out", ids: [...this.ticked] })), link("ls-tick-done", "ls.chosen.done", () => { this.ticked.clear(); this.many = null; this.panel(); })),
      off && this.s.doing === "fitting" && el("p", { class: "note busy", role: "status" }, el("i", { class: "spin" }), t("ls.fitting")),
      r?.info.names.marker ? el("div", { class: "inside" }, el("div", { class: "goes", role: "radiogroup", "aria-label": t("cv.where") }, LINES.map(l => LsWays.line(l, r)))) : el("p", { class: "note busy" }, el("i", { class: "spin" }), t("way.reading"))];
  },

  // What holds for all: the kind of work, and what it needs to know.
  recipe(d) {
    // (what a list has made was made with these: they stay; the effort of a master changes nothing that is there)
    const o = d.opts, busy = !!this.s.doing || d.mode === "view", off = busy || d.locked !== false, own_ = now => (now == null ? [["", t("ls.each_own")]] : []), set = opts => this.send({ do: "set", opts })(), task = d.task;
    const choose = (id, label, list, now, pick, no = off) => el("select", { id: "ls-" + id, "aria-label": t(label), disabled: no, onchange: e => pick(e.target.value) }, [...own_(now), ...list].map(([v, w]) => el("option", { value: v, selected: String(v) === String(now ?? "") }, w)));
    const typed_ = (id, now, shown, take, label) => el("input", { type: "text", class: id, id: "ls-typed", inputmode: "decimal", maxlength: 6, value: shown, disabled: off, "aria-label": t(label), onfocus: e => e.target.select(), onkeydown: e => { if (e.key === "Enter") e.target.blur(); }, onchange: e => { const x = typed(e.target.value); if (isFinite(x)) take(x); else e.target.value = shown; } });
    const more = [], says = [];
    if ("d" in o) {
      const tiff = task === "archive_tiff", fine = tiff && Programs.fine, stops = (tiff ? stopsFor([{ kind: "tiff" }]) : REDUCED).filter(x => x <= USEFUL && (tiff || x)), own = this.other === "d" || o.d != null && !stops.includes(o.d);
      const name = x => (!x ? t("d.0") : tiff || x > MASTER ? t("d." + x) : t(`d.${x}.near`));
      more.push(choose("d", "cv.distance", [...stops.map(x => [x, `${dist(x)} ${name(x)}`]), ["other", t("cv.other_d")]], own ? "other" : o.d, v => { this.other = v === "other" ? "d" : ""; if (v !== "other") return set({ d: +v }); this.draw(); $("#ls-typed")?.select(); }));
      if (own) more.push(typed_("distance", o.d, o.d == null ? "" : dist(o.d), x => set({ d: cleanDistance(x, fine) }), "cv.distance"));
      if (o.d != null) says.push(tiff ? keepsSays(o.d) : t("cv.distance_sub"));
    }
    if ("quality" in o) { const l = [80, 85, 90, 92, 95, 98, 100]; more.push(choose("quality", "ls.choose.quality", (o.quality == null || l.includes(o.quality) ? l : [...l, o.quality].sort((a, b) => a - b)).map(x => [x, t("ls.quality", { n: String(x) })]), o.quality, v => set({ quality: +v }))); }
    if ("long" in o) {
      const own = this.other === "long" || o.long != null && !LONGS.includes(o.long);
      more.push(choose("long", "ls.choose.long", [...LONGS.map(x => [x, x ? t("ls.long", { n: String(x) }) : t("ls.long.0")]), ["other", t("cv.other")]], own ? "other" : o.long, v => { this.other = v === "other" ? "long" : ""; if (v !== "other") return set({ long: +v }); this.draw(); $("#ls-typed")?.select(); }));
      if (own) more.push(typed_("long", o.long, o.long ? String(o.long) : "", x => set({ long: cleanLong(x) }), "ls.choose.long"));
      more.push(choose("icc", "ls.choose.icc", ["srgb", "own"].map(k => [k, t("ls.icc." + k)]), o.icc, v => set({ icc: v })), choose("sharpen", "ls.choose.sharpen", ["none", "screen", "print"].map(k => [k, t("ls.sharp." + k)]), o.sharpen, v => set({ sharpen: v })));
    }
    if (App.words["ls.say." + task]) says.push(t("ls.say." + task));
    says.push(t("ls.do.all"));
    if (!d.base && d.kind === "jxl" && !task.startsWith("re")) says.push(t("ls.do.from_jxl"));
    return el("div", { class: "line" }, el("div", { class: "label" }, t("ls.do")), el("div", { class: "ctl" },
      el("div", { class: "pick" }, choose("task", "ls.do", (d.base ? [task] : ["archive_tiff", "archive_jpeg", "derive_jxl", "export_jpeg", "export_png", "restore_tiff", "recover_jpeg"]).map(k => [k, t("ls.task." + k)]), task, v => { this.other = ""; this.send({ do: "task", task: v })(); }, busy || !!d.base), more),
      el("small", {}, says.join(gap())),
      d.locked && Object.keys(o).some(k => k !== "e") && el("small", { id: "ls-fixed" }, t("ls.fixed") + " ", d.mode === "change" && el("button", { class: "link", id: "ls-other-recipe", disabled: busy, onclick: this.send({ do: "like" }) }, t("ls.as_another"))),
      "e" in o && el("details", { id: "ls-effort" }, el("summary", {}, t("more")), el("div", { class: "pick" }, el("span", {}, t("cmp.effort")), choose("e", "cmp.effort", (o.e == null || o.e < 10 ? [1, 2, 3, 4, 5, 6, 7, 8, 9] : [1, 2, 3, 4, 5, 6, 7, 8, 9, o.e]).map(x => [x, String(x)]), o.e, v => set({ e: +v }), task.startsWith("archive") ? busy : off), el("small", {}, t("cmp.effort_sub"))))));
  },

  pickers(first, cls) {
    const off = !!this.s.doing;
    return [el("button", { class: cls, id: "ls-pick", disabled: off, onclick: this.send({ do: "pick", title: t("ls.pick.title") }) }, t(first)),
      el("button", { class: cls === "primary" ? "plain" : "link", id: "ls-each", disabled: off, onclick: this.send({ do: "each", title: t("ls.each.title") }) }, t("ls.each"))];
  },
  solo() {
    return el("div", { class: "solo" }, el("h2", {}, t("ls.drop")), el("p", {}, t("ls.drop.sub")), el("div", { class: "row" }, this.pickers("ls.pick", "primary")), el("p", {}, el("small", {}, t("ls.drop.auto"))),
      this.s.doing === "each" && el("p", { class: "note busy", role: "status" }, el("i", { class: "spin" }), t("ls.looking")));
  },
  tools(d) {
    const l = d.lines, n = l.reduce((a, x) => a + (x.n || 0), 0), dim = l.some(x => x.lazy && x.n == null), counting = l.some(this.waits), look = l.filter(x => this.asks(x)).length;
    if (!look) this.few = false;
    return [el("div", { class: "tools" }, el("b", { id: "ls-count" }, t("ls.folders", { n: l.length }) + comma() + (counting && !n ? t("ls.row.counting") : dim ? t("ls.count.part", { n }) : `${num(n)} ${t("photos.photos", { n })}`)), d.mode !== "view" && this.pickers("ls.add", "plain"),
        l.length > 9 && el("input", { type: "text", id: "ls-find", placeholder: t("ls.find"), "aria-label": t("ls.find"), value: this.find, oninput: e => { this.find = e.target.value; this.draw(); } })),
      this.s.doing === "each" && el("p", { class: "note busy", role: "status" }, el("i", { class: "spin" }), t("ls.looking")), this.s.doing === "fitting" && el("p", { class: "note busy", role: "status" }, el("i", { class: "spin" }), t("ls.fitting")),
      look > 0 && l.length > 1 && el("p", { class: "amber", id: "ls-look" }, t("ls.look", { n: look }) + " ", el("button", { class: "link", "aria-pressed": this.few, onclick: () => { this.few = !this.few; this.draw(); } }, t(this.few ? "way.all" : "ls.look.only")))];
  },
  waits: x => !x.lazy && (x.s === "?" || x.s === "ok" && x.n == null && !x.refused),
  asks: x => !!x.why || x.s === "gone" || x.s === "unread" || x.refused || !x.lazy && x.n === 0 && x.of > 0,

  // What became of the folders that were chosen, when not each of them is a line.
  said(s) {
    const x = s.said, e = x?.each, line = [];
    if (e) {
      const more = e.empty.slice(0, 8), out = [e.loose && t("ls.each.loose", { n: e.loose, a: e.in }), e.ours.length && t("ls.each.ours", { a: e.ours.slice(0, 8).join(comma()) + (e.ours.length > 8 ? comma() + t("ls.each.more", { n: e.ours.length - 8 }) : "") }), more.length && t("ls.each.empty", { a: more.join(comma()) + (e.empty.length > more.length ? comma() + t("ls.each.more", { n: e.empty.length - more.length }) : "") })].filter(Boolean);
      line.push(t(e.new ? "ls.each.done" : "ls.each.none", { n: e.new, a: e.in }), out.length && t("ls.each.out", { a: out.join(marks("、", "; ")()) }));
    }
    const left = [...(x?.out || []), ...(e?.out || [])], files = left.some(o => o.k === "files");
    line.push(files && t("ls.left.files"), ...left.filter(o => o.k !== "files").slice(0, 5).map(o => t("ls.left." + o.k, { a: o.a })));
    const bad = s.trouble;
    return [line.some(Boolean) && el("p", { class: "note mine", id: "ls-said", role: "status" }, line.filter(Boolean).join(gap()) + " ", el("button", { class: "link", onclick: this.send({ do: "heard" }) }, t("close"))), bad && this.trouble(bad)];
  },
  trouble: x => el("div", { class: "note bad", id: "ls-trouble", role: "alert" }, el("p", {}, t(x.key, { a: x.what })), x.said && x.said !== x.what && el("details", {}, el("summary", {}, t("res.details")), el("p", { class: "out" }, x.said)),
    x.file && el("button", { class: "link", onclick: reveal("list_trouble") }, t("mk.show_file"))),

  // The lines, under the folder that they share.
  groups(d) {
    const by = new Map(), q = this.find.trim().toLowerCase();
    this.shown = [];
    for (const x of d.lines) if ((!q || (x.at + "\\" + x.name).toLowerCase().includes(q)) && (!this.few || this.asks(x) || x.id === this.open)) by.has(x.at) ? by.get(x.at).push(x) : by.set(x.at, [x]);
    this.shown = [...by.values()].flat().map(x => x.id);
    return [...by].map(([at, l]) => [el("p", { class: "group" }, t("ls.in", { a: at.endsWith("\\") ? at : at + "\\" }) + (by.size > 1 ? " · " + t("ls.folders", { n: l.length }) : "")), el("ul", { class: "folders" + (d.mode === "view" ? "" : " ticks") }, l.map(x => this.item(x)))]);
  },
  item(x) {
    const open = this.open === x.id, sub = this.why(x);
    return el("li", { class: open ? "opened" : "", "data-line": x.id }, this.d.mode !== "view" && el("label", { class: "check" }, el("input", { type: "checkbox", checked: this.ticked.has(x.id), "aria-label": t("ls.tick", { a: x.name }), disabled: !!this.s.doing, onclick: e => this.tick(x.id, e.target.checked, e.shiftKey) }), el("i")), el("button", { class: "lrow" + (this.pick === x.id ? " at" : ""), "aria-expanded": open, onpointerenter: e => e.pointerType !== "touch" && this.at(x.id), onfocus: () => this.at(x.id), onclick: () => { this.open = open ? 0 : x.id; this.extra = false; this.at(x.id); this.ask(); this.draw(); } },
      el("span", { class: "nm", title: x.name }, x.name), el("span", { class: "wy" }, x.way && this.way(x.way)), el("span", { class: "ct" + (this.asks(x) || !x.lazy && x.n < x.of ? " look" : "") }, this.count(x)), el("i", { class: "dn" }), sub && el("span", { class: "says-why" }, sub)),
      open && el("div", { class: "inside" }, this.inside(x)));
  },
  way(w, num = true) {
    if (w.n == null) return el("span", {}, t("way.new"));
    const k = LINES.find(l => l.slice(1).includes(w.n))[0], half = w.n === 2 ? "" : w.n === 7 ? t("way.only", { a: w.sub }) : w.n === 5 || w.n === 4 ? "" : t("way." + w.n);
    return [el("span", {}, t(App.words["ls.way." + k] ? "ls.way." + k : "way." + k) + (half ? comma() + half : "")), num && LsWays.num(w.n)];
  },
  count(x) {
    if (x.off) return t("ls.row.off");
    if (x.s === "gone") return t("ls.row.away");
    if (x.s === "unread") return t("ls.row.unread");
    if (this.waits(x)) return t("ls.row.counting");
    if (x.lazy) return x.n == null ? t("ls.row.unlooked") : t("way.photos", { n: x.n });
    return x.n < x.of ? t("ls.row.of", { n: x.n, of: x.of }) : t("way.photos", { n: x.n || 0 });
  },
  why(x) {
    const w = x.why?.[0], e = x.else;
    return w ? t("ls.why." + w.k, { a: ["twice", "inside", "around", "feeds"].includes(w.k) ? short(w.a) : w.a, b: w.b, c: w.c && short(w.c) }) : x.refused && x.s === "ok" ? t("ls.why.alone") : e ? t("ls.why.none", { a: e.a, b: t("n." + this.d.kind, { n: e.n }), c: e.c }) : "";
  },

  // An open line: Convert's six lines, and what else one can do with it.
  inside(x) {
    const r = this.rows.get(x.id)?.r, off = !!this.s.doing || this.d.mode === "view", kept = r && (r.kept.length || r.found) ? el("p", { class: "note", id: "ls-kept" }, [r.found && t("ls.row.old"), r.kept.length && t("ls.more.kept", { a: r.kept.join(comma()) })].filter(Boolean).join(periods())) : null, link = (id, key, f) => el("button", { class: "link", id, disabled: off, onclick: f }, t(key)), out = link("ls-out", "ls.out", this.send({ do: "out", ids: [x.id] }));
    if (x.s === "gone" || x.s === "unread") return [el("p", { class: "note" }, t(x.s === "gone" ? "ls.away.sub" : "ls.unread.sub")), el("div", { class: "links" }, link("ls-again", "ls.again", this.send({ do: "again", ids: [x.id] })), out)];
    if (!r || !r.info.names.marker || !x.way) return el("p", { class: "note busy" }, el("i", { class: "spin" }), t("way.reading"));
    if (this.d.mode === "view") return [el("p", { class: "note" }, this.way(x.way)), kept];
    const many = this.d.lines.length > 1, more = r.leaves || r.renames;
    return [r.cells.length ? el("p", { class: "note", id: "ls-cells" }, this.way(x.way), periods(), t("ls.why.cells", { a: r.cells.join(comma()) })) : el("div", { class: "goes", role: "radiogroup", "aria-label": t("cv.where"), onpointerleave: () => LsWays.unpeek(), onfocusout: e => { if (!e.currentTarget.contains(e.relatedTarget)) LsWays.unpeek(); } }, LINES.map(l => LsWays.line(l, r))),
      el("div", { class: "links" }, many && !r.cells.length && link("ls-same", "ls.same_all", this.send({ do: "all", id: x.id })), link("ls-another", "ls.another", this.send({ do: "another", id: x.id, title: t("ls.pick.title") })), more && el("button", { class: "link", id: "ls-extra", "aria-expanded": this.extra, onclick: () => { this.extra = !this.extra; this.draw(); } }, t("ls.more")), out),
      kept, this.extra && more && el("div", { class: "extra" },
        r.leaves && el("label", {}, t("ls.more.exclude"), el("input", { type: "text", id: "ls-leave", value: r.leave.join("; "), disabled: off, onkeydown: e => { if (e.key === "Enter") e.target.blur(); }, onchange: e => this.send({ do: "more", id: x.id, leave: e.target.value.split(";") })() }), el("small", {}, t("ls.more.exclude.sub"))),
        r.renames && el("label", {}, t("ls.more.folder"), el("input", { type: "text", id: "ls-folder", value: r.folder, disabled: off, onkeydown: e => { if (e.key === "Enter") e.target.blur(); }, onchange: e => this.send({ do: "more", id: x.id, folder: e.target.value })() }), el("small", {}, t("ls.more.folder.sub", { a: r.info.names["6"] })))) ];
  },

  // --- the panel

  paint() {
    if (App.screen !== "lists") return;
    const box = $("#ls-panel"), s = this.s, d = this.d;
    if (this.table) return this.about(box, this.all.find(p => p.name === this.chosen) || this.all[0]);
    box.hidden = s.can === false;
    if (this.ticked.size) return renew(box, el("div", { class: "scroll" }, this.tellsMany(this.many?.r), this.changed(d)), this.foot(d));
    const x = this.line(this.pick), r = LsWays.peeked?.id === this.pick ? LsWays.peeked : this.row;
    renew(box, el("div", { class: "scroll" }, x ? this.tells(x, r, !!LsWays.peeked && r === LsWays.peeked) : [el("h2", {}, t("ls.panel")), el("p", { class: "note" }, t("ls.panel.none"))], this.changed(d)), this.foot(d));
  },
  tellsMany(r) {
    const head = el("h2", {}, t("ls.folders", { n: this.ticked.size }));
    if (!r) return [head, el("p", { class: "note busy" }, el("i", { class: "spin" }), t("way.reading"))];
    return [head, el("p", { class: "big" }, el("b", {}, num(r.todo)), " ", r.of > r.todo ? t("way.of", { n: r.of }) : t("photos.photos", { n: r.todo })), r.dim ? el("p", { class: "note" }, t("ls.dim", { n: r.dim })) : null,
      r.left_n ? el("p", { class: "left-out" }, r.left.map((l, i) => [i ? " " : "", el("b", {}, t("way.left", { n: l.n })), " " + t(`way.left.${l.why}`, { a: r.info.names.marker || "_EXPORT" }) + period()])) : null, r.same ? null : el("p", { class: "note" }, t("ls.not_alike"))];
  },
  tells(x, r, look) {
    const head = el("h2", { title: r?.src || x.name }, x.name);
    if (x.s === "gone" || x.s === "unread") return [head, el("p", { class: "big amber" }, this.count(x)), el("p", { class: "note" }, t(x.s === "gone" ? "ls.away.sub" : "ls.unread.sub")), el("p", { class: "use" }, el("button", { class: "link", id: "ls-read", disabled: !!this.s.doing, onclick: this.send({ do: "again", ids: [x.id] }) }, t("ls.again")))];
    if (!r || r.waiting || !r.asked) return [head, el("p", { class: "note busy" }, el("i", { class: "spin" }), t("way.reading"))];
    const again = el("p", { class: "use" }, el("button", { class: "link", id: "ls-recheck", disabled: !!this.s.doing, onclick: this.send({ do: "again", ids: [x.id] }) }, t("ls.again")));
    if (r.refused) return [head, el("p", { class: "note amber" }, this.why(r.away ? { why: [r.away] } : x) || t("ls.why.alone")), r.away && again];
    const task = this.d.task, e = !look && x.else, back = Object.keys(r.back || {}), safe = task === "archive_tiff" ? "ls.safe" : task === "archive_jpeg" ? "ls.safe.archive_jpeg" : task.startsWith("re") ? "ls.safe.back" : "ls.safe.copy";
    return [head, look && el("p", { class: "sub" }, t("way.would")), el("p", { class: "big" }, el("b", {}, num(r.todo)), " ", r.left_n ? t("way.of", { n: r.of }) : t("photos.photos", { n: r.todo })),
      !look && x.why && [x.why.map(w => el("p", { class: "note amber" }, this.why({ why: [w] }))), again],
      LsWays.outside(r), LsWays.tree(r),
      !r.todo && !r.left_n ? el("p", { class: "note", id: "ls-nothing" }, t("ls.nothing")) : null,
      e && el("p", { class: "use" }, el("button", { class: "link", id: "ls-use", disabled: !!this.s.doing, onclick: this.send({ do: "way", ids: [x.id], n: 7, sub: e.sub }) }, t("ls.use_sub", { a: e.sub }))),
      !look && x.auto && r.todo ? el("p", { class: "note", id: "ls-auto" }, t("ls.row.taken") + period()) : null,
      x.off ? el("p", { class: "note mine", id: "ls-off" }, t("ls.off.sub")) : null,
      r.there ? el("p", { class: "note", id: "ls-there" }, t(r.stands ? "ls.lie" : "ls.there", { n: r.there })) : null,
      r.named ? el("p", { class: "note mine", id: "ls-named" }, t("ls.named", { n: r.named })) : null,
      r.others ? el("p", { class: "note mine", id: "ls-others" }, t("ls.others", { a: r.out.split("\\").pop() })) : null,
      back.length ? el("p", { class: "note mine", id: "ls-back-tiffs" }, t("ls.came_back", { n: back.reduce((a, k) => a + r.back[k], 0), a: listed(back) }) + " ", !look && el("button", { class: "link", disabled: !!this.s.doing, onclick: this.send({ do: "more", id: x.id, leave: [...r.leave, ...back] }) }, t("ls.came_back.leave"))) : null,
      this.d.task === "recover_jpeg" && r.there + r.older + r.named ? el("p", { class: "note", id: "ls-slow" }, t("ls.slow_look")) : null,
      r.older ? el("p", { class: "note", id: "ls-older" }, t("ls.older", { n: r.older })) : null,
      r.mixed ? el("p", { class: "note mine", id: "ls-mixed" }, t("ls.mixed", { a: r.out.split("\\").pop(), b: r.mixed })) : null,
      r.made ? el("p", { class: "note mine", id: "ls-made" }, t("ls.made_folder")) : null,
      x.note ? el("p", { class: "note mine", id: "ls-circle" }, t("ls.circle", { a: listed(x.note) })) : null,
      r.also?.length ? el("p", { class: "note mine", id: "ls-also" }, t("ls.also", { a: listed(r.also) })) : null,
      x.part ? el("p", { class: "note amber" }, t("ls.part")) : null,
      el("p", { class: "safe" }, t(safe))];
  },
  changed(d) {
    const u = d?.undo;
    return u && [el("h3", {}, t("ls.changed")), el("ul", { class: "moved" }, u.changed.map(c => el("li", {}, el("span", {}, t("ls.folders", { n: c.n })), el("span", {}, this.way(c.from, false), " → ", this.way(c.to, false))))), u.n ? el("p", { class: "note amber", id: "ls-unfit" }, t("ls.unfit", { n: u.n, a: u.unfit.slice(0, 8).join(comma()) + (u.n > 8 ? "…" : "") })) : null,
      u.held_n ? el("p", { class: "note amber", id: "ls-held" }, t("ls.held", { n: u.held_n, a: u.held.slice(0, 8).join(comma()) + (u.held_n > 8 ? "…" : "") })) : null,
      u.changed.length > 0 && el("p", { class: "use" }, el("button", { class: "link", id: "ls-undo", disabled: !!this.s.doing, onclick: this.send({ do: "undo" }) }, t("ls.undo")))];
  },
  foot(d) {
    const s = this.s, n = d ? d.lines.filter(x => x.why).length + d.more : 0, run = Today.s?.busy || Today.s?.other || Convert.busy || Quick.on, off = !d?.ready || !!s.doing || !!run, save = look => this.send({ do: "save", look, sign: d?.sign });
    if (d?.mode === "view") return this.footOf(d);
    if (s.doing === "saving") return el("div", { class: "foot" }, el("p", { class: "note busy", id: "ls-saving", role: "status" }, el("i", { class: "spin" }), s.at?.n ? t("ls.saving", { n: s.at.n, of: s.at.of }) : t("ls.saving0")), el("p", { class: "safe", id: "ls-leave-it" }, t("ls.may_leave")));
    const link = (id, key, b) => el("div", { class: "links" }, el("button", { class: "link", id, disabled: !!s.doing, onclick: this.send(b) }, t(key))), why = d?.trouble?.key;
    const again = why === "ls.why.changed" ? link("ls-reread", "ls.why.changed.again", { do: "reread" }) : why === "ls.why.program" ? link("ls-like", "ls.as_another", { do: "like" }) : d?.base && ["ls.why.no_preset", "ls.why.gone"].includes(why) ? link("ls-fresh", "ls.fresh", { do: "fresh" }) : null;
    return el("div", { class: "foot" }, d?.trouble && [this.trouble(d.trouble), again, !again && !d.ready && !d.checking && el("button", { class: "link", id: "ls-retry", onclick: this.send({ do: "again", ids: [] }) }, t("ls.retry"))], n ? el("p", { class: "amber", id: "ls-stuck" }, t("ls.stuck", { n })) : null, run && d?.lines.length ? el("p", { class: "note mine", id: "ls-run" }, t("ls.why.run_on")) : null, d?.away && el("p", { class: "safe" }, t("ls.away.note")),
      el("button", { class: "primary", id: "ls-save", disabled: off, onclick: save(true) }, t("ls.save_look")),
      Object.entries(d?.loses || {}).map(([a, n], i) => el("p", { class: "note mine", id: i ? false : "ls-loses" }, t("ls.loses", { n, a }))),
      d?.mode === "change" && !d.base.ours && d.moved ? el("p", { class: "safe", id: "ls-copy" }, t("ls.dated_copy")) : null,
      d?.lines.length ? [el("button", { class: "link", id: "ls-only-save", disabled: off, onclick: save(false) }, t("ls.save")), d.lines.some(this.waits) ? el("p", { class: "safe", id: "ls-counting", role: "status" }, t("ls.counting")) : el("p", { class: "safe" }, t("ls.save.safe"))] : null);      // (down here: above the lines it would move them all when it goes)
  },

  // A list that is only shown: what one can do with it.
  footOf(d) {
    const b = d.base, off = !!this.s.doing, sure = this.sure === "ls-yes", name = { a: b.preset, b: listed([b.preset, ...b.also]) };
    return el("div", { class: "foot" }, sure && el("p", { class: "note mine", id: "ls-yes-says", role: "alert" }, t(b.also.length ? "ls.yes.also" : "ls.yes", name)),
      d.may && el("button", { class: sure ? "primary" : "plain", id: "ls-yes", disabled: off, onclick: () => { if (sure) { this.sure = ""; return this.send({ do: "change", yes: true }, () => $("#ls .lrow")?.focus({ preventScroll: true }))(); } this.sure = "ls-yes"; this.paint(); $("#ls-yes")?.focus({ preventScroll: true }); } }, t(sure ? "ls.yes.go" : "ls.change_list")),
      !b.locked.length && !b.long && el("button", { class: d.may ? "link" : "plain", id: "ls-like", disabled: off, onclick: this.send({ do: "like" }) }, t("ls.as_another")));
  },

  // --- all lists

  lists(s) {
    const l = this.all, d = this.d, on = l.find(p => p.name === this.chosen) || l[0], open = !!d?.dirty;
    return [el("header", {}, el("h1", {}, t("ls.title")), !open && el("button", { class: "plain", id: "ls-new", disabled: s.can === false || !!s.doing, onclick: this.send({ do: "new" }, () => { this.view = "edit"; this.render(); }) }, t("ls.new"))),
      s.doing === "opening" && el("p", { class: "note busy", role: "status" }, el("i", { class: "spin" }), t("ls.opening")),
      s.can === false && el("p", { class: "note mine", id: "ls-old" }, t("ls.why.old", { a: s.folder })), s.trouble && this.trouble(s.trouble),
      s.saved && el("section", { class: "notice mine", id: "ls-saved", role: "status" }, el("p", {}, el("b", {}, t("ls.saved", { a: s.saved.name })), ` ${t("ls.folders", { n: s.saved.folders })}` + (s.saved.photos == null ? "" : `${comma()}${num(s.saved.photos)} ${t("photos.photos", { n: s.saved.photos })}`) + period()), !s.saved.look && el("button", { class: "primary", id: "ls-see", disabled: !!Today.s.busy || Convert.busy, onclick: () => this.see(s.saved.name) }, t("ls.see"))),
      open && el("section", { class: "notice mine", id: "ls-unsaved" }, el("p", {}, t("ls.unsaved", { a: d.name })), el("button", { class: "plain", id: "ls-go-on", onclick: () => { this.view = "edit"; this.render(); } }, t("ls.go_on")), this.asked_twice("ls-throw", "ls.throw", "ls.throw.sure", {}, () => this.send({ do: "drop_draft" })())),
      l.length ? el("ul", { class: "table" }, l.map(p => el("li", { "data-line": p.name }, el("button", { class: p === on ? "at" : "", "aria-pressed": p === on, onclick: () => { this.chosen = p.name; this.render(); } }, el("b", {}, p.name), el("span", {}, upper(Today.what(p))), el("span", {}, p.rows.length ? t("ls.folders", { n: p.rows.length }) : "–"), el("span", {}, this.whose(p))), el("button", { class: "link", id: "ls-open-" + p.name, disabled: open || s.can === false || !!s.doing, "aria-label": t(p.ours ? "ls.change" : "ls.open") + " " + p.name, onclick: this.send({ do: "open", name: p.name }) }, t(p.ours ? "ls.change" : "ls.open"))))) : el("p", { class: "note" }, t("ls.none"))];
  },
  whose: p => [t(p.ours ? "ls.by.here" : p.list.by || p.first ? "ls.by.program" : "ls.by.you", { a: p.list.by || p.first }), p.list.at && when(p.list.at)].filter(Boolean).join(comma()),
  see(name) { this.send({ do: "heard" })(); Today.pick = name; go("today"); Today.look([name])(); },
  // Asked in place: the button becomes the question.
  asked_twice(id, key, sure, v, f) {
    const now = this.sure === id;
    return el("button", { class: "link", id, disabled: !!this.s.doing || Today.s.busy || Convert.busy, onclick: () => { if (now) { this.sure = ""; return f(); } this.sure = id; clearTimeout(this.unsure); this.unsure = setTimeout(() => { this.sure = ""; this.render(); }, 6000); this.render(); } }, t(now ? sure : key, v));
  },
  about(box, p) {
    box.hidden = !p;
    if (!p) return;
    const row = (k, v) => el("div", {}, el("dt", {}, t(k)), el("dd", {}, v));
    renew(box, el("div", { class: "scroll" }, el("h2", {}, p.name), el("p", { class: "sub" }, ended(upper(Today.what(p)))), p.why.map(w => el("p", { class: "note bad" }, t(w))),
      el("dl", { class: "facts-of" }, row("ls.fact.folders", num(p.rows.length)), p.list.at && row("ls.fact.at", when(p.list.at)), p.list.at && row("ls.fact.file", el("button", { class: "link", id: "ls-file", onclick: reveal("list", { name: p.name }) }, t("ls.show_file")))),
      el("p", { class: "safe" }, t(p.ours ? "ls.in_menu" : p.first ? "today.list_first" : p.list.by ? "today.list_by" : "ls.read_only", { a: p.first || p.list.by, d: p.list.at && when(p.list.at) }))),
      el("div", { class: "foot" }, el("button", { class: "plain", id: "ls-open", disabled: this.busyOr(), onclick: this.send({ do: "open", name: p.name }) }, t(p.ours ? "ls.change_list" : "ls.open_list")),
        el("button", { class: "link", id: "ls-look", disabled: !!p.why.length || !!p.asks || p.all_off || !!Today.s.busy || Convert.busy, onclick: () => this.see(p.name) }, t("ls.see")),
        p.origin === "tiff" || p.origin === "jpeg" && p.dest === "jxl" ? el("button", { class: "link", id: "ls-copies", disabled: this.busyOr(), onclick: this.send({ do: "copies", name: p.name }, () => { this.view = "edit"; this.render(); }) }, t(p.origin === "tiff" && p.distance > 0.1 ? "ls.copies.above" : "ls.copies")) : null,
        p.ours && this.asked_twice("ls-forget", "ls.forget", "ls.forget.sure", { a: p.name }, () => this.send({ do: "forget", name: p.name })())));
  },

  busyOr() { return !!this.d?.dirty || this.s.can === false || !!this.s.doing; },

  // The way here from Sync.
  link: () => el("button", { class: "link", id: "ls-from-sync", onclick: () => { Lists.view = "edit"; go("lists"); } }, t("ls.from_sync")),
};

const LsWays = {
  own: "ls-", called: () => null,                             // (a list has a column for the name of the export folders); all the rest is that of Ways (begin, below: its script comes later)
  peeked: null, all: false, out: false, slow: false,
  get host() { return Lists; },
  get ids() { return Lists.ticked.size ? [...Lists.ticked] : [Lists.open]; },
  get its() { return Lists.ticked.size ? Lists.many?.r : Lists.rows.get(Lists.open)?.r; },
  get way() { const r = this.its; return Lists.ticked.size && r && !r.same ? { n: -1, sub: "" } : r?.way ?? null; },
  get info() { return this.its?.info; },
  get beside() { return Lists.ticked.size && this.its ? t("ls.beside_each", { a: this.its.beside }) : this.its?.beside; },
  pick(n, sub = "") { this.drop(); return n === 2 ? this.folder() : Lists.send({ do: "way", ids: this.ids, n, sub: n === 7 ? sub || this.sub() : "" })(); },
  folder() { return Lists.send({ do: "flat", ids: this.ids, title: t("way.pick_flat") })(); },
  peek(n, sub = "") {
    clearTimeout(this.soon);
    const same = (n ?? null) === (this.way?.n ?? null) && (n !== 7 || (sub || this.sub()) === this.way.sub), id = Lists.open;
    if (same || this.slow || Lists.ticked.size || Lists.s.doing || n != null && this.no(n) || n === 2) return this.unpeek();
    this.soon = setTimeout(async () => {
      const at = performance.now(), mine = (this.asked = (this.asked || 0) + 1);
      let r; try { r = await post("lists_row", { id, way: n == null ? null : { n, sub: n === 7 ? sub || this.sub() : "" } }); } catch { return; }
      if (performance.now() - at > 1200) this.slow = true;
      if (mine !== this.asked || id !== Lists.open || r.waiting) return;
      this.peeked = r; Lists.paint();
    }, 90);
  },
};

on("lists", s => Lists.set(s));
on("today", s => { if (App.screen !== "lists") return; if (Lists.s?.folder && s.folder && Lists.s.folder !== s.folder && !Lists.s.doing) Lists.send({})(); else Lists.render(); });      // (another jxl-photo folder: its lists are others)
on("run", r => { if (App.screen === "lists" && r.state === "done") Lists.render(); });
page("lists", {
  begin(state) { Object.setPrototypeOf(LsWays, Ways); Lists.s = state.lists; },
  show() { Lists.rows.clear(); Lists.set(Lists.s); Lists.send({})(); },
  leave() { LsWays.drop(); Lists.ticked.clear(); Lists.many = null; if (Lists.view === "table" || !Lists.d?.dirty) Lists.view = ""; },
  words() { if (App.screen === "lists") Lists.render(); },
  drop(names) { if (Lists.d?.mode === "view") return toast({ key: "ls.why.not_ours" }); Lists.view = "edit"; return Lists.send({ do: "pick", names })(); },
  escape() { if (Lists.ticked.size && !Lists.table) { Lists.ticked.clear(); Lists.many = null; Lists.panel(); } },
});
