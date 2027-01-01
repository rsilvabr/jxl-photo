"use strict";
// JPEGs that were exported again after they were packed (gui/exported.py). In Sync stands how many, and a
// button. Behind it lies the box of renamed.js: first the comparison, then the question with its numbers, then,
// after a yes, the work and what came of it. The server counts; the page names a question by its number.
const Exported = {
  send: b => Renamed.send({ do: "write", of: "exported", ...b }),
  // The list of the scripts has an end: when it holds nothing else, their number is that of all that need a look.
  count(r) { const all = r?.items || [], n = all.filter(i => i.key === "why.exported").length; return n && n === all.length ? Math.max(n, r.total?.err || 0) : n; },

  // On the card and in the panel of the step.
  short(p, r) { const n = p.exports ? this.count(r) : 0; return n ? t("exp.short", { n }) : ""; },
  note(p, r) {                                               // (a run came after that count: then nobody knows, until somebody looks)
    const n = p.exports && !r?.stale ? this.count(r) : 0;
    return n ? el("section", { class: "notice mine exported", id: "td-exported" }, el("p", {}, el("b", {}, t("exp.card", { n }))), el("p", {}, t("exp.card_sub")),
      el("div", { class: "row" }, el("button", { class: "plain", id: "exp-ask", disabled: Events.off, onclick: this.send({ name: p.name }) }, t("exp.ask"))), el("p", { class: "sub" }, t("exp.dates"))) : null;
  },

  work: j => [el("h2", { id: "rn-title" }, t(j.writes ? "exp.on" : "exp.on_q")), el("p", {}, j.sum ? t("exp.of", { a: num(Math.min(j.done, j.sum)), n: num(j.sum) }) : t("exp.first")), el("p", { class: "sub" }, t(j.writes ? "exp.on_sub" : "exp.on_q_sub"))],

  ended(e) {
    const close = el("button", { class: "plain", id: "rn-close", onclick: Renamed.send({ do: "seen" }) }, t(e.can ? "go.not_now" : "close")), log = el("p", {}, el("button", { class: "link", onclick: reveal("renamed") }, t("res.log")));
    const title = x => el("h2", { id: "rn-title" }, x);
    if (e.broken) return [title(t(e.step === "ask" ? "exp.broken" : "exp.broken_run")), el("p", {}, t(e.step === "ask" ? "exp.broken_sub" : "exp.broken_run_sub")), el("p", { class: "out" }, e.broken), log, el("div", { class: "row" }, close)];
    if (e.step === "ask") return [title(e.n ? t("exp.title", { n: e.n }) : t(e.stay.length ? "exp.none" : "exp.nothing")), e.anew && el("p", { class: "warn", id: "exp-anew" }, t("exp.anew")),
      e.events.length ? el("div", { id: "exp-event" }, e.events.map(([a, b]) => el("p", { class: "warn" }, t("exp.event", { a, b })))) : Events.asked(),
      e.n ? [el("p", { class: "big" }, t("exp.what", { a: bytes(e.size) })), el("p", { id: "exp-backup" }, t("exp.backup", { a: e.place })), el("p", {}, t("exp.data"), e.data ? gap() + t("today.new_data", { n: e.data }) : ""),
        e.same ? [el("p", { class: "warn", id: "exp-same" }, t("exp.same", { n: e.same })), el("details", { class: "names" }, el("summary", {}, t("care.which")), el("ul", {}, e.dated.map(f => el("li", { title: f }, el("b", {}, tail(f)), el("small", {}, f.slice(0, -tail(f).length - 1)))), e.same > e.dated.length ? el("li", {}, t("sw.and_more", { n: e.same - e.dated.length })) : null))] : null,
        e.new ? el("p", { id: "exp-new" }, t("exp.new", { n: e.new })) : null, el("p", { class: e.fits ? "" : "warn", id: "exp-room" }, t(e.fits ? "exp.room" : "exp.no_room", { a: bytes(e.need), b: bytes(e.free) }))] : null,
      this.stay(e), el("div", { class: "row" }, close, e.can && el("button", { class: "primary", id: "exp-yes", onclick: Exported.send({ name: e.name, id: e.id }) }, t("exp.yes")))];
    return [title([e.n && !e.stopped ? tick() : null, t(e.stopped ? "rn.stopped" : e.n ? "exp.done" : "exp.done0", { n: e.n })]), e.stopped && e.n ? el("p", { class: "big" }, t("exp.done", { n: e.n })) : null, e.stopped ? el("p", {}, t("exp.stopped_sub")) : null, e.more ? el("p", { class: "warn", id: "exp-more" }, t("exp.more")) : null,
      e.n ? el("p", { id: "exp-backup" }, t("exp.backup", { a: e.place })) : null, e.same ? el("p", {}, t("exp.same_done", { n: e.same })) : null, e.new ? el("p", {}, t("exp.new_done", { n: e.new })) : null,
      e.also.length ? [el("p", { class: "warn", id: "exp-also" }, t("exp.also", { n: e.also.length })), el("ul", { class: "names" }, e.also.map(f => el("li", { class: "out" }, f)))] : null,
      e.more ? null : this.stay(e), log, el("div", { class: "row" }, e.day ? el("button", { class: "plain", onclick: reveal("exported") }, t("ev.show")) : null, close)];
  },
  // Who stays, each with its reason; the names on demand.
  stay: e => (e.stay.length ? el("details", { class: "names", id: "exp-stay" }, el("summary", {}, t("exp.stay", { n: e.stay.reduce((a, x) => a + x.n, 0) + e.cropped })),
    e.stay.map(x => [el("p", { "data-line": x.key }, t(x.key) + period()), el("ul", {}, x.files.map(f => el("li", { title: f }, el("b", {}, tail(f)), el("small", {}, f.slice(0, -tail(f).length - 1)))), x.n > x.files.length ? el("li", {}, t("sw.and_more", { n: x.n - x.files.length })) : null)]), e.cropped ? el("p", {}, t("sw.and_more", { n: e.cropped })) : null) : null),
};
