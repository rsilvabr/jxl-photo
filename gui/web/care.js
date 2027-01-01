"use strict";
// Settings, "Care of the archive": are the JXLs of a folder in order? A look at one
// folder, which reads and writes nothing (gui/care.py, with the table of the groups), and
// above what it found the things that can be mended, with a tick each. The button below
// them opens the question of in_order.js. The gravest sentence here is "do not come back":
// the server alone says of which files, and it alone counts what a press would do.
const Care = {
  s: null, open: {}, names: {},                               // which lists are open, and their names as they were asked for
  MENDS: [["mendable", "jpeg"], ["exif", "camera"], ["picture", "picture"]],
  ROWS: ["differs", "same", "alone", "newer", "other", "mended", "aged", "broken", "another", "damaged", "closed", "rotten", "unread", "cloud", "linked", "lost", "folders", "unproven", "unasked", "odd", "signed", "bare", "torn"],
  GRAVE: ["differs", "broken", "another", "damaged", "closed", "rotten", "lost"],
  // Beside one of these nothing is called in order: it was not looked at, or something is wrong with it.
  OPEN: ["unread", "cloud", "linked", "folders", "unproven", "unasked", "odd"],

  show() { this.draw(); this.load(); },                       // (settings.js: also after another language was chosen)
  load: attempt(async () => Care.set(await post("care"))),
  ask: b => attempt(async () => { if (b.do !== "tick") Care.names = {}; Care.set(await post("care", b)); }),
  set(s) {
    const was = this.s, over = was?.job && !s.job || was?.result && s.result && JSON.stringify(was.result.counts) !== JSON.stringify(s.result.counts) && !s.job;
    this.s = s;
    if (over) { this.names = {}; for (const g of Object.keys(this.open)) if (this.open[g]) this.which(g); }
    this.draw();
  },

  draw() {
    if (App.screen !== "settings" || !this.s?.offers) return;
    const s = this.s, j = s.job, some = s.offers.length + s.others.length > 0, off = !!j || !!InOrder.job;
    const known = [...s.offers.map(x => [x.id, `${x.of}  ·  ${short(x.at)}`]), ...s.others.map(x => [x.id, short(x.at)])], mine = known.some(x => x[0] === s.id);
    renew($("#care-box"),
      el("div", { class: "line" }, el("div", { class: "label" }, el("b", {}, t("care.q")), el("small", {}, t("care.q.why"))),
        el("div", { class: "ctl" },
          some && el("select", { id: "care-folder", "aria-label": t("care.known"), disabled: off, onchange: e => e.target.value && this.ask({ do: "choose", id: e.target.value })() },
            !mine && el("option", { value: "", selected: true }, s.folder ? short(s.folder) : t("care.choose")), known.map(([id, a]) => el("option", { value: id, selected: id === s.id }, a))),
          s.folder ? el("p", { class: "out", id: "care-at" }, s.folder) : !some && el("p", { class: "sub" }, t("care.no_folder")),
          el("div", { class: "links" },
            j ? el("button", { class: "plain", id: "care-stop", disabled: j.stopping, onclick: this.ask({ do: "stop" }) }, t(j.stopping ? "today.stopping" : "today.stop"))
              : el("button", { class: "plain", id: "care-look", disabled: !s.folder || off, onclick: this.ask({ do: "look" }) }, t(s.result ? "care.again" : "care.look")),
            el("button", { class: "link", id: "care-pick", disabled: off, onclick: () => this.ask({ do: "pick", title: t("care.pick_title") })() }, t("care.pick"))),
          j && el("p", { class: "note busy", id: "care-now", role: "status" }, el("i", { class: "spin" }), el("span", {}, [this.at(j), j.left > 5 && !j.stopping && t("run.left", { t: duration(j.left) })].filter(Boolean).join("  ·  "))),
          s.error && el("p", { class: "note bad out", id: "care-bad", role: "alert" }, t(s.error.key) + (s.error.what ? `\n${s.error.what}` : "")))),
      s.result && this.result(s.result));
  },
  at: j => (j.n ? t({ boxes: "care.boxes", places: "care.places", pictures: "care.pictures", decoding: "care.decoding" }[j.phase] || "care.at", { a: num(j.done), n: j.n }) : t("care.listing")),

  // What it says of the folder. While it goes on the numbers grow; the date comes with the end.
  result(r) {
    const c = r.counts, packed = ["same", "alone", "newer", "other", "mended", "mendable", "aged", "broken", "another", "differs"].reduce((a, g) => a + c[g], 0), odd = c.unread + c.damaged + c.cloud + c.folders + c.lost + c.linked;
    const d = when(r.at), head = packed ? t(r.live ? "care.so_far" : "care.head", { n: packed, d }) : r.live ? "" : odd || !r.whole ? t("care.looked", { d }) : t(r.files ? "care.none" : "care.empty", { n: r.files, d });
    return el("div", { id: "care-result", class: "care" + (r.live ? " live" : "") },
      r.put && !r.live && el("p", { class: "sub", id: "care-put" }, t(r.put.n ? "ord.last" : "ord.last0", { n: r.put.n, d: when(r.put.at) }), " ", InOrder.link(r.put.id)),
      head && el("p", { id: "care-head" }, el("b", {}, head)),
      !r.live && !r.whole && el("p", { class: "note mine", id: "care-part" }, t("care.part", { a: num(r.done), n: r.files }) + (r.before ? gap() + t("care.before", { d: when(r.before) }) : "")),
      this.mends(r),
      el("ul", { "data-line": "rows" }, this.ROWS.filter(g => c[g]).map(g => this.row(g, c[g], r))),
      packed && r.none ? el("p", { class: "sub", id: "care-others" }, t("care.others", { n: r.none })) : null);
  },
  // The ticks, and what a press would do. Without a look of this sitting there are numbers, but no button.
  mends(r) {
    const c = r.counts, o = this.s.order, some = this.MENDS.filter(([g]) => c[g]);
    const again = () => el("p", { class: "note", id: "care-again" }, t("ord.again")), left = !r.live && r.put?.left && r.put.at > r.at;       // the last press did not come to all: nobody knows of these before the next look
    if (!some.length && left) return again();
    if (!some.length) return !r.live && o && r.files && r.whole && !this.GRAVE.some(g => c[g]) ? el("p", { class: this.OPEN.some(g => c[g]) ? "sub" : "proof", id: "care-fine" }, this.OPEN.some(g => c[g]) ? null : tick(), t("ord.fine")) : null;
    return el("section", { id: "care-mends" }, el("h3", {}, t("ord.title")),
      el("ul", {}, some.map(([g, m]) => this.row(g, c[g], r, m))),
      r.live ? null : !o ? again() : [
        left ? again() : null,
        el("p", { class: "sub", id: "care-cost" }, o.n ? t("ord.written", { n: o.n, a: bytes(o.size) }) : t("ord.none")),
        el("div", { class: "row" }, el("button", { class: "primary", id: "care-go", disabled: !o.n || !!InOrder.job, onclick: () => InOrder.question(this.s) }, t("ord.go", { n: o.n })))]);
  },
  row(g, n, r, mend) {
    const why = { same: "", alone: "", folders: "" }[g] ?? t(`care.${g}.why`, { n }), says = t("care." + g, { n }), m = num(n), it = says.startsWith(m) && /\s/.test(says[m.length]) ? says.slice(m.length + 1) : says, o = this.s.order;
    const can = mend && o && !r.live && (mend !== "picture" || this.s.pictures === "on"), id = "care-tick-" + mend;
    const text = [can ? el("label", { for: id }, it) : el("span", {}, it), why && el("small", {}, why)];
    return el("li", { "data-line": g, class: this.GRAVE.includes(g) ? "grave" : "" },
      mend ? el("span", { class: "box" }, can && el("input", { type: "checkbox", id, checked: o.ticks.includes(mend), disabled: !!InOrder.job, onchange: e => this.ask({ do: "tick", what: mend, on: e.target.checked })() })) : null,
      el("b", {}, m), el("div", {}, text, g === "unread" && r.old ? el("small", {}, t("care.old")) : null,
        g === "mendable" && r.counts.orig ? this.better(r.counts.orig, n, r) : null,
        g === "aged" && r.counts.aged_hidden ? el("small", { id: "care-aged" }, this.part("care.aged.camera", r.counts.aged_hidden, n)) : null,
        g === "broken" && r.counts.shut ? el("div", { id: "care-shut", class: "of" }, el("small", {}, this.part("care.shut", r.counts.shut, n)), r.counts.shut < n && this.list("shut", r.counts.shut, r)) : null,
        mend === "picture" && !r.live && this.s.pictures !== "on" ? el("small", { id: "care-pictures" }, t("care.picture." + this.s.pictures), " ", this.s.pictures === "none" && el("button", { class: "link", onclick: () => Settings.open("tools") }, t("set.tools"))) : null,
        this.list(g, n, r)));
  },
  part: (key, n, of) => t(n === of ? key + ".all" : key, { n }),      // of all that the line is about, or of some
  // The very JPEG it was made from still lies there: packed again from that one, the original itself comes back. So this is offered before the mend.
  better: (n, of, r) => el("div", { id: "care-better", class: "of" }, el("small", {}, Care.part("care.orig", n, of)), el("small", {}, t("care.orig.how"), " ", el("button", { class: "link", onclick: attempt(() => post("menu")) }, t("way.menu"))), n < of && Care.list("orig", n, r)),
  list(g, n, r) {
    return r.which.includes(g) && !r.live ? el("details", { class: "names", "data-line": "of-" + g, open: !!this.open[g], ontoggle: e => { if (this.open[g] === e.target.open) return; this.open[g] = e.target.open; if (e.target.open) this.which(g); } },
      el("summary", {}, t("care.which")), this.names[g] ? el("ul", {}, this.names[g].map((f, i) => el("li", {}, el("span", { class: "out" }, f), g !== "folders" && el("button", { class: "link", onclick: attempt(() => post("reveal", { what: "care", group: g, n: i })) }, t("care.show")))), n > this.names[g].length && el("li", {}, t("care.more", { n: n - this.names[g].length }))) : null) : null;
  },
  which: attempt(async g => { const id = Care.s.id, at = Care.s.result?.at, r = await post("care", { do: "names", group: g }); if (Care.s.id === id && Care.s.result?.at === at) { Care.names[g] = r.names; Care.draw(); } }),

  // On the card of a step that packs JPEGs: a quiet way to here, with its folder chosen.
  link: p => (p.dest === "jxl" && p.origin === "jpeg" && ["", "transcode_lossless"].includes(p.how) && p.rows.length
    ? el("button", { class: "link quiet", id: "care-link", onclick: async () => { Settings.open("care"); await Care.ask({ do: "of", name: p.name })(); } }, t("care.link")) : null),
};

on("care", s => Care.set(s));
on("today", () => { if (App.screen === "settings" && Care.s && !Care.s.job && Care.of !== (Care.of = JSON.stringify(Today.s.presets.map(p => [p.name, p.rows.length])))) Care.load(); });
