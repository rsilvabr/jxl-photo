"use strict";
// What was done before, and what in it still needs a look.
const History = {
  m: { runs: [], wait: [], wait_n: 0, open: [] }, open: new Set(), items: new Map(),

  set(m) {
    this.m = m;
    const d = $('#rail [data-go="history"] .dot'); d.hidden = !m.wait_n && !m.open.length;
    if (App.screen === "history") this.render();
  },

  render() {
    const m = this.m, box = $("#hs");
    if (!m.runs.length) { box.className = "none"; return fill(box, el("p", {}, t("hist.none"))); }
    box.className = "";
    const groups = ["again", "look", "nothing"].map(k => [k, m.wait.filter(w => w.do === k)]).filter(([, w]) => w.length), need = m.wait_n - (m.calm_n || 0);      // (calm: nothing is to be done about them)
    fill(box,
      el("header", {}, el("h1", {}, t("hist.title")), el("button", { class: "link", id: "hist-clear", onclick: e => this.clear(e.target) }, t("hist.clear"))),
      m.open.length ? el("section", { class: "wait open" }, el("div", { class: "head" }, el("h2", {}, t("hist.open"))), el("p", { class: "sub" }, t("hist.open_sub")),
        el("ul", {}, m.open.map(r => el("li", {}, el("div", {}, el("b", {}, this.name(r)), el("small", {}, upper(when(r.at))), el("p", {}, Today.missing(r) || (r.say === "look" ? t("today.needs", { n: r.total?.err || 1 }) : t("today." + (r.say || r.state), { a: "" })))))))) : null,
      m.wait_n ? el("section", { class: "wait" }, el("div", { class: "head" }, el("h2", {}, need ? t("hist.wait", { n: need }) : t("hist.calm", { n: m.wait_n })), el("button", { class: "link", onclick: this.seen({ all: true }) }, t("hist.seen_all"))),
        groups.map(([k, w]) => [need > 0 && el("h3", {}, t("hist.do." + k)), el("ul", {}, w.map(i => this.item(i, i.run, i.n, true)))])) : m.open.length ? null : el("p", { class: "proof" }, tick(), t("hist.fine")),
      el("h2", { class: "past" }, t("hist.past")),
      el("ul", { class: "past" }, m.runs.map(r => this.run(r))));
  },

  why: i => (i.key ? t(i.key, { a: i.a }) : i.state === "kept" ? whyKept(i.why) : i.class && App.words["class." + i.class] ? t("class." + i.class) : why(i.why)),

  item(i, run, n, waiting) {
    const link = (key, f, on = true) => on && el("button", { class: "link", onclick: f }, t(key));
    return el("li", {}, el("div", {}, el("b", {}, i.name), i.folder && el("small", {}, i.folder), el("p", {}, this.why(i)),
      i.names && el("details", { class: "names" }, el("summary", {}, t("way.all")), el("ul", {}, i.names.map(n => el("li", {}, n)), i.a > i.names.length && el("li", {}, t("sw.and_more", { n: i.a - i.names.length })))),
      i.why && el("details", {}, el("summary", {}, t("res.details")), el("small", { class: "out" }, plain(i.why))), waiting && el("small", {}, this.name(i) + comma() + when(i.at))),
      el("div", { class: "links" }, link("res.log", attempt(() => post("reveal", { what: "past_log", run, n })), i.log), link("hist.show", attempt(() => post("reveal", { what: "past_file", run, n })), i.file),
        link("hist.open_result", attempt(() => post("reveal", { what: "past_result", run, n })), i.out), waiting && link("hist.seen", this.seen({ which: [[run, n]] }))));
  },

  name: r => (r.kind === "in_order" ? t("ord.hist") : r.kind === "event" ? Events.past.name(r) : r.kind === "aside" ? Aside.past.name(r.run ? History.m.runs.find(x => x.id === r.run) : r) : r.kind === "run" ? t("hist.run", { a: r.task }) : r.kind === "look" ? t("hist.look", { a: r.task }) : taskName(r)),
  result(r) {
    if (r.tag) return Tag.did(r.tag);
    if (r.kind === "in_order") return InOrder.hist.result(r);
    if (r.kind === "event") return Events.past.result(r);
    if (r.kind === "aside") return Aside.past.result(r);
    if (r.kind === "run") return r.state === "cut" ? (r.row ? t("hist.cut_at", { i: r.row, n: r.rows }) : t("hist.cut")) : r.state === "not_run" ? [t("hist.not_run"), Go.over(r.over, true)].join(": ") : Go.became(r) + (r.say === "part" ? gap() + Today.missing(r) : "") + (r.rule ? gap() + t("today.rule", { n: r.rule }) + period() : r.noted?.length ? " " + r.noted[0].trim() : "") + Go.counted(r).map(x => gap() + x).join("");
    if (r.state === "off") return t("sw.step_off");
    if (r.kind === "look") { const n = r.total, say = r.say || (r.state === "ok" ? "good" : r.state); return n ? [r.off && t("sw.of", { a: Switch.of(r)[0], n: Switch.of(r)[1] }), n.todo ? t("today.n_todo", { n: n.todo }) : !n.over && t(say === "good" || say === "some" ? "today.nothing_new" : "today." + say), (n.todo || n.over) && say === "part" && t("today.part"), n.over && t("today.n_over", { n: n.over }), n.same && t("today.n_same", { n: n.same }), n.err && t("today.n_err", { n: n.err })].filter(Boolean).join(comma()) : t("today." + r.state); }
    return [r.task === "tiff" ? t("res.tiffs", { n: r.ok }) : r.task === "jpeg" ? t("res.jpegs", { n: r.ok }) : t("res.all", { n: r.ok }), r.failed && t("hist.failed", { n: r.failed }), r.kept && t("res.kept.short", { n: r.kept }), r.skipped && t("hist.skipped", { n: r.skipped }), r.beside && t("hist.beside", { n: r.beside }), r.cancelled && t(r.cut ? "hist.killed" : "hist.stopped", { n: r.left }), r.unread && t("hist.unread", { n: r.unread })].filter(Boolean).join(comma());
  },

  run(r) {
    const open = this.open.has(r.id), list = this.items.get(r.id);
    const more = attempt(async () => { open ? this.open.delete(r.id) : this.open.add(r.id); if (!open && !list) this.items.set(r.id, (await post("history", { do: "items", run: r.id })).items); this.render(); });
    return el("li", { class: r.kind === "in_order" ? (InOrder.hist.bad(r) ? "bad" : "") : r.kind === "event" ? (Events.past.bad(r) ? "bad" : "") : r.kind === "aside" ? (Aside.unsure(r) || r.why_not ? "bad" : "") : r.failed || (r.kind !== "convert" && !(r.say ? ["good", "some", "off", "left", "said", "stopped", "nothing"] : ["ok", "said", "stopped"]).includes(r.say || r.state)) ? "bad" : "" },
      el("time", {}, upper(when(r.at))), el("div", {}, el("b", {}, this.name(r)), el("span", {}, this.result(r)), el("small", { class: "out" }, [r.off && r.state !== "off" && !r.tag ? t("sw.n_off", { n: Switch.of(r)[1] - Switch.of(r)[0] }) : "", r.kind === "aside" ? (r.folders || []).join(comma()) : r.kind === "in_order" ? r.folder : r.kind === "event" ? [r.folder, ...(r.folders || [])].filter(Boolean).join(comma()) : r.kind !== "convert" ? "" : r.folders?.length ? r.folders.join(comma()) + (r.folders_n > r.folders.length ? " " + t("way.more_folders", { n: r.folders_n - r.folders.length }) : "") : r.folder, duration(r.spent), r.out && r.in ? t("hist.sizes", { a: bytes(r.out), b: bytes(r.in) }) : "", r.proven ? t(r.task === "jpeg" ? "res.proven_back" : "res.proven", { n: r.proven }) : ""].filter(Boolean).join("  ·  ")),
        open && list && el("ul", { class: "wait" }, list.map((i, n) => this.item(i, r.id, n)))),
      el("div", { class: "links" }, r.kind === "in_order" && InOrder.link(r.press), r.kind === "convert" && el("button", { class: "link", "data-again": r.id, disabled: Convert.busy, onclick: attempt(() => More.redo(r.id)) }, t("hist.again")), r.notes > 0 && el("button", { class: "link", "aria-expanded": open, onclick: more }, t(open ? "hist.less" : "hist.more", { n: r.notes })), r.kind === "aside" ? Aside.past.links(r).slice(0, 1).map(() => [el("button", { class: "link", disabled: !!Aside.job, onclick: () => { Aside.send({ do: "back", folders: Aside.past.links(r) })(); go("aside"); } }, t("aside.back")), Aside.show(Aside.past.links(r)[0])]) : r.folder && el("button", { class: "link", onclick: attempt(() => post("reveal", { what: "past_folder", run: r.id })) }, t("res.open")), r.log && el("button", { class: "link", onclick: attempt(() => post("reveal", { what: "past_log", run: r.id })) }, t("res.log"))));
  },

  seen: which => attempt(async () => History.set(await post("history", { do: "seen", ...which }))),
  clear(b) {                                                 // asked in place: the button becomes the question
    if (!b.dataset.sure) { b.dataset.sure = 1; b.textContent = t("hist.clear_sure"); setTimeout(() => { if (b.isConnected) { delete b.dataset.sure; b.textContent = t("hist.clear"); } }, 5000); return; }
    attempt(async () => { this.open.clear(); this.items.clear(); this.set(await post("history", { do: "clear" })); })();
  },
};
on("memory", m => History.set(m));
on("run", () => { for (const b of $$("#hs [data-again]")) b.disabled = Convert.busy; });
page("history", { begin: state => History.set(state.memory), show: () => { History.render(); if (Aside.s?.later) Aside.ask(); }, words: () => History.render() });
