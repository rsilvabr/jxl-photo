"use strict";
// What the photos should become, said in words before anything starts; then
// the run, and what came of it.
const TASKS = ["masters", "srgb", "phone", "light", "tiff", "pack", "jpeg"];
const BACK = ["tiff", "jpeg"];                               // what brings a file back
const offered = () => (l => (l === OF_JPEG ? REDUCED : l))(stopsFor(Photos.usable())).filter(d => d <= USEFUL);      // a higher distance is typed, never picked by accident
const SIZES = [2048, 3072, 4096];
const COPY_TASKS = ["srgb", "phone", "light"];              // copies, not masters (gui/ways.py: COPIES)

const Convert = {
  task: "masters", opts: {}, plan: null, run: null, showSetup: true,

  start() {
    for (const k of TASKS) this.opts[k] = { ...App.state.defaults[k] };
    if (App.state.run) { this.run = App.state.run; this.showSetup = App.state.run.state === "done"; }
    this.render();
  },
  // A JXL is a master already: with the quality just compared it becomes a copy.
  // A JPEG kept whole is packed, among TIFFs as one of the masters: their
  // distance stays what it was. At a distance it is a copy too.
  fromCompare(d, e, kind) {
    this.typing = false;
    if (kind === "jpeg" && !d && this.tasks.includes("masters")) { this.task = "masters"; this.touched = true; if (!this.busy) this.showSetup = true; return; }
    if (kind === "copy") { this.task = "phone"; this.touched = true; Object.assign(this.opts.phone, { d, e, format: "jxl", icc: "srgb" }); if (!this.busy) this.showSetup = true; return; }
    const pack = kind === "jpeg" && !d, copy = kind === "jxl" || (kind === "jpeg" && d > 0);
    this.task = pack ? "pack" : copy ? "srgb" : "masters"; this.touched = true;
    Object.assign(this.opts[this.task], pack ? { e } : copy ? { d, e, format: "jxl" } : { d, e }); if (!this.busy) this.showSetup = true;
  },
  // What fits what was picked, the likely one first. JXLs go back to what they
  // came from: a TIFF, or the very JPEG when they hold one.
  get tasks() {
    const kinds = this.kinds, only = k => kinds.size === 1 && kinds.has(k), copies = ["srgb", "phone"];
    if (only("jpeg")) return ["pack", ...copies];
    const x = kinds.has("jxl") ? this.sources.filter(i => i.kind === "jxl") : [], j = x.length && { n: x.length, jpeg: x.filter(i => i.treat === "jpeg").length };
    if (j) copies.push("light");                             // the same photos at a higher distance: only somebody with JXLs looks for that
    const back = !j ? [] : !j.jpeg ? ["tiff"] : ["tiff", "jpeg"];
    if (only("jxl")) return j.jpeg && j.jpeg === j.n ? ["jpeg", ...copies, "tiff"] : [...back, ...copies];
    return ["masters", ...copies, ...back];
  },

  // The photos it works on: not what was made from another one here (gui/results.py), unless
  // somebody ticked that kind in Photos, said "Include", or nothing else is there.
  get sources() {
    const all = Photos.chosen(), key = [App.photos?.id, App.photos?.turn, App.photos?.done, all.length, [...App.kinds || []], [...App.byHand || []], this.include].join();
    if (this.of?.key !== key || this.of.items !== App.photos?.items) {
      const some = this.include ? all : all.filter(i => i.from == null || App.byHand?.has(i.kind));
      this.of = { key, items: App.photos?.items, list: some.some(i => i.ok) ? some : all };
    }
    return this.of.list;
  },
  get kinds() { return new Set(this.sources.map(i => i.kind)); },
  get asked_for() { return { kinds: [...this.kinds], made: [...new Set(this.sources.filter(i => i.from != null || App.byHand?.has(i.kind)).map(i => i.kind))] }; },      // (of a kind that was ticked by hand nothing has to be read first)
  // One line for them, with the way back.
  results() {
    const l = Photos.chosen().filter(i => i.from != null && !App.byHand?.has(i.kind));
    if (!l.length || !this.include && Photos.chosen().length === this.sources.length) return null;
    const names = [...new Set(l.map(i => i.from).filter(Boolean))], a = listed([...names.slice(0, 3), ...(l.some(i => !i.from) ? [t("says.made.beside")] : [])]);
    return el("p", { class: "note mine", id: "cv-made" }, t(this.include ? "says.made.in" : "says.made", { n: l.length, a }) + " ", el("button", { class: "link", id: "cv-include", onclick: () => { this.include = !this.include; this.touched = false; this.render(); } }, t(this.include ? "says.made.leave" : "says.made.include")));
  },

  // --- the size and sharpening of the smaller copies: shown here and in Compare

  get phone() { const { long, sharpen, d } = App.state.defaults.phone; return { long, sharpen, d }; },
  again() { App.screen === "compare" ? Compare.paint() : this.render(); },
  seg: (list, now, pick) => el("div", { class: "seg" }, list.map(([v, w]) => el("button", { class: now === v ? "on" : "", "aria-pressed": now === v, onclick: () => pick(v) }, w))),
  sizes(now, pick, whole = !now) {
    const other = this.other || now && !SIZES.includes(now), box = el("div", { class: "typed" });
    box.append(this.seg([...(whole ? [[0, t("cv.whole")]] : []), ...SIZES.map(n => [n, String(n)]), ["other", t("cv.other")]], other ? "other" : now, v => {
      this.other = v === "other";
      if (v === "other") { this.again(); setTimeout(() => $(`#${App.screen} .long`)?.select()); } else { pick(v); this.again(); }
    }));
    if (other) box.append(this.field("long", now, now ? String(now) : "", (x, at) => { const n = cleanLong(x); at.value = String(n); pick(n); }, t("cv.size")));
    return box;
  },
  // None, one of the two that are there, or one's own three numbers. These begin as the one that was chosen, and are there again
  // when somebody looks at another one meanwhile; in the choices there is never more than the one value.
  sharpenings(now, pick) {
    const l = sharpOf(now), box = el("div", { class: "typed sharp" });
    box.append(this.seg([...["none", "screen", "print"].map(k => [k, t("cv.sharp_" + k)]), ["own", t("cv.sharp_own")]], l ? "own" : now, v => pick(v === "own" ? (l ? now : this.mine || ownSharp(SHARP_IS[now] || SHARP_IS.screen)) : v)));
    if (l) box.append(el("div", { class: "own-sharp" }, ["radius", "amount", "level"].map((k, n) => el("label", {}, el("span", {}, t("cv.sharp." + k)),
      this.field("sharp-" + k, l[n], exactly(l[n]), (x, at) => { const v = ownSharp(l.map((y, m) => (m === n ? x : y))); at.value = exactly(sharpOf(v)[n]); pick(this.mine = v); }, t("cv.sharp." + k)), k !== "level" && el("span", {}, k === "radius" ? "px" : "%")))));
    return box;
  },
  // The recipe that is recommended: said when it is the one chosen, else one click away.
  recipeLine(o, use) {
    const p = this.phone, v = { n: String(p.long), d: dist(p.d) };
    return Object.keys(p).every(k => p[k] === o[k]) ? el("small", { class: "recipe-is" }, t("cv.recipe_is")) : el("button", { class: "link recipe-use", onclick: () => { this.other = false; use(); } }, t("cv.recipe_use", v));
  },
  // The other recipe of that page: the same picture, only lighter.
  lightLine(o) {
    const { format, long, sharpen, d, icc } = App.state.defaults.light, p = { format, long, sharpen, d, icc };
    return Object.keys(p).every(k => p[k] === o[k]) ? el("small", { class: "recipe-is" }, t("cv.light_is")) : el("button", { class: "link recipe-use", onclick: () => { this.other = this.typing = false; Object.assign(o, p); this.render(); } }, t("cv.light_use", { d: dist(d) }));
  },
  // A number typed by hand; what makes no sense leaves the old one. take also gets the field, to write into it what is used: a
  // number beyond the limits may be the one that was there, and then nothing is drawn anew.
  field(name, now, shown, take, label) {
    return el("input", { type: "text", class: name, inputmode: "decimal", maxlength: 6, value: shown, "aria-label": label, onfocus: e => e.target.select(), onkeydown: e => { if (e.key === "Enter") e.target.blur(); },
      onchange: e => { const x = typed(e.target.value); if (isFinite(x)) take(x, e.target); else e.target.value = shown; } });
  },

  get busy() { return this.run && this.run.state !== "done"; },

  async refresh() {
    if (!App.photos || this.busy || !this.showSetup) return;
    const n = (this.asking = (this.asking || 0) + 1), go = $("#cv-go");
    this.waiting = true; if (go) go.disabled = true;          // what is said there is of the choice before
    const wait = setTimeout(() => { if (n === this.asking && this.waiting && Ways.way) this.panel(true); }, 400);
    try {
      const p = await post("plan", { task: this.task, opts: this.opts[this.task], ...this.asked_for, way: Ways.way });
      if (n !== this.asking) return;
      this.plan = p; this.waiting = false; clearTimeout(wait); Pace.take(p.computer); Ways.heard(p);
      Ways.load();
      const copies = this.sizedCopies(p);
      if (copies ? !Compare.estimates[Compare.ek(p.opts.d, true, p.opts.e)]?.r : this.task === "masters" && Photos.usable().length > 1) post("estimate", { d: p.opts.d, e: p.opts.e, kinds: [...App.kinds], copies, scan: this.opts.masters.scan }).catch(() => 0);
    } catch (e) {
      clearTimeout(wait);
      if (n !== this.asking) return;
      this.waiting = false;
      if (["prof.gone", "prof.damaged"].includes(e.key)) { this.opts[this.task].icc = "srgb"; toast(e); return this.render(); }
      if (Ways.way && /^way\./.test(e.key || "")) { Ways.way = null; Ways.key = ""; if (/^way\.(mark_|bad_mark)/.test(e.key)) Ways.mark = ""; toast(e); return this.refresh(); }      // that way is not offered for this work, or nobody could say where the photos go: the new folder again
      this.plan = null; toast(e);
    }
    this.panel();
  },

  // Above MASTER a JXL is a copy of its TIFF, no master (gui/convert.py: above). A scan that stays without loss is one all the same.
  above(o) { return this.task === "masters" && o.d > MASTER && this.sources.some(i => i.kind === "tiff" && ((i.treat === "scan" ? scansOf([i]).d : null) ?? o.d) > MASTER); },
  // Copies whose size can be foretold: JXLs in full size.
  sizedCopies: p => p.task === "srgb" && p.opts.format === "jxl" && !p.opts.long,

  set(k, v) { this.opts[this.task][k] = v; if (k === "scan") Compare.estimates = {}; this.other_now = null; this.render(); },

  // The press is for what the panel says. If it would be another thing by now,
  // nothing starts: a new plan comes, with one sentence on what is other (gui/convert.py: changed).
  async press() {
    const was = this.plan, slow = setTimeout(() => { const b = $("#cv-go"); if (b) { b.disabled = true; b.append(" ", el("i", { class: "spin" })); } }, 400);      // (the scripts are asked again when something of theirs was changed: that can take seconds)
    try {
      this.run = await post("run", { task: this.task, opts: this.opts[this.task], ...this.asked_for, way: Ways.way, seen: was.sign });
      clearTimeout(slow); this.other_now = null; this.showSetup = false; this.render(); busyMark();
    } catch (e) {
      clearTimeout(slow);
      if (e.key !== "run.changed") { this.panel(); throw e; }
      this.other_now = { was, why: e.detail.split(",").filter(Boolean) };
      await this.refresh();
    }
  },
  others(p) {
    const { was, why } = this.other_now, n = k => +(why.find(x => x.startsWith(k + ":"))?.split(":")[1] || 0), has = k => why.includes(k), d = x => (x ? dist(x) : t("d.0").toLowerCase()), out = [];
    if (has("programs")) out.push(t("other.programs"));
    if (has("set")) out.push(t("other.set"));
    if (has("mark")) out.push(t("other.mark", { a: p.marker }));
    if (was.opts.d !== p.opts.d) out.push(t("other.d", { a: d(was.opts.d), b: d(p.opts.d) }));
    if (n("again")) out.push(t("other.again", { n: n("again") }));
    if (n("gone")) out.push(t("other.gone", { n: n("gone") }));
    if (was.out !== p.out || has("way") || has("photos") && was.todo === p.todo && !n("again") && !n("gone")) out.push(t("other.out"));
    if (was.todo !== p.todo && !n("gone")) out.push(t("other.photos", { a: num(was.todo), b: num(p.todo) }));
    return t("other.say", { a: listed(out.length ? out : [t("other.opts")]) });
  },

  render() {
    if (this.run && !this.showSetup) return this.busy ? this.progress() : this.result();
    this.setup(); this.panel(); this.refresh();
  },

  // --- the choices ----------------------------------------------------------------

  setup() {
    // Until the user chooses, the first card follows what is being found out about the files.
    More.check();
    if (App.photos && (!this.tasks.includes(this.task) || !this.touched) && !More.waits()) this.task = this.tasks[0];
    const cv = $("#cv"), o = this.opts[this.task], open = $("#cv details")?.open, back = More.stay(cv);
    cv.className = "setup";
    if (!App.photos) { cv.replaceChildren(el("div", { class: "none" }, el("p", {}, t("cv.none")), el("button", { class: "primary", onclick: () => go("photos") }, t("cmp.none_go")))); return; }
    const seg = (k, list, now) => this.seg(list, now, v => this.set(k, v));
    const range = (k, min, max, step, show) => { const out = el("output", {}, show(o[k])); return el("div", { class: "slide" }, el("input", { type: "range", min, max, step, value: o[k], style: `--at:${(o[k] - min) / (max - min) * 100}%`, "aria-label": t("cv." + k), oninput: e => { out.textContent = show(+e.target.value); e.target.style.setProperty("--at", (e.target.value - min) / (max - min) * 100 + "%"); }, onchange: e => this.set(k, +e.target.value) }), out); };
    const row = this.row;
    const lossyJxl = this.task === "masters" || o.format === "jxl";
    const here = this.kinds, fine = this.task === "masters" && here.has("tiff") && Programs.fine;
    const OFFERED = this.task === "light" ? REDUCED.filter(d => d) : offered(), typing = this.typing || !OFFERED.includes(o.d), apart = this.task === "masters" ? ["jpeg", "png"].filter(k => here.has(k)) : [];      // as masters these know no distance
    const name = d => (d && !(d <= MASTER && this.task !== "masters") ? t("d." + d) : d ? t(`d.${d}.near`) : t("d.0"));
    const rows = [], copy = COPY_TASKS.includes(this.task), small = copy && this.task !== "srgb";      // small: the page of the smaller copies, with one recipe or the other
    if (this.task === "tiff") { const k = More.eight(o) ? "kind.eight" : "kind.full"; rows.push(row(t("cv.kind"), el("p", { class: "out" }, t(k)), t(k + ".why"))); }
    if (this.task === "jpeg") rows.push(row(t("cv.kind"), el("p", { class: "out" }, t("kind.jpeg_back")), t("kind.jpeg_back.why")));
    if (this.task === "pack") rows.push(row(t("cv.what"), el("p", { class: "out" }, t("kind.pack")), t("kind.pack.why")));
    if (copy) rows.push(row(t("cv.format"), el("div", { class: "two three", role: "radiogroup", "aria-label": t("cv.format") }, (small ? ["jxl", "jpeg", "png"] : ["jpeg", "jxl", "png"]).map(f => el("button", { role: "radio", "aria-checked": f === o.format, class: f === o.format ? "on" : "", "data-format": f, onclick: () => this.set("format", f) }, el("b", {}, t("kind." + f)), el("span", {}, t(`cv.${f}_why${small ? "" : ".any"}`)))))));
    if (apart.length && !here.has("tiff")) rows.push(row(t("cv.distance"), el("p", { class: "out" }, t("d.0")), t("cv.apart_all")));
    else if (lossyJxl) rows.push(row(t("cv.distance"), [el("div", { class: "pick" },
      el("select", { "aria-label": t("cv.distance"), onchange: e => { this.typing = e.target.value === "other"; if (this.typing) { this.render(); $("#convert .distance")?.select(); } else this.set("d", +e.target.value); } }, OFFERED.map(d => el("option", { value: d, selected: !typing && d === o.d }, `${dist(d)}  ${name(d)}`)), el("option", { value: "other", selected: typing }, t("cv.other_d"))),
      typing && this.field("distance", o.d, dist(o.d), x => this.set("d", cleanDistance(x, fine)), t("cv.distance")),
      ["srgb", undefined].includes(o.icc) && el("button", { class: "link", onclick: () => Compare.lookAt(o.d, small ? "copy" : "photo") }, t("cv.look"))),      // (Compare shows copies in sRGB)
      this.above(o) && el("p", { class: "note mine", id: "cv-copy" }, t("cv.not_archive"))],
      [typing && t("cv.typed_d"), typing && fine && t("cv.fine_d"), o.d > USEFUL ? t("cv.too_far") : this.task === "masters" ? (o.d > MASTER ? "" : keepsSays(o.d)) : t("cv.distance_sub"), apart.length && t("cv.apart", { a: listed(apart.map(k => t("kinds." + k))) })].filter(Boolean).join(gap())));
    if (copy) {
      if (o.format === "png") rows.push(More.bits(o, row));
      else if (!lossyJxl) rows.push(row(t("cv.quality"), range("quality", 60, 100, 1, v => num(v)), t("cv.quality_sub") + gap() + t(o.quality >= 90 ? "cv.q_high" : "cv.q_ok")));
    }
    const more = [], fold = More.fold = [];                  // fold: which choices stand under "More options" now
    const put = (keys, ...l) => { if (l.some(Boolean)) { more.push(...l); fold.push(...keys.split(" ")); } };
    if (copy) { const r = row(t("cv.sharpen"), this.sharpenings(o.sharpen, v => this.set("sharpen", v)), sharpOf(o.sharpen) && t("cv.sharp_own.why")); small ? rows.push(r) : put("sharpen", r); }
    if (small) {
      rows.splice(rows.length - 1, 0, row(t("cv.size"), this.sizes(o.long, v => this.set("long", v), true), o.long ? t("cv.size_sub") : t("cv.whole_sub")));
      rows.push(More.colours(o, row));
      put("icc", More.otherColours(o, row));
      rows.push(row("", this.task === "light" ? this.lightLine(o) : this.recipeLine(o.format === "png" || o.icc !== "srgb" ? { ...o, d: -1 } : o.format === "jxl" ? o : { ...o, d: this.phone.d }, () => { Object.assign(o, this.phone, { icc: "srgb", ...(o.format === "png" ? { format: "jxl" } : {}) }); this.typing = false; this.render(); })));
    }
    if (copy) put("turned", More.turned(o, row));
    if (lossyJxl || this.task === "pack") put("e", row(t("cmp.effort"), range("e", 1, 9, 1, v => num(v)), t("cmp.effort_sub")));
    if ("verify" in o) put("verify", row(t("cv.verify"), seg("verify", [[true, t("yes")], [false, t("no")]], o.verify), t(this.task === "pack" ? "cv.verify_pack" : "cv.verify_sub")));
    if (this.task === "tiff") put("bits pack preview", ...More.tiff(o, row));
    if (this.task === "masters") put("scan", More.scans(o, row));
    if ("beside" in o) { const b = More.beside(o, row); b.id = "mo-beside"; put("beside", b); }
    more.push(Pace.row(), el("div", { id: "cv-command" }, More.command()));
    fill(cv,
      el("h1", {}, t("cv.title")), More.redone(),
      el("div", { class: "tasks" + (this.tasks.length > 3 ? " four" : ""), role: "radiogroup" }, this.tasks.map(k => el("button", { role: "radio", "aria-checked": k === this.task, class: k === this.task ? "on" : "", "data-task": k, onclick: () => { this.task = k; this.touched = true; this.typing = this.other = false; this.other_now = null; this.render(); } },
        glyph(k), el("b", {}, t("task." + k)), el("span", {}, t("task." + k + ".sub"))))),
      el("div", { class: "lines" }, rows,
        el("div", { class: "line" }, el("div", { class: "label" }, t("cv.where")), el("div", { class: "ctl", id: "cv-where" })),
        el("details", { open }, el("summary", {}, t("more"), el("span", { id: "more-odd" })), more)));
    More.tally(); this.where(); back();
  },

  row: (label, ctl, sub) => el("div", { class: "line" }, el("div", { class: "label" }, label), el("div", { class: "ctl" }, ctl, sub && el("small", {}, sub))),

  where() {
    More.placed(); More.redraw();
    const box = $("#cv-where"), p = this.plan;
    if (box && p && p.task === this.task) Ways.draw(box, p);
  },
  async other_folder() {
    const r = await post("out", { task: this.task, title: t("cv.pick_out") });
    if (r.cancelled) return;
    Ways.way ? Ways.pick(null) : this.refresh();
  },

  // --- what will happen, in words -----------------------------------------------------

  // The list of the ways and the panel, for what is chosen. What a line would do is shown in the panel alone (Ways.peek: paint).
  panel(asking = false) { this.where(); this.paint(asking); },
  paint(asking = false) {
    const box = $("#cv-panel"), chosen = this.plan, look = !asking && Ways.peeked?.task === this.task && chosen ? Ways.peeked : null, p = look || chosen;      // look: of the line under the pointer
    box.hidden = !App.photos && !this.run;
    if (this.run && !this.showSetup) return;
    if (!p || p.task !== this.task) { fill(box, el("div", { class: "scroll" })); return; }
    if (p.reading || asking) { renew(box, el("div", { class: "scroll" }, el("h2", {}, t("cv.will")), el("p", { class: "note busy" }, el("i", { class: "spin" }), t(p.proving ? "says.proving" : p.comparing ? "says.comparing" : p.checking ? "says.checking" : p.sorting ? "says.made.reading" : asking || p.way && !p.tiff && p.task !== "masters" && p.task !== "jpeg" && p.task !== "tiff" ? "way.reading" : p.task === "masters" ? "says.pages.reading" : p.task === "jpeg" ? "says.jpeg.reading" : "says.tiff.reading", { n: p.proving || p.comparing || p.checking }))), el("div", { class: "foot" }, el("button", { class: "primary", disabled: true }, t("photos.convert")))); return; }
    const x = p.tiff, bad = p.notfor.filter(n => n.why === "why.kind").length;
    const copies = this.sizedCopies(p), est = Compare.estimates[Compare.ek(p.opts.d, copies, p.opts.e)], says = [];
    const what = listed(KINDS.filter(k => p.kinds[k]).map(k => t("n." + k, { n: p.kinds[k] })));
    if (p.todo && x) {
      says.push(t(More.eight(p.opts) ? "says.tiff8" : "says.tiff", { n: p.todo }));
      if (x.scans) says.push(t("says.tiff.scans", { n: x.scans }));
      if (x.copies) says.push(t("says.tiff.copies", { n: x.copies }));
      if (x.jpegs) says.push(t("says.tiff.jpegs", { n: x.jpegs }));
      if (!More.eight(p.opts)) says.push(t("says.tiff.same"));
      if (p.opts.preview === "no") says.push(t("says.tiff.no_preview") + (x.paged ? gap() + t("says.tiff.paged", { n: x.paged }) : ""));
    } else if (p.todo && p.task === "jpeg") {
      says.push(t("says.jpeg_back", { n: p.todo }), t("says.jpeg_back.proof"));
    } else if (p.todo && p.task === "pack") {
      says.push(t("says.pack", { n: p.todo }), t("says.pack.size", { a: bytes(p.in_size), b: bytes(p.in_size * 0.8) }));
      says.push(t(p.opts.verify ? "says.pack.check" : "says.pack.nocheck"));
    } else if (p.todo) {
      const own = p.opts.icc === "own", kind = p.task === "masters" ? (p.above_any ? "masters_above" : "masters") : own ? (p.opts.long ? "own_px" : "own") : (p.opts.long ? "phone" : "srgb") + (p.opts.format === "jxl" ? ".jxl" : "");
      says.push(More.says(p, what) || t(`says.${kind}`, { n: p.todo, what, d: p.opts.d && !(p.task === "masters" && !p.kinds.tiff) ? t("cmp.distance", { d: dist(p.opts.d) }) : t("d.0"), px: p.opts.long }));
      if (own && !p.opts.long && p.opts.sharpen === "none" && p.kinds.tiff) says.push(t("says.once"));
      if (p.task === "light" && p.lossy) says.push(t(p.lossy === p.todo ? "says.twice_all" : "says.twice", { n: p.lossy }));
      if (p.task === "light" && p.kinds.jxl) says.push(t("says.light.some"));
      says.push(...More.shapes(p));
      if (p.small) says.push(t(p.small === p.todo ? "says.small_all" : "says.small", { n: p.small }));
      if (p.task === "masters" && p.kinds.jpeg) says.push(t("says.jpeg", { n: p.kinds.jpeg }));
      if (p.lossless?.png && p.opts.d > 0 && p.kinds.tiff) says.push(t("says.png", { n: p.lossless.png }));
      if (p.scans?.n && p.scans.d != null && (p.scans.d !== p.opts.d || p.scans.chosen && p.scans.d)) says.push(scanSays("says.scan", p.scans));
      if (p.looking) says.push(scanSays("says.looking", { d: p.opts.scan ?? App.about?.scan_distance, chosen: p.opts.scan != null }));
      says.push(More.scanWarn(p));
      if (p.lossless?.eight && p.opts.d > 0) says.push(t("says.eight", { n: p.lossless.eight }));
    }
    says.push(More.besideSays(p));
    if (p.finish) says.push(t("says.finish", { n: p.finish }));
    if (p.prove) says.push(t("says.prove", { n: p.prove }));
    const kept = [Said.plan(p)], need = x?.need || p.need;
    kept.push(this.results());
    for (const [d, n] of p.there_d || []) kept.push(el("p", { class: "note mine there-d" }, t("says.there_d", { n, d: d ? t("says.at_d", { d: dist(d) }) : t("d.0").toLowerCase() })));
    if (p.owners?.length) kept.push(el("p", { class: "note mine" }, t(p.way || p.into ? "says.owned_way" : "says.owned", { n: p.owners.length, a: listed(p.owners) }), " ", el("button", { class: "link", onclick: () => { Today.pick = p.owners[0]; go("today"); } }, t("says.owned_go"))));
    if (p.unread) kept.push(el("p", { class: "note bad" }, t("says.unread", { n: p.unread })));
    if (p.capped) kept.push(el("p", { class: "note bad" }, t("says.capped")));
    if (x?.short_n) kept.push(this.list(t("says.tiff.short", { n: x.short_n }), x.short));
    kept.push(this.old(p, !p.todo));
    if (p.exists_n) kept.push(this.list(t("says.exists", { n: p.exists_n }), p.exists));
    if (p.clash_n) kept.push(this.list(t("says.clash", { n: p.clash_n }), p.clash, x => t("why.same_name", { a: x.with })));
    if (p.moved_n) kept.push(this.moved(p));
    if (p.doubt_n) { const l = this.list(t("says.doubt", { n: p.doubt_n }), p.doubt); l.id = "cv-doubt"; kept.push(l); }
    if (p.notfor_n) kept.push(this.list(t("says.notfor", { n: p.notfor_n }), p.notfor, x => t(x.why, { a: x.a }), !p.todo));
    if (p.renamed) kept.push(el("p", { class: "note mine", id: "cv-renamed" }, t("rn.convert"), " ", Renamed.link({ of: "convert", id: p.renamed.id, n: p.renamed.n })));
    // What is compressed already can grow: said by the sizes, never by a list of distances.
    if (copies && est?.r && p.todo === est.n) for (const k of ["jpeg", "jxl"]) if (est.r.by[k] > est.in_by[k]) {
      const only = this.tasks.includes("pack");
      kept.push(el("p", { class: "note mine grows" }, t("says.grows." + k, { n: p.kinds[k], a: bytes(est.r.by[k]), b: bytes(est.in_by[k]) }), " ", k === "jpeg" && only && el("button", { class: "link", onclick: () => { this.task = "pack"; this.touched = true; this.render(); } }, t("says.grows_go"))));
    }
    // Of photos that are still being read nobody knows the size: no number, and no warning made of one.
    const early = !App.photos?.done && !need, size = early || !(copies || p.task === "masters") || !est?.r ? 0 : p.todo === est.n ? est.r.size : (p.way || this.results()) && est.in ? est.r.size * p.in_size / est.in : 0, short = !early && p.free && (need || size || p.in_size * (p.task === "pack" ? 0.9 : p.task === "masters" ? 0.7 : 0.25)) > p.free;
    renew(box,
      el("div", { class: "scroll" },
        el("h2", {}, t(look ? "way.would" : "cv.will")),
        el("p", { class: "big" }, el("b", {}, num(p.todo)), " ", p.left_n ? t("way.of", { n: p.of }) : t("photos.photos", { n: p.todo }), bad ? el("span", {}, " " + t("says.bad", { n: bad })) : null),
        need || BACK.includes(p.task) ? el("p", { class: "sub" }, p.todo ? t("says.tiff.room", { a: bytes(need), b: bytes(p.free), drive: p.drive }) : "") : early && p.todo ? el("p", { class: "sub" }, t("cv.size_wait")) : size ? el("p", { class: "sub", "data-tip": "tip.estimate" }, t("cv.size_est", { a: bytes(size), b: bytes(p.in_size) })) : el("p", { class: "sub" }, p.todo ? t("cv.size_now", { b: bytes(p.in_size) }) : ""),
        Ways.outside(p), Ways.tree(p),
        el("div", { class: "says" }, says.filter(Boolean).map(s => el("p", {}, s)), this.colours(p), p.todo ? el("p", { class: "safe" }, t("says.safe")) : el("p", {}, t(p.left_n && [6, 7].includes(p.way?.n) ? "way.none_there" : "says.nothing"))),
        kept, short && el("p", { class: "note bad" }, t("says.space", { a: bytes(p.free) })),
        !early && this.passing(p),
        App.about?.unsafe?.length ? el("p", { class: "note bad" }, t("err.unsafe")) : null),
      el("div", { class: "foot" }, this.other_now && el("p", { class: "note mine", id: "cv-other", role: "alert" }, this.others(p)), el("button", { class: "primary", id: "cv-go", disabled: !chosen.todo || this.waiting || !!App.about?.unsafe?.length, onclick: attempt(() => this.press()) }, chosen.todo ? t(chosen.tiff ? "cv.go.tiff" : chosen.task === "jpeg" ? "cv.go.jpeg" : "cv.go", { n: chosen.todo }) : t("photos.convert"))));
  },

  // Which colours the new files are in, and from which: a profile that is not known is never called "none".
  colours(p) {
    const c = p.colours;
    if (!p.todo || !c) return null;
    const line = (...a) => el("p", { class: "colours" }, a.filter(Boolean).join(periods()));
    if (!COPY_TASKS.includes(p.task) || p.opts.icc === "own") return line(t("says.col.stay", { a: coloursSay(c) }));
    const kinds = c.names.length + !!c.unknown + !!c.reading, a = coloursSay({ ...c, none: 0, grey: 0 }), grey = c.grey && t("says.col.grey_too", { n: c.grey });
    if (More.other(p.opts)) return More.coloursTo(p, c, line, a, grey);
    if (!kinds) return c.none ? line(t("says.col.none"), grey) : line(t("says.col.grey"));
    const say = kinds > 1 || !c.names.length ? "many" : c.names[0][0] === "sRGB" ? "srgb" : "from";
    return line(t("says.col." + say, { a }), c.none && t("says.col.none_too", { n: c.none }), grey);
  },

  // Said by itself, when it is worth it: about the folder for passing files.
  passing(p) {
    const w = p.work;
    if (!p.todo || !w || (!w.short && !w.slow)) return null;
    if (w.short) return el("p", { class: "note mine", id: "work-short" }, t("work.short", { a: bytes(w.need), b: bytes(w.free), c: letter(w.drive) }), " ", Settings.link());
    return el("div", { class: "note mine", id: "work-slow" }, el("p", {}, t("work.slow", { a: letter(w.slow.drive), b: letter(w.slow.better) })), el("div", { class: "links" }, Settings.link(), el("button", { class: "link quiet", onclick: () => { w.slow = null; post("settings", { hint: "slow" }).catch(() => 0); this.panel(); } }, t("work.slow_ok"))));
  },

  list(title, items, why, open = false) {
    return el("details", { class: "names", open }, el("summary", {}, title), el("ul", {}, items.map(x => el("li", {}, el("b", {}, x.name), x.folder && el("small", {}, x.folder), why && el("span", {}, why(x))))));
  },

  // Photos whose name is there already in a file that does not hold them as they are now (gui/convert.py: _held).
  // Never counted among those that are there, and said before them.
  old(p, open = false) {
    if (!p.older_n && !p.differs_n) return null;
    const says = [p.older_n && t("says.older", { n: p.older_n, k: p.there }), p.differs_n && t("says.differs", { n: p.differs_n, k: p.there }), t(p.task === "masters" && p.old.some((x) => x.why === "why.older" && /\.tiff?$/i.test(x.name)) ? "says.old.sync" : "says.old.do", { n: p.older_n + p.differs_n })];
    const n = p.older_n + p.differs_n, both = !!(p.older_n && p.differs_n);
    return el("details", { class: "names old", open }, el("summary", {}, el("b", {}, says.filter(Boolean).join(gap()))), el("ul", {}, p.old.map(x => el("li", {}, el("b", {}, x.name), x.folder && el("small", {}, x.folder), both && el("span", {}, t(x.why)))), n > p.old.length && el("li", {}, t("sw.and_more", { n: n - p.old.length }))));
  },

  // Photos whose JXL names another place: one line with the first of them, never opened by itself.
  moved(p) {
    return el("details", { class: "names moved" }, el("summary", {}, el("span", {}, t("says.moved", { n: p.moved_n, a: p.moved.slice(0, 3).map(x => x.name).join(comma()) }), " ", el("span", { class: "link" }, t("way.all")))),
      el("ul", {}, p.moved.map(x => el("li", {}, el("b", {}, x.name), x.folder && el("small", {}, x.folder))), p.moved_n > p.moved.length && el("li", {}, t("sw.and_more", { n: p.moved_n - p.moved.length }))));
  },

  // --- under way -----------------------------------------------------------------------

  progress() {
    const r = this.run, cv = $("#cv"), box = $("#cv-panel");
    if (cv.className !== "running") {
      cv.className = "running";
      cv.replaceChildren(el("h1", {}), el("p", { class: "left" }), el("div", { class: "track", role: "progressbar", "aria-valuemin": 0, "aria-valuemax": 100 }, el("i")), el("div", { class: "wall" }));
      box.hidden = false;
      fill(box, el("div", { class: "scroll" }, el("h2", {}, taskName(r)), el("dl", {}), el("p", { class: "out", title: r.folder }, r.folder), el("p", { class: "note", id: "run-note" })),
        el("div", { class: "foot" }, el("div", { class: "pace", id: "run-pace" }), el("button", { class: "plain", id: "run-pause", onclick: attempt(async () => this.news(await post("control", { do: this.run.state === "paused" ? "resume" : "pause" }))) }), el("button", { class: "plain", id: "run-stop", onclick: attempt(async () => { const now = this.run.state === "stopping"; if (!now) this.stopSeen = Date.now(); this.news(await post("control", { do: now ? "cancel_now" : "cancel" })); }) })));
    }
    $("h1", cv).replaceChildren(el("b", {}, num(r.done)), " " + t("run.of", { n: r.total }));
    $(".left", cv).textContent = r.state === "paused" ? t(r.active.length ? "run.pausing" : "run.paused") : r.state === "stopping" || r.pace?.measuring && r.pace.phase === "last" ? (r.active.length ? t("run.stopping", { n: r.active.length }) : t("run.ending")) : r.pace?.measuring ? t("pace.measuring") : r.left == null ? t("run.starting") : r.pace?.pressed ? t("pace.left", { t: duration(r.left), n: r.left < 90 ? 1 : 2 }) : t("run.left", { t: duration(r.left) });
    $(".left", cv).append(...(r.rate ? [el("span", {}, "  ·  " + t("run.rate", { n: Math.round(r.rate) }))] : []), ...(r.at ? [el("span", {}, "  ·  " + r.at)] : []));
    $(".track i", cv).style.width = r.progress * 100 + "%"; $(".track", cv).setAttribute("aria-valuenow", Math.round(r.progress * 100));
    const wall = $(".wall", cv), want = [...r.active.map(a => [a.id, true]), ...r.last.slice().reverse().map(id => [id, false])].slice(0, 18);
    const have = new Map([...wall.children].map(c => [c.dataset.id, c]));
    wall.replaceChildren(...want.map(([id, now]) => {
      const c = have.get(id) || el("span", { "data-id": id }, el("img", { alt: "", src: thumb(id), draggable: "false" }));
      c.className = now ? "now" : ""; return c;
    }));
    const saved = r.out ? 1 - r.out / r.in : 0;
    $("dl", box).replaceChildren(...[[t("run.written"), bytes(r.out)], [t("run.from"), bytes(r.in)], !BACK.includes(r.task) && [t("run.saved"), saved > 0 ? num(saved * 100) + "%" : "–"], r.need && [t("run.need"), num(r.need)]].filter(Boolean).map(([a, b]) => el("div", {}, el("dt", {}, a), el("dd", {}, b))));
    $("#run-pause").textContent = t(r.state === "paused" ? "run.resume" : "run.pause");
    // Stop, and once it was pressed "Stop now", which sleeps for a moment: a double click or a held key never reaches it.
    const stopping = r.state === "stopping", asleep = stopping && Date.now() - (this.stopSeen ||= Date.now()) < 900;
    if (!stopping) this.stopSeen = 0;
    if (asleep) { clearTimeout(this.wakes); this.wakes = setTimeout(() => this.busy && !this.showSetup && this.progress(), 950); }
    put($("#run-stop"), t(stopping ? "today.stop_now" : "run.stop"));
    $("#run-pause").disabled = stopping; $("#run-stop").disabled = asleep || !!r.killed;
    $("#run-note").textContent = stopping ? t("run.stop_note") + gap() + t("run.stop_note_now") : "";
    Pace.run(r);
  },

  // The memory, or the drive for passing files, did not hold as many as were asked for.
  fewer: r => (r.lanes < r.asked ? t(r.pace?.why === "room" ? "run.fewer_room" : "run.fewer", { n: r.lanes, m: r.asked, a: letter(r.pace?.drive || "") }) : ""),
  // What the program could not write down when the run ended.
  unsaved(r) {
    const u = r.unsaved, a = letter(u?.drive || "");
    return u ? el("p", { class: "note mine", id: "run-unsaved" }, [u.what.includes("history") && t("res.unsaved_history", { a }), u.lost ? t("res.unsaved_proof", { n: u.lost, a }) : u.what.includes("note") && t("res.unsaved_note", { a }), u.dropped && t("res.unsaved_full", { n: u.dropped })].filter(Boolean).join(gap())) : null;
  },
  title: r => t(r.cancelled ? "res.stopped" : r.failed_n === 1 ? "res.some1" : r.failed_n ? "res.some" : r.task === "tiff" ? "res.tiffs" : r.task === "jpeg" ? "res.jpegs" : "res.all", { n: r.ok, m: r.failed_n }),
  result() {
    const r = this.run, cv = $("#cv"), box = $("#cv-panel"), saved = r.in && !BACK.includes(r.task) ? 1 - r.out / r.in : 0;
    cv.className = "result";
    const good = r.ok && !r.failed_n && !r.cancelled && !r.kept_n && !r.unread && !r.capped;
    const row = (f, text, cls) => el("li", {}, el("img", { src: thumb(f.id), alt: "", onerror: e => e.target.remove() }), el("div", {}, el("b", {}, f.name), f.folder && el("small", {}, f.folder), el("p", {}, text), f.why && el("details", {}, el("summary", {}, t("res.details")), el("small", { class: "out" }, plain(f.why)))), f.log && el("button", { class: "link", onclick: attempt(() => post("reveal", { what: "log", id: f.id })) }, t("res.log")));
    fill(cv,
      el("h1", {}, this.title(r)),
      r.ok ? el("p", { class: "left" }, t("res.sizes", { a: bytes(r.out), b: bytes(r.in), t: duration(r.spent) })) : null,
      r.away ? el("p", { class: "note mine", id: "run-away" }, t("res.away", { c: letter(r.away) })) : r.full ? el("p", { class: "note mine", id: "run-full" }, t(r.full.both ? "work.was_full_both" : r.full.what === "work" ? "work.was_full" : "work.out_full", { c: letter(r.full.drive) }), " ", (r.full.both || r.full.what === "work") && Settings.link()) : r.gone ? el("p", { class: "note mine", id: "run-gone" }, t("prog.run_gone"), " ", el("button", { class: "link", onclick: () => Settings.open("tools") }, t("prog.see"))) : r.lost ? el("p", { class: "note mine", id: "run-lost" }, t("work.was_lost"), " ", Settings.link()) : null,
      faulty(r.faulty),
      good && Make.s?.offer && (r.task === "pack" || r.task === "masters" && r.opts.d <= FREES) ? el("p", { class: "note", id: "next-step" }, t("res.next")) : null,      // (what Free up space can take, once Sync has the folder)
      Make.offer(), Make.frees(), (r.way || r.by_menu) && r.ok && !Make.s?.offer ? el("p", { class: "note", id: "way-again" }, t("way.again")) : null,
      r.proven ? el("p", { class: "proof" }, tick(), t(r.task === "jpeg" ? "res.proven_back" : "res.proven", { n: r.proven })) : null,
      r.made ? el("p", { class: "note", id: "run-made" }, t("res.made", { n: r.made.n, a: madeIn(r.made) }), r.keep && " " + t("res.made.keep")) : null,
      r.copied ? el("p", { class: "note", id: "run-copied" }, t("res.copied", { n: r.copied })) : null,
      r.completed ? el("p", { class: "note" }, t("res.completed", { n: r.completed })) : null,
      r.failed_n ? el("div", { class: "fails" }, el("h2", {}, t("res.failed", { n: r.failed_n })), el("ul", {}, r.failed.map(f => row(f, f.key ? t(f.key, { a: f.a }) : why(f.why))))) : null,
      r.kept_n ? el("div", { class: "fails calm" }, el("h2", {}, t("res.kept", { n: r.kept_n })), el("ul", {}, r.kept.map(f => row(f, whyKept(f.why))))) : null,
      r.skipped?.length ? this.list(t("says.exists", { n: r.skipped_n }), r.skipped) : null,
      this.old(r), r.moved_n ? this.moved(r) : null,
      r.unfit?.length ? this.list(t("res.notfor", { n: r.notfor_n }), r.unfit, x => t(x.key, { a: x.with })) : null,
      More.result(r),
      r.notes?.length ? this.list(t("res.notes", { n: r.notes.length }), r.notes, x => (x.key ? t(x.key) : App.words["class." + x.class] ? t("class." + x.class) + " " + x.why : x.why)) : null,
      r.unread ? el("p", { class: "note bad" }, t("res.unread", { n: r.unread })) : null, r.capped ? el("p", { class: "note bad" }, t("res.capped")) : null,
      r.cut_n ? el("p", { class: "note", id: "run-cut" }, t("res.cut", { n: r.cut_n }), r.cut_there && !r.unsaved?.lost ? gap() + t("res.cut_there", { n: r.cut_there }) : "") : null, this.unsaved(r),
      r.not_started ? el("p", { class: "note" }, t("res.not_started", { n: r.not_started })) : null, this.fewer(r) && el("p", { class: "note" }, this.fewer(r)),
      el("div", { class: "wall" + (good ? " good" : "") }, r.last.slice().reverse().map(id => el("button", { "data-tip": "tip.open_result", onclick: attempt(() => post("reveal", { what: "result", id })) }, el("img", { src: thumb(id), alt: "", draggable: "false" })))));
    box.hidden = false;
    fill(box, el("div", { class: "scroll" }, el("h2", {}, taskName(r)),
        r.ok ? el("p", { class: "big" }, el("b", {}, Math.abs(saved) >= 0.005 ? num(Math.abs(saved) * 100) + "%" : bytes(r.out)), " ", saved >= 0.005 ? t("res.smaller") : saved <= -0.005 ? t("res.bigger") : "") : null,
        r.above > 0 && r.opts.d > MASTER ? el("p", { class: "note mine", id: "run-copy" }, t("cv.not_archive")) : null,
        el("p", { class: "out", title: r.folder }, r.way && r.folders_n > 1 ? t("way.in_folders", { n: r.folders_n, a: r.folder }) : r.folder), el("p", { class: "safe" }, t("res.safe"))),
      el("div", { class: "foot" }, el("button", { class: "primary", onclick: attempt(() => post("reveal", { what: "out" })) }, t("res.open")),
        el("button", { class: "plain", onclick: () => { this.showSetup = true; this.plan = null; this.render(); } }, t("res.again")),
        el("div", { class: "links" }, el("button", { class: "link", onclick: attempt(() => post("reveal", { what: "log" })) }, t("res.runlog")))));
  },

  news(r) {
    const was = this.busy;
    this.run = r;
    busyMark();
    if (!this.showSetup) this.busy ? this.progress() : this.result();
    if (was && !this.busy && App.screen !== "convert") toast(this.title(r));
  },
};

// The scripts speak English and in log lines: the reason without the file name.
const plain = s => s.split(" | ").filter(x => !/^(\[\d+\/\d+\]\s*)?(ERROR|UNREADABLE)\b/.test(x) && !/^[^:]*\.(tiff?|jxl|jpe?g|png)$/i.test(x.trim())).join(". ") || s;
const letter = d => d.replace(":", "");                    // "drive C", in the middle of a sentence
const NO_ROOM = /space left|disk (is )?full|no space|not enough space|Errno 28/i;
const why = s => t(/chosen in jxl-photo/.test(s) ? "fail.program" : /is a reduced (copy|decode)/.test(s) ? "fail.reduced_copy" : /changed while it was being encoded/.test(s) ? "fail.saved_again" : /beside its master/.test(s) ? "why.beside" : /requires jbrd box/.test(s) ? "why.no_jpeg" : UNPACKABLE.test(s) ? "fail.not_packed" : /Getting pixel data failed/.test(s) ? "fail.kind" : /MD5 FAIL/.test(s) ? "fail.md5" : /does not match its integrity record/i.test(s) ? "fail.changed" : /damaged|cut short|corrupt|unreadable|truncated/i.test(s) ? "fail.damaged" : NO_ROOM.test(s) ? "fail.space" : /memory/i.test(s) ? "fail.memory" : "fail.other");

// The reasons the recompressor gives when its rules leave a photo alone.
function whyKept(s) {
  const d = /already lossy at d=([\d.]+)/.exec(s) || /same distance d=([\d.]+)/.exec(s);
  return d ? t("kept.finer", { d: exactly(+d[1]) }) : /film scan \(/.test(s) ? t("kept.scan") : /thumbnail or IR mask/.test(s) ? t("kept.page") : /generation/i.test(s) ? t("kept.again") : t("kept.other");
}

function glyph(k) {
  const s = { masters: '<path d="M9 13h30v24H9zM14 13V9h30v24h-5"/><path class="fill" d="M9 30l9-8 7 6 5-4 9 7v6H9z"/>',
    srgb: '<circle cx="21" cy="20" r="10"/><circle cx="31" cy="20" r="10"/><circle cx="26" cy="28.5" r="10"/><path class="fill" d="M26 22.2l2.8 4.7h-5.6z"/>',
    tiff: '<path d="M12 8h21l7 7v24H12z"/><path d="M33 8v7h7"/><path class="fill" d="M12 33l7-7 6 5 4-3 11 8v3H12z"/><path d="M8 24v-7M4.5 20.500L8 17l3.500 3.500" transform="translate(-3 0)"/>',
    pack: '<rect x="8" y="10" width="36" height="25" rx="2"/><path class="fill" d="M10 33l10-10 7 7 5-4 10 7z"/><path d="M26 3v8M22.500 7.800L26 11l3.500-3.200M26 42v-8M22.500 37.200L26 34l3.500 3.200"/>',
    jpeg: '<rect x="14" y="10" width="30" height="25" rx="2"/><path class="fill" d="M16 33l8-9 6 6 4-3 8 6z"/><path d="M9 29a11 11 0 0 1 0-13M5.300 17.500L9 16l1.200 3.900"/>',
    light: '<rect x="8" y="9" width="30" height="24" rx="2"/><path class="fill" d="M10 31l9-9 6 6 4-3 7 6z"/><path d="M42 13c-7 1-13 7-14 17M42 13c1 8-4 15-12 16M28 34l3-8"/>',
    phone: '<rect x="17" y="5" width="18" height="34" rx="3"/><path d="M24 35.5h4"/><path class="fill" d="M19.5 26l5-5 4 4 2-1.6 2 2V31h-13z"/>' }[k];
  const g = el("i", { class: "glyph" }); g.innerHTML = `<svg viewBox="0 0 52 44">${s}</svg>`; return g;
}
const tick = () => { const i = el("i", { class: "tick" }); i.innerHTML = '<svg viewBox="0 0 16 16"><path d="M3 8.500l3.300 3.200L13 4.800"/></svg>'; return i; };
function busyMark() { const b = Convert.busy, r = $("#rail .ring"); r.hidden = !b; if (b) r.style.setProperty("--p", Convert.run.progress * 360 + "deg"); document.title = b ? `${Math.round(Convert.run.progress * 100)}% - ${programName()}` : programName(); }

on("run", r => Convert.news(r));
on("compared", () => { if (App.screen === "convert" && Convert.showSetup && !Convert.busy) Convert.refresh(); });
on("chosen", () => { if (App.screen === "convert" && Convert.showSetup) Convert.render(); });
on("colours", () => { if (App.screen === "convert" && Convert.showSetup && Convert.plan?.colours?.reading) Convert.refresh(); });      // a name that took longer came
on("collection", () => { Convert.plan = Convert.other_now = Convert.mine = null; Convert.touched = Convert.include = false; if (!Convert.busy) Convert.showSetup = true; });
on("estimated", () => { if (App.screen === "convert" && Convert.showSetup) Convert.panel(); });
page("convert", {
  begin() { Convert.start(); busyMark(); },
  show: () => Convert.render(),
  words() { if (Convert.opts.masters) { $("#cv").className = ""; Convert.render(); } },
});
