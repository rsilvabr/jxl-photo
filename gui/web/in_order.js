"use strict";
// Finished JXLs are put in order (gui/in_order.py). One box over every page: the question,
// with all that has to be known before the yes; the work; and what became of each file, which
// History opens again later. The page names what it showed by its number, and how many files it said.
const InOrder = {
  s: {}, ask: null, past: null, sent: false, names: {}, open: {},

  get job() { return this.s.job; },
  set(s) {
    const was = this.job;
    if (!s.job && this.past && !was) return void (this.s = s);
    this.s = s;
    if (s.job || s.end) this.ask = this.past = null;
    if (!!was !== !!s.job) { this.names = {}; this.open = {}; if (Care.s) { Care.draw(); if (!s.job) Care.load(); } }
    this.render();
  },
  question(s) { this.ask = s; this.past = null; this.render(); $("#ord-not")?.focus(); },
  link: id => el("button", { class: "link", "data-press": id, onclick: attempt(async () => { const x = (await post("in_order", { do: "kept", id })).end; Object.assign(InOrder, { ask: null, past: x, names: {}, open: {} }); InOrder.render(); }) }, t("ord.list")),
  press: attempt(async () => {
    if (InOrder.sent) return;
    const o = InOrder.ask.order;
    InOrder.sent = true; InOrder.render();
    try { const s = await post("care", { do: "press", id: o.id, n: o.n }); Care.set(s); } catch (e) { InOrder.ask = null; Care.load(); throw e; } finally { InOrder.sent = false; InOrder.render(); }
  }),
  shut() { const seen = !this.ask && !this.past && this.s.end; this.ask = this.past = null; if (seen) { this.s = { ...this.s, end: null }; attempt(() => post("in_order", { do: "seen" }))(); } this.render(); },

  render() {
    const box = $("#in-order"), kids = this.job ? this.work(this.job) : this.ask ? this.asks(this.ask) : this.past || this.s.end ? this.ended(this.past || this.s.end) : null;
    if (!kids) { if (box.open) box.close(); return; }
    renew(box, ...kids);
    if (!box.open) box.showModal();
  },
  asks(s) {
    const o = s.order, p = (key, n) => (n ? el("p", { "data-line": key }, t(n === o.n && App.words[`ord.${key}.all`] ? `ord.${key}.all` : "ord." + key, { n })) : null), jpeg = o.by.jpeg;
    return [el("h2", { id: "ord-title" }, t("ord.ask", { n: o.n })), el("p", { class: "out" }, s.folder),
      el("ul", { id: "ord-by" }, o.ticks.filter(m => o.by[m]).map(m => el("li", { "data-line": m }, t("ord.by." + m, { n: o.by[m] })))),
      o.odd_answers ? el("p", { class: "warn", "data-line": "differs" }, t("ord.differs")) : null,
      jpeg ? el("div", { class: "ord-jpeg", "data-line": "jpeg-says" }, el("p", {}, el("b", {}, t("ord.keep"))), o.orig ? el("p", {}, t(o.orig === jpeg ? "care.orig.all" : "ord.orig", { n: o.orig })) : null, el("p", {}, t("ord.jpeg", { n: jpeg }))) : null,
      p("unproven", o.unproven), p("gone", o.gone), o.gone && o.aside?.length ? el("p", { "data-line": "aside" }, t("ord.aside", { a: listed(o.aside) })) : null, p("unknown", o.unknown), p("there", o.there),
      o.read_only ? el("p", { "data-line": "read_only" }, t("ord.read_only", { n: o.read_only })) : null,
      el("p", { "data-line": "cost" }, t("ord.cost", { n: o.n, a: bytes(o.size) })), el("p", { "data-line": "safe" }, t("ord.safe")),
      s.result.yes ? null : el("p", { "data-line": "backup" }, el("b", {}, t("ord.backup"))),
      el("div", { class: "row" }, el("button", { class: "plain", id: "ord-not", disabled: this.sent, onclick: () => this.shut() }, t("go.not_now")), el("button", { class: "primary", id: "ord-go", disabled: this.sent, onclick: this.press }, t("ord.go", { n: o.n })))];
  },
  work(j) {
    return [el("h2", { id: "ord-title" }, t("ord.on_it")), el("p", { class: "out" }, j.folder),
      el("div", { class: "track", role: "progressbar", "aria-valuemin": 0, "aria-valuemax": 100, "aria-valuenow": Math.round(j.x * 100) }, el("i", { style: `width:${j.x * 100}%` })),
      el("p", { id: "ord-at" }, [t("ord.at", { a: num(j.done), n: j.n }), j.left > 5 && !j.stopping && t("run.left", { t: duration(j.left) })].filter(Boolean).join("  ·  ")), el("p", { class: "sub" }, t("ord.wait")),
      el("div", { class: "row" }, el("button", { class: "plain", id: "ord-stop", disabled: j.stopping, onclick: attempt(async () => InOrder.set(await post("in_order", { do: "stop" }))) }, t(j.stopping ? "today.stopping" : "today.stop")))];
  },
  // What was written first, then what stayed and why. A file can stand in two lines: written for one thing, and left for another.
  AGAIN: ["open", "read_only", "full", "lines", "no_tool", "setting", "cloud", "tool", "memory"],
  ended(e) {
    const says = (g, n) => { const [a, w] = g.split("."); return a === "stay" || a === "part" ? t("ord.g." + a, { n, w: t("ord.why." + w) }) : t("ord.g." + g, { n }); };
    const again = Object.keys(e.n).some(g => /^(stay|part)\./.test(g) && this.AGAIN.includes(g.split(".")[1]));
    return [el("h2", { id: "ord-title" }, e.wrote ? t("ord.over", { n: e.wrote }) : t("ord.over0")), el("p", { class: "out" }, [e.folder, this.past && upper(when(e.at))].filter(Boolean).join("  ·  ")),
      e.cut ? el("p", { class: "warn" }, t("ord.cut")) : e.stopped ? el("p", {}, t("ord.stopped")) : null, e.broken ? [el("p", { class: "warn" }, t("ord.broken")), el("p", { class: "out", id: "ord-broken" }, e.broken)] : null,
      Object.entries(e.n).map(([g, n]) => el("details", { class: "names", "data-line": g, open: !!this.open[g], ontoggle: ev => { if (this.open[g] === ev.target.open) return; this.open[g] = ev.target.open; if (ev.target.open && !this.names[g]) this.which(e.id, g); } }, el("summary", {}, says(g, n)),
        this.names[g] ? el("ul", {}, this.names[g].map((f, i) => el("li", {}, el("span", { class: "out" }, f), " ", el("button", { class: "link", onclick: attempt(() => post("reveal", { what: "in_order", id: e.id, group: g, n: i })) }, t("care.show")))), n > this.names[g].length && el("li", {}, t("care.more", { n: n - this.names[g].length }))) : null)),
      again && !this.past ? el("p", { class: "sub", id: "ord-again" }, t("ord.again_ok")) : null,
      e.log ? el("p", {}, el("button", { class: "link", onclick: attempt(() => post("reveal", { what: "in_order_log", id: e.id })) }, t("res.log"))) : null,
      el("div", { class: "row" }, el("button", { class: "plain", id: "ord-close", onclick: () => this.shut() }, t("close")))];
  },
  which: attempt(async (id, g) => { const r = await post("in_order", { do: "names", id, group: g }); if ((InOrder.past || InOrder.s.end)?.id === id) { InOrder.names[g] = r.names; InOrder.render(); } }),

  // Its line in History.
  hist: {
    result: r => [r.cut && t("hist.cut"), r.broken && t("ord.broken"), [r.wrote ? t("ord.h.wrote", { n: r.wrote }) : t("ord.over0"), r.stayed && t("ord.h.stayed", { n: r.stayed }), r.unreached && t("ord.h.unreached", { n: r.unreached }), r.right && t("ord.h.right", { n: r.right })].filter(Boolean).join(comma())].filter(Boolean).join(gap()),
    bad: r => !!(r.cut || r.broken),
  },
};
$("#in-order").addEventListener("cancel", e => { e.preventDefault(); if (!InOrder.job && !InOrder.sent) InOrder.shut(); });      // (Esc)
on("in_order", s => InOrder.set(s));
