"use strict";
// In which order Sync does its work: the steps, the lines of a list, and whether all
// of one folder comes before the next. Whatever is moved, only the time of it
// changes; what can't pass what is the server's word (today.py: must), and it asks
// that again. A thing is moved with the pointer, with its two arrows, or with Alt and
// the arrow keys. The steps file and the lists are never written.
const Order = {
  moving: false,                                              // the steps stand as a list that can be moved
  next: new Map(),                                            // of what is on its way to the server: {what: its keys}, so that a quick second move goes on from there
  held: null, late: false,                                    // what the pointer holds; the page has something new to draw meanwhile

  NONE: { steps: { must: [], hand: false }, lines: [], folders: { on: false, why: "", must: [], keys: [], hand: false }, mark: null, file: false },
  get o() { return Today.s?.order || this.NONE; },
  // true: the server has taken it.
  send: b => attempt(async () => { Today.set(await post("order", b)); return true; })(),

  // One kind of thing that stands in an order: {keys: all of them as they are now, must, label, put}.
  of(kind, name = "") { const c = this.now(kind, name); return { ...c, id: kind + "|" + name, keys: this.next.get(kind + "|" + name) || c.keys }; },
  now(kind, name) {
    const s = Today.s, o = this.o;
    if (kind === "steps") return { keys: s.steps, must: o.steps.must, label: k => k, put: order => this.send({ of: kind, order }) };
    if (kind === "places") return { keys: o.folders.keys, must: o.folders.must, label: k => s.folders[o.folders.keys.indexOf(k)]?.name || k, put: order => this.send({ of: kind, order }) };
    const p = Today.by.get(name);
    return { keys: p ? Lines.of(p).map(x => x.key) : [], must: o.line_must?.[name] || [], label: k => Lines.titled(name, k), put: order => this.send({ of: "lines", name, order }) };
  },
  // Why this order can't be, in one sentence; "" when it can.
  no(c, keys) {
    const at = new Map(keys.map((k, i) => [k, i])), m = c.must.find(([a, b]) => at.has(a) && at.has(b) && at.get(a) > at.get(b));
    if (!m) return "";
    const [a, b] = [c.label(m[0]), c.label(m[1])];
    if (m.length < 5) return t("or.why." + m[2], { a, b, c: m[3] });
    return m[4] === "through" ? t("or.why.through", { a, b, c: m[5] }) : t("or.no_place", { a, b, p: m[2], q: m[3] });
  },
  // All keys with this one before or behind another.
  moved(keys, k, to, behind) { const out = keys.filter(x => x !== k); out.splice(out.indexOf(to) + (behind ? 1 : 0), 0, k); return out; },
  async put(c, k, want) {
    const why = this.no(c, want);
    if (why) return toast(why);
    if (want.every((x, i) => x === c.keys[i])) return;
    const inside = () => document.activeElement?.closest?.("[data-mv]")?.dataset.mv === k, was = document.activeElement?.className, on = this.next.has(c.id);
    this.next.set(c.id, want);
    if (on) return;                                           // one is on its way: this one goes when that is there
    let sent, ok;
    try { do ok = await c.put(sent = want = this.next.get(c.id)); while (ok && this.next.get(c.id) !== sent); } finally { this.next.delete(c.id); }
    if (!ok) return;                                          // (the page has said why)
    if (!inside()) $$("[data-mv]").find(e => e.dataset.mv === k)?.querySelector(was && /\b(up|down)\b/.test(was) ? "." + /\b(up|down)\b/.exec(was)[0] + ":not(:disabled)" : ".grip")?.focus();
    this.say(t("or.now", { a: c.label(k), i: want.indexOf(k) + 1, n: want.length }));
  },
  // Said aloud, and seen by nobody.
  say(text) {
    const e = this.live ??= document.body.appendChild(el("p", { class: "aloud", role: "status", id: "or-live" }));
    e.textContent = ""; e.textContent = text;
  },

  // One place up or down, among those that can be seen.
  step(li, kind, name, d, far = false) {
    const all = new Set(this.items(li).map(e => e.dataset.mv)), c = this.of(kind, name), seen = c.keys.filter(k => all.has(k)), k = li.dataset.mv, to = far ? seen.filter(x => x !== k).at(d < 0 ? 0 : -1) : seen[seen.indexOf(k) + d];
    if (to && to !== k && !Switch.locked) this.put(c, k, this.moved(c.keys, k, to, d > 0));
  },
  items: li => [...li.parentNode.children].filter(e => e.dataset.mv),
  key(e, kind, name = "") {
    const li = e.target.closest?.("[data-mv]"), d = { ArrowUp: -1, ArrowDown: 1, Home: -1, End: 1 }[e.key];
    if (!e.altKey || !d || !li) return false;
    e.preventDefault(); e.stopPropagation();
    this.step(li, kind, name, d, e.key === "Home" || e.key === "End");
    return true;
  },

  // --- the pointer

  grip(kind, name, label, tab = 0) {
    const b = el("button", { class: "grip", tabindex: tab, "data-tip": "or.tip", "aria-label": t("or.move", { a: label }), "aria-keyshortcuts": "Alt+ArrowUp Alt+ArrowDown Alt+Home Alt+End", disabled: Switch.locked, onpointerdown: e => this.take(e, kind, name) });
    b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01"/></svg>';
    return b;
  },
  take(e, kind, name) {
    const li = e.target.closest("[data-mv]");
    if (e.button || Switch.locked || this.held || !li) return;
    e.preventDefault();
    const b = e.target.closest(".grip"), c = this.of(kind, name), h = this.held = { li, c, k: li.dataset.mv, y: e.clientY, want: null, why: "", id: e.pointerId, b, box: $("#td") };
    b.focus({ preventScroll: true });
    b.setPointerCapture(e.pointerId);
    li.dataset.held = "";
    h.move = e => { h.y = e.clientY; this.over(); };
    h.drop = () => this.end(true); h.stop = () => this.end(false);
    h.esc = e => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); this.end(false); } };
    b.addEventListener("pointermove", h.move); b.addEventListener("pointerup", h.drop); b.addEventListener("pointercancel", h.stop); addEventListener("keydown", h.esc, true);
    h.timer = setInterval(() => {                             // near the edge the page goes along
      const r = h.box.getBoundingClientRect(), d = h.y < r.top + 40 ? -Math.min(70, 8 + (r.top + 40 - h.y)) : h.y > r.bottom - 40 ? Math.min(70, 8 + (h.y - r.bottom + 40)) : 0;      // the further, the faster
      if (d) { h.box.scrollTop += d; this.over(); }
    }, 30);
  },
  over() {
    const h = this.held, rest = this.items(h.li).filter(e => e !== h.li), at = rest.findIndex(e => { const r = e.getBoundingClientRect(); return h.y < r.top + r.height / 2; });
    const to = at < 0 ? rest.at(-1) : rest[at];
    for (const e of $$("[data-drop]")) delete e.dataset.drop;
    if (!to) return;
    h.want = this.moved(h.c.keys, h.k, to.dataset.mv, at < 0);
    h.why = this.no(h.c, h.want);
    if (h.want.every((k, i) => k === h.c.keys[i])) h.want = null;
    else to.dataset.drop = (at < 0 ? "behind" : "before") + (h.why ? " no" : "");
    const says = this.tip ??= document.body.appendChild(el("p", { id: "or-tip", hidden: true })), r = h.li.getBoundingClientRect();
    says.hidden = !h.want || !h.why; put(says, h.why);
    if (!says.hidden) { says.style.left = Math.max(8, Math.min(r.left + 44, innerWidth - says.offsetWidth - 8)) + "px"; says.style.top = Math.min(innerHeight - says.offsetHeight - 8, h.y + 18) + "px"; }
  },
  end(drop) {
    const h = this.held;
    if (!h) return;
    clearInterval(h.timer);
    h.b.removeEventListener("pointermove", h.move); h.b.removeEventListener("pointerup", h.drop); h.b.removeEventListener("pointercancel", h.stop); removeEventListener("keydown", h.esc, true);
    if (h.b.hasPointerCapture?.(h.id)) h.b.releasePointerCapture(h.id);
    this.held = null; delete h.li.dataset.held;
    for (const e of $$("[data-drop]")) delete e.dataset.drop;
    if (this.tip) this.tip.hidden = true;
    if (this.late) { this.late = false; Today.render(); }
    if (drop && h.want) this.put(h.c, h.k, h.want);
  },

  // --- above the cards: what can be chosen, and the way back

  // Can any two that stand beside each other change places?
  get movable() { const c = this.of("steps"); return !!Today.s.order && c.keys.some((k, i) => i && !this.no(c, this.moved(c.keys, k, c.keys[i - 1], false))); },
  bar(folders) {
    if (Now.shown) return null;
    const o = this.o, back = (what, key) => el("button", { class: "link", "data-back": what, disabled: Switch.locked, onclick: () => this.send({ of: what }) }, t(key));
    if (!folders) {
      if (!this.movable && !o.steps.hand) { this.moving = false; return null; }
      return el("div", { class: "turn" }, o.steps.hand && el("span", { class: "sub" }, t("or.hand")), o.steps.hand && back("steps", o.file ? "or.back_file" : "or.back"),
        el("button", { class: "link", id: "or-steps", "aria-expanded": this.moving, onclick: () => { this.moving = !this.moving; Today.render(); $(this.moving ? ".turns .grip" : "#or-steps")?.focus(); } }, t(this.moving ? "or.ready" : "or.change")));
    }
    const f = o.folders;
    if (Today.s.steps.length < 2) return null;
    return el("div", { class: "turn" }, el("span", { class: "sub", id: "or-run" }, t("or.run")), el("div", { class: "seg", role: "radiogroup", "aria-labelledby": "or-run" }, [false, true].map(v => el("button", { class: v === f.on ? "on" : "", role: "radio", "aria-checked": v === f.on ? "true" : "false", "data-by": v ? "folder" : "step", disabled: Switch.locked || v && !!f.why, onclick: () => v !== f.on && this.send({ of: "by_folder", on: v }) }, t(v ? "or.by_folder" : "or.by_step")))),
      f.on && f.hand && back("places", "or.back"));
  },
  // Beneath it, in the view by folder: what that means.
  means(folders) {
    const f = this.o.folders, names = (Today.s.folders || []).map(x => x.name), by = [...new Set(Today.s.presets.filter(p => Today.s.steps.includes(p.name) && p.first).map(p => p.first))];
    return !folders || Now.shown || Today.s.steps.length < 2 ? null : f.why ? el("p", { class: "note" }, t(f.why === "sw.old" ? "or.old" : f.why)) : f.on ? el("p", { class: "note" }, [t("or.means", { a: names[0], b: names[1] }), t(names.length > 8 ? "or.costs_many" : "or.costs", { n: names.length }), by.length && t("or.first_folders", { a: listed(by) })].filter(Boolean).join(gap())) : null;
  },
  // Beside the button that runs, whatever view is open.
  note(names) { const l = this.tour(names); return l.length ? el("p", { class: "sub", id: "or-note" }, t("or.tour", { a: this.then(l) })) : null; },
  then: l => { const a = l.map(f => f.name); return a.slice(0, 6).join(t("or.then")) + (a.length > 6 ? t("or.then") + "…" : ""); },
  // The folders one after the other, as the server will go (today.py: tour); [] when it goes step by step.
  tour(names) {
    if (!this.o.folders.on) return [];
    const on = new Map(names.map(n => Today.by.get(n)).filter(Boolean).map(p => [p.name, new Set(Lines.of(p).filter(x => !x.off).map(x => x.key))]));
    const l = Today.s.folders.filter(f => f.lines.some(([n, k]) => on.get(n)?.has(k)));
    return l.length > 1 && [...on.values()].filter(x => x.size).length > 1 ? l : [];
  },

  // --- the steps as a list

  arrows: (li, kind, i, n) => [["up", -1, "M6 15l6-6 6 6"], ["down", 1, "M6 9l6 6 6-6"]].map(([cls, d, path]) => {
    const b = el("button", { class: "ico " + cls, "aria-label": t("or." + cls, { a: li.label }), "data-tip": d < 0 ? "or.tip_up" : "or.tip_down", disabled: Switch.locked || (d < 0 ? !i : i === n - 1), onclick: e => Order.step(e.target.closest("[data-mv]"), kind, "", d) });
    b.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`;
    return b;
  }),
  list() {
    const c = this.of("steps"), n = c.keys.length;
    return el("section", { class: "fcard", id: "or-list" }, el("p", { class: "note" }, t("or.how")),
      el("ol", { class: "turns", onkeydown: e => this.key(e, "steps") }, c.keys.map((k, i) => {
        const p = Today.by.get(k), needs = c.must.filter(m => m[1] === k);
        return el("li", { "data-mv": k }, this.grip("steps", "", k), el("b", { class: "nr" }, num(i + 1)), el("div", {}, el("b", {}, k), " ", el("span", {}, upper(Today.what(p))),
          needs.map(m => el("small", {}, t("or.why." + m[2], { a: m[0], b: m[1], c: m[3] }))), p.first && el("small", {}, t("or.first", { a: p.first }))), this.arrows({ label: k }, "steps", i, n));
      })),
      this.o.file ? el("p", { class: "safe" }, t("or.file_stays")) : null, el("button", { class: "plain", id: "or-ready", onclick: () => { this.moving = false; Today.render(); $("#or-steps")?.focus(); } }, t("or.ready")));
  },
};
