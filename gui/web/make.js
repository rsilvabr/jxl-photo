"use strict";
// A routine made in the window: one folder that changes, what to make of it, and
// where to. What is chosen is kept by the server (make.py), for the page never
// knows a path it could send; here are the words. Nothing is made before the
// press, and what is made is only looked at first.
const Make = {
  s: null, open: false, sure: 0,

  get d() { return this.s?.draft; },
  get doing() { return this.s?.doing || ""; },
  // It is Sync's page as long as there is nothing else to show there.
  get empty() { const s = Today.s; return !s.problem && (!s.folder || !!s.own && !s.presets.length && !s.error && !s.reading); },
  get shown() { return !Now.shown && !Today.s.problem && (this.empty || this.open || this.doing === "making"); },

  set(s) {
    const was = this.s;
    this.s = s;
    if (was?.draft && !s.draft) this.open = false;           // made, or given up: nothing is being chosen any more, and the cards are there
    if (App.screen === "today") Today.render();
    if (App.screen === "convert" && JSON.stringify([was?.offer, was?.frees]) !== JSON.stringify([s.offer, s.frees]) && !Convert.busy && !Convert.showSetup) Convert.result();
  },
  send: (b, then) => attempt(async () => { const s = await post("make", b); Make.set(s); if (!s.cancelled) then?.(s); }),
  show(on) { this.open = on; if (!on) this.send({ do: "drop" })(); Today.render(); },

  page() {
    const d = this.d, s = this.s, making = this.doing === "making", trouble = this.trouble();
    const row = (label, ...ctl) => el("div", { class: "line" }, el("div", { class: "label" }, t(label)), el("div", { class: "ctl" }, ...ctl));
    const pick = (what, key, cls = "plain") => el("button", { class: cls, id: "mk-" + what, disabled: making, onclick: this.send({ do: what, title: t(what === "source" ? "mk.pick_from" : "mk.pick_to") }) }, t(key));
    return el("section", { class: "make", id: "make" },
      el("header", {}, el("div", {}, el("h1", {}, t("today.title")), el("p", { class: "sub" }, t("mk.what"))), !this.empty && el("button", { class: "link", id: "mk-back", disabled: making, onclick: () => this.show(false) }, t("mk.back"))),
      this.halves(),
      el("div", { class: "lines" },
        row("mk.from", el("div", { class: "path-row" }, el("p", { class: "out", title: d?.source || "" }, d ? d.source : t("mk.no_folder")), pick("source", d ? "mk.pick_other" : "mk.pick", d ? "link" : "primary")), d && this.count(d.count, d.scans), d?.proving ? el("p", { class: "note busy", id: "mk-proving", role: "status" }, el("i", { class: "spin" }), t("mk.proving", { n: d.proving })) : null, d?.comparing ? el("p", { class: "note busy", id: "mk-comparing", role: "status" }, el("i", { class: "spin" }), t("mk.comparing", { n: d.comparing })) : null, d?.made && el("p", { class: "note mine", id: "mk-made" }, t("mk.made", { n: d.made.n, a: madeIn(d.made) }))),
        d && row("mk.do", el("div", { class: "parts-of" }, d.parts.map(p => this.part(d, p, making))), ...this.says(d)),
        d && row("mk.to", el("div", { class: "path-row" }, el("p", { class: "out", title: d.place }, d.place), pick("place", "mk.elsewhere", "link"), !d.beside && el("button", { class: "link", id: "mk-beside", disabled: making, onclick: this.send({ do: "place", reset: true }) }, t("mk.beside"))))),
      d && Said.works("mk-menu", d.parts.filter(p => p.on).map(p => p.k)),
      d && el("div", { class: "says" }, this.promises(d).map(x => el("p", { class: "safe" }, x))),
      trouble,
      d && el("div", { class: "row go" }, making ? el("p", { class: "note busy", role: "status" }, el("i", { class: "spin" }), t("mk.making"))
        : el("button", { class: "primary", id: "mk-go", disabled: !this.can(d), onclick: this.send({ do: "make", sign: d.sign }) }, t("mk.go"))),
      !d && el("p", { class: "note" }, Lists.link()),
      !Today.s.folder && el("p", { class: "note presets" }, t("mk.presets"), " ", pickKit("link", "mk.presets_pick")));
  },
  can: d => d.ready && !Convert.busy && !Today.s.busy && !Today.s.other && !Quick.on && d.parts.filter(p => p.on).every(p => p.s === "new" || p.s === "filled"),

  // What was found, as Convert says it: a scan is kept without loss by itself.
  count(c, scans) {
    if (!c.scanned) return el("p", { class: "note busy", role: "status" }, el("i", { class: "spin" }), t("mk.counting"));
    const n = ["tiff", "jpeg"].filter(k => c[k]).map(k => t("n." + k, { n: c[k] })), other = ["png", "jxl"].filter(k => c[k]).map(k => t("n." + k, { n: c[k] }));
    return [el("p", { id: "mk-count" }, c.capped ? t("mk.capped") : n.length ? t("mk.count", { a: listed(n), n: c.folders }) : t("mk.count0")),
      scans.n ? el("small", { id: "mk-scans" }, scanSays("says.scan", scans)) : null, other.length ? el("small", {}, t("mk.others", { a: listed(other) })) : null, c.unread ? el("small", { class: "warn" }, t("photos.unread", { n: c.unread })) : null, c.aside ? el("small", {}, t("photos.aside")) : null, c.kept ? el("small", { id: "mk-kept" }, t("photos.kept", { n: c.kept })) : null, c.kept_jxl ? el("small", {}, t("photos.kept_jxl", { n: c.kept_jxl })) : null];
  },

  part(d, p, making) {
    const copy = d.d > MASTER, name = p.k === "masters" ? t(copy ? "mk.copies" : "task.masters") : t("task." + p.k);
    const how = p.k === "masters" ? [t("mk.how.masters"), " ", this.distances(d, making || !p.on)] : t(p.k === "pack" ? "mk.how.pack" : d.copied ? "mk.how.phone_all" : d.before === "pack" ? "mk.how.phone_pack" : copy ? "mk.how.phone_copies" : "mk.how.phone", { n: String(App.state.defaults.phone.long), a: d.copied });
    return el("div", { class: "part" + (p.on ? "" : " no"), "data-part": p.k },
      el("label", { class: "check" }, el("input", { type: "checkbox", checked: p.on, disabled: making, onchange: e => this.send({ do: "set", part: p.k, on: e.target.checked })() }), el("i"), el("b", {}, name)),
      el("p", { class: "made-from" }, how),
      p.k === "masters" && p.on && el("p", { id: "mk-d-says" }, keepsSays(d.d)),
      p.on && el("p", { class: "to" + (["new", "filled", "?"].includes(p.s) ? "" : " warn") }, el("span", { class: "out", title: p.folder }, p.name), " · ", t(p.with ? (p.n ? "mk.s.with" : "mk.s.with0") : "mk.s." + p.s, { n: p.n, a: p.a })),
      p.k === "pack" && d.twice && el("div", { class: "note mine", id: "mk-twice" }, this.lie(d.twice, p.on).map(x => el("p", {}, x))));
  },
  // Of JPEGs that have a JXL already: each number is of what is so, and what is not known has its own.
  lie: (x, on) => [["newer"], ["fresh"], ["n", "mk.twice", x.a], ["unsure", "mk.unsure", x.b], on ? ["stays"] : []].filter(([k]) => x[k]).map(([k, key, a]) => t(key || "mk." + k, { n: x[k], a })).concat(x.dim ? [t("mk.twice_unread", { a: x.dim })] : []),
  // The steps of Convert for a TIFF. Another number is Convert's: here is what one keeps for good.
  distances(d, off) {
    const all = stopsFor([{ kind: "tiff" }]).filter(x => x <= USEFUL), list = all.includes(d.d) ? all : [...all, d.d].sort((a, b) => a - b);
    return el("select", { "aria-label": t("cv.distance"), id: "mk-d", disabled: off, onchange: e => this.send({ do: "set", d: +e.target.value })() },
      list.map(x => el("option", { value: x, selected: x === d.d }, `${dist(x)}  ${all.includes(x) ? t(x && x <= MASTER ? `d.${x}` : "d." + x) : ""}`)));
  },
  says(d) {
    const on = k => d.parts.find(p => p.k === k).on;
    return on("masters") && on("pack") && on("phone") && !d.copied ? [el("small", {}, t("mk.only_tiffs"))] : [];
  },
  // Only what is so: a folder that has something in it already is not called new.
  promises(d) {
    const on = d.parts.filter(p => p.on);
    if (!on.length || on.some(p => p.s === "?")) return [];
    if (on.some(p => p.s !== "new" && p.s !== "filled")) return [t("mk.blocked")];
    return [Tag.honest(t(on.every(p => p.s === "new") ? "mk.all_new" : "mk.some_filled")), d.other_d && t(d.other_d.d == null ? "mk.keep_own" : d.other_d.d ? "mk.keep_d" : "mk.keep_0", { n: d.other_d.n, d: exactly(d.other_d.d ?? 0) }), on.some(p => p.k === "masters") && t("mk.again"), on.some(p => p.k === "pack") && t("mk.again_jpeg")].filter(Boolean);
  },

  // A making that was cut: it runs never, and this is the only place that speaks of it.
  halves() {
    return (Today.s.half || []).map(h => el("section", { class: "notice mine", "data-half": h.id }, el("h2", {}, t("mk.half", { a: h.name })), el("p", {}, t("mk.half_sub")), el("p", { class: "out" }, h.source),
      el("div", { class: "links" }, el("button", { class: "link", disabled: !!this.doing || Switch.locked || Convert.busy, onclick: this.send({ do: "forget_half", id: h.id }) }, t(this.doing === "forgetting" ? "mk.forgetting" : "mk.half_forget")))));
  },

  // Why it was not made, or what stayed: until something else is chosen.
  trouble() {
    const x = this.s?.trouble;
    return x ? el("div", { class: "note bad", id: "mk-trouble", role: "alert" }, el("p", {}, t(x.key, { a: x.what })), x.said && el("details", {}, el("summary", {}, t("res.details")), el("p", { class: "out" }, x.said)),
      x.file && el("button", { class: "link", id: "mk-file", onclick: reveal("make_file") }, t("mk.show_file"))) : null;
  },

  // --- on the page of the cards

  more: () => [el("button", { class: "link", id: "mk-more", disabled: Switch.locked, onclick: () => Make.show(true) }, t("mk.more")), Lists.link()],
  // Asked in place: the button becomes the question.
  forget(p) {
    const m = p.made, sure = this.sure === m.id;
    return this.doing === "forgetting" ? el("p", { class: "note busy", role: "status" }, el("i", { class: "spin" }), t("mk.forgetting"))
      : el("button", { class: "link", id: "mk-forget", disabled: Switch.locked || Convert.busy, onclick: () => { if (sure) { this.sure = 0; return this.send({ do: "forget", id: m.id })(); } this.sure = m.id; clearTimeout(this.timer); this.timer = setTimeout(() => { this.sure = 0; Today.render(); }, 6000); Today.render(); } }, t(sure ? "mk.forget_sure" : "mk.forget", { a: m.name }));
  },
  // A preset of the menu may be let run from here; not where a steps file of the user's says what runs.
  allow: p => [p.list && el("button", { class: "link", id: "td-list", disabled: Switch.locked, onclick: () => Lists.go(p.name) }, t(p.ours ? "ls.change_list" : "ls.open_list")), Make.lets(p)],
  lets: p => (p.may ? el("p", { class: "note mine", id: "mk-allow" }, t("mk.menu"), " ", el("button", { class: "link", disabled: Switch.locked || Convert.busy, onclick: Make.send({ do: "allow", name: p.name }) }, t("mk.allow")))
    : p.here ? el("button", { class: "link", id: "mk-disallow", disabled: Switch.locked || Convert.busy, onclick: Make.send({ do: "disallow", name: p.name }) }, t("mk.disallow")) : null),
  // Where one of a routine reads and where it writes, each with its way to Explorer.
  places: p => el("dl", { class: "recipe places" }, [["source", p.rows[0]?.src || p.made.source], ["output", p.made.output]].map(([k, at]) => el("div", {}, el("dt", {}, t(k === "source" ? "mk.from" : "mk.to")), el("dd", {}, el("button", { class: "link out", "data-place": k, title: at, onclick: reveal("routine", { name: p.name, which: k }) }, at))))),
  // All of one routine, by the name of any of it.
  all: p => Today.s.presets.filter(q => q.made?.id === p.made?.id).map(q => q.name),

  // --- after a conversion: one line below the result

  // Or its originals can go already, for Sync looks after the folder (gui/aside.py: after). It leads there, and presses nothing.
  frees() {
    const f = this.s?.frees;
    return f ? el("p", { class: "note", id: "run-frees" }, t("res.frees"), " ", el("button", { class: "link", onclick: () => Aside.lead(f) }, t("aside.title"))) : null;
  },
  offer() {
    const o = this.s?.offer;
    return o ? el("p", { class: "note", id: "keep-up" }, t("mk.more_photos"), " ", el("button", { class: "link", onclick: o.list ? Lists.send({ do: "from_run" }, () => { Lists.view = "edit"; go("lists"); }) : this.send({ do: "from_run" }, () => { this.open = true; go("today"); }) }, t("mk.keep"))) : null;
  },
};
on("make", s => Make.set(s));
