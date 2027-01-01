"use strict";
// Bringing the library up to date: the question before it, the run, and what
// came of it. Everything shown is the server's word (routine.py); nothing here
// decides what runs. The page only names the steps and the recipes it showed.
const Go = {
  asked: null, seen: 0,
  // A yes to many JXLs being replaced: {preset: what it was said to}. It is to that number: another one is asked anew.
  sure: new Map(), sign: p => [p.most.n, p.most.of, p.most.by, p.switches].join("|"), said(p) { return this.sure.get(p.name) === this.sign(p); },

  get s() { return Today.s; },
  get r() { return this.s?.routine; },
  get writes() { return !!(this.s?.busy && this.r && !this.r.dry); },
  steps() { return this.s.steps.map(n => Today.by.get(n)).filter(Boolean); },

  // Why these can't start yet: the first reason of each. One that is off as a
  // whole is not asked for anything.
  blocked(ps) {
    return ps.filter(p => !p.all_off).map(p => ({ p, why: p.why.length ? "why" : this.s.switches?.problem ? "unread" : Switch.old && (p.off || Switch.kept(p).length) ? "old" : p.asks ? "asks" : !p.counted ? "never" : p.again ? "changed" : p.uncounted ? "uncounted" : p.unseen?.length ? "unseen" : "" })).filter(b => b.why);
  },
  // Those that do not start while the others go: where one of them would replace a JXL there is one that was not made
  // here (whose.py), or it is made from what such a one makes. {preset: "" or what it waits for}
  holds(ps) {
    const out = new Map();
    for (const p of ps) { const a = p.after.find(a => out.has(a)); if (p.theirs || a) out.set(p.name, p.theirs ? "" : a); }
    return out;
  },
  goes(ps) { const on = ps.filter(p => !p.all_off), held = this.holds(on); return on.filter(p => !held.has(p.name)); },
  // What to do about it, in one sentence, and the way to the file.
  theirs: (name, x) => el("div", { class: "note mine theirs", "data-theirs": name }, el("p", {}, el("b", {}, name), " ", t("theirs.not"), gap(), x.unread ? t("theirs.unread", { a: x.unread }) : t("theirs.why", { n: x.n, a: listed(x.names.concat(x.n > x.names.length ? ["…"] : [])) })),
    el("button", { class: "link", onclick: reveal("theirs", { name }) }, t(x.unread ? "theirs.show_folder" : "theirs.show"))),
  // switched: the switches this very question has turned on: "Not now" takes those back, and no others.
  open(names, switched = 0) { this.asked = this.s.steps.filter(n => names.includes(n));      // (in the order in which they run)
    this.switched = switched; this.sure.clear(); Tag.yes = ""; this.seen = this.r?.at || 0; Events.ask(); Today.render(); $("#go-not")?.focus();
    // A double click on "Bring up to date" must not answer the question it opens.
    this.early = true; setTimeout(() => { this.early = false; const b = $("#go-start"); if (b) b.disabled = Convert.busy || Quick.on || Events.waits || $$("[data-sure]").some(x => !x.checked); }, 900); },

  // Stop, and beside it, once that was pressed, "Stop now": another button that
  // sleeps for a moment, so a double click or a held key never reaches it.
  stops(id, send, on, killed, key = "today.stop", cls = "plain") {
    if (!on) this.stopSeen = 0; else if (!this.stopSeen) { this.stopSeen = Date.now(); setTimeout(() => Today.render(), 950); }
    const press = what => attempt(async () => Today.set(await post(send, { do: what })));
    return [el("button", { class: cls, id, disabled: on, onclick: press(id === "other-stop" ? "stop_other" : "stop") }, t(on ? "today.stopping" : key)),
      on && el("button", { class: cls, id: id + "-now", disabled: killed || Date.now() - this.stopSeen < 900, onclick: press(id === "other-stop" ? "stop_other_now" : "stop_now") }, t("today.stop_now"))];
  },

  // --- above the presets: what the user should know or answer first

  notices() {
    const s = this.s, out = [], box = (cls, ...k) => el("section", { class: "notice " + cls }, ...k), links = (...k) => el("div", { class: "links" }, ...k);
    if (s.other) { const n = s.other.now; out.push(box("mine", el("h2", {}, t(s.other.dry ? "other.look" : "other.title")), n?.name && el("p", {}, [n.place, n.name, n.row && t("today.row", { i: n.row, n: n.rows })].filter(Boolean).join(comma())), s.other.stopping && el("p", {}, t("other.finishing")),
      s.other.steps && !s.other.killed && links(this.stops("other-stop", "routine", !!s.other.stopping, false, "other.stop", "link")))); }
    if (s.switches?.problem) out.push(box("bad", el("h2", {}, t("sw.unread")), el("p", {}, t("sw.unread_sub")), el("div", { class: "row" }, el("button", { class: "plain", id: "sw-reset", disabled: s.busy, onclick: Switch.send({ do: "reset" }) }, t("sw.reset")), el("button", { class: "plain", onclick: refresh }, t("today.again")))));
    if (s.gaps.length) out.push(box("mine", el("h2", {}, t("gap.title")), this.gaps(s.gaps)));
    if (s.cut && !s.busy && !this.r) out.push(this.cutNote(box, links));
    if (s.steps_problem) out.push(box("bad", el("h2", {}, t("steps.bad")), el("p", {}, t("steps.line", { n: s.steps_problem.line || 1, x: t(s.steps_problem.key, { a: s.steps_problem.what, b: s.steps_problem.with }) })), links(el("button", { class: "link", onclick: reveal("toolkit") }, t("steps.open")), el("button", { class: "link", onclick: reveal("example") }, t("steps.show")))));
    for (const p of s.programs.filter(p => !p.allowed)) out.push(this.permission(p, box, links));
    out.push(...Make.halves());
    const trouble = Make.trouble();
    if (trouble) out.push(trouble);
    if (s.notes_bad) out.push(box("bad", el("h2", {}, t("mk.notes_bad")), el("p", {}, t("mk.notes_bad_sub"))));
    // Not a word of files to somebody who uses the scripts of this program.
    if (!s.steps.length && !s.steps_problem) out.push(box("", el("h2", {}, t("steps.how_title")), el("p", {}, t("steps.how")), !s.own && el("p", {}, t("steps.how_file", { a: s.folder })), !s.own && links(el("button", { class: "link", id: "example", onclick: reveal("example") }, t("steps.show")), el("button", { class: "link", onclick: reveal("toolkit") }, t("steps.open")))));
    if (!s.busy) out.push(links(Make.more()));
    return out;
  },
  gaps: list => list.map(g => el("p", {}, t("gap.line", { x: listed(g.names), a: g.from, b: g.to }))),
  cutNote(box, links) {
    const c = this.s.cut;
    return box("mine", el("h2", {}, t("cut.title")), el("p", {}, (c.place ? t("or.cut_in", { p: c.place, a: c.name, d: when(c.at) }) : t(c.row ? "cut.where" : "cut.where0", { a: c.name, i: c.row, n: c.rows, d: when(c.at) })) + gap() + t(c.restart ? "cut.sub_power" : "cut.sub")),
      c.restart && el("p", {}, t("cut.power0")), c.log && links(el("button", { class: "link", onclick: reveal("cut") }, t("res.log"))));
  },
  permission(p, box, links) {
    const say = { a: p.name, s: listed(p.steps) };
    return box(p.problem ? "bad" : "mine", el("p", {}, p.problem ? t(p.problem) : t(p.changed ? "ask.first_changed" : "ask.first", say)),
      !p.problem && el("div", { class: "row" }, el("button", { class: "plain", id: "first-show", onclick: reveal("first", { name: p.name }) }, t("ask.show")),
        el("button", { class: "plain", id: "first-allow", disabled: this.s.busy, onclick: attempt(async () => Today.set(await post("allow", { name: p.name, sha: p.sha }))) }, t("ask.allow"))));
  },

  // --- the panel, when it is not a preset's: true when it was drawn here

  panel(box) {
    const r = this.r;
    if (this.writes) { this.asked = null; r.asks ? Tag.asks(box, r) : this.running(box, r); return true; }
    if (r && !r.dry && r.done && r.at !== this.seen) { this.ended(box, r); return true; }
    if (this.asked && !this.s.busy) { const ps = this.asked.map(n => Today.by.get(n)).filter(Boolean); if (ps.length) { this.question(box, ps); return true; } }
    this.asked = this.s.busy ? this.asked : null;
    return false;
  },

  question(box, ps) {
    const all = ps, sure = this.sure;
    const on = all.filter(p => !p.all_off), held = this.holds(on);
    ps = on.filter(p => !held.has(p.name));
    const told = s => s?.total && !s.ran && !s.stale && !s.changed, makes = p => { const r = this.s.results[p.name]; return !told(r) || r.total.todo > 0; };
    const one = all.length === 1, bad = this.blocked(ps), never = bad.filter(b => b.why === "never"), names = ps.map(p => p.name), notes = [], many = ps.filter(p => p.most && !p.again && !p.uncounted), look = ps.reduce((a, p) => { const r = this.s.results[p.name]; return a + (r && !r.ran ? r.spent : 0); }, 0);
    const line = p => {
      const r = this.s.results[p.name], n = r?.total && (r.total.todo || r.total.over), from = p.after.filter(a => names.includes(a)), says = [];
      if (p.first) says.push(t("go.first", { a: p.first }));
      if (p.uncounted) says.push(t(r.total ? "go.uncounted_part" : "go.uncounted", { d: when(r.at) }));
      else if (r && !r.changed && !(p.first && r.ran)) says.push(r.ran || r.stale ? t("go.since", { d: when(r.at) }) : n && this.s.switches?.can ? t("go.count_is", { x: [r.total.todo > r.total.over && t("ln.new", { n: r.total.todo - r.total.over }), r.total.over && t("go.count_over", { n: r.total.over })].filter(Boolean).join(comma()), d: when(r.at) }) : t(n ? "go.counted" : "go.counted0", { n, d: when(r.at) }));
      if (Quick.hit(p)) says.push(t("qk.asked", { x: Quick.count(Quick.hit(p)), d: when(this.s.quick.answer.at) }));
      if (from.length) { const x = t("go.follows", { a: listed(from) }); says.push(says.length ? t("go.also", { x }) : x); }
      return el("li", {}, el("b", {}, p.name), el("span", {}, says.join(comma())));
    };
    for (const p of ps) {
      const r = this.s.results[p.name], n = r?.total && !r.ran && !r.changed ? r.total.todo || r.total.over : 0;
      if (n > 20 && n > r.total.same && !many.includes(p) && !this.fresh(p)) notes.push(el("p", { class: "note mine" }, t(r.new_recipe ? "go.most_recipe" : "go.most", { a: p.name, n })));
      if (r?.left_out?.length && !r.changed) notes.push(el("p", { class: "note mine" }, p.name + ": " + t("go.part", { a: Today.names(r) })));
    }
    for (const p of bad.length ? [] : ps.filter(p => p.changes.length)) notes.push(el("p", { class: "note mine" }, t("go.soft", { a: p.name, x: this.diffs(p.changes) })));
    for (const g of this.s.gaps.filter(g => names.includes(g.to))) notes.push(el("div", { class: "note mine" }, this.gaps([g])));
    for (const w of Switch.warns(this.s.warns, names)) notes.push(el("p", { class: "note mine" }, w));
    const still = on.filter(p => held.has(p.name)).map(p => (p.theirs ? this.theirs(p.name, p.theirs) : el("p", { class: "note mine" }, t("theirs.after", { a: p.name, b: held.get(p.name) })))), look0 = bad.length || !ps.length;
    const paced = ps.find(p => p.pace), waits = () => Convert.busy || Quick.on || this.early || Events.waits || many.some(p => !this.said(p));
    // How many are replaced is known from a look of 3.0.0 on, as of that look: not what an earlier step of
    // this run brings, nor what was exported again since, but for what the quick look has seen of it.
    // Where a preset keeps the older JXL of a JPEG exported again apart, that is said, and it replaces none.
    const apart = ps.filter(p => p.apart), crowd = apart.filter(p => p.swaps.n > 9 && p.swaps.n * 2 > p.swaps.of), kept = apart.reduce((a, p) => a + (crowd.includes(p) ? 0 : p.swaps.n), 0), swap = ps.filter(p => !p.apart);
    const over = swap.reduce((a, p) => a + p.swaps.n, 0), at = when(Math.min(...ps.map(p => this.s.results[p.name]?.at || Infinity))), exact = !ps.some(p => p.swaps.seen) && this.s.switches?.can && ps.every(p => told(this.s.results[p.name]) && (this.fresh(p) || !p.first && !p.after.some(a => names.includes(a) && makes(Today.by.get(a)))));
    // With a yes to the mark that count is not all of it (Tag.question says how many more).
    const says = Tag.redo(names) ? "go.replaces" : null;
    // A packed JPEG is never replaced, also when the JPEG was exported again: then it is named as needing a look.
    const packs = !over && swap.every(p => p.made && p.how === "transcode_lossless");
    const mostSays = p => t(p.most.by ? "go.replace_by" : p.most.n === p.most.of ? "go.replace_all" : "go.replace_most", { a: p.name, b: p.most.by, n: p.most.n, m: num(p.most.of) });
    const most = bad.length ? [] : many.map(p => el("label", { class: "note mine most" }, el("input", { type: "checkbox", "data-sure": p.name, checked: this.said(p), onchange: e => { e.target.checked ? sure.set(p.name, this.sign(p)) : sure.delete(p.name); $("#go-start").disabled = waits(); } }), el("i", { "aria-hidden": "true" }), el("span", {}, mostSays(p), gap(), el("b", {}, t("go.replace_sure")))));
    fill(box, el("div", { class: "scroll" }, el("h2", {}, t(one ? "go.title_one" : "go.title", { a: all[0].name })), Events.asked(), still, Switch.names(all.filter(p => p.off || p.all_off).map(p => { const us = Lines.of(p), off = us.filter(x => x.off); return { name: p.name, all: !p.to_come, n: us.length, src: off.map(x => x.src), because: off.filter(x => x.why).map(x => [x.src, x.why]) }; }), "sw.not_in"), ps.filter(p => p.lost).map(p => Switch.lost(p.name, p.lost)), Order.tour(names).length ? el("p", { class: "note", id: "go-tour" }, t("or.tour", { a: Order.then(Order.tour(names)) })) : null, look0 ? null : Tag.question(names), el("ul", { class: "steps" }, ps.map(line)),
      never.length > 1 && el("p", { class: "note mine" }, t("go.never_many", { a: listed(never.map(b => b.p.name)) })), bad.length && Quick.q?.answer ? el("p", { class: "safe" }, t("qk.not_enough")) : null,
      bad.filter(b => never.length < 2 || b.why !== "never").map(b => el("p", { class: "note mine" }, this.reason(b))), most, notes,
      !look0 && [apart.length ? el("p", { class: "safe strong", id: "go-apart" }, t(kept ? "go.apart_n" : "go.apart", { n: kept })) : null, crowd.map(p => el("p", { class: "note mine" }, t("go.apart_many", { a: p.name, n: p.swaps.n, m: num(p.swaps.of) }))), (swap.length || says) && el("p", { class: "safe strong", id: "go-replaces" }, Tag.honest(t(says || (packs ? "go.replaces_never" : exact ? (over ? "go.replaces_n" : "go.replaces_none") : over ? "go.replaces_least" : "go.replaces"), { n: over, d: at }), !!Tag.offer(names))), !exact && !over && !packs && el("p", { class: "safe" }, t("go.after")),
        el("p", { class: "safe" }, paced ? t("go.time", { a: paced.name, n: Math.round(paced.pace.rate), t: duration(paced.pace.check) }) : look ? t("go.time_first", { t: duration(look) }) : "")]),
      el("div", { class: "foot" }, look0 ? el("button", { class: "primary", id: "look-first", disabled: Convert.busy || Quick.on || bad.some(b => ["why", "asks", "unread", "old"].includes(b.why)), onclick: Today.look(on.map(p => p.name)) }, t(Quick.q?.answer ? "qk.full_now" : "today.look_all"))
        : el("button", { class: "primary", id: "go-start", disabled: waits(), onclick: attempt(async () => { const s = await post("routine", { steps: Object.fromEntries(all.map(p => [p.name, p.of])), order: Order.o.mark, ...Tag.send(names), held: all.filter(p => p.theirs).map(p => p.name), switches: Object.fromEntries(all.filter(p => p.switches).map(p => [p.name, p.switches])), sure: Object.fromEntries(many.filter(p => this.said(p)).map(p => [p.name, p.most.n])) }); this.asked = null; Today.set(s); }) }, t("go.start")),
        el("button", { class: "plain", id: "go-not", onclick: async () => { this.asked = null; this.switched && Switch.last?.id === this.switched ? await Switch.back() : Today.render(); } }, t("go.not_now"))));
  },
  // A routine made here whose one folder had no JXL at the count: whatever comes, none is replaced.
  fresh(p) { const n = this.s.results[p.name]?.total; return !!p.made && !!n && !n.over && !n.same && !n.err; },
  reason({ p, why }) {
    const gone = why === "changed" && p.changes.find(c => c.k === "gone");
    if (gone) return t("over.gone", { a: gone.a });
    if (why === "why") return p.name + ": " + t(p.why[0]);
    if (why === "asks") return p.name + ": " + t("today.asks.short", { a: p.asks });
    if (why === "never") return t("go.never", { a: p.name });
    if (why === "uncounted") return t("over.uncounted", { s: p.name });
    if (why === "unread") return t("over.lines_unread", { s: p.name });
    if (why === "old") return t("over.no_rows", { s: p.name });
    if (why === "unseen") return t("over.unseen", { s: p.name, a: Switch.some(p.unseen.map(src => Lines.called({ name: p.name, folder: src }))) });
    const recipe = p.changes.some(c => !["folders", "program", "tools", "settings", "release", "scripts", "disk", "other"].includes(c.k));
    if (p.changes.every(c => c.k === "disk")) return t("over.disk", { a: p.changes[0].b, b: p.changes[0].a });
    return t("go.changed", { a: p.name, x: this.diffs(p.changes) }) + gap() + t(!recipe ? "go.changed_other" : p.origin === "tiff" ? "go.changed_masters" : "go.changed_copies");
  },
  diffs: list => listed(list.map(c => { const v = x => (x == null || x === "" ? t("no") : typeof x === "number" ? dist(x) : String(x).replace(/^long:(\d+)$/, "$1 px")); return t("diff." + c.k, { a: v(c.a), b: v(c.b) }); })),

  // --- under way

  // The number, the bar and the time stand in the middle (now.js); here are the
  // details, and the way to stop.
  running(box, r) {
    const l = r.now, f = l?.folder ? tail(l.folder) : "", done = r.steps.filter(s => s.result);
    renew(box, el("div", { class: "scroll" }, el("h2", {}, t("run2.title")),
        el("div", { class: "doing" }, Now.each(r) && r.bar?.kind === "photos" && !r.bar.check && el("p", {}, t(r.bar.sure ? "run2.all" : "run2.all_least", { a: num(r.bar.a), n: r.bar.n })), l?.folder && el("p", { class: "sub out" }, l.folder), l?.need ? el("p", { class: "warn" }, t("today.needs", { n: l.need })) : null, el("p", { class: "sub", id: "look-for" }, Today.since())),
        r.tour && r.tour.i ? el("ul", { class: "steps", id: "run-tour" }, r.tour.folders.filter(f => f.state === "done").map(f => this.place(f, r))) : null,
        Tag.line(r), done.length ? el("ul", { class: "steps" }, done.map(s => this.line(s))) : null),
      el("div", { class: "foot" }, Pace.sync(r), this.stops("go-stop", "routine", r.stopping, r.killed),
        el("p", { class: "safe" }, t(r.stopping ? "run2.now_costs" : "run2.closed_ok"))));
  },

  // A folder whose steps are all through, when it goes folder by folder.
  place: (f, r) => el("li", { class: f.need || f.held.length ? "bad" : "" }, el("b", {}, f.name), el("span", {}, [f.good && (r.others?.length ? t("now.done") : t("or.folder_done")), f.todo && t("today.n_made", { n: f.todo }), ...Go.lacks(f)].filter(Boolean).map((x, i) => (i ? x : upper(x))).join(comma()))),
  // What of a folder that is done was not done: every step by its name.
  lacks: f => { const some = [f.need && t("today.needs", { n: f.need }), f.off.length && t("or.folder_off", { a: listed(f.off) }), f.held.length && t("or.folder_held", { a: listed(f.held) })].filter(Boolean); return some.length || f.good ? some : [t("today.look_some")]; },

  // --- one step, in one line. A tick only for what the server calls good.

  line(s, otherwise = t("end.not_run")) {
    const r = s.result;
    return el("li", { class: r && !this.fine(r) && !["good", "nothing", "some", "off", "left"].includes(r.say) ? "bad" : "" }, el("b", {}, r && this.fine(r) ? tick() : null, s.name), el("span", {}, r ? this.became(r, s.first) : otherwise),
      r?.noted?.length ? el("small", { class: "said" }, (r.rule ? [t("today.rule", { n: r.rule }) + ":", ...r.noted] : r.noted).join("\n")) : null, r?.left_out?.length ? el("small", {}, t("end.missing", { n: r.left_out.length, a: Today.names(r) }) + (r.left_out.some(x => ["killed", "failed", "", "interrupted"].includes(x.state)) ? gap() + t("end.killed") : "")) : null, r && this.counted(r, s.name).map(x => el("small", {}, x)), r?.slept > 300 && el("small", {}, t("end.slept", { t: duration(r.slept) })));
  },
  // What a run counted beside its table (summary.py: COUNTED). A look skips what the run would skip, and makes nothing again.
  counted(r, name) {
    const c = r.skip_same || 0, u = r.skip_untold || (c ? 0 : r.skip_moved || 0), n = (r.skip_moved || 0) - u;      // (each row of a list says its own: what is known of one is not known of the next)
    const link = x => (name ? [x, " ", Renamed.sync(name, r)] : x);              // (once, for both sentences; History takes the words alone)
    const look = r.ran === false ? ".look" : "";
    return [r.new_exports && t("today.new_exports" + look, { n: r.new_exports }), r.new_data && t("today.new_data", { n: r.new_data }), r.put_back && t("today.put_back" + look, { n: r.put_back }), r.ran !== false && r.unproven && t("today.unproven", { n: r.unproven }), n > 0 && (u > 0 ? x => x : link)(t("today.skip_moved", { n, c })), u > 0 && link(t("today.skip_moved_untold", { n: u })),
      r.skip_name && t("today.skip_name", { n: r.skip_name }), r.skip_unread && t("today.skip_unread", { n: r.skip_unread }), r.behind && t("today.behind", { n: r.behind }), r.links_untold && t("today.links_untold", { n: r.links_untold })].filter(Boolean);
  },
  fine: r => (r.say === "good" || r.say === "nothing") && !r.off && !r.dry && !r.lost,
  made: n => (n.over ? t(n.todo > 1 && n.over === 1 ? "today.n_made_over1" : "today.n_made_over", { n: n.todo, o: n.over }) : t("today.n_made", { n: n.todo })),
  became(r, first = "") {
    const n = r.total, stopped = r.state === "stopped", end = x => x + period();
    if (r.state === "off") return t("sw.step_off");
    if (r.state === "theirs" || r.state === "held") return end(t("today." + r.state));
    if (stopped) return n ? t("end.stopped_line", { x: this.made(n) }) : t("end.stopped_none");
    if (r.state === "nothing") return r.said?.[0]?.trim() || t("today.nothing.any");       // its program's own words
    if (!n) return t(r.say === "failed" ? "end.failed_line" : "today." + r.say, { a: first || "" });
    return [r.off && upper(t("sw.of", { a: Switch.of(r)[0], n: Switch.of(r)[1] })), n.todo ? this.made(n) : t(["good", "some", "left"].includes(r.say) ? "today.nothing_new" : "today.done_none"), n.same && t("today.n_same", { n: n.same }), n.err && t("today.needs", { n: n.err })].filter(Boolean).map(end).join(gap());
  },

  // --- the end

  // Every word says what this run did, and no more: a run of one step names it,
  // and what it did not touch is named under the title.
  title(r) {
    const done = r.steps.filter(s => s.result), names = list => listed(list.map(s => s.name)), has = (...say) => done.filter(s => say.includes(s.result.say));
    const programs = list => listed([...new Set(list.map(s => s.first).filter(Boolean))]), need = done.reduce((a, s) => a + (s.result.total?.err || 0), 0);
    const v = { h: new Date(r.at * 1000).toLocaleTimeString(locale(), { hour: "numeric", minute: "2-digit" }), s: names(r.steps), a: r.covers.length ? listed(r.covers) : t("end.photos", { p: programs(r.steps) }) };
    const off = has("refused", "first_failed", "first_late"), broken = has("failed"), stopped = done.find(s => s.result.state === "stopped"), next = r.steps.find(s => !s.result);
    switch (r.word) {
      case "good": return t(r.whole ? "end.good" : "end.good_one", v);
      case "some": return t("end.some", { a: num(Switch.sum(r).a), n: Switch.sum(r).n });
      case "left": if (done.some(s => s.result.rule)) return t("end.left_rule", { ...v, n: done.reduce((a, s) => a + (s.result.rule || 0), 0) });
        return t(r.whole ? "end.left" : "end.left_one", { ...v, p: programs(has("left")) });
      case "look": return need ? t("end.look", { n: need }) : t("end.look0");
      case "refused": return [off.length && t("end.refused", { a: names(off), n: off.length }), broken.length && t("end.failed", { a: names(broken), n: broken.length })].filter(Boolean).join(gap());
      case "theirs": return t("end.theirs", { a: names(has("theirs")) });
      case "cut": return t("end.cut", { a: names(has("cut")) });
      case "stopped": return !done.length ? t("end.stopped_before") : !stopped ? t("end.stopped_between", { a: next.name }) : t(r.killed ? "end.stopped_now" : "end.stopped", { a: stopped.name });
      case "over": return t(this.begun(r) ? "end.over" : "end.over_start");
      default: return t("end." + r.word);                   // gaps, part, off
    }
  },
  begun: r => r.steps.some(s => s.result || s.state !== "waiting"),

  ended(box, r) {
    const done = r.steps.filter(s => s.result), need = done.reduce((a, s) => a + (s.result.total?.err || 0), 0), others = r.others || [];
    const said = done.filter(s => s.result.said?.length && !["good", "some", "off", "left", "look", "part", "nothing"].includes(s.result.say) || s.result.first_said?.length);
    fill(box, el("div", { class: "scroll", id: "ended", "data-word": r.word }, el("h2", { class: "end " + r.word }, r.word === "good" ? tick() : null, this.title(r)), others.length && this.begun(r) ? el("p", { class: "sub", id: "end-others" }, t("end.only", { s: listed(r.steps.map(s => s.name)), o: listed(others), n: others.length })) : null, r.gaps.length ? el("div", { class: "note mine" }, this.gaps(r.gaps)) : null, this.begun(r) ? [Switch.names(r.off || [], "sw.left_out", "end-off"), (r.lost || []).map(x => Switch.lost(x.name, [x.gone, x.new], true)), Switch.warns(r.warns, null).map(w => el("p", { class: "note mine" }, w)), Switch.came(r.came)] : null, r.over && el("p", { class: "note mine" }, this.over(r.over, this.begun(r))), faulty(r.faulty), done.filter(s => s.result.theirs).map(s => this.theirs(s.name, s.result.theirs)),
        Tag.line(r), el("ul", { class: "steps" }, r.steps.map(s => this.line(s))), el("p", { class: "sub" }, t("end.took", { t: duration(r.spent) })),
        said.length ? el("details", { class: "names" }, el("summary", {}, t("res.details")), said.map(s => [el("h3", {}, s.name), s.result.why && el("p", {}, t(s.result.why)), el("p", { class: "out said" }, [...(s.result.first_said || []), ...(["good", "some", "off", "left", "look", "part", "nothing"].includes(s.result.say) ? [] : s.result.said || [])].join("\n"))])) : null,
        need ? el("p", {}, el("button", { class: "link", onclick: () => go("history") }, t("hist.title"))) : null),
      el("div", { class: "foot" }, el("button", { class: "plain", id: "end-close", onclick: () => { this.seen = r.at; Today.render(); } }, t("end.close"))));
  },
  over(o, begun) {
    const v = { a: Array.isArray(o.what) ? "" : o.what || "", s: o.step || "" };
    if (o.key === "over.others") return t(begun && o.step ? "over.others_before" : "over.others", v);
    if (o.key === "over.changed" && o.what.every(c => c.k === "disk")) return t("over.disk", { a: o.what[0].b, b: o.what[0].a });
    if (o.key === "over.changed") return t("over.changed", { ...v, x: this.diffs(o.what) });
    if (o.key === "over.unseen") return t(o.key, { ...v, a: Switch.some(o.what.map(src => Lines.called({ name: o.step, folder: src }))) });
    if (o.key === "over.most") return t(o.key, { ...v, n: o.what });
    if (o.key === "over.full") return t(o.key, v) + (o.replaced == null ? "" : gap() + t(o.replaced ? "over.full_n" : "over.full_none", { n: o.replaced }));
    return t(o.key, v) + (o.key === "over.kit" || o.key === "over.preset" ? gap() + t(o.why) : "");
  },
};
const reveal = (what, more = {}) => attempt(() => post("reveal", { what, ...more }));
