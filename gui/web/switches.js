"use strict";
// Units of the lists, on and off: a line, or an event in a list that a program
// writes. What is off is the server's word (today.py, switches.py): a click sends
// it, and only the answer moves the switch. The user's lists are never written.
// Nothing here says "all" while something is off.
const Switch = {
  // His jxl-photo can't run some lines of a list: no switches, one sentence why.
  get old() { const s = Today.s; return !!s?.switches && !s.switches.can && !s.reading && s.presets.some(Lines.many); },
  get locked() { const s = Today.s; return s.busy || !!s.other || Quick.on || !!s.switches?.problem; },
  can: p => !!Today.s.switches?.can && !p.why.length,
  send: b => attempt(async () => Today.set(await post("lines", b))),
  set: (...set) => Switch.send({ set })(),
  // The last switch of many, as long as the server can take it back: {what, id}.
  get last() { return Today.s.switches?.undo; },
  back() { return this.send({ do: "undo", id: this.last.id })(); },
  // Why lines of it have no switch: its list has named one event only, or does not show whose they are.
  fixed: p => (p.fixed === "one" ? "sw.fixed_one" : "sw.fixed"),
  // What is off and not in the list now, of one preset.
  kept: p => p.kept || [],

  // A switch: keys: these units of the preset, or null for all of them and those
  // to come. how: true, false or "mixed".
  box: click => el("button", { class: "sw", role: "switch", onclick: click }, el("i", { "aria-hidden": "true" })),
  put(b, how, label, tip = "") {
    const v = how === "mixed" ? "mixed" : how ? "true" : "false";
    if (b.getAttribute("role") !== (how === "mixed" ? "checkbox" : "switch")) b.setAttribute("role", how === "mixed" ? "checkbox" : "switch");
    if (b.getAttribute("aria-checked") !== v) b.setAttribute("aria-checked", v);
    if (b.getAttribute("aria-label") !== label) b.setAttribute("aria-label", label);
    if (b.title !== tip) b.title = tip;
    b.disabled = this.locked;
  },

  // --- in words

  // Beside the button that runs: nothing as long as all are on. A folder that
  // two steps have off is one folder.
  count(names) {
    const ps = Today.s.presets.filter(p => (!names || names.includes(p.name)) && (p.off || p.all_off)), src = ps.flatMap(p => Lines.of(p).filter(x => x.off).map(x => x.src.toLowerCase().replace(/\\+$/, "")));
    return { n: new Set(src).size || ps.length, steps: ps.length };
  },
  counted(names) {
    const c = this.count(names);
    return c.steps ? [t("sw.n_off", { n: c.n }), c.steps > 1 && t("sw.in_steps", { n: c.steps })].filter(Boolean).join(comma()) : "";
  },
  note() {
    const says = this.counted(), u = this.last;
    return says || u ? el("p", { class: "n-off", id: "sw-note" }, el("span", {}, says || t("sw.none_off")), says && [" · ", el("button", { class: "link", id: "sw-all", disabled: this.locked, onclick: this.send({ do: "all_on" }) }, t("sw.all_on"))], u && [" · ", el("button", { class: "link", id: "sw-undo", disabled: this.locked, onclick: () => this.back() }, t("sw.undo"))]) : null;
  },
  name: (preset, src) => { const p = Today.by.get(preset); return p && !Lines.many(p) ? preset : preset + " " + Lines.called({ name: preset, folder: src }); },
  some: list => listed(list.slice(0, 4).concat(list.length > 4 ? [t("qk.others_n", { n: list.length - 4 })] : [])),
  // What is to be said of a unit that is off: that it goes along with another one, or
  // the name it had when it was switched off: only what is another one in it now.
  why(name, src, w) {
    if (w.with) return t("sw.with", { a: Lines.called({ name, folder: w.with }) });
    const a = Lines.parts(w.was), b = Lines.parts(src), same = (x, y) => x?.toLowerCase() === y?.toLowerCase();
    while (a.length > 1 && b.length > 1 && same(a[0], b[0])) { a.shift(); b.shift(); }
    while (a.length > 1 && b.length > 1 && same(a.at(-1), b.at(-1))) { a.pop(); b.pop(); }
    return t("sw.was", { a: a.join("\\") });
  },
  // What is off and gone, while something new came: [its folders, the new ones].
  lost: (name, [gone, now], ran) => el("p", { class: "note mine lost" }, [t("sw.lost", { p: name, n: gone.length, a: Switch.some(gone.map(folder => Lines.called({ name, folder }))), b: t(ran ? "sw.came_ran" : "sw.came_new", { n: now.length, b: Switch.some(now.map(folder => Lines.called({ name, folder }))) }) }), t("sw.lost_do", { n: Math.max(gone.length, now.length) })].join(gap())),
  // list: [{name, src: [folders], all, n, because}] of what was off: every one by its name,
  // the first lines at once and the others in a part that opens.
  names(list, title, id = "") {
    if (!list.length) return null;
    const rows = list.map(x => ({ head: x.name, all: !x.src.length || x.src.length >= x.n && x.all, src: x.src.map(s => Lines.called({ name: x.name, folder: s })), why: (x.because || []).map(([s, w]) => Lines.called({ name: x.name, folder: s }) + ": " + this.why(x.name, s, w)) }));
    const line = r => el("li", {}, el("b", {}, r.head), " ", el("span", {}, r.src.length ? r.src.join(comma()) : t("sw.whole")), r.all && r.src.length && !Today.by.get(r.head)?.made ? el("small", {}, " " + t("sw.to_come")) : null, (r.why || []).slice(0, 3).map(w => el("small", { class: "why" }, w)));
    const some = rows.map(r => ({ ...r, src: r.src.slice(0, 6), more: r.src.length - 6 })), more = some.some(r => r.more > 0);
    return el("div", { class: "note mine offs", id: id || null }, el("p", {}, t(title)), el("ul", {}, (more ? some : rows).map(line)),
      more && el("details", { class: "names" }, el("summary", {}, t("sw.and_more", { n: some.reduce((a, r) => a + Math.max(0, r.more), 0) })), el("ul", {}, rows.filter(r => r.src.length > 6).map(r => line({ ...r, src: r.src.slice(6), all: false, why: r.why.slice(3) })))));
  },
  // A line that is on and is fed by one that is off, or feeds one: one sentence
  // for all of which the same is said. names: only what is said of these
  // presets; null: everything.
  warns(list, names) {
    const of = (list || []).filter(w => !names || w.names.some(n => names.includes(n))), by = new Map();
    for (const w of of) {
      const key = w.kind === "bare" ? "sw.bare" : Today.by.get(w.off[0])?.origin === "tiff" && !(Today.by.get(w.off[0]).made && Today.by.get(w.off[0]).distance > MASTER) ? "sw.dry_masters" : "sw.dry", k = JSON.stringify([key, w.names]);
      by.has(k) ? by.get(k).off.push(this.name(...w.off)) : by.set(k, { key, b: listed(w.names), off: [this.name(...w.off)] });
    }
    return [...by.values()].map(x => t(x.key, { a: this.some(x.off), b: x.b, n: x.off.length }));
  },
  came: list => (list || []).map(x => el("p", { class: "note mine" }, t("sw.came", { a: listed(x.src.map(s => Switch.name(x.name, s))) }))),
  // Of a run: how many units were on, of how many.
  of: r => r.units || (r.off ? [r.of_rows - r.off, r.of_rows] : [r.folders || 0, r.folders || 0]),
  sum(r) { return r.steps.reduce((s, x) => { const [a, n] = x.result ? this.of(x.result) : [0, 0]; return { a: s.a + a, n: s.n + n }; }, { a: 0, n: 0 }); },
};
