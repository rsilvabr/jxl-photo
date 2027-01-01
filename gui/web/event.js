"use strict";
// An event got another name (gui/event_name.py): the question above the cards of Sync, what
// can't be offered and why, and what became of a press. The server says all of it; a press
// names the event by its number and never by a path. While it works, the box of renamed.js
// lies over the page, for nothing else can be done meanwhile.
const Events = {
  s: { offers: [], not: [], rest: [], no: [] }, open: new Set(), said: null, wait: 0,         // said: the last pair that was called other photos; wait: the look the open question waits for

  set(s) {
    if (!s?.offers || s.rev < this.s.rev) return;            // (an answer can come after the word that followed it)
    const names = x => [...x.offers, ...x.not, ...x.rest].filter(o => o.a || o.b).map(o => o.a + "\n" + o.b), had = names(this.s);
    if (s.on && !this.s.on) this.from();                    // each look has its own LIMIT: one follows an answer given in the open question
    this.s = s;
    if (Go.asked && names(s).some(n => !had.includes(n))) { this.sleep = Date.now() + 900; setTimeout(() => this.again_(), 950); }
    if (App.screen === "today" && Today.s) Today.render();
    this.settings();
  },
  send: b => attempt(async () => Events.set(await post("event", b))),
  get off() { return !!Renamed.job || Renamed.sent || Convert.busy || !!Today.s?.busy || Quick.on || !!Today.s?.other || !!Aside.job; },
  two: o => ({ a: o.a, b: o.b }),

  // --- between the quick look and the cards

  draw(box) {
    const s = this.s, some = s.did || this.said || s.offers.length || s.not.length || s.rest.length, shut = Now.shown || !some, off = this.off;
    const sig = shut ? "" : JSON.stringify([App.lang, off, s.did, this.said, s.id, s.offers, s.not, s.rest, s.no]);
    box.hidden = shut;
    if (box.dataset.sig === sig) return;
    box.dataset.sig = sig;
    const few = s.offers.slice(0, 3), more = s.offers.slice(3);
    fill(box, shut ? null : [s.did && this.did(s.did), this.said && this.taken(this.said), few.map(o => this.offer(o, off)), more.length ? this.fold("more", t("ev.more", { n: more.length }), more.map(o => this.offer(o, off))) : null, this.not(s)]);
  },
  fold(id, title, ...kids) { return el("details", { class: "names", "data-line": id, open: this.open.has(id), ontoggle: e => this.open[e.target.open ? "add" : "delete"](id) }, el("summary", {}, title), kids); },
  count: (k, n) => t("ev.k." + k, { n }),
  sum(steps, of) { const by = new Map(); for (const x of steps) by.set(x.kind, (by.get(x.kind) || 0) + x[of]); return [...by].filter(([, n]) => n).map(([k, n]) => this.count(k, n)); },

  offer(o, off) {
    const masters = o.steps.some(x => x.kind === "masters"), press = Renamed.send({ do: "write", of: "event", id: this.s.id, k: o.k });
    const give = key => el("button", { class: "plain", "data-give": o.k, disabled: off, onclick: () => { this.said = null; return press(); } }, t(key));
    if (o.notes) return el("section", { class: "notice mine event", "data-event": o.k }, el("h2", {}, t("ev.left", this.two(o))), el("p", {}, t("ev.left_sub")), el("div", { class: "row" }, give("ev.finish")));
    if (o.unfinished) return el("section", { class: "notice mine event", "data-event": o.k }, el("h2", {}, t("ev.half", this.two(o))), el("p", {}, t("ev.half_sub", this.two(o))), this.lone(o), this.left(o), el("p", { class: "sub" }, t(masters ? "ev.yes" : "ev.yes0")), el("div", { class: "row" }, give("ev.finish")), this.details(o));
    return el("section", { class: "notice mine event", "data-event": o.k },
      el("h2", {}, t(tail(o.a).toLowerCase() === tail(o.b).toLowerCase() ? "ev.is_place" : "ev.is", this.two(o))),
      el("p", {}, t("ev.sub", { n: o.photos })), this.lone(o), this.left(o), el("p", {}, t(masters ? "ev.yes" : "ev.yes0")), el("p", {}, t("ev.older")),
      el("div", { class: "row" }, give("ev.give"), el("button", { class: "link", "data-no": o.k, disabled: off, onclick: attempt(async () => { const x = await post("event", { do: "no", id: this.s.id, k: o.k }); this.said = x.no.at(-1); this.set(x); }) }, t("ev.no"))),
      el("p", { class: "sub" }, [...this.sum(o.steps, "jxls"), t("ev.time", { t: duration(o.secs) })].join(" · ")),
      el("p", { class: "sub" }, t("ev.no_sub")), this.details(o));
  },
  // They have no photo any more, so nobody can compare them: said before the yes. Packed JPEGs say nothing of
  // their photo, and can be those of a line whose folder is not there now.
  lone: o => (o.lone ? [el("p", { class: "warn", "data-lone": o.lone }, t("ev.lone", { n: o.lone, x: listed(Events.sum(o.steps, "lone")) })), o.away.map(x => el("p", { class: "warn", "data-away": x.folder }, t(x.name ? "ev.lone_away" : "ev.lone_away0", { c: x.folder, x: x.name })))] : null),
  // Nobody finds the folder of such a step later on, so that is said before the yes, too.
  left: o => [...o.off.map(a => el("p", { class: "warn", "data-off": a }, t("ev.off", { a }))), ...o.menu.map(a => el("p", { class: "warn", "data-off": a }, t("ev.menu", { a })))],
  details(o) {
    return this.fold("d-" + o.k, t("res.details"), el("p", {}, t("ev.all")), el("ul", {}, o.steps.map(x => el("li", {}, el("b", {}, x.name + ": " + this.count(x.kind, x.jxls) + (x.lone ? comma() + t("ev.k.lone", { n: x.lone }) : "")), el("small", { class: "out" }, x.named ? t("ev.has_it", { a: x.folder }) : `${x.folder} → ${x.to}`)))),
      o.beside.map(a => el("p", {}, t("ev.beside", { a }))), el("p", {}, t("ev.back")));
  },
  taken: x => el("section", { class: "notice event", id: "ev-taken" }, el("p", {}, t("ev.taken", { a: x.a, b: x.b })), el("div", { class: "links" }, el("button", { class: "link", id: "ev-again", onclick: Events.again(x) }, t("ev.ask_again")), el("button", { class: "link", onclick: () => { Events.said = null; Today.render(); } }, t("close")))),
  again: x => attempt(async () => { const s = await post("event", { do: "ask", old: x.old, new: x.new, why: x.why, c: x.c }); Events.said = null; Events.set(s); }),

  // --- no offer: with a way on in one line, the other reasons behind "Details"

  why: x => t(x.key || (x.why === "other_line" ? "ev.why.other_line." + (x.line || "other") : (x.why === "away" || x.why === "shared_output") && !x.a ? "ev.why." + x.why.replace("_output", "") + "0" : "ev.why." + x.why), { a: x.a || "", b: x.b || "", c: x.what || x.c || "", f: tail(x.c || ""), s: x.s || "", d: x.d || "", x: listed(x.names?.length ? x.names : [""]) }),
  not(s) {
    if (!s.not.length && !s.rest.length) return null;
    const line = x => el("p", { "data-why": x.why || x.key }, x.a ? [t("ev.maybe", this.two(x)), gap()] : null, this.why(x), " ", x.why === "originals_aside" && el("button", { class: "link", onclick: () => go("aside") }, t("nav.aside")), (x.why === "new_exists" || x.folders?.length > 0) && el("button", { class: "link", onclick: reveal("event_old", { k: x.k }) }, t("ev.show")), ["own", "reads"].includes(x.line) ? el("button", { class: "link", onclick: () => go("lists") }, t("nav.lists")) : null, " ",
      x.a ? el("button", { class: "link", "data-hide": x.k, onclick: this.send({ do: "no", id: s.id, k: x.k }) }, t("ev.hide")) : null, x.folders?.length ? el("ul", { class: "paths" }, x.folders.map(f => el("li", { class: "out" }, f))) : null);
    const rest = s.rest.length ? this.fold("rest", t(s.rest.some(x => x.a) ? "ev.rest" : "ev.rest0"), s.rest.map(x => el("p", { "data-why": x.why || x.key }, x.a ? [t("ev.maybe", this.two(x)), gap()] : null, this.why(x)))) : null;
    return s.not.length ? el("section", { class: "notice mine event", id: "ev-not" }, s.not.map(line), rest) : el("section", { class: "event quiet", id: "ev-not" }, rest);
  },

  // --- what became of a press

  did(d) {
    const x = this.two(d), end = (...k) => el("section", { class: "notice event" + (d.done && !d.unfinished ? "" : " mine"), id: "ev-did", "data-why": d.why }, ...k, el("div", { class: "links" }, d.aside.folders.length ? el("button", { class: "link", onclick: reveal("event_aside") }, t("ev.show")) : null, !d.done && ["ended", "failed", "rename_failed", "half"].includes(d.why) ? el("button", { class: "link", onclick: reveal("event_log") }, t("res.log")) : null, el("button", { class: "link", id: "ev-close", onclick: this.send({ do: "seen" }) }, t("close"))));
    if (!d.done) return end(el("h2", {}, t(d.changed ? "ev.not_all" : d.why === "stopped" ? "ev.stopped0" : "ev.nothing", x)), d.why === "stopped" ? null : el("p", {}, this.why({ ...x, why: d.why, c: d.path, s: d.s, d: d.d, names: d.blame, line: d.line })), d.kept.length ? [el("p", {}, t("ev.kept", { n: d.kept.length })), el("ul", { class: "paths" }, d.kept.map(f => el("li", { class: "out" }, f)))] : null, ["failed", "rename_failed"].includes(d.why) && d.error ? el("p", { class: "out" }, d.error) : null, d.folders?.length ? el("ul", { class: "paths" }, d.folders.map(f => el("li", { class: "out" }, f))) : null);
    const notes = Object.entries(d.notes).filter(([k, n]) => n && !["mended", "already", "failed", "no_jxl"].includes(k));
    return end(el("h2", {}, d.unfinished ? null : tick(), t("ev.done", x)), d.already && el("p", {}, t("ev.already")),
      d.aside.n ? el("p", {}, t("ev.aside", { n: d.aside.n })) : null, d.lone ? el("p", {}, t("ev.went")) : null, d.unfinished ? el("p", {}, t(d.unfinished === "stopped" ? "ev.stopped" : "ev.notes_left")) : null,
      d.notes.failed ? el("p", { class: "warn" }, t("ev.failed", { n: d.notes.failed })) : null, notes.map(([k, n]) => el("p", {}, t(App.words["rn.not." + k] ? "rn.not." + k : "rn.not.unread", { n }))),
      d.not_told ? this.fold("untold", t("ev.untold", { n: d.not_told }), el("ul", {}, d.names.map(f => el("li", { class: "out" }, f)), d.not_told > d.names.length ? el("li", {}, t("sw.and_more", { n: d.not_told - d.names.length })) : null)) : null);
  },

  // --- in other places

  // In the box of renamed.js, while it works.
  work: j => [el("h2", { id: "rn-title" }, t("ev.on_it", { a: j.a, b: j.b })), el("p", {}, t("ev.at." + j.phase) + (j.sum > 1 && j.phase !== "look" ? " " + t("ev.of", { a: num(Math.min(j.done, j.sum)), n: num(j.sum) }) : "")), el("p", { class: "sub" }, t("ev.wait"))],
  // In the question before a run: what is still open.
  // It opens: it is asked now, whatever was known before, for a folder gets its name in Explorer and tells nobody.
  // "Start" waits for that look, "Not now" does not.
  // Not for ever: after LIMIT it wakes, and the question says that it does not know. A name that comes puts it to sleep
  // for an instant more: a click may be on its way.
  LIMIT: 20000,
  ask() {
    this.wait = Infinity; this.from();
    post("event", { do: "look" }).then(s => { this.wait = s?.asked || 0; this.set(s); }, () => { this.wait = 0; }).then(() => this.again_());
  },
  from() { this.since = Date.now(); clearTimeout(this.timer); this.timer = setTimeout(() => this.again_(), this.LIMIT + 50); },
  again_() { if (App.screen === "today" && Go.asked) Today.render(); },
  get looks() { return !!this.s.on || this.wait > (this.s.over || 0); },
  get late() { return this.looks && Date.now() - (this.since || 0) > this.LIMIT; },
  get waits() { return this.looks && !this.late || Date.now() < (this.sleep || 0); },
  asked: () => [...Events.s.offers.filter(o => !o.unfinished).map(o => el("p", { class: "note mine", "data-open": o.k }, t("ev.open", { ...Events.two(o), n: o.photos }))), Events.s.offers.some(o => o.unfinished && !o.notes) ? el("p", { class: "note mine" }, t("ev.open_half")) : null, Events.kept.length ? el("p", { class: "note mine", id: "ev-open-not" }, t("ev.open_not", { x: Events.some(Events.kept) })) : null, Events.s.rest.some(x => x.key === "ev.unknown.broken") ? el("p", { class: "note mine" }, t("ev.unknown.broken", { c: Events.s.rest.find(x => x.key === "ev.unknown.broken").what })) : null, Events.late ? el("p", { class: "note mine", id: "ev-late", role: "status" }, t("ev.late")) : Events.looks ? el("p", { class: "note busy", id: "ev-on", role: "status" }, el("i", { class: "spin" }), t("ev.looking")) : null],
  get kept() { return [...this.s.not, ...this.s.rest].filter(x => x.a); },             // events with a new name that can't be offered
  some(l) { const x = l.slice(0, 3).map(o => t("ev.pair", { a: o.a, b: o.b })); return listed(l.length > 3 ? [...x, t("ev.many_more", { n: l.length - 3 })] : x); },
  settings() {
    const box = $("#event-box"), no = this.s.no;
    if (!box) return;
    fill(box, no.length ? el("div", { class: "line" }, el("div", { class: "label" }, el("b", {}, t("ev.set")), el("small", {}, t("ev.set.why"))), el("div", { class: "ctl" }, no.map(x => el("div", { class: "place" }, el("p", { class: "out", title: `${x.old}\n${x.new}` }, `${x.a} → ${x.b}`, x.why ? el("small", {}, ` (${t("ev.hidden")})`) : null), el("button", { class: "link", "data-ask": x.old, onclick: this.again(x) }, t("ev.ask_again")))))) : null);
  },
  // Its line in History.
  past: {
    name: r => t("ev.hist", { a: r.a, b: r.b }),
    result(r) {
      if (!r.done) return r.why === "cut" ? t("hist.cut") : r.why === "stopped" ? t("ev.stopped0") : (r.changed ? "" : t("ev.nothing") + periods()) + Events.why({ why: r.why, a: r.a, b: r.b, c: r.path || "", s: r.s, d: r.d, names: r.blame || [], line: r.line });
      return [t(r.already ? "ev.already" : r.finish ? "ev.h_finished" : "ev.h_done", { n: r.same }), r.aside && t("ev.aside", { n: r.aside }), r.lone && t("ev.went"), r.unfinished && t("ev.notes_left"), r.failed_notes && t("ev.failed", { n: r.failed_notes }), r.not_told && t("ev.untold", { n: r.not_told })].filter(Boolean).join(gap());
    },
    bad: r => !r.done && !["stopped", "in_use", "busy"].includes(r.why) || !!r.unfinished || !!r.failed_notes || !!r.not_told,
  },
};
on("event", s => Events.set(s));
// Somebody comes back from Explorer, with the question open: a folder may have got its name just now.
addEventListener("focus", () => { if (Go.asked && App.screen === "today") { Events.ask(); Today.render(); } });
