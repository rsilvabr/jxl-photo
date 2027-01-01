"use strict";
// Freeing space: which originals may leave the library, the press that sets
// them aside, and the way back. Every number is the server's (gui/aside.py): the
// page names a look and a folder by their numbers, never by a path. Nothing
// starts by itself, and what was ticked is not remembered. Deleting for good is the
// last step, and the only red button here: the person types how many, no key but
// a press on the button sends it, and leaving the page forgets the question.
const Aside = {
  s: null, leads: null, ticks: new Map(), sums: new Map(), open: new Set(), lists: new Map(), chosen: false,

  get job() { return this.s?.job; },
  get writes() { return !!this.job && !this.job.looks; },
  state: id => Aside.s?.folders.find(f => f.id === id)?.state,

  set(s) {
    const was = this.s;
    if (was && s.seq < was.seq) return;                      // the answer to a press, overtaken by the news of what came of it
    this.s = { ...was, ...s, at: Date.now() };
    if (this.s.look?.id !== was?.look?.id || this.s.erase?.id !== was?.erase?.id || this.s.end?.at !== was?.end?.at) for (const k of ["stay", "end", "kept"]) { this.open.delete(k); this.lists.delete(k); }
    if (this.s.erase?.id !== was?.erase?.id) $("#as-question")?.remove();        // another question: nothing typed for the last one stays
    for (const o of this.s.offers || []) { const now = JSON.stringify([o.kind, o.d, o.rows.map(r => r.src)]); if (this.sums.get(o.name) !== now) { this.sums.set(o.name, now); this.ticks.delete(o.name); } }      // its folders are others now
    // Somebody came from the end of a conversion: its folders are ticked, and no others.
    const to = this.leads && this.s.offers?.find(o => o.name === this.leads.name);
    if (to) {
      this.ticks.clear(); this.chosen = true;
      this.ticks.set(to.name, new Set(to.rows.flatMap((r, n) => (this.leads.src.includes(r.src) && !r.why ? [n] : []))));
      this.leads = null;
    }
    // One folder is ticked to begin with, never all of them.
    if (!this.chosen && this.s.offers?.length) {
      for (const o of this.s.offers) { const n = o.rows.findIndex(r => !r.why && !r.off); if (n >= 0) { this.ticks.set(o.name, new Set([n])); this.chosen = true; break; } }
    }
    const d = $('#rail [data-go="aside"] .dot'); d.hidden = !this.s.open && !this.s.folders.some(f => f.cut);
    if (App.screen === "aside") this.render();
    if (App.screen === "history" && !this.job && was?.job) History.render();
    runbar();
  },
  lead(to) { this.leads = to; if (this.s?.look) this.send({ do: "look_no" })(); go("aside"); },
  ask: attempt(async () => Aside.set(await post("aside", { do: "state" }))),
  // One press is one request: a second click, or the key once more, before the first is answered asks for nothing.
  send: b => attempt(async () => {
    const starts = ["look", "set", "back", "erase_look", "erase"].includes(b.do);
    if (starts && Aside.asking) return;
    Aside.asking ||= starts;
    try { Aside.set(await post("aside", b)); if (starts) $("#toast").hidden = true; } catch (e) { if (e.key === "aside.old_look" || e.key === "aside.changed") Aside.ask(); throw e; } finally { if (starts) Aside.asking = false; }
  }),

  // --- words

  many(kinds) { const l = ["tiff", "jpeg", "other"].filter(k => kinds?.[k]).map(k => t("aside.n." + k, { n: kinds[k] })); return listed(l); },
  why: k => t("aside.why." + k),
  // The words of an end are the server's (aside.py: tell), for the page, for a run that was cut and for History: e.head is
  // how it begins, e.says what became of all others. Here is only how each looks.
  UNSURE: ["untold", "unknown", "missing"],
  unsure: e => (e.says || []).some(([k]) => Aside.UNSURE.includes(k)),
  line(e, k, n) {
    const key = App.words[`aside.end.${k}_${e.do}`] ? `aside.end.${k}_${e.do}` : "aside.end." + k;
    return [el("p", { class: this.UNSURE.includes(k) ? "warn" : k === "stay" || k === "elsewhere" ? "" : "sub" }, t(key, { n })), k === "elsewhere" && el("ul", { class: "names" }, (e.places || []).map(p => el("li", { class: "out" }, p)))];
  },
  goes: o => [...(Aside.ticks.get(o.name) || [])].sort((a, b) => a - b),
  of() { return this.s.offers.map(o => ({ name: o.name, sum: o.sum, rows: this.goes(o) })).filter(x => x.rows.length); },
  // Is what is ticked what was looked at: the same presets as they were then, and the same folders of them?
  same(look) { const all = l => JSON.stringify(l.map(x => [x.name, x.sum, x.rows])); return all(look.of) === all(this.of()); },
  // Another tick: the look was at something else, and is forgotten, here and by the server.
  ticked() { if (this.s.look || this.s.dropped) { this.s.look = null; this.s.dropped = false; this.send({ do: "look_no" })(); } this.render(); },

  render() {
    const s = this.s, box = $("#as");
    this.now();
    if (!s) return;
    const head = !this.job && el("header", {}, el("div", {}, el("h1", {}, t("aside.title")), el("p", { class: "sub" }, t("aside.sub"))));
    const none = s.kit.why || (!s.kit.folder || s.kit.n === 0 && !s.kit.reading ? "aside.none" : s.offers && !s.offers.length && !s.kit.reading ? "aside.no_masters" : "");
    this.soon = Math.min(...s.folders.map(f => (f.state === "here" && f.opens > Date.now() / 1000 ? f.opens : Infinity)));      // then the page says something else
    if (s.erase && !this.job) {                              // one question, and nothing beside it
      renew(box, head, this.question(s.erase));
      if (this.asked !== s.erase.id) { this.asked = s.erase.id; $("#as-q").focus(); }      // who can't see it is told that it stands there; no key does anything on it
      return;
    }
    const had = document.activeElement;
    renew(box, head, this.cuts(), this.ended(),
      !this.job && (none ? [this.cannot(none), this.others()] : !s.offers?.length ? el("p", { class: "note busy" }, el("i", { class: "spin" }), t("today.reading")) : [this.which(), this.found()]), this.done());
    for (const i of $$("input[type=checkbox]", box)) i.checked = i.hasAttribute("checked");       // (a box somebody has pressed goes by itself, not by its attribute)
    if (document.activeElement !== had && box.contains(document.activeElement)) document.activeElement.blur();          // the button that had the keys is gone: no other one gets them
  },
  cannot: why => el("section", { class: "notice" + (why === "aside.none" ? "" : " mine"), id: "as-cannot" }, el("p", {}, t(why, { a: Aside.s.kit.version || "?", b: Aside.s.kit.mine })),
    ["aside.none", "aside.no_masters"].includes(why) && el("div", { class: "links" }, el("button", { class: "link", "data-go": "today" }, t("aside.to_sync")))),

  // --- which folders: one line for each preset, and behind it its folders

  which() {
    const s = this.s, look = s.look, same = look && this.same(look), some = this.of().length > 0;
    return el("section", { id: "as-which" }, el("div", { class: "rows" }, s.offers.map(o => this.offer(o)), this.others()),
      el("div", { class: "act" }, el("button", { class: same ? "plain" : "primary", id: "as-look", disabled: !some || Convert.busy || Today.s?.busy, onclick: () => this.send({ do: "look", of: this.of() })() }, t(look ? "aside.look_again" : "aside.look")),
        el("small", { id: "as-look-why" }, t(s.dropped ? "aside.dropped" : !some ? "aside.pick" : "aside.look_why"))));
  },
  // Those that would keep an original whole, and can't be used as they are: with the reason Sync gives.
  others() { return (this.s.others || []).map(o => el("div", { class: "offer other", "data-line": "x:" + o.name }, el("b", {}, [t("aside.kind." + o.kind), o.name].join("  ·  ")), el("small", {}, t(o.why)))); },
  offer(o) {
    const can = o.rows.map((r, n) => (r.why ? -1 : n)).filter(n => n >= 0), on = this.goes(o), one = o.rows.length === 1, key = "o:" + o.name, open = this.open.has(key) && !one;
    const all = can.filter(n => !o.rows[n].off), full = all.length > 0 && all.every(n => on.includes(n)), title = [t("aside.kind." + o.kind), o.made ? "" : o.name, o.d != null ? t("aside.d", { d: dist(o.d) }) : ""].filter(Boolean).join("  ·  ");
    const tick = n => { const x = new Set(on); x.has(n) ? x.delete(n) : x.add(n); this.ticks.set(o.name, x); this.ticked(); };
    // A folder that is off in Sync is ticked by its own box alone.
    const every = () => { this.ticks.set(o.name, new Set(full || !all.length ? [] : all)); this.ticked(); };
    const box = (checked, mixed, label, off, f, ...more) => el("label", { class: "tick-line" + (off ? " no" : "") }, el("input", { type: "checkbox", checked, disabled: off, "aria-label": label, "aria-checked": mixed ? "mixed" : checked, onchange: f }), el("i", { "aria-hidden": "true", class: mixed ? "some" : "" }), more);
    const says = r => (r.why ? t("aside.row." + r.why) : r.off ? t("aside.row.off") : "");
    return el("div", { class: "offer", "data-line": o.name },
      el("div", { class: "top" }, box(on.length > 0, on.length > 0 && !full, one ? o.rows[0].src : t("aside.tick_all", { a: o.name }), !can.length, one ? () => tick(0) : every, el("span", {}, el("b", {}, title), el("small", { class: "path", title: one ? o.rows[0].src : "" }, one ? [o.rows[0].src, says(o.rows[0])].filter(Boolean).join("  ·  ") : on.length === 1 ? o.rows[on[0]].src : ""))),
        !one && el("button", { class: "link more", "aria-expanded": open, onclick: () => { open ? this.open.delete(key) : this.open.add(key); this.render(); } }, t("aside.folders", { a: num(on.length), n: o.rows.length }), el("i", { "aria-hidden": "true" }, open ? "▴" : "▾"))),
      open && el("div", { class: "of" }, o.rows.map((r, n) => box(on.includes(n), false, r.src, !!r.why, () => tick(n), el("span", {}, el("b", {}, tail(r.src) || r.src), el("small", { class: "path", title: r.src }, [says(r), r.src].filter(Boolean).join("  ·  ")))))));
  },

  // --- what the look found

  found() {
    const l = this.s.look;
    if (!l || !this.same(l)) return null;                    // of other folders than those that are ticked: nothing is offered from it
    const guard = r => r.why === "rejected" && r.words.includes("--no-overwrite-guard"), x = this.many(l.kinds);
    const at = [...new Set(l.of.flatMap(x => x.folders))];
    return el("section", { id: "as-found" }, el("p", { class: "sub out", id: "as-looked" }, t("aside.looked", { a: listed([...at.slice(0, 4), ...(at.length > 4 ? [t("aside.names.more", { n: at.length - 4 }).replace(/^(and|e) /, "")] : [])]) })),
      l.n ? el("div", { class: "as-part" }, el("h2", {}, t("aside.may")), el("div", {}, el("p", { class: "sum" }, el("b", {}, x), el("span", {}, bytes(l.size))),
        el("ul", { class: "as-ways" }, l.ways.map(w => el("li", {}, el("b", {}, t("aside.way.n", { n: w.n })), el("span", {}, t("aside.way." + (w.proof || "other"), { d: w.d == null ? "?" : exactly(w.d) }), w.proof === "same_picture" && el("button", { class: "link as-hard", onclick: () => this.hard(w.d) }, t("aside.hard"))))))))
        : el("p", { class: "none", id: "as-none" }, t(l.stay ? "aside.nothing" : l.refused.length ? "aside.nothing1" : "aside.nothing0", { n: l.stay })),
      l.stay ? el("div", { class: "as-part" }, el("h2", {}, t("aside.stay")), this.stays("stay", l.stay, l.why, true, l.renamed && Today.s?.mends ? { other_place: Renamed.link({ of: "aside", id: l.id, n: l.renamed }) } : {})) : null,
      l.refused.map(r => el("div", { class: "note mine refused" }, el("p", {}, el("b", {}, t("aside.refused", { a: r.src }))), el("p", {}, r.why === "cloud" ? t("aside.cloud") : guard(r) ? t("aside.guard") : upper(this.why(r.why))), r.n > 0 && r.why === "two_for_one" && el("p", { class: "sub" }, r.names.slice(0, 12).join(comma()) + (r.n > 12 ? " " + t("aside.names.more", { n: r.n - 12 }) : "")), r.words && (r.why === "rejected" ? !guard(r) : !App.words["aside.why." + r.why]) && el("p", { class: "out" }, r.words))),
      l.n ? [el("div", { class: "as-part" }, el("h2", {}, t("aside.goes")), el("div", {}, l.folders.map(f => el("p", { class: "out where" }, f)), el("p", { class: "sub" }, t("aside.free_when") + gap() + t("aside.before")))),
        el("div", { class: "act" }, el("button", { class: "primary", id: "as-go", disabled: Convert.busy || Today.s?.busy, onclick: () => this.send({ do: "set", look: l.id, n: l.n, of: l.of.map(({ name, sum, rows }) => ({ name, sum, rows })) })() }, t("aside.go", { x })), el("div", { class: "first" }, el("p", { id: "as-first" }, t("aside.first")), el("small", {}, l.secs ? t("aside.takes", { t: Now.about(l.secs) }) : t("aside.takes0"))))] : null);
  },
  // How many stay and why; the names on demand, and the way to the photos.
  stays(what, n, why, photos = true, ways = {}) {
    const open = this.open.has(what), list = this.lists.get(what);
    const more = attempt(async () => { if (open) this.open.delete(what); else { this.lists.set(what, await post("aside", { do: "names", which: what })); this.open.add(what); } this.render(); });
    const rows = k => (list?.photos || []).filter(p => p.why === k);
    return el("div", {}, el("ul", { class: "as-ways" }, why.map(([k, m]) => el("li", { "data-line": k }, el("b", {}, num(m)), el("span", {}, this.why(k), ways[k] && [" ", ways[k]]),
      open && el("ul", { class: "names" }, rows(k).map(p => el("li", {}, el("b", {}, p.name), el("small", { class: "out" }, p.folder))), rows(k).length < m && el("li", {}, t("aside.names.more", { n: m - rows(k).length })))))),
      el("div", { class: "links" }, el("button", { class: "link", id: "as-see-" + what, "aria-expanded": open, onclick: more }, t(open ? "aside.names_not" : "aside.names")), photos && el("button", { class: "link", onclick: () => this.photos(what)() }, t("aside.see_photos"))));
  },
  photos: what => attempt(async () => { Photos.set(await post("aside", { do: "photos", which: what })); go("photos"); }),
  // The photos of a loss, in Compare: the places of them where that distance is easiest to see.
  // They are read first, as in Photos; whoever goes elsewhere meanwhile is not called back.
  hard: d => attempt(async () => { const r = await post("aside", { do: "photos", which: "lossy", d }); Aside.next = { id: r.id, d }; Photos.set(r); go("photos"); Aside.harder(App.photos); })(),
  harder(p) {
    const n = this.next;
    if (!n || p.id !== n.id || !p.done) return;
    this.next = null;
    if (App.screen !== "photos") return;
    if (n.d != null) { Compare.d = n.d; Compare.wished = null; }
    Compare.setScope("folder");
  },

  // --- at work: a number, a bar, the time that is left, and the way to stop

  now() {
    const box = $("#as-now"), j = this.job;
    box.hidden = !j;
    if (!j) return box.replaceChildren();
    const since = (Date.now() - this.s.at) / 1000, left = j.left == null || since > 20 ? null : Math.max(0, j.left - since), looks = j.looks, b = j.backup;
    const so = b ? t("aside.at.backup_so", { a: bytes(b.read), n: bytes(b.size) }) : looks ? j.folder : [j.went > 0 && t(`aside.at.${j.do}_so`, { x: num(j.went), s: bytes(j.size) }), j.kept > 0 && t("aside.at.kept", { n: j.kept })].filter(Boolean).join("  ·  ");
    const no = j.stopping, mute = j.killed || Date.now() - (this.stopSeen ||= no ? Date.now() : 0) < 900;
    if (!no) this.stopSeen = 0; else if (!this.timer) this.timer = setTimeout(() => { this.timer = 0; this.now(); }, 950);
    renew(box, el("div", {}, el("p", { class: "step", role: "status" }, t("aside.at." + j.do)),
      el("h1", {}, looks || !j.n ? el("span", {}, j.backup ? t("aside.at.backup") : j.of[0] ? upper(t("aside.at.row", { i: j.of[0], n: j.of[1] })) : t("aside.at.first")) : [el("b", {}, num(j.done)), el("span", {}, t("aside.at.of", { n: j.n }))]),
      el("div", { class: "track" + (looks ? " looks" : ""), role: "progressbar", "aria-valuemin": 0, "aria-valuemax": 100, "aria-valuenow": Math.floor(j.x * 100), "aria-label": t("aside.at." + j.do) }, el("i", { style: `width:${j.x * 100}%` })),
      el("p", { class: "time" }, no ? t("today.stopping") : left != null ? t("run.left", { t: Now.about(left), n: left < 90 ? 1 : 2 }) : looks ? (j.step ? t("aside.at.photos", { a: num(j.step[0]), n: j.step[1] }) : "") : j.do === "set" ? t("aside.at.measuring") : j.do === "erase" ? t("aside.at.erase_first") : ""),
      el("p", { class: "more" }, so),
      el("div", { class: "act" }, el("button", { class: "plain", id: "as-stop", disabled: no, onclick: () => this.send({ do: "stop" })() }, t(no ? "today.stopping" : "aside.stop")),
        no && !looks && el("button", { class: "plain", id: "as-stop-now", disabled: mute, onclick: () => this.send({ do: "stop_now" })() }, t("today.stop_now")),
        el("small", {}, b ? this.reads(b) : j.do === "erase_look" ? t("aside.erase_look_why") : looks ? t("aside.look_why") : t("aside.stop_" + j.do))),
      j.priority && this.pace(j)));
  },
  // How long it may take, and from when on nobody needs it.
  reads: b => t("aside.at.backup_why", { s: bytes(b.size) }) + gap() + (!b.day ? "" : Date.now() / 1000 >= b.day ? t("aside.at.backup_over") : t("aside.at.backup_until", { d: moment(b.day) })) + gap() + t("aside.erase_look_why"),
  pace(j) {
    const how = { low: "light", normal: "normal" }[j.priority] || "own";
    return el("div", { class: "pace", id: "as-pace" }, el("h2", {}, t("pace")), Pace.seg({ how }, ["light", "normal"], b => this.send({ do: "pace", priority: b.how === "light" ? "low" : "normal" })()), el("small", {}, t("pace.sync." + j.priority)));
  },

  // --- the end, as it was counted on the disk

  ended() {
    const e = this.s.end;
    if (!e || this.job) return null;
    const says = [], sets = e.do === "set", x = this.many(e.kinds);
    if (e.why || e.why_not) {
      const key = e.why || e.why_not, k = key.includes(".") ? key : "aside.not." + key;
      says.push(el("p", { class: "warn" }, t(k, { a: e.said || "" })), !key.includes(".") && e.said && el("details", {}, el("summary", {}, t("res.details")), el("small", { class: "out" }, e.said)));
    }
    if (e.n != null) {
      says.unshift(el("h2", { role: "status" }, [e.stopped && t("aside.end.stopped"), t("aside.end." + e.head, { x, n: e.n, s: bytes(e.size) })].filter(Boolean).join(gap())));
      if (e.changed_n) says.push(el("p", { class: "warn" }, t("aside.end.changed", { n: e.changed_n, a: e.changed.slice(0, 5).join(comma()) + (e.changed_n > 5 ? "…" : "") })));
      for (const [k, n] of e.says) says.push(...this.line(e, k, n), k === "stay" && this.stays("end", n, e.why_stay || []));
    }
    const here = (e.ids || []).filter(i => this.state(i) === "here");
    return el("section", { class: "notice end" + (e.why || e.why_not || this.unsure(e) ? " bad" : ""), id: "as-end" }, says,
      el("div", { class: "links" }, sets && here.length > 0 && [here.slice(0, 1).map(i => this.show(i)), el("button", { class: "link", id: "as-back-all", onclick: () => this.send({ do: "back", folders: here })() }, t("aside.back_all"))],
        e.log && el("button", { class: "link", onclick: reveal("aside_log") }, t("res.log"))));
  },
  show: (i, f) => el("button", { class: "link", "aria-label": f ? t("aside.show") + ", " + f.path : null, onclick: () => reveal("aside", { folder: i })() }, t("aside.show")),

  // A run whose window went away: said once, until it was read.
  cuts() {
    if (this.job) return null;
    const seen = new Set();
    return this.s.folders.filter(f => f.cut && !seen.has(f.cut.ids.join()) && seen.add(f.cut.ids.join())).map(f => {
      const c = f.cut, fine = c.of > 0 && !this.unsure(c) && !c.before;
      return el("section", { class: "notice mine cut", "data-line": "cut" + f.id }, el("h2", {}, t("aside.cut." + c.head, { x: this.many(c.kinds) })), !c.of && el("p", {}, t("aside.cut.no_list")), fine && el("p", {}, t(c.do === "erase" ? "aside.cut.fine_erase" : "aside.cut.fine")),
        c.says.filter(([k]) => k !== "stay" && k !== "already").map(([k, n]) => this.line(c, k, n)), el("div", { class: "links" }, el("button", { class: "link", onclick: () => this.send({ do: "seen", folder: f.id })() }, t("aside.ok"))));
    });
  },

  // --- what was set aside before

  done() {
    const s = this.s, all = s.folders.filter(f => f.state !== "empty"), here = all.some(f => f.state === "here");
    const older = s.older ? el("p", { class: "sub", id: "as-older" }, t("exp.aside", { n: s.older.n, a: bytes(s.older.size) }), " ", el("button", { class: "link", onclick: reveal("aside_older") }, t("aside.show"))) : null;
    if (!all.length) return older && el("section", { id: "as-done" }, el("h2", {}, t("aside.done")), older);
    const said = !this.job && (s.end?.do === "set" && s.end.n > 0 || s.look?.n > 0 && this.same(s.look));       // the space is not free yet: said once on a page
    const label = (key, f) => [t(key), this.many(f.kinds), f.path].join(comma());
    return el("section", { id: "as-done" }, el("h2", {}, t("aside.done")), el("p", { class: "sub" }, [!all.some(f => f.lost > 0) && t("aside.done_why"), !said && t("aside.free_when")].filter(Boolean).join(gap())),
      el("ul", {}, all.map(f => el("li", { "data-line": "f" + f.id }, el("time", {}, upper(when(f.at))),
        el("div", {}, f.state === "here" || f.state === "no_list" ? [el("b", {}, this.many(f.kinds)), el("span", {}, "  ·  " + bytes(f.size) + (f.part ? comma() + t("aside.part") : ""))] : el("span", { class: "warn" }, t("aside.state." + f.state, { a: f.drive })), el("small", { class: "out" }, f.path),
          f.state === "no_list" ? el("small", { class: "warn" }, t("aside.no_list")) : f.lost > 0 && el("small", { class: "warn" }, t("aside.lost", { n: f.lost })),
          f.state === "here" && !this.may(f) && el("small", { class: "later" }, f.opens ? t("aside.from_day", { d: moment(f.opens) }) : t("aside.no_day")),
          f.state === "here" && this.may(f) && !past(f.opens) && el("small", { class: "later" }, t("aside.by_backup") + (f.opens ? gap() + t("aside.by_backup_until", { d: moment(f.opens) }) : ""))),
        el("div", { class: "links" }, f.state === "here" && [el("button", { class: "link", disabled: !!this.job, "aria-label": label("aside.back", f), onclick: () => this.send({ do: "back", folders: [f.id] })() }, t("aside.back")), this.show(f.id, f), this.may(f) && this.erases(f)], f.state === "no_list" && this.show(f.id, f), f.state === "gone" && el("button", { class: "link", onclick: () => this.send({ do: "forget", folder: f.id })() }, t("aside.forget"))))),
      ), older, here && !this.job && this.backup());
  },
  // The seven days are over, or there is a backup that can be asked; what may go then the look says.
  may: f => past(f.opens) || !Aside.s.backup.why,
  erases(f) {
    const some = ["tiff", "jpeg"].filter(k => f.kinds[k]);
    return some.map(kind => el("button", { class: "link", "data-line": "erase-" + kind, "aria-label": [t(some.length > 1 ? "aside.erase." + kind : "aside.erase"), f.path].join(comma()), disabled: !!this.job, onclick: () => this.send({ do: "erase_look", folder: f.id, kind })() }, t(some.length > 1 ? "aside.erase." + kind : "aside.erase")));
  },
  backup() {
    const b = this.s.backup, pick = key => el("button", { class: "link", id: "as-backup", onclick: () => this.send({ do: "backup", title: t("aside.backup.title") })() }, t(key));
    return el("p", { class: "backup sub" }, b.folder ? [t("aside.backup.is", { a: b.folder }) + (b.why ? ` (${t("aside.backup." + b.why)})` : ""), " ", pick("aside.backup.other"), " ", el("button", { class: "link", onclick: () => this.send({ do: "no_backup" })() }, t("aside.backup.forget"))] : [t("aside.backup.none"), " ", pick("aside.backup.pick")]);
  },

  // --- for good: one question, with what is known, and a number to type

  question(q) {
    const x = this.many({ [q.kind]: q.n }), b = q.backup, no = () => this.send({ do: "erase_no" })();
    const cancel = key => el("button", { class: "plain", id: "as-cancel", onclick: no }, t(key)), more = [
      q.waits > 0 && el("p", { class: "sub" }, t(b.day ? "aside.er.waits" : "aside.er.waits_no_day", { n: q.waits, d: b.day && moment(b.day) }), b.why && b.why !== "none" ? gap() + this.untellable(b.why) : ""),
      q.stay > 0 && el("div", { class: "as-part" }, el("h2", {}, t("aside.stay")), this.stays("kept", q.stay, q.why, false)),
      q.deleted > 0 && el("p", { class: "sub" }, t("aside.er.deleted", { n: q.deleted })), q.untold > 0 && el("p", { class: "warn", id: "as-untold" }, t("aside.er.untold", { n: q.untold })), q.shut > 0 && el("p", { class: "warn" }, t("aside.er.shut", { n: q.shut }))];
    const box = { class: "question", id: "as-question", role: "group", "aria-labelledby": "as-q" }, title = s => el("h2", { id: "as-q", tabindex: -1 }, s);
    if (q.refused) return el("section", box, title(t("aside.er.refused")), el("p", { class: "out" }, q.path), el("p", {}, App.words["aside.no." + q.refused.why] ? t("aside.no." + q.refused.why) : ""), q.refused.words && el("details", {}, el("summary", {}, t("res.details")), el("small", { class: "out" }, q.refused.words)), el("div", { class: "act" }, cancel("aside.er.close")));
    if (!q.n) return el("section", box, title(t("aside.er.none")), el("p", { class: "out" }, q.path), !q.waits && b.why && b.why !== "none" && el("p", { class: "sub" }, this.untellable(b.why)), more, el("div", { class: "act" }, cancel("aside.er.close")));
    const go = () => { const f = $("#as-typed"); if (f?.value.trim()) this.send({ do: "erase", look: q.id, typed: f.value.trim() })(); };
    return el("section", box, title(t("aside.er.title", { x, s: bytes(q.size) })), el("p", { class: "out sub" }, q.path),
      el("p", { class: "what" }, t("aside.er.what")), el("p", {}, q.lossy === q.n ? t("aside.er.lossy") : q.lossy ? t("aside.er.some", { a: num(q.lossy), b: num(q.n - q.lossy) }) : t("aside.er.same")),
      el("p", { id: "as-in-backup" }, this.held(q), !b.asked && !b.why && [" ", el("button", { class: "link", id: "as-check", onclick: () => this.send({ do: "erase_look", folder: q.folder, kind: q.kind, check: true })() }, t("aside.er.check"))]),
      el("p", {}, t("aside.er.before")), more,
      el("div", { class: "type" }, el("label", { for: "as-typed" }, t("aside.er.type." + q.kind)), el("input", { type: "text", id: "as-typed", inputmode: "numeric", autocomplete: "off", maxlength: 12, onkeydown: e => { if (e.key === "Enter") e.preventDefault(); }, oninput: () => { $("#as-erase").disabled = !$("#as-typed").value.trim(); } }),
        cancel("aside.er.cancel"), el("button", { class: "danger", id: "as-erase", disabled: !$("#as-typed")?.value.trim(), onkeydown: e => { if (e.key === "Enter") e.preventDefault(); }, onclick: go }, t("aside.er.go"))));
  },
  // What is known of the backup, for the photos that would go. "In it" is said only of copies that were read just now.
  held(q) {
    const b = q.backup, all = b.over ? b.yes + b.no + b.unknown : q.n, yes = b.over ? b.yes : q.n, why = b.why && b.why !== "none" ? gap() + this.untellable(b.why) : "";
    if (!b.asked) return b.why ? t("aside.er.unknown") + why : t("aside.er.not_read");
    if (yes === all) return t("aside.er.all_in", { d: day(Date.parse(b.last) / 1000) });
    if (b.unknown === all) return t("aside.er.unknown") + why;
    if (!b.unknown) return b.yes ? t("aside.er.some_in", { a: num(b.yes), b: num(b.no) }) : t("aside.er.none_in");
    return [b.yes && t("aside.er.in_n", { n: b.yes }), b.no && t("aside.er.not_in_n", { n: b.no }), t("aside.er.untold_n", { n: b.unknown })].filter(Boolean).join(gap()) + why;
  },
  untellable: why => (["same_disk", "which_disk", "copy_unread"].includes(why) ? t("aside.er." + why) : upper(t("aside.backup." + why)) + period()),

  // --- in History, and in the line at the bottom of the other pages

  past: { name: r => (r?.head ? t("aside.hist." + r.head, { x: Aside.many(r.kinds) }) : t("aside.title")),
    result: r => [r.n ? bytes(r.size) : "", r.cut ? t("aside.hist.cut") : r.stopped ? t("aside.hist.stopped") : "", ...(r.says || []).filter(([k]) => k !== "already").map(([k, n]) => t("aside.hist." + k, { n })), r.why_not && t("aside.not." + r.why_not)].filter(Boolean).join(comma()),
    // The number and the place: a number alone could be another folder's after the window's notes were lost.
    links: r => (r.do === "set" ? (r.where || []).filter(([i, path]) => { const f = Aside.s?.folders.find(f => f.id === i), rest = p => p.slice(p.indexOf(":") + 1).toLowerCase(); return f?.state === "here" && rest(f.path) === rest(path); }).map(([i]) => i) : []) },
  short() {
    const j = this.job;
    return [t("aside.at." + j.do), j.n ? `${num(j.done)} ${t("aside.at.of", { n: j.n })}` : j.of[1] ? t("aside.at.row", { i: Math.max(1, j.of[0]), n: j.of[1] }) : "", j.left != null && t("run.left", { t: Now.about(j.left), n: 2 })];
  },
};
const day = s => new Date(s * 1000).toLocaleDateString(locale(), { day: "numeric", month: "long", ...(new Date(s * 1000).getFullYear() !== new Date().getFullYear() ? { year: "numeric" } : {}) });
const past = s => !!s && Date.now() / 1000 >= s;
// "1 January at 14:37": the seven days end at the hour of the press.
const moment = s => t("when.at", { d: new Date(s * 1000).toDateString() === new Date().toDateString() ? t("when.today") : day(s), h: new Date(s * 1000).toLocaleTimeString(locale(), { hour: "numeric", minute: "2-digit" }) });
on("aside", s => Aside.set(s));
on("photos", p => Aside.harder(p));
// Its folders are those of Sync's lists: when these were read anew, so are they.
{ let seen = ""; on("today", s => { const now = JSON.stringify([s.folder, s.reading, s.busy, s.presets.map(p => p.of)]); if (now !== seen && !s.reading) { seen = now; if (App.screen === "aside" && !Aside.job) Aside.ask(); } }); }
on("run", () => { if (App.screen === "aside") Aside.render(); });
setInterval(() => { if (App.screen !== "aside") return; if (Aside.job) Aside.now(); else if (past(Aside.soon)) Aside.render(); }, 1000);
page("aside", { begin(state) { Aside.set(state.aside); if (state.aside.open || state.aside.later) Aside.ask(); }, show() { Aside.render(); Aside.send({ do: "open" })(); }, leave() { if (Aside.s?.erase) Aside.send({ do: "erase_no" })(); }, words: () => Aside.s && App.screen === "aside" && Aside.render() });
