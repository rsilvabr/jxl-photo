"use strict";
// photo-origin-tag as a step of Sync (gui/tagging.py): only for whoever has named the
// program in Settings; for everybody else there is not a word of it here. It writes
// into originals, so the page shows what a look of its own found, asks for a yes that
// nobody has given beforehand, and sends back the word that stands for those very TIFFs.
const Tag = {
  yes: "",                                                   // the word of what was said yes to
  open: new Set(), named: {}, asking: "",                    // which lists of names are open; {word: the files behind it}

  get s() { return Today.s?.tag || null; },
  get ready() { return !!this.s && !this.s.why && this.s.steps.length > 0; },
  // The steps of these that read TIFFs, and what stands to be written before them.
  mine(names) { return this.ready ? this.s.steps.filter(n => names.includes(n)).map(n => ({ name: n, ...this.s.by[n] })) : []; },
  // What a run of these steps would write, as the server has worked it out for these very steps: its numbers, and the
  // word that stands for the files behind them. Nothing is counted here. null: nothing can be written.
  offer(names) { const o = this.ready ? this.s.offers[this.s.steps.filter(n => names.includes(n)).join("\n")] : null; return o?.mark ? o : null; },
  // "40 TIFFs and 12 JPEGs"
  files: (a, b) => listed([(a || !b) && t("tag.tiffs", { n: a }), b && t("tag.jpegs", { n: b })].filter(Boolean)),
  is(names) { return !!this.yes && this.yes === this.offer(names)?.mark; },

  // As long as the step is there no sentence says that the originals are only read.
  honest(says, on = !!this.s) { const x = t("tag.only_read"); return on && says.endsWith(x) ? says.slice(0, -x.length).trimEnd() : says; },

  kinds: o => ["raw", "jpeg", "tiff"].filter(k => o.kinds[k]).map(k => `${num(o.kinds[k])} ${k.toUpperCase()}`).join(comma()),
  code: i => (i.code && App.words["tag.c." + i.code] ? t("tag.c." + i.code) : i.why),
  list(id, says, items, n) {
    return el("details", { class: "names", id }, el("summary", {}, says), el("ul", {}, items.map(i => el("li", {}, el("b", {}, i.name), el("small", { class: "out" }, i.folder), el("p", { title: i.why }, this.code(i)))), n > items.length && el("li", {}, t("sw.and_more", { n: n - items.length }))));
  },

  // Which files the number stands for. They are asked for when somebody opens the list.
  which(id, names, o) {
    const got = this.named[o.mark], n = o.tiffs + o.jpegs, box = got ? this.list(id, t("tag.which", { n }), got, n) : el("details", { class: "names", id }, el("summary", {}, t("tag.which", { n })), el("p", { class: "sub" }, t("tag.reading")));
    box.open = this.open.has(id);
    hears(box, "toggle", () => { box.open ? this.open.add(id) : this.open.delete(id); if (box.open) this.ask(names, o.mark); });
    return box;
  },
  ask(names, mark) {
    if (this.named[mark] || this.asking === mark) return;
    this.asking = mark;
    return attempt(async () => {
      try { const r = await post("tag_names", { steps: names }); this.named = { ...(Object.keys(this.named).length < 8 ? this.named : {}), [mark]: r.mark === mark ? r.items : [] }; } finally { this.asking = ""; }
      if (App.screen === "today") Today.render();
    })();
  },

  // --- its place above the cards

  draw(box) {
    const s = this.s, on = !!s && s.steps.length > 0 && !Now.shown;
    box.hidden = !on;
    if (!on) return fill(box);
    const all = this.mine(s.steps), l = all.filter(x => !x.why), bad = all.filter(x => x.why), o = this.offer(s.steps), n = o ? o.tiffs + o.jpegs : 0, g = k => (s.offers[s.steps.join("\n")] || { n: {} }).n[k] || 0, plus = k => l.reduce((a, x) => a + (x[k] || 0), 0), says = [], more = [];
    if (s.why) says.push(el("span", { class: "warn" }, t("tag.not_ready"), gap(), t(s.why)));
    else if (!l.length) says.push(...this.bad(bad, false));
    else {
      says.push(el("span", { class: "count" }, n ? [el("b", {}, num(n)), " " + t("tag.to_mark", { n }) + ": " + this.files(o.tiffs, o.jpegs)] : t(l.some(x => x.all) ? "tag.nothing" : "tag.no_export")));
      if (n) says.push(el("span", {}, t("tag.from", { a: this.kinds(o) })), this.which("tag-which", s.steps, o));
      more.push(...this.bad(bad, true));
      if (g("redo")) more.push(el("span", { class: "warn" }, t("tag.redo", { n: g("redo") })));
      for (const [k, v] of [["there", g("there")], ["unknown", g("unknown")], ["ok", plus("ok")], ["rewrites", o?.rewrites || 0], ["jpeg", s.loose || 0], ["other", plus("other")], ["leftovers", plus("leftovers")]]) if (v) more.push(el("span", { class: ["unknown", "leftovers"].includes(k) ? "warn" : "" }, t("tag.n." + k, { n: v })));
      // Who can't be asked: a step keeps all of these from being written, another preset does not.
      for (const [name, why, what, step, kind] of s.bad) more.push(el("span", { class: step ? "warn" : "" }, t("tag.bad." + why, { a: name, b: what }), ["list", "away"].includes(why) ? gap() + t(step ? "tag.bad_step" : "tag.bad_none", { a: name, k: kind ? kind.toUpperCase() : "TIFF / JPEG" }) : ""));
      // Where JXLs were put before, and nobody can look now.
      for (const [where, at, by, why] of s.past) more.push(el("span", { class: "warn" }, t("tag.past." + (why === "lost" && at ? "broken" : why || "away") + (by && why !== "work" ? "_by" : ""), { a: by, b: where, d: at ? when(at) : "" })));
      for (const k of ["undecided", "alone", "failed"]) if (g(k)) more.push(this.list("tag-" + k, t("tag.n." + k, { n: g(k) }), s[k], g(k)));
      const dirs = [...new Set(l.flatMap(x => x.folders || []))];
      if (dirs.length) more.push(this.list("tag-dirs", t("tag.n.folders", { n: dirs.length }), dirs.map(f => ({ name: tail(f), folder: f, code: "", why: "" })), dirs.length));
      more.push(el("span", { class: "state" }, upper(when(Math.min(...l.map(x => x.at))))));
    }
    fill(box, el("section", { class: "fcard tagcard" }, el("header", {}, el("h2", {}, t("tag.step")), el("span", { class: "sub" }, t("tag.before", { a: listed(s.steps) })), el("button", { class: "link", id: "tag-set", onclick: () => { Programs.open["prog-own"] = true; go("settings"); setTimeout(() => $("#prog-own")?.scrollIntoView({ block: "center" }), 60); } }, t("tag.set"))),
      el("div", { class: "says" }, says, more)));
  },

  // Why a look says nothing of a step now. One sentence for all of them where it is the same.
  bad(l, named) {
    return [...new Set(l.map(x => x.why + x.say))].map(k => { const some = l.filter(x => x.why + x.say === k), x = some[0]; return el("span", { class: x.why === "failed" ? "warn" : "sub" }, named ? listed(some.map(x => x.name)) + ": " : "", t("tag.why." + x.why, { a: x.say, d: x.at ? when(x.at) : "" })); });
  },

  // --- the question before a run

  question(names) {
    if (!this.s) return null;
    const all = this.mine(names), l = all.filter(x => !x.why), note = (cls, ...k) => el("p", { class: "note " + cls }, ...k);
    if (this.s.why) return this.s.steps.some(n => names.includes(n)) ? note("mine", t("tag.without"), gap(), t(this.s.why)) : null;
    if (!all.length) return null;
    const bad = this.bad(all.filter(x => x.why), l.length > 0), o = this.offer(names), redo = o?.n.redo, on = this.is(names), rate = Today.by.get(l.find(x => x.n.redo)?.name)?.pace?.rate;
    const without = bad.map(x => note("mine", l.length ? null : [t("tag.without"), gap()], x));
    if (!o) return without.length ? without : note("", t("tag.step") + ": ", t("tag.nothing") + period());
    return [without, el("label", { class: "note mine most", id: "tag-ask" }, el("input", { type: "checkbox", id: "tag-yes", checked: on, onchange: e => { this.yes = e.target.checked ? o.mark : ""; Today.render(); $("#tag-yes")?.focus(); } }), el("i", { "aria-hidden": "true" }),
        el("span", {}, el("b", {}, t("tag.ask", { a: this.files(o.tiffs, o.jpegs) })), gap(), t("tag.from", { a: this.kinds(o) }), redo ? [gap(), el("b", {}, t("tag.ask_redo", { n: redo }) + (rate ? gap() + t("tag.ask_time", { t: duration(redo / rate * 60) }) : ""))] : null)), this.which("tag-which-ask", this.s.steps.filter(n => names.includes(n)), o), note("", t("tag.ask_sub")),
      on ? null : note("", t("tag.ask_no"), o.jpegs ? gap() + t("tag.ask_no_jpeg") : "")];
  },
  // What the question says of the JXLs that are replaced, when some are only because of the mark.
  redo(names) { return this.is(names) ? this.offer(names).n.redo : 0; },
  send(names) { return this.is(names) ? { tag: this.yes } : {}; },

  // --- while it works, and when it has a question

  now(r, v) {
    const x = r.tagged, n = r.tag?.of || 0, writes = x?.label === "writing";
    v.name = t("tag.step"); v.place = t("tag.before", { a: r.steps[r.i].name }); v.x = x?.n ? x.a / x.n : 0; v.look = writes ? "" : "check";
    v.big = writes ? num(x.a) : t("now.checking"); v.of = writes ? t("tag.of", { a: this.these(r, x.n) }) : ""; v.n = writes ? x.n : null;
    v.time = r.stopping ? t("tag.stopping") : t(r.dry ? "tag.looking" : writes ? "tag.writing" : "tag.checking", { n });
    if (r.stopping) v.look = "stop";
    if (r.asks) { v.look = "see"; v.big = num(r.asks.n); v.n = r.asks.n; v.of = t("tag.asks_short"); v.x = 1; v.time = t("tag.asks_time"); }
    return v;
  },
  these: (r, n) => (r.tag?.kind === "jpeg" ? Tag.files(0, n) : Tag.files(n, 0)),
  asks(box, r) {
    const a = r.steps[r.i].name;
    fill(box, el("div", { class: "scroll", id: "tag-asks" }, el("h2", {}, t("tag.asks", { n: r.asks.n, a: this.these(r, r.asks.n) })), el("p", {}, t("tag.asks_sub", { a }), r.tag?.kind === "jpeg" ? gap() + t("tag.ask_no_jpeg") : ""), this.list("tag-bad-list", t("tag.asks_which"), r.asks.items, r.asks.n)),
      el("div", { class: "foot" }, el("button", { class: "primary", id: "tag-go", onclick: attempt(async () => Today.set(await post("routine", { do: "tag_go" }))) }, t("tag.go", { a })),
        el("button", { class: "plain", id: "tag-stop", onclick: attempt(async () => Today.set(await post("routine", { do: "stop" }))) }, t("tag.stop"))));
    $("#tag-bad-list", box).open = true;
  },

  // --- what it did, beside the steps of the run

  did: x => [x.done && t("tag.done", { n: x.done, a: Tag.files(x.done - (x.jpegs || 0), x.jpegs || 0) }), x.same && t("tag.same", { n: x.same }), x.failed && t("tag.failed", { n: x.failed }), x.late && t("tag.late", { n: x.late }), x.unsure && t("tag.unsure", { n: x.unsure }), x.left && t("tag.left", { n: x.left }), x.new && t("tag.new", { n: x.new })].filter(Boolean).join(gap()) || t("tag.done0"),
  line(r) {
    if (!r.tag || !r.tag.n || !r.done && !["done", "same", "late", "left", "unsure", "failed"].some(k => r.tag[k])) return null;
    const x = r.done ? { ...r.tag, left: r.tag.n - r.tag.done - r.tag.same - r.tag.late - r.tag.failed - (r.tag.unsure || 0) } : r.tag;
    return el("ul", { class: "steps", id: "tag-line" }, el("li", { class: x.failed || x.unsure || x.left > 0 ? "bad" : "" }, el("b", {}, t("tag.step")), el("span", {}, x.began ? this.did(x) : t("end.not_run"))), r.tag.failed ? el("li", {}, this.list("tag-bad-end", t("tag.asks_which"), r.tag.items, r.tag.failed)) : null);
  },
};
