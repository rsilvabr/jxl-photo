"use strict";
// The quick look of Sync, by names and dates only (quick.py, quicklook.py): the
// choice between it and the complete one, the block with its answer, and its
// words for a line. It never gives a tick, and it never hides what the complete
// look or a run has said of a line and still holds.
const Quick = {
  choosing: false, closed: 0, open: new Set(),

  get q() { return Today.s?.quick; },
  get on() { return !!this.q?.on; },
  hit(p) { return this.q?.answer?.presets.find(x => x.name === p.name && (x.new || x.again)); },
  // What the card says of it: found something, or could not see all of it.
  card(p) {
    const x = this.q?.answer?.presets.find(x => x.name === p.name);
    return !x ? "" : this.count(x) ? t("qk.card", { x: [this.count(x), x.links && t("qk.links", { n: x.links })].filter(Boolean).join(comma()) }) : (x.gone.length ? t("ln.gone") : x.unread.length ? t("qk.unread") : x.dim || x.links || x.part ? this.words(x) : "");
  },
  start: attempt(async () => { Quick.choosing = false; Quick.closed = 0; Today.set(await post("quick")); }),
  stop: attempt(async () => Today.set(await post("quick", { do: "stop" }))),

  // --- one button for looking, two ways

  choice(first, off) {
    const s = Today.s, names = Today.usable.map(p => p.name), took = (n, key) => el("small", {}, n ? t("qk.took", { t: duration(n) }) : t(key));
    const writes = s.programs.filter(p => p.allowed).map(p => p.name), no = off || !names.length, open = this.choosing && !no;
    return el("div", { class: "looks" },
      el("button", { class: first ? "primary" : "plain", id: "look-all", disabled: no, "aria-expanded": open ? "true" : "false", onclick: () => { this.choosing = !this.choosing; Today.render(); if (this.choosing) $("#look-quick")?.focus(); } }, t("today.look_all"), el("i", { class: "chev", "aria-hidden": "true" })),
      open && el("div", { class: "ways", role: "group", "aria-label": t("today.look_all"), onkeydown: e => { if (e.key === "Escape") { e.stopPropagation(); this.choosing = false; Today.render(); $("#look-all")?.focus(); } } },
        el("button", { id: "look-quick", onclick: this.start }, el("b", {}, t("qk.quick")), took(this.q?.took, "qk.quick_first")),
        el("button", { id: "look-full", onclick: () => { this.choosing = false; Today.look(names)(); } }, el("b", {}, t("qk.full")), took(s.took, "qk.full_first")),
        writes.length ? el("p", { class: "safe" }, t("qk.writes", { a: listed(writes) })) : null));
  },

  // --- in words

  count(x) { return [x.new && t("ln.new", { n: x.new }), x.again && t("ln.again", { n: x.again })].filter(Boolean).join(comma()); },
  words(x) {                                                  // of a line, or of a preset
    const main = this.count(x) || (x.dim || x.part || x.rest ? t("qk.none_seen") : x.s === "told" && !x.n ? t("ln.empty") : t("qk.none"));
    return [main, x.dim && t("qk.dim", { n: x.dim }), x.links && t("qk.links", { n: x.links }), x.part && t("qk.part")].filter(Boolean).join(comma()) + (x.after ? t("today.and_after", { a: x.after }) : "");
  },
  // A preset's row: what still holds, and why the rest does not.
  row(x) {
    if (x.all_off) return t("ln.off");
    const now = x.idle ? t("today.nothing.any") : x.told ? this.words(x) : x.why || x.full.length || x.gone.length || x.unread.length ? t("qk.no_row") : "";
    return [now, ...x.past.map(w => t((x.all && x.past.length === 1 ? "qk.past_" : "qk.some_") + w.why, { n: w.n, a: w.a }))].filter(Boolean).join("; ");
  },
  // What a line shows after a quick look: {text, at, some, bad}, or null when what
  // is known of it says more. add: it goes behind that.
  line(s, x) {
    if (!x || x.s === "full") return null;
    if (x.s !== "told") return { text: t(x.s === "gone" ? "ln.gone" : "qk.unread"), at: x.at, bad: true };
    const n = x.new + x.again, v = { text: this.words(x), at: x.at, some: n > 0 };
    if (["none", "empty", "made", "never", "stale", "unknown", "idle"].includes(s.s)) return v;
    if (s.s === "todo" && n && n >= s.todo) return v;
    return n ? { ...v, add: true } : null;
  },
  finds: x => !!x && (x.s === "gone" || x.s === "unread" || x.new + x.again + x.dim + (x.links || 0) > 0 || !!x.part),

  // --- the block above the cards

  draw(box) {
    const q = this.q, a = q?.answer, shut = !q || Now.shown || !(q.on || q.error || a && a.at !== this.closed);
    const sig = shut ? "" : JSON.stringify([App.lang, q.on, q.on ? 0 : [q.error, a, a && when(a.at), a && a.at === this.closed], Today.s.busy, !!Today.s.other, Convert.busy]);
    box.hidden = shut;
    if (box.dataset.sig !== sig) { box.dataset.sig = sig; fill(box, shut ? null : q.on ? this.working() : this.answer(q, a)); }
    if (!shut && q.on) this.news(box, q);
  },
  working: () => el("section", { class: "notice quick", "aria-label": t("qk.title") }, el("h2", {}, t("qk.title")), el("p", { class: "note busy" }, el("i", { class: "spin" }), el("span", { id: "quick-now", role: "status" })), el("p", { class: "sub", id: "quick-far" }),
    el("div", { class: "row" }, el("button", { class: "plain", id: "quick-stop", onclick: Quick.stop }, t("today.stop")))),
  // While it works only its words change: the button stays where it is.
  news(box, q) {
    const n = q.news;
    put($("#quick-now", box), t("qk.at_" + (q.phase || "begin"), { a: n.a || n.name || "" }));
    put($("#quick-far", box), n.folders ? [t("qk.folders", { n: n.folders }), t("qk.photos", { n: n.photos })].join(comma()) : "\u00a0");
  },

  answer(q, a) {
    const e = q.error, shown = a && a.at !== this.closed, off = Convert.busy || Today.s.busy || !!Today.s.other;
    return el("section", { class: "notice quick", id: "quick" },
      e && el("p", { class: "note mine", id: "quick-error" }, t(e.key, { a: e.what })),
      shown && [el("h2", {}, t("qk.title"), el("small", {}, t("qk.when", { d: when(a.at), t: duration(a.spent) }))),
        el("p", { class: "big", id: "quick-says" }, this.head(a)),
        a.off && this.aside(a.off, off),
        a.past && a.says === "some" && el("p", { id: "quick-rest" }, t("qk.only_rest")),
        (a.presets.length > 1 || a.past) && el("ul", { class: "each" }, a.presets.map(x => el("li", {}, el("b", {}, x.name), el("span", {}, this.row(x))))),
        a.lones ? this.lone(a) : null,
        this.missing(a),
        this.fold("sees", t("qk.sees_not"), el("p", {}, el("b", {}, t("qk.only_full")), " ", t("qk.only_full_sub")), el("p", {}, el("b", {}, t("qk.neither")), " ", t("qk.neither_sub")), a.quiet ? el("p", {}, t("qk.quiet", { n: a.quiet })) : null)],
      el("div", { class: "row" }, shown && a.steps.length ? el("button", { class: "plain", id: "quick-go", disabled: off, onclick: () => Go.open(a.steps) }, t("qk.go", { a: listed(a.steps) })) : null,
        el("button", { class: "link", id: "quick-close", onclick: () => { this.closed = a?.at || 0; q.error = null; Today.render(); } }, t("qk.close"))));
  },
  head(a) {
    if (a.says === "some") return [[a.new, "ln.new"], [a.again, "ln.again"]].filter(x => x[0]).map(([n, k], i) => { const s = t(k, { n }), m = num(n), [before, ...after] = s.split(m); return [i ? comma() : "", before, el("b", {}, m), after.join(m)]; });
    return t({ none: "qk.none", none_on: "qk.none_on", off: "qk.all_off", rest: "qk.none_seen", past: "qk.past", idle: "today.nothing.any" }[a.says] || "qk.no_answer");
  },
  // Lines that are off stand apart. Nothing runs them from here: they can be
  // switched on, and then the usual question comes.
  aside(x, off) {
    const unit = ([n, key]) => { const p = Today.by.get(n); return p && Lines.of(p).find(y => y.key === key); }, names = x.lines.map(l => { const y = unit(l); return y ? Switch.name(l[0], y.src) : l[0]; }), on = async () => {
      await Switch.send({ set: x.lines.map(([name, key]) => ({ name, keys: [key], on: true })), undo: "go" })();
      if (!x.lines.some(l => unit(l)?.off)) Go.open(Today.s.steps.filter(n => Today.s.quick.answer?.steps.includes(n) || x.lines.some(l => l[0] === n)), Switch.last?.id);
    };
    return el("div", { class: "note mine", id: "quick-off" }, el("p", {}, x.lines.length ? t("qk.off", { x: this.count(x), a: Switch.some(names) }) : t(x.rest ? "qk.off_rest" : "qk.off_none", { n: x.n })),
      names.length > 4 ? this.fold("aside", t("sw.and_more", { n: names.length - 4 }), el("ul", { class: "paths" }, names.slice(4).map(n => el("li", {}, n)))) : null,
      x.lines.length && x.rest ? el("p", {}, t("qk.off_part", { n: x.rest })) : null,
      x.lines.length ? el("button", { class: "link", id: "quick-on", disabled: off || Switch.locked, onclick: on }, t(x.lines.every(([n]) => Today.s.steps.includes(n)) ? "qk.on_go" : "qk.on")) : null);
  },
  // JXLs whose photo is not there: said, named, and left alone.
  lone(a) {
    const from = [...new Set(a.lone.map(x => x[0]))], key = from.length > 1 || !from[0] ? "qk.lone" : from[0] === "jxl" ? "qk.lone_copy" : "qk.lone_of";
    return this.fold("lone", t(key, { n: a.lones, o: from[0].toUpperCase() }), el("ul", { class: "paths" }, a.lone.map(x => el("li", { class: "out" }, x[1])), a.lones > a.lone.length ? el("li", {}, "…") : null));
  },
  missing(a) {
    const name = (x, n) => { const p = Today.by.get(x.name), r = p?.rows[n - 1]; return x.name + (r && p.rows.length > 1 ? " " + Lines.name(p, r.src).join("\\") : ""); };
    const some = (s, key) => { const l = [...new Set(a.presets.flatMap(x => x[s].map(n => name(x, n))))]; return l.length ? el("p", { class: "note mine" }, t(key, { n: l.length, a: listed(l.slice(0, 5).concat(l.length > 5 ? [t("qk.others_n", { n: l.length - 5 })] : [])) })) : null; };
    const links = a.presets.reduce((n, x) => n + (x.links || 0), 0);       // of modes 6 and 7: a complete look and a run say it as well
    return [some("gone", "qk.gone"), some("unread", "qk.unread_all"),
      links ? el("p", { class: "note mine", id: "quick-links" }, t("qk.links_out", { n: links })) : null,
      a.bads ? this.fold("bad", t("qk.bad", { n: a.bads }), el("ul", { class: "paths" }, a.bad.map(x => el("li", { class: "out" }, x)))) : null,
      some("full", "qk.only_there"),
      a.presets.filter(x => x.why).map(x => el("p", { class: "note mine" }, x.name + ": " + t(x.why))),
      Object.entries(a.old).map(([n, x]) => el("p", { class: "note mine" }, t(x.why === "asks" ? "qk.old_asks" : "qk.old_failed", { s: n, a: x.a }) + (x.at ? gap() + t("qk.old_list", { d: when(x.at) }) : "")))];
  },
  fold(id, title, ...kids) { return el("details", { class: "names", "data-fold": id, open: this.open.has(id), ontoggle: e => this.open[e.target.open ? "add" : "delete"](id) }, el("summary", {}, title), kids); },
};
