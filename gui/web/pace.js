"use strict";
// How much of the computer to use: one control, in Convert, in Settings and on
// the page of a run. The numbers are the server's (gui/pace.py); in Convert and
// Settings it is the remembered choice, on the page of a run that run's alone.
const Pace = {
  details: false,                                            // open? The same in all three places
  names: ["light", "normal", "full"], priorities: ["normal", "below", "low"],

  get now() { return App.state.computer; },
  called: (x, n, priority) => [x.how, "normal", "light", "full"].find(k => x.three[k]?.[0] === n && x.three[k][1] === priority) || "own",
  // What a press makes of it, shown before the server has answered.
  after(x, b) {
    if (b.how) return { ...x, how: b.how, n: x.three[b.how][0], priority: x.three[b.how][1] };
    const n = b.n ?? x.n, priority = b.priority ?? x.priority;
    return { ...x, n, priority, how: this.called(x, n, priority) };
  },
  // What is there stays the same elements (core.js: renew): a button that is held down is still the one that is let go,
  // and the keyboard stays where it is. Where "Custom" was and has gone, the choice that is lit has it.
  put(box, ...kids) {
    const at = document.activeElement, mine = box.contains(at);
    renew(box, ...kids);
    if (mine && !at.isConnected) $("button.on", box)?.focus({ preventScroll: true });
  },
  numbers: x => t("pace.numbers", { n: x.n, p: t("pace.is." + x.priority) }),
  says(x) { return x.how === "own" ? this.numbers(x) : t(`pace.${x.how}.why`); },

  // The three, or four, the sentence, and the two numbers behind them. send: what a press does.
  seg: (x, names, send) => el("div", { class: "seg", role: "group", "aria-label": t("pace") }, [...names, ...(names.includes(x.how) ? [] : ["own"])].map(k => el("button", { class: "k" + (k === x.how ? " on" : ""), "aria-pressed": k === x.how, "data-how": k, onclick: () => k !== x.how && send({ how: k }) }, t("pace." + k)))),
  fold(draw) { return el("button", { class: "link more", "aria-expanded": this.details, onclick: () => { this.details = !this.details; draw(); } }, t("pace.details"), el("i", { "aria-hidden": "true" }, this.details ? "▴" : "▾")); },
  box(x, send, fixed) {
    if (!this.details) return null;
    const by = (d, sign, key, off) => el("button", { class: "by", "aria-label": t(key), disabled: off || fixed, onclick: () => send({ n: x.n + d }) }, sign);
    return el("div", { class: "numbers" },
      el("div", {}, el("span", {}, t("cv.lanes")), el("div", { class: "count" }, by(-1, "–", "pace.less", x.n <= 1), el("output", {}, num(x.n)), by(1, "+", "pace.more_n", x.n >= x.most), fixed == null && el("span", {}, t("pace.most", { n: x.most })))),
      el("div", {}, el("span", {}, t("pace.priority")), el("select", { "aria-label": t("pace.priority"), onchange: e => send({ priority: e.target.value }) }, this.priorities.map(p => el("option", { value: p, selected: p === x.priority }, t("pace.p." + p))))));
  },
  control(x, send, draw) { return [el("div", { class: "pace-line" }, this.seg(x, this.names, send), this.fold(draw)), el("small", { role: "status" }, this.says(x)), this.box(x, send)]; },

  // --- the remembered one: Convert, "More options", and Settings

  row() { return el("div", { class: "line" }, el("div", { class: "label" }, t("pace")), el("div", { class: "ctl pace" }, this.control(this.now, b => this.choose(b), () => this.draw()))); },
  draw() {
    for (const box of $$(".ctl.pace")) this.put(box, this.control(this.now, b => this.choose(b), () => this.draw()));
    this.settings();
  },
  take(c) { if (!c || this.sent) return; const was = JSON.stringify(this.now); App.state.computer = c; if (was !== JSON.stringify(c)) this.draw(); },
  // One after the other: of two quick presses the later one holds.
  sent: 0, line: Promise.resolve(),
  choose(b) {
    if (b.how || b.n || b.priority) App.state.computer = this.after(this.now, b);
    this.sent++; this.draw();
    const go = $("#cv-go");
    if (go && App.screen === "convert") { Convert.waiting = true; go.disabled = true; }        // what is said there is of the choice before
    this.line = this.line.then(async () => {
      let c = null;
      try { c = await post("computer", b); } catch (e) { toast(e); c = await post("computer").catch(() => null); }
      this.sent--; this.take(c);
      if (!this.sent) App.screen === "convert" && Convert.showSetup ? Convert.refresh() : (Convert.waiting = false);      // (it plans anew when it is shown again)
    });
  },

  // --- Settings, "Performance"

  settings() {
    const box = $("#pace-box"), x = this.now, m = x.memory;
    if (App.screen !== "settings" || !box) return;
    const line = (key, why, cls, ...ctl) => el("div", { class: "line " + cls }, el("div", { class: "label" }, el("b", {}, t(key)), el("small", {}, why)), el("div", { class: "ctl" }, ctl));
    const seg = (list, now, pick, label) => el("div", { class: "seg", role: "group", "aria-label": t(label) }, list.map(([v, w]) => el("button", { class: v === now ? "on" : "", "aria-pressed": v === now, "data-v": v, onclick: () => pick(v) }, w)));
    const all = x.cores > x.usual, now = this.typing ? "other" : x.most_is === "all" || !all && x.most === x.cores ? "all" : x.most_is || "usual", off = m.limit !== true;
    const pick = (key, list, value, send) => el("select", { "aria-label": t(key), disabled: off, onchange: e => send(e.target.value) }, list.map(([v, w]) => el("option", { value: v, selected: v === value }, w)));
    const shares = [...new Set([0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.2, 1.5, 2, m.share || 1])].sort((a, b) => a - b), percent = v => num(v * 100) + "%";
    const known = App.about && !App.about.broken, theirs = m.copies && el("p", { class: "note", id: "pace-copies" }, t("pace.copies", { a: m.copies.share ? [percent(m.copies.share), t("pace.which." + m.copies.which)].join(comma()) : t("pace.no_limit") }), " ",
      el("button", { class: "link", id: "pace-both", onclick: () => this.choose(m.limit ? { share: m.share, which: m.which } : { limit: false }) }, t("pace.both")));
    this.put(box,
      el("div", { class: "line" }, el("div", { class: "label" }, el("b", {}, t("pace")), el("small", {}, t("pace.why"))), el("div", { class: "ctl pace" }, this.control(x, b => this.choose(b), () => this.draw()))),
      line("pace.end", t("pace.end.why", { n: x.cores }), "", el("div", { class: "typed" },
        seg([...(all ? [["usual", num(x.usual)]] : []), ["all", t("pace.end.all", { n: x.cores })], ["other", t("cv.other")]], ["all", "usual", "other"].includes(now) ? now : "other", v => { this.typing = v === "other"; if (this.typing) { this.settings(); $("#pace-most")?.select(); } else this.choose({ most: v === "all" ? "all" : x.usual }); }, "pace.end"),
        !["all", "usual"].includes(now) && el("input", { type: "text", id: "pace-most", class: "long", inputmode: "numeric", maxlength: 3, value: String(x.most), "aria-label": t("pace.end"), onkeydown: e => { if (e.key === "Enter") e.target.blur(); }, onchange: e => { const n = typed(e.target.value); this.typing = false; isFinite(n) ? this.choose({ most: Math.max(1, Math.round(n)) }) : this.settings(); } }))),
      line("pace.limit", t("pace.limit.why"), "", seg([[true, t("yes")], [false, t("no")]], m.limit, v => this.choose({ limit: v }), "pace.limit"),
        m.limit == null && el("p", { class: "note" + (App.about ? "" : " busy"), id: "pace-unknown" }, !App.about && el("i", { class: "spin" }), t(App.about ? "pace.unknown" : "pace.reading")), known && theirs),
      line("pace.share", t("pace.share.why"), off ? "dim" : "", pick("pace.share", shares.map(v => [v, percent(v)]), m.share || 1, v => this.choose({ share: +v }))),
      line("pace.which", t("pace.which.why"), off ? "dim" : "", pick("pace.which", ["physical", "commit", "both"].map(k => [k, t("pace.which." + k)]), m.which || "both", v => this.choose({ which: v }))));
  },

  // --- while it runs: that run's own

  // The sentence: first what is true from now on and what is still to come, then the numbers.
  running(x) {
    const from = x.turned && t("pace.from." + x.priority), more = k => [from, k].filter(Boolean).join(gap());
    switch (x.phase) {
      case "ending": return more(t("pace.ending", { a: x.at, n: x.n }));
      case "more": return more(t("pace.asking", { n: x.n }));
      case "few": return t(x.why === "room" ? "pace.few_room" : "pace.few", { n: x.now, a: letter(x.drive || "") });
      case "last": return more(t("pace.last"));
      case "stopping": return x.turned ? from : t("pace.stopping");
      default: return x.pressed ? this.numbers(x) : this.says(x);
    }
  },
  run(r) {
    const box = $("#run-pace"), x = r.pace;
    if (!box || !x) return;
    // Photos that pass change only the sentence; the rest is touched when a button has to show another thing.
    const no = ["stopping", "last"].includes(x.phase), sign = JSON.stringify([x.how, x.n, x.priority, x.three, x.most, no, this.details, App.lang]);
    if (box.dataset.of !== sign) {
      box.dataset.of = sign;
      const send = b => {                                      // (of the run as it is when somebody presses)
        Convert.run = { ...Convert.run, pace: this.after(Convert.run.pace, b) }; this.run(Convert.run);
        this.line = this.line.then(async () => { try { Convert.news(await post("control", { do: "pace", ...b })); } catch (e) { toast(e); } });
      };
      this.put(box, el("h2", {}, t("pace")), this.seg(x, this.names, send), el("small", { role: "status", class: x.priority === "below" ? "long" : "" }, this.running(x)), this.fold(() => this.run(Convert.run)), this.box(x, send, no));      // (no room there for how far it goes)
    }
    const says = $("small", box), now = this.running(x);
    if (says.textContent !== now) says.textContent = now;
  },

  // --- Sync: the priority alone. How many at a time the preset says.

  sync(r) {
    if (!r.priority || r.done) return null;
    const how = { low: "light", normal: "normal" }[r.priority] || "own", x = { how };
    const send = b => attempt(async () => Today.set(await post("routine", { do: "pace", priority: b.how === "light" ? "low" : "normal" })))();
    return el("div", { class: "pace", id: "sync-pace" }, el("h2", {}, t("pace")), this.seg(x, ["light", "normal"], send), el("small", {}, t("pace.sync." + r.priority) + gap() + t("pace.sync")));
  },
};
// What the scripts' settings say of the memory is known a moment after the start.
on("about", () => post("computer").then(c => { Pace.take(c); Pace.settings(); }).catch(() => 0));
