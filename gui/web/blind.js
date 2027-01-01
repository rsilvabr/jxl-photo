"use strict";
// The blind test: the same place twice, X and Y, and nobody says which is the
// original. Eight answers of the user's own eyes, kept beside the verdict. It
// changes nothing else: not the verdict, not what is converted.
const Blind = {
  on: false, N: 8,

  // In a verdict's box: what these eyes said here before, and the way in.
  beside(p, r) {
    if (r?.score == null || r.identical || !r.full || Compare.d <= 0) return null;
    const now = (p.eyes || []).filter(x => x.d === Compare.d && x.e === Compare.e && x.how === Compare.how)[0];
    return el("div", { class: "eyes" },
      now ? el("p", { title: when(now.when) }, t("eyes.you", { i: now.right, n: now.of, what: t("eyes." + this.said(now.right)) })) : "",
      el("button", { class: "link", "data-tip": "tip.blind", onclick: () => this.start() }, t(now ? "eyes.again" : "eyes.test")),
      now ? el("button", { class: "link quiet", onclick: () => this.forget() }, t("eyes.forget")) : "");
  },
  // Seven or eight right by luck: 4 tests in a hundred. None or one right is no
  // luck either: the difference was seen, and the result taken for the original.
  said: right => (right >= 7 ? "told" : right <= 1 ? "swapped" : "chance"),

  start() {
    const c = Compare, v = c.view, r = c.r;
    if (Several.on) c.mode("hold");
    if (this.on || !c.photo || !r?.full || r.score == null || r.identical || !c.d) return;
    // After a push the verdict's worst part may be all white: then it is held where the push shows a loss first.
    const how = c.pushing, hard = how ? c.photo.hard?.[how] : null;
    if (how && !hard) { c.hunt().then(x => x && this.start()); return; }
    const w = r.worst || [], at = hard?.length ? hard[c.hard?.how === how && c.hard.of === c.photo.id ? c.hard.i : 0] : c.worst >= 0 ? w[c.worst] : w.length ? w.reduce((a, b) => (b[2] < a[2] ? b : a)) : null;
    if (!at) return;
    if (v.mode !== "hold") c.mode("hold");
    c.setBare(false);
    v.latch(false); c.marking(false); c.frame(null);
    this.was = { x: v.x, y: v.y, s: v.scale, fit: v.fitting };
    this.on = true; this.round = 0; this.right = 0; this.how = c.how; this.d = c.d; this.e = c.e;
    v.fitting = false; v.least = 1; v.test = press => (this.other !== press) !== (this.x === "o");       // is it the original? X unless turned; a press shows the other one
    $("#compare").classList.add("testing"); $("#cmp-panel").inert = $("#bar").inert = true;
    v.fly(at[0], at[1], Math.max(1, Math.min(2, v.scale)), 0);
    $("#blind").dataset.at = "";
    this.next(); c.badge();
  },

  next() {
    this.x = crypto.getRandomValues(new Uint8Array(1))[0] & 1 ? "o" : "r"; this.other = false;
    this.veil = true; Compare.view._which(); Compare.pushed(); this.paint();
    // A moment of plain grey, so the change from one round to the next says nothing.
    clearTimeout(this.timer);
    const see = () => { if (!this.on) return; if (!Compare.view.ready) { this.timer = setTimeout(see, 60); return; } this.veil = false; this.paint(); };
    this.timer = setTimeout(see, 280);
  },
  turn(y = !this.other) { if (this.veil || this.done) return; this.other = y; Compare.view._which(); this.paint(); },
  looked() { if (this.on) this.paint(); },

  answer() {
    if (this.veil || this.done || Compare.view.pressed) return;
    if (Compare.view.holding) this.right++;                  // what is really on the screen decides, not a second reckoning
    this.round++;
    if (this.round < this.N) this.next(); else this.end();
  },

  async end() {
    this.done = true; this.paint();
    try {
      const r = await post("blind", { id: Compare.photo.id, d: this.d, e: this.e, how: this.how, right: this.right });
      if (Compare.photo) Compare.photo.eyes = r.eyes;
    } catch (e) { toast(e); }
  },
  async forget() {
    const c = Compare;
    try { c.photo.eyes = (await post("blind", { id: c.photo.id, d: this.on ? this.d : c.d, e: this.on ? this.e : c.e, how: this.on ? this.how : c.how, forget: true })).eyes; } catch (e) { toast(e); }
    this.on ? this.leave() : c.paint();
  },

  leave() {
    if (!this.on) return;
    clearTimeout(this.timer);
    const v = Compare.view;
    this.on = this.done = this.veil = false; v.test = null; v.least = 0; v.spaceHeld = false; v.pressed = false; v.holding = false;
    $("#compare").classList.remove("testing"); $("#cmp-panel").inert = $("#bar").inert = false; $("#blind").hidden = $("#veil").hidden = true;
    if (Compare.photo) { this.was.fit ? v.fit(false) : v.fly(this.was.x, this.was.y, this.was.s, 0); Compare.paint(); }
    $("#gl").focus({ preventScroll: true });
  },

  paint() {
    if (!this.on) return;
    const box = $("#blind"), shown = this.other !== Compare.view.pressed ? "Y" : "X";
    box.hidden = false; $("#veil").hidden = !this.veil;
    box.classList.toggle("done", !!this.done);
    if (this.done) {
      const k = this.said(this.right), d = dist(this.d);
      if (box.dataset.at !== "done") {
        box.dataset.at = "done";
        box.replaceChildren(
          el("h2", {}, t("blind.score", { i: this.right, n: this.N })),
          el("p", {}, t("blind." + k, { d: (this.how ? `${d} (${pushSays(this.how).toLowerCase()})` : d) })),
          el("p", { class: "sub" }, t("blind.kept")),
          el("div", { class: "row" }, el("button", { class: "primary", onclick: () => this.leave() }, t("blind.close")), el("button", { class: "plain", onclick: () => this.again() }, t("blind.again")), el("button", { class: "link", onclick: () => this.forget() }, t("blind.drop"))));
        $("button", box).focus();
      }
      return;
    }
    if (box.dataset.at !== "test" + App.lang) {
      box.dataset.at = "test" + App.lang;
      box.replaceChildren(
        el("div", { class: "top" }, el("b", {}, t("blind.ask")), el("span", { class: "dots", role: "img" }, Array.from({ length: this.N }, () => el("i")))),
        el("div", { class: "pick" },
          el("div", { class: "xy", role: "group" }, ["X", "Y"].map(n => el("button", { "data-side": n, onclick: () => this.turn(n === "Y") }, n))),
          el("button", { class: "primary", onclick: () => this.answer() }, t("blind.this"))),
        el("div", { class: "low" }, el("span", { class: "sub" }, t("blind.hint")), el("button", { class: "link", onclick: () => this.leave() }, t("blind.leave"))));
    }
    $$(".dots i", box).forEach((i, n) => { i.className = n < this.round ? "past" : n === this.round ? "now" : ""; });
    $(".dots", box).setAttribute("aria-label", t("blind.round", { i: this.round + 1, n: this.N }));
    for (const b of $$(".xy button", box)) { b.classList.toggle("on", b.dataset.side === shown && !this.veil); b.setAttribute("aria-pressed", b.dataset.side === shown); }
  },
  again() { this.done = false; this.round = this.right = 0; $("#blind").dataset.at = ""; this.next(); },

  keys(e) {
    const k = e.key.toLowerCase();
    if (e.ctrlKey || e.altKey) { e.preventDefault(); return; }
    if (k === "escape") { e.preventDefault(); return this.leave(); }
    if (this.done) return;
    if (k === "tab" || (k === "enter" && e.target.closest?.("#blind .link"))) return;
    const f = { x: () => this.turn(false), y: () => this.turn(true), " ": () => { if (!e.repeat) this.turn(); }, enter: () => { if (!e.repeat) this.answer(); }, arrowleft: () => this.turn(false), arrowright: () => this.turn(true) }[k];
    e.preventDefault(); f?.();
  },
};
