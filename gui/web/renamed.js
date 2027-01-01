"use strict";
// A folder got another name: the new one is written down in the masters (gui/renamed.py).
// Three pages have the same quiet link; behind it stands one box: the question, the work,
// and what came of it. The page names what it showed by its number, never a path.
const Renamed = {
  s: {}, ask: null, sent: false,

  get job() { return this.s.job; },

  // b: {of, n, ...}, what the page has just said. The number stands in the question.
  link(b) {
    return el("button", { class: "link rn-link", "data-renamed": b.of, disabled: !!this.job || Convert.busy || !!Today.s?.busy || Quick.on || !!Aside.job, onclick: () => { this.ask = b; this.render(); $("#rn-not")?.focus(); } }, t("rn.link"));
  },
  // In Sync: beside the sentence that counts them, where the step makes masters.
  sync(name, r) {
    const p = Today.by.get(name);
    return Today.s.mends && r.skip_moved && p?.origin === "tiff" && p.dest === "jxl" && !p.why.length ? this.link({ of: "sync", name, at: r.at, n: r.skip_moved }) : null;
  },

  set(s) {
    const was = this.s;
    this.s = s;
    if (s.job || s.end) this.ask = null;
    this.render();
    if (!!was.job !== !!s.job) { Today.s && App.screen === "today" && Today.render(); App.screen === "aside" && Aside.s && Aside.render(); }      // (their links)
  },
  send: b => attempt(async () => {
    if (Renamed.sent) return;
    Renamed.sent = true;
    try { Renamed.set(await post("renamed", b)); } catch (e) { Renamed.ask = null; Renamed.render(); throw e; } finally { Renamed.sent = false; }
  }),

  render() {
    const box = $("#renamed"), kids = this.ask ? this.question(this.ask) : this.s.job ? this.work(this.s.job) : this.s.end ? this.ended(this.s.end) : null;
    if (!kids) { if (box.open) box.close(); return; }
    renew(box, ...kids);
    if (!box.open) box.showModal();
  },
  question(b) {
    return [el("h2", { id: "rn-title" }, t("rn.title")), el("p", { class: "big" }, t("rn.what", { n: b.n })), el("p", {}, t("rn.why")), el("p", {}, t("rn.safe")), el("p", {}, t("rn.proof")),
      el("div", { class: "row" }, el("button", { class: "plain", id: "rn-not", onclick: () => { this.ask = null; this.render(); } }, t("go.not_now")), el("button", { class: "primary", id: "rn-go", onclick: this.send({ do: "write", ...b }) }, t("rn.go")))];
  },
  work(j) {
    const event = j.of === "event" ? Events.work(j) : j.of === "exported" && Exported.work(j);
    return [event ? event[0] : el("h2", { id: "rn-title" }, t("rn.on_it")), el("div", { class: "track", role: "progressbar", "aria-valuemin": 0, "aria-valuemax": 100, "aria-valuenow": Math.round(j.x * 100) }, el("i", { style: `width:${j.x * 100}%` })),
      event ? event.slice(1) : el("p", {}, j.sum ? t("rn.done", { a: num(j.done), n: j.sum }) : t("rn.reading")),
      el("div", { class: "row" }, el("button", { class: "plain", id: "rn-stop", disabled: j.stopping, onclick: this.send({ do: "stop" }) }, t(j.stopping ? "today.stopping" : "today.stop")))];
  },
  // How many were written down, and of the others how many and why; nothing is said of what was right before.
  ended(e) {
    if (e.of === "exported") return Exported.ended(e);
    const n = e.n, not = ["other_bytes", "from_jxl", "no_record", "cloud", "unread", "failed"].filter(k => n[k]), trouble = e.broken || e.lost.length || n.failed || n.unread || e.missing;
    return [el("h2", { id: "rn-title" }, t(e.stopped ? "rn.stopped" : n.mended ? "rn.over" : trouble || not.length ? "rn.none" : "rn.right")),
      n.mended ? el("p", { class: "big", id: "rn-mended" }, t("rn.mended", { n: n.mended })) : null, n.mended ? el("p", {}, t("rn.copies")) : null, e.stopped && el("p", {}, t("rn.stopped_sub")),
      not.map(k => el("details", { class: "names", "data-line": k }, el("summary", {}, t("rn.not." + k, { n: n[k] })), k === "failed" && e.words && el("p", { class: "out" }, e.words), el("ul", {}, e.names[k].map(f => el("li", { title: f }, el("b", {}, tail(f)), el("small", {}, f.slice(0, -tail(f).length - 1)))), n[k] > e.names[k].length && el("li", {}, t("sw.and_more", { n: n[k] - e.names[k].length }))))),
      e.missing > 0 && !e.stopped && el("p", { class: "warn" }, t("rn.missing", { n: e.missing })),
      e.lost.length > 0 && !e.stopped && [el("p", { class: "warn" }, t("rn.lost", { n: e.lost.length })), el("ul", { class: "names" }, e.lost.slice(0, 20).map(f => el("li", { class: "out" }, f)))],
      e.broken && el("p", { class: "out" }, e.broken), trouble && el("p", {}, el("button", { class: "link", onclick: reveal("renamed") }, t("res.log"))),
      el("div", { class: "row" }, el("button", { class: "plain", id: "rn-close", onclick: this.send({ do: "seen" }) }, t("close")))];
  },
};
$("#renamed").addEventListener("cancel", e => { e.preventDefault(); if (Renamed.ask) { Renamed.ask = null; Renamed.render(); } else if (!Renamed.job) Renamed.send({ do: "seen" })(); });      // (Esc)
on("renamed", s => Renamed.set(s));
