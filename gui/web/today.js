"use strict";
// Today: the presets of the user's own jxl-photo folder and what each would do
// now. The numbers are the toolkit's, from the preset's own dry run; nothing
// here adds them up. Bringing up to date is in routine.js.
const Today = {
  s: null, pick: "", chosen: false,                          // chosen: something on this page was pressed already

  get by() { return new Map((this.s?.presets || []).map(p => [p.name, p])); },
  get usable() { return this.s.presets.filter(p => !p.why.length && !p.asks && !p.all_off); },
  // Begun for a folder (gui/app.py: --page=sync): its card, or the page of a new routine filled in with it. The server
  // says so once it has read the presets; who has pressed something here meanwhile stays where they are.
  begun(at) {
    if (!at?.sure || this.told) return;
    this.told = true;
    if (at.gone) return void setTimeout(() => toast(Object.assign(new Error("err.gone"), { key: "err.gone", detail: at.folder })));
    if (this.chosen) return;
    if (at.pick) this.pick = at.pick; else if (Make.d) Make.open = true;
    if (App.screen === "today") this.render();
  },
  look: names => attempt(async () => { Go.asked = null; Go.seen = Go.r?.at || 0; Today.go = true; Today.set(await post("look", { names })); }),
  now(p) { return this.s.look?.name === p.name ? this.s.look : null; },

  set(s) {
    // The panel goes along with the looks, as long as the user stays on them.
    const was = this.s?.look?.name || this.last, now = s.look?.name;
    if (now && now !== was && (this.pick === was || this.go)) this.pick = now;
    this.go = false; this.last = s.busy ? now || was : "";
    this.s = s; this.at = Date.now();
    App.made = s.presets.length > 0 && s.presets.every(p => p.made);
    this.tab();
    if (App.screen === "today") this.render();
    runbar(); kitField(); Now.title();
  },

  // The first tab for whoever uses it; with nothing in it, it stands behind what one begins with. The folder lists come right after it.
  tab() {
    const b = $('#rail [data-go="today"]'), l = $('#rail [data-go="lists"]'), rail = b.parentNode, before = this.s.folder ? rail.firstElementChild : $('[data-go="history"]', rail);
    if (before !== b && l.nextElementSibling !== before) rail.insertBefore(b, before);
    if (b.nextElementSibling !== l) b.after(l);
  },

  render() {
    if (Order.held) { Order.late = true; return; }            // something is held with the pointer: what is new is drawn when it is let go
    const s = this.s, box = $("#td"), panel = $("#td-panel");
    Now.render();
    Lines.live || (Lines.shut = { at: 0, names: new Set() });
    if (s.problem) { panel.hidden = true; box.className = "none"; return fill(box, this.broken(s)); }
    if (Make.shown) { panel.hidden = true; box.className = ""; return fill(box, Make.page()); }
    if (s.error || !s.presets.length) {
      panel.hidden = true; box.className = "none";
      return fill(box, el("div", { class: "drop" }, s.reading ? el("p", { class: "note busy" }, el("i", { class: "spin" }), t("today.reading")) : [el("h1", {}, t(s.error ? "today.unread" : "today.none")), s.error && el("p", { class: "out" }, s.error), el("p", { class: "out" }, s.folder), el("div", { class: "row" }, el("button", { class: "plain", onclick: refresh }, t("today.again")), pickKit("plain", "today.other"))]));
    }
    if (!this.by.has(this.pick)) this.pick = s.presets[0].name;
    box.className = "";
    if (!this.top) { this.top = el("div", { id: "td-top" }); this.cards = el("div", { id: "td-cards" }); this.foot = el("div", { id: "td-foot" }); this.quick = el("div", { id: "td-quick" }); this.event = el("div", { id: "td-event" }); this.ways = el("div", { id: "td-ways" }); this.places = el("div", { id: "td-places" }); this.tag = el("div", { id: "td-tag" }); }
    if (this.cards.parentNode !== box) box.replaceChildren(this.top, this.quick, this.event, this.ways, this.tag, this.cards, this.places, this.foot);
    const again = s.busy || s.other ? renew : fill;          // while something goes on it is drawn again all the time: a button that is held down must stay
    again(this.top,
      !Now.shown && el("header", {}, el("div", {}, el("h1", {}, t("today.title")), App.made ? el("p", { class: "sub" }, t("mk.what")) : s.own ? el("p", { class: "sub" }, t(s.presets.every(p => p.made || p.ours) ? "ls.made_here" : "today.from_own")) : el("p", { class: "sub", title: s.folder }, t("today.from", { a: s.folder, v: s.version }))),
        el("button", { class: "link", onclick: refresh, disabled: s.busy || s.reading, "data-tip": "tip.today_refresh" }, t(s.reading ? "today.reading" : "today.refresh"))),
      Go.notices());
    fill(this.foot, !s.steps.length && el("p", { class: "note only" }, t("today.only_looks")), Switch.old && el("p", { class: "note only", id: "sw-old" }, t("sw.old", { v: s.version })));
    Quick.draw(this.quick); Events.draw(this.event); Tag.draw(this.tag);
    Lines.draw(this.cards);
    Folders.draw(this.ways, this.cards, this.places);
    panel.hidden = false;
    if (Go.panel(panel)) delete panel.dataset.of; else { this.panel(panel, this.by.get(this.pick)); panel.dataset.of = this.pick; }
  },

  broken(s) {
    return el("div", { class: "drop" }, el("h1", {}, t("today.kit_broken")),
      el("p", {}, t(s.problem)), el("p", { class: "out" }, s.file || s.folder), el("div", { class: "row" }, pickKit("primary", "today.choose"), s.file && el("button", { class: "plain", onclick: reveal("presets") }, t("mk.show_file")), el("button", { class: "plain", onclick: refresh }, t("today.again"))));
  },

  since() { const l = Go.writes ? Go.r : this.s.look; return l ? t("today.since", { t: duration(l.spent + (Date.now() - this.at) / 1000) }) : ""; },

  // One line for each chain: a preset and those that read what it makes.
  chains() {
    const out = [];
    for (const p of this.s.presets) {
      const c = out.find(c => p.after.includes(c.at(-1).name));
      c ? c.push(p) : out.push([p]);
    }
    return out;
  },

  // --- one preset, in plain words

  what(p) {
    const same = k => (new Set(p.rows.map(r => r[k])).size === 1 ? p.rows[0][k] : ""), r = { size: same("size"), icc: same("icc") }, d = p.distance == null ? "" : p.distance ? t("today.d", { d: dist(p.distance) }) : t("d.0").toLowerCase();
    const px = /^long:(\d+)/.exec(r.size || "");
    const says = p.origin === "tiff" ? [t(p.distance > MASTER ? "what.tiff_copies" : "what.masters"), d] : p.origin === "jpeg" && p.how === "transcode_lossless" ? [t("what.pack")] : p.origin === "jxl" && p.dest === "tiff" ? [t("what.tiff")] : p.origin === "jxl" ? [t("what.copies", { a: p.dest.toUpperCase(), icc: r.icc && r.icc !== "none" ? r.icc : "" }).replace(/(,|、| in)?[ \u200b]*$/, ""), px && t("what.px", { n: px[1] }), d] : [t("what.any", { a: p.origin.toUpperCase(), b: p.dest.toUpperCase() }), d];
    return says.filter(Boolean).join(comma());
  },
  way(p) {                                                    // TIFF16 → 16B_JXL, when every row says the same
    const inside = (path, m) => { const a = path.split("\\"), i = a.findLastIndex(x => x.toLowerCase() === m.toLowerCase()); return i >= 0 && a[i + 1] || ""; };
    const w = new Set(p.rows.map(r => (r.from && r.to ? `${r.from} → ${r.to}` : r.dst && r.marker && inside(r.dst, r.marker) ? `${inside(r.src, r.marker)} → ${inside(r.dst, r.marker)}` : "")));
    return w.size === 1 ? [...w][0] : "";
  },
  // Something still waits in a preset whose results this one reads.
  // Also when that one has nothing itself, and waits for another.
  waits(p, seen = new Set([p.name])) { return p.after.filter(a => { const q = this.by.get(a), r = this.s.results[a]; if (!q || seen.has(a) || q.all_off) return false; return this.waits(q, new Set([...seen, a])).length > 0 || !(["good", "some", "left", "nothing"].includes(r?.say) && !(!r.ran && (r.total?.todo || r.total?.over))); }); },
  // The main line of a result. Only "good" gets a tick: the server found that the
  // exit code, every folder and the total agree (summary.py), and only while no
  // line of the list is off or unknown to that result.
  line(r, wait, first = true) {
    const n = r.total, fine = r.say === "good" || r.say === "some", part = r.part && { a: r.part[0], n: r.part[1] }, tic = () => (r.say === "good" && !part && r.whole !== false ? tick() : null);
    if (fine && part && (r.ran || !(n?.todo || n?.over) && !r.stale && !wait)) return [t(r.ran && n?.todo ? "sw.up_to_date" : "sw.nothing_new", part)];
    if (r.say === "left" && (r.ran || !(n?.todo || n?.over))) return [t(r.rule ? (r.ran ? "today.left_rule" : "today.left_rule_look") : r.ran ? "today.left" : "today.left_look")];
    if (r.ran && n) return r.say === "good" ? [tic(), t(n.todo ? "today.up_to_date" : "today.nothing_new")] : r.say === "look" && n.todo ? [el("b", {}, num(n.todo)), " " + t("today.made", { n: n.todo })] : [t(r.say === "look" ? "today.done_none" : "today." + r.say)];
    if (r.say === "nothing" || r.say === "first_failed" || r.say === "first_late") return [r.say === "nothing" ? r.said?.[0]?.trim() || t("today.nothing.any") : t("today." + r.say, { a: this.programs(r) })];
    if (r.stale && !(n && (n.todo || n.over))) return [t("today.stale")];
    if (n && (n.todo || n.over)) return [el("b", {}, num(n.todo || n.over)), " " + t(n.todo ? "today.todo" : "today.over", { n: n.todo || n.over }), first && wait && t("today.and_after", { a: wait })];
    if (wait && (fine || r.say === "look" || r.say === "empty")) return [t("today.later", { a: wait })];
    return r.say === "good" ? [tic(), t("today.nothing_new")] : [t(r.ran && r.say === "failed" ? "end.failed_line" : "today." + r.say)];
  },
  programs: () => listed(Today.s.programs.map(p => p.name)),
  names: r => listed(r.left_out.slice(0, 5).map(x => `${x.src ? tail(x.src) : "#" + x.n} (${rowWord(x)})`).concat(r.left_out.length > 5 ? ["…"] : [])),
  missing: r => (r.left_out?.length ? t("today.left_out", { n: r.left_out.length, a: Today.names(r) }) : ""),

  card(p) {
    const s = this.s, wait = this.waits(p)[0], r = s.results[p.name], queued = s.waiting.includes(p.name), off = p.why.length > 0, n = r?.total, fast = off || p.all_off || Now.shown ? "" : Quick.card(p);     // what the dates say since then: never beside a tick
    const rt = s.busy ? Go.r : null, now = rt && rt.steps[rt.i].name === p.name && !rt.steps[rt.i].result, bar = now && rt.bar, on = Go.writes ? now : p.name === this.pick;      // while it runs, the frame is at the step at work
    // Its place in the run that is going on, or has just ended: a count from before says nothing about that.
    const mine = Go.writes || Now.ended ? Go.r.steps.find(x => x.name === p.name) : null, halted = mine && (mine.result ? mine.result.state === "stopped" : Now.ended);
    return el("button", { class: "preset" + (on ? " on" : "") + (off || p.all_off ? " off" : ""), "aria-pressed": on ? "true" : "false", "data-preset": p.name, onclick: () => { this.pick = p.name; if (!this.s.busy) { Go.asked = null; Go.seen = Go.r?.at || 0; } this.render(); } },
      el("span", { class: "id" }, el("b", {}, p.name), el("span", { class: "what" }, upper(this.what(p))), el("span", { class: "way" }, this.way(p)), !off && Said.short(p) && el("span", { class: "way besides" }, Said.short(p))),
      el("span", { class: "tells" }, off ? el("span", { class: "state" }, t(p.why[0] + ".short"))
        : now ? el("span", { class: "state at" }, t(rt.stopping ? "today.stopping" : !bar || bar.check ? "now.checking" : "now.at_work"), el("i", { class: "mini", "aria-hidden": "true" }, el("u", { style: `width:${(bar?.x || 0) * 100}%` })))
        : p.all_off ? el("span", { class: "state" }, t("ln.off"))
        : queued ? el("span", { class: "state" }, t("today.queued"))
        : halted ? el("span", { class: mine.result ? "warn" : "state" }, upper(mine.result ? Go.became(mine.result) : t("end.not_run")))
        : p.asks ? el("span", { class: "warn" }, t("today.asks.short", { a: p.asks }))
        : !r ? el("span", { class: "state" }, t("today.never"))
        : p.theirs ? [el("span", { class: "warn" }, this.held(p)), el("span", { class: "state" }, upper(when(r.at)))]
        : [el("span", { class: "count" + (n && (n.todo || n.over) ? "" : " zero") }, this.line(r, wait).filter(x => !fast || !x?.matches?.(".tick"))),
          r.say === "part" && !r.ran && n && (n.todo || n.over) ? el("span", { class: "warn" }, t("today.part")) : null,
          p.too && !r.ran ? el("span", { class: "warn" }, t("today.too.card", { n: p.too.n })) : null,
          r.noted?.length ? el("span", { class: "warn" }, r.rule ? t("today.rule", { n: r.rule }) : r.noted[0].trim()) : null,
          r.ran && n?.todo && ["good", "some", "left"].includes(r.say) ? el("span", { class: "way" }, Go.made(n)) : null,
          Exported.short(p, r) && el("span", { class: "warn" }, Exported.short(p, r)),
          n && n.err ? el("span", { class: "warn" }, t("today.err", { n: n.err })) : r.ran && n && r.say === "look" ? el("span", { class: "warn" }, t("today.look_some")) : null,
          el("span", { class: "state" }, upper(when(r.at)) + (p.again || r.changed ? " · " + t("today.changed.short") : r.stale ? " · " + t("today.stale.short") : ""))],
        fast && el("span", { class: "warn fast" }, fast)));
  },

  // One amber button: "Bring up to date" once every step has been counted as it
  // is now, "See what is new" before that.
  buttons(p) {
    const s = this.s, steps = Go.steps(), ready = Go.goes(steps).length > 0 && !Go.blocked(steps).length, off = Convert.busy || !!s.other || Quick.on;
    const look = Quick.choice(!ready, off);
    const all = steps.length ? el("button", { class: ready ? "primary" : "plain", id: "go-all", disabled: off || steps.every(p => p.all_off), onclick: () => Go.open(s.steps) }, t("go.all")) : null;
    // Of a routine made here all of it goes together, by its name.
    const names = p.made ? Make.all(p) : [p.name], a = p.made ? p.made.name : p.name, whole = names.length === s.presets.length && !!p.made;
    return [Switch.note(), Order.note(s.steps), ...(ready ? [all, look] : [look, all]), el("div", { class: "links only-one" },
      !whole && el("button", { class: "link", id: "look-one", disabled: !!p.why.length || !!p.asks || p.all_off || off, onclick: this.look(names) }, t("today.look_one", { a })),
      !whole && s.steps.includes(p.name) ? el("button", { class: "link", id: "go-one", disabled: off || p.all_off, onclick: () => Go.open(names) }, t("go.one", { a })) : null,
      p.made ? Make.forget(p) : Make.allow(p))];
  },

  held: p => (p.theirs.unread ? t("theirs.card_unread") : t("theirs.card", { n: p.theirs.n })),

  panel(box, p) {
    const s = this.s, r = s.results[p.name], now = this.now(p), waits = this.waits(p), rows = r && !r.changed && !now ? r.rows : [], notes = [];
    const n = r?.total, count = x => (x && x.todo != null ? [x.todo && t("today.n_todo", { n: x.todo }), x.over && t("today.n_over", { n: x.over }), x.same && t("today.n_same", { n: x.same }), x.err && t("today.n_err", { n: x.err })].filter(Boolean).concat(["ok", "failed"].includes(x.state) ? [] : [rowWord(x)]).join(comma()) || t("today.n_none") : x ? rowWord(x) : "");
    for (const w of p.why) notes.push(el("p", { class: "note bad" }, t(w) + (["today.why.flags", "today.why.script"].includes(w) ? " " + p.bad_flags.join(" ") : "")));
    notes.push(Said.preset(p));
    if (p.said) notes.push(el("p", { class: "note out" }, p.said));
    if (p.asks) notes.push(el("p", { class: "note mine" }, t("today.asks.short", { a: p.asks }) + period()));
    if (r?.ran && r.said?.length && r.why) notes.push(el("p", { class: "note bad" }, t(r.why)));
    if (r && !r.ran && !now && waits.length) notes.push(el("p", { class: "note" }, t("today.after", { a: listed(waits) })));
    if (p.theirs) notes.push(Go.theirs(p.name, p.theirs));
    if (p.too && !r?.ran) notes.push(el("p", { class: "note mine", id: "td-too" }, t("today.too", { n: p.too.n, a: madeIn(p.too) })));
    if (p.again) notes.push(el("p", { class: "note mine" }, Go.reason({ p, why: "changed" })));
    else if (r?.changed) notes.push(el("p", { class: "note" }, t("today.changed")));
    else if (r?.stale) notes.push(el("p", { class: "note" }, t("today.stale")));
    if (p.first) notes.push(el("p", { class: "note" }, t("today.list_first", { a: p.first })));
    else if (p.list?.by) notes.push(el("p", { class: "note" }, t("today.list_by", { a: p.list.by, d: when(p.list.at) })));
    for (const w of Switch.warns(s.warns, [p.name])) notes.push(el("p", { class: "note mine" }, w));
    const ready = Go.goes(Go.steps()).length && !s.busy && !Go.blocked(Go.steps()).length;
    (s.busy && box.dataset.of === p.name ? renew : fill)(box,
      el("div", { class: "scroll" },
        el("h2", {}, p.name), el("p", { class: "sub" }, ended(upper(this.what(p)))),
        now ? el("div", { class: "doing" }, now.folder && el("p", { class: "out" }, now.folder), now.found != null && el("p", { class: "sub" }, t("today.found", { n: now.found })), el("p", { class: "sub", id: "look-for" }, this.since()))
          : p.all_off ? el("p", { class: "big" }, t("ln.off")) : r ? [el("p", { class: "big" }, p.theirs ? this.held(p) : this.line(r, waits[0], false)),
            r.left_out?.length ? el("p", { class: "note bad" }, this.missing(r)) : null,
            r.ran ? n && (n.todo || n.same || n.err) && el("p", { class: "sub" }, Go.became(r, p.first)) : n && el("p", { class: "sub" }, [n.todo && n.over && t("today.n_over", { n: n.over }), n.same && t("today.n_same", { n: n.same }), n.err && t("today.n_err", { n: n.err })].filter(Boolean).join(comma())),
            Go.counted(r, p.name).map(x => el("p", { class: "sub" }, x)),
            el("p", { class: "sub" }, t(r.ran ? "today.ran" : p.uncounted ? "today.tried" : "today.counted", { d: when(r.at), t: duration(r.spent) })), r.first_said?.length ? el("p", { class: "out said" }, r.first_said.join("\n")) : null, r.said?.length && !r.first_said?.length ? el("p", { class: "out said" }, r.said.join("\n")) : null] : !p.why.length && el("p", { class: "note" }, t("today.never_sub")),
        !now && Exported.note(p, r), notes,
        !now && r?.items?.length ? Convert.list(t("today.items", { n: r.items.length }), r.items.map(i => ({ name: tail(i.file), folder: i.file.slice(0, -tail(i.file).length - 1), why: i.why, class: i.class, key: i.key })), x => t(x.key || "class." + x.class)) : null,
        !Lines.isOpen(p) && !p.made && el("h3", {}, t("today.folders", { n: Lines.many(p) && p.lines ? Lines.of(p).length : p.rows.length })),
        !Lines.isOpen(p) && !p.made && el("ul", { class: "rows" }, Lines.many(p) && p.lines ? Lines.of(p).slice(0, 300).map(x => el("li", { title: x.src }, ...(x.event ? [el("b", { class: "out" }, Lines.called({ name: p.name, folder: x.src })), el("small", {}, x.event)] : place(x.row)), el("span", {}, x.off ? t("ln.off") : Lines.words(x.s))))
          : p.rows.map((x, i) => el("li", { title: x.src }, ...place(x), el("span", {}, count(rows.find(y => y.n === i + 1)))))),
        p.made ? Make.places(p) : el("dl", { class: "recipe" }, [[t("today.list"), p.list ? p.list.name : t("today.one_folder")], p.list?.at && [t("today.list_at"), when(p.list.at)], [t("today.guard"), t(p.guard ? "today.on" : "today.off")]].filter(Boolean).map(([a, b]) => el("div", {}, el("dt", {}, a), el("dd", {}, b)))),
        Care.link(p),
        !p.why.length && el("p", { class: "safe" }, Tag.honest(t(p.apart ? "go.apart" : p.made?.task === "archive_jpeg" ? "mk.again_jpeg" : "today.replaces")))),
      el("div", { class: "foot" },
        s.busy ? Go.stops("look-stop", "look", !!Go.r?.stopping, !!Go.r?.killed)
          : this.buttons(p),
        !ready && el("p", { class: "safe" }, t("today.writes_nothing")),
        !now && r?.log && el("div", { class: "links" }, el("button", { class: "link", onclick: attempt(() => post("reveal", { what: "look", name: p.name })) }, t("res.log")))));
  },
};

// A folder of a list that gave no numbers: what became of it.
const rowWord = x => (!x.state || x.state === "ok" || x.state === "failed" ? t("row.no_count") : t("row." + x.state.replace(/ /g, "_")));
const tail = p => p.split(/[\\/]/).pop();
// A long path by its ends; a place under `base` by what is new in it.
function short(p, base = "") {
  if (base) { const a = p.split("\\"), b = base.split("\\"); let i = 0; while (i < a.length - 1 && a[i] === b[i]) i++; return a.slice(i).join("\\"); }
  const a = p.split("\\");
  return p.length < 44 || a.length < 5 ? p : [a[0], a[1], "…", ...a.slice(-3)].join("\\");
}
// A row of a list: its folder, and what goes where in it. Inside an export
// folder the event's name says more than the whole path.
function place(x) {
  const [a, i, , j] = marked(x);
  return [el("b", { class: "out" }, i > 1 && j > 0 ? a.slice(Math.max(1, i - 2), i).join("\\") : short(x.src)), el("small", {}, wayOf(x))];
}
// Its two paths in pieces, and where the marker stands in each.
function marked(x) {
  const at = a => (x.marker ? a.findLastIndex(y => y.toLowerCase() === x.marker.toLowerCase()) : -1), a = x.src.split("\\"), b = (x.dst || "").split("\\");
  return [a, at(a), b, at(b)];
}
function wayOf(x) {
  const [a, i, b, j] = marked(x);
  return x.from && x.to ? `${x.from} → ${x.to}` : i > 0 && j > 0 ? `${a.slice(i + 1).join("\\")} → ${b.slice(j + 1).join("\\")}` : x.dst ? "→ " + short(x.dst, x.src) : "";
}
const arrow = down => { const i = el("i", { class: "then" + (down ? " down" : ""), "aria-hidden": "true" }); i.innerHTML = '<svg viewBox="0 0 24 24"><path d="M4 12h15M14 7l5 5-5 5"/></svg>'; return i; };
const refresh = attempt(async () => Today.set(await post("today")));
const pickFolder = attempt(async () => { const r = await post("toolkit", { title: t("today.pick_title") }); if (!r.cancelled) { Today.set(r); if (App.screen !== "settings") go("today"); } });
const pickKit = (cls, key) => el("button", { class: cls, onclick: pickFolder }, t(key));
function kitField() {
  const f = Today.s?.own ? "" : Today.s?.folder;                 // (this program's own scripts were never chosen)
  $("#settings .kit .out").textContent = f || t("set.toolkit_none"); $("#kit-forget").hidden = !f; $("#kit-pick").textContent = t(f ? "set.toolkit_other" : "set.toolkit_pick"); about();
}
$("#kit-pick").addEventListener("click", pickFolder);
$("#kit-forget").addEventListener("click", attempt(async () => Today.set(await post("toolkit", { do: "forget" }))));

setInterval(() => { const p = $("#look-for"); if (p) p.textContent = Today.since(); }, 1000);

on("today", s => Today.set(s));
on("at", at => Today.begun(at));
$("#today").addEventListener("click", e => { if (e.target.closest("button")) Today.chosen = true; }, true);
page("today", {
  begin(state) { Make.s = state.make; Today.set(state.today); Today.begun(state.at); },
  show: () => Today.render(),
  words() { Today.render(); kitField(); },
});
