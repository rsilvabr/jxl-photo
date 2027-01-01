"use strict";
// The same lines by folder: one switch for a folder, and one for each preset
// beneath it. A way to see and to switch them: the states, the switches and the
// button that runs are those of the cards. And the place to say that all of one
// folder comes before the next, and which one first (order.js).
const Folders = {
  on: false,

  get list() { return Now.shown ? [] : Today.s.folders || []; },
  view(on) { this.on = on; Today.render(); },

  draw(ways, cards, box) {
    const some = this.list.length > 0, on = this.on && some, moving = Order.moving && !on && !Now.shown;
    fill(ways, some && el("div", { class: "seg", role: "radiogroup", "aria-label": t("fo.view") }, [false, true].map(v => el("button", { class: v === on ? "on" : "", role: "radio", "aria-checked": v === on ? "true" : "false", "data-view": v ? "folders" : "steps", onclick: () => this.view(v) }, t(v ? "fo.folders" : "fo.steps")))), Order.bar(on), Order.means(on));
    cards.hidden = on || moving;
    const all = on && this.lines();
    fill(box, on ? this.list.map((f, i) => this.card(f, all, i)) : moving && Order.list());
    box.onkeydown = e => { if (on && Order.o.folders.on) Order.key(e, "places"); };
  },

  // The lines of a folder, by preset, in the order of the cards.
  groups(f, all = this.lines()) {
    const by = new Map();
    for (const [name, key] of f.lines) {
      const { p, at } = all.get(name) || {}, x = at?.get(key);
      if (x) by.has(name) ? by.get(name).xs.push(x) : by.set(name, { p, xs: [x] });
    }
    return [...by.values()];
  },
  // Each line by its key, made once for the whole view.
  lines: () => new Map(Today.s.presets.map(p => [p.name, { p, at: new Map(Lines.of(p).map(x => [x.key, x])) }])),
  how(xs) { const off = xs.filter(x => x.off).length; return !off ? true : off === xs.length ? false : "mixed"; },
  // A click on what is on turns it off; on a dash, or on what is off, all of it
  // on: with it what is kept as off in this folder and is not in a list now.
  flip(gs, f, all = false) {
    const on = this.how(gs.flatMap(g => g.xs)) !== true, there = x => (x.toLowerCase().replace(/\\+$/, "") + "\\").startsWith(f.src.toLowerCase().replace(/\\+$/, "") + "\\");
    const kept = p => (on ? Switch.kept(p).filter(k => there(k.src)).map(k => k.key) : []), mine = new Set(gs.map(g => g.p.name));
    return gs.map(g => ({ name: g.p.name, keys: g.p.made ? null : g.xs.filter(x => !x.fixed || on && x.off).map(x => x.key).concat(kept(g.p)), on })).concat(all ? Today.s.presets.filter(p => Switch.can(p) && !mine.has(p.name)).map(p => ({ name: p.name, keys: kept(p), on })) : []).filter(x => !x.keys || x.keys.length);
  },
  only(f) {
    const mine = new Set(f.lines.map(([n, k]) => n + "\n" + k));
    return Today.s.presets.filter(p => Switch.can(p)).flatMap(p => p.made ? [{ name: p.name, keys: null, on: Lines.of(p).some(x => mine.has(p.name + "\n" + x.key)) }] : [true, false].map(on => ({ name: p.name, keys: Lines.of(p).filter(x => mine.has(p.name + "\n" + x.key) === on).map(x => x.key), on }))).filter(x => !x.keys || x.keys.length);
  },

  // (What has no switch of its own goes with the whole step only.)
  // One that was made here has one line for good: its switch is that of the whole.
  can: ({ p, xs }) => Switch.can(p) && (!!p.made || xs.some(x => !x.fixed || x.off && p.to_come)),

  card(f, all, i = 0) {
    const turn = Order.o.folders, key = turn.on && turn.keys[i];
    const gs = this.groups(f, all), can = gs.filter(g => this.can(g)), xs = can.flatMap(g => g.xs), how = this.how(xs), fresh = xs.filter(x => x.fresh && !x.off).length, sw = Switch.box(() => Switch.set(...this.flip(can, f, true)));
    if (can.length) Switch.put(sw, how, t("fo.all_of", { a: f.name }), t("fo.tip"));
    return el("section", { class: "fcard", "data-folder": f.src, "data-mv": key || null },
      el("header", {}, key ? [Order.grip("places", "", f.name), el("b", { class: "nr" }, num(i + 1))] : null, can.length ? sw : null, el("h2", {}, f.name), f.at && el("small", {}, f.at), how !== true && fresh ? el("small", { class: "warn" }, t("fo.new", { n: fresh })) : null,
        can.length && this.list.length > 1 && !Today.s.presets.some(p => p.fixed) ? el("button", { class: "link", "data-tip": "fo.only_tip", disabled: Switch.locked, onclick: () => Switch.send({ set: this.only(f), undo: "only" })() }, t("fo.only")) : null, key ? el("span", { class: "arrows" }, Order.arrows({ label: f.name }, "places", i, turn.keys.length)) : null),
      el("ul", {}, gs.map(g => this.row(f, g))), [...new Set(gs.filter(g => Switch.can(g.p) && !this.can(g)).map(g => t(Switch.fixed(g.p))))].map(x => el("p", { class: "safe" }, x)));
  },

  row(f, { p, xs }) {
    const how = this.how(xs), says = xs.length > 1 ? this.some(xs) : this.one(p, xs[0]), sw = Switch.box(() => Switch.set(...this.flip([{ p, xs }], f)));
    const can = this.can({ p, xs }), see = See.button(() => [p.name, xs.map(x => x.key), f.name]);
    see.tabIndex = 0; see.setAttribute("aria-label", `${t("see.tip")}: ${p.name}${comma()}${f.name}`);
    if (can) Switch.put(sw, how, `${p.name} ${f.name}`);
    const cold = [...new Set(xs.filter(x => !x.off).flatMap(x => x.dry || []).map(o => o[0]))], names = xs.map(x => Lines.called({ name: p.name, folder: x.src }));
    return el("li", { class: [!how && "off", says.bad && "bad", says.some && "some"].filter(Boolean).join(" "), "data-preset-row": p.name }, can ? sw : null,
      el("button", { class: "who", onclick: () => { Today.pick = p.name; Go.asked = null; Today.render(); } }, p.name),
      el("span", { class: "ds", title: xs.map(x => x.src).join("\n") }, xs.length > 1 ? t("fo.many", { n: xs.length, a: Switch.some(names) }) : xs[0].src.toLowerCase() === f.src.toLowerCase() ? upper(Today.what(p)) : names[0]),
      el("span", { class: "st" }, says.text, cold.length ? el("em", { title: Switch.warns(xs.flatMap(x => (x.off ? [] : x.dry || []).map(o => ({ off: o, kind: "dry", names: [p.name] })))).join("\n") }, " · " + t("sw.cold", { a: listed(cold) })) : null), see);
  },
  // One line in the words of the cards; never with a tick.
  one(p, x) {
    if (p.why.length) return { text: t("ln.menu") };
    if (x.off) { const n = Quick.count(x.quick || {}); return { text: t("ln.off") + (x.why ? comma() + Switch.why(p.name, x.src, x.why) : "") + (n ? comma() + t("qk.card", { x: n }) : "") }; }
    const v = Lines.say(x.s), fast = Quick.line(x.s, x.quick), over = fast && !fast.add;
    return { text: (over ? fast.text : v.text + (fast ? comma() + t("qk.card", { x: fast.text }) : "")) + (x.fresh && !(x.s.s === "never" && x.s.fresh) ? comma() + t("sw.new") : ""), bad: over ? fast.bad : v.bad, some: fast ? fast.some : v.some };
  },
  // Several lines of one preset in a folder: what there is to do in those that
  // are on, and what of them is not known. "Nothing new" only when each says so.
  some(xs) {
    const on = xs.filter(x => !x.off), off = xs.length - on.length, has = (...s) => on.some(x => s.includes(x.s.s));
    if (!on.length) return { text: t("ln.off") };
    const todo = on.reduce((a, x) => a + (x.s.s === "todo" ? x.s.todo : 0), 0), quick = { new: 0, again: 0 };
    for (const x of on) if (x.quick?.s === "told") { quick.new += x.quick.new; quick.again += x.quick.again; }
    const fine = on.length > 0 && on.every(x => ["none", "made", "empty", "idle"].includes(x.s.s) && !x.s.after), n = Quick.count(quick);
    const says = [off && t("sw.off_here", { n: off }), todo && t("today.n_todo", { n: todo }), n && t("qk.card", { x: n }), has("look", "gone", "word", "stopped", "lost") && t("today.look_some"), has("never", "changed", "stale", "unknown") && t("ln.never"),
      fine && !n && t(on.every(x => x.s.s === "empty") ? "ln.empty" : on.some(x => x.s.s === "made") && !on.some(x => x.s.s === "none") ? "ln.through0" : "ln.none")].filter(Boolean);
    const after = on.find(x => x.s.after)?.s.after;
    return { text: says.length ? says.map((s, i) => (i ? s.charAt(0).toLowerCase() + s.slice(1) : s)).join(comma()) : after ? t("today.later", { a: after }) : t("ln.unknown"), some: todo > 0 || !!n, bad: has("look", "gone", "word", "stopped", "lost") };
  },
};
