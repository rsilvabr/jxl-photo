"use strict";
// The heart of the program: one photo, the original and its result.
const STOPS = [0, 0.05, 0.1, 0.3, 0.5, 0.7, 1, 2, 5];         // more, up to 25, by the exact distance
// A file that has lost already: the closest steps only make it larger, and a small one may be wanted.
const REDUCED = [0, 0.3, 0.5, 0.7, 1, 2, 5, 10, 15];
// A JPEG, also inside a JXL: 0.3 gives up the way back and saves little more than 0, and 0.7 is close to 0.5. Both can be typed.
const OF_JPEG = [0, 0.5, 1, 2, 5, 10, 15];
const isJpeg = i => i.kind === "jpeg" || i.kind === "jxl" && i.treat === "jpeg";
const hasLost = i => isJpeg(i) || i.kind === "jxl" && i.stored === "lossy";
const stopsFor = list => (!list.length || !list.every(hasLost) ? STOPS : list.every(isJpeg) ? OF_JPEG : REDUCED);
// What cjxl says of a sound JPEG it can't pack: a rare kind, or too much behind the picture.
const UNPACKABLE = /did not transcode it losslessly|JxlEncoderProcessOutput failed|JPEG bitstream reconstruction data could not/i;
const USEFUL = 2;                                            // above it the loss is visible: said beside the button, and Convert's list ends here (more can be typed)
const GAINS = [2, 4, 8, 16, 32, 64];
// The push (gui/push.py), as it is named between the page and the program: so many stops, and "s" behind it for the shadows.
const UP = { e: 2, e4: 4, e6: 6 }, FAR = 4;                    // from there on hardly any edit goes
const upOf = how => how.replace(/s$/, ""), lifted = how => how.endsWith("s");
const pushSays = how => t("push.on." + (upOf(how) && "e") + (lifted(how) ? "s" : ""), { n: UP[upOf(how)] });
// What the words of a step promise, as the verdict's score: at the worst place no difference side by side.
const PROMISED = { 0.5: 80, 1: 80 };

// What a JXL says about itself, read by the scripts and told in words. The
// other kinds have nothing to tell that their name does not.
const Card = {
  known: new Map(),

  of(it) {
    const box = el("div", { class: "card" }), got = this.known.get(it.id);
    if (got) box.append(...this.says(it, got));
    else {
      box.append(el("p", { class: "note busy" }, el("i", { class: "spin" }), t("card.reading")));
      post("what", { id: it.id }).then(r => { this.known.set(it.id, r); box.replaceChildren(...this.says(it, r)); }).catch(e => box.replaceChildren(el("p", { class: "note bad" }, t(e.key || "err.internal"))));
    }
    return box;
  },

  says(it, r) {
    const p = s => el("p", {}, s);
    if (r.unread) return [p(t("why.marks"))];
    if (r.jpeg) return [p(t("card.archive")), p(t("card.archive_sub"))];
    const out = [p(t(r.page ? "card.page" : r.copy ? "card.copy" : r.ours ? (Math.max(r.distance || 0, ...r.chain) > MASTER ? "card.above" : "card.master") : r.distance != null ? "card.made" : "card.unknown"))];
    if (r.distance != null) out.push(p(r.distance ? t("card.distance", { d: dist(r.distance), e: r.effort }) : t("card.lossless")));
    const lossy = r.chain.filter(d => d > 0), times = Math.max(r.generations, lossy.length) + r.before;
    if (times > 1) out.push(p(t("card.times", { n: times }) + (lossy.length > 1 ? ` (${lossy.map(dist).join(" → ")})` : "")));
    else if (times === 1) out.push(p(t("card.once")));
    if (r.origin) out.push(p(t(r.origin.startsWith("jpeg") ? "card.from_jpeg" : r.origin.startsWith("tiff") ? "card.from_tiff" : "card.from", { a: r.origin })));
    // Another program can compress it again and keep the notes: they are told as what is so only when the file's integrity record fits its picture.
    const noted = r.page || r.copy || r.ours || r.origin || r.distance != null;
    if (r.state === "ok") return [...out, el("p", { class: "proof" }, tick(), t("card.data_ok"))];
    return noted ? [p(t("card.notes_" + r.state)), ...out] : out;
  },
};

const Compare = {
  photo: null, d: 0.1, e: 7, results: new Map(), about: new Map(), worst: -1, area: null, estimates: {},
  wished: null,                                              // the distance for TIFFs while a file with one of its own is looked at
  typed: null,                                               // a distance somebody typed that was no step of the list then: it is never moved to one
  jpegs: null,                                               // the distance somebody chose for a JPEG since the program began
  up: "e", hard: null, hunting: "",                          // how far the button brightens; the hard place that is shown: {how, i}; the push one is looked for with
  scope: "photo", push: "", bare: false,                     // photo, copy (resized, as Convert writes it) or folder; the push of push.py; hold shows the copy without sharpening
  key(d = this.d, e = this.e) { return `${d}|${e}`; },
  get r() { return this.results.get(this.key()); },
  get eye() { return Several.on ? Several.v : this.view; },     // what is looked through: one picture, or several (several.js)
  // The difference has its own amplifier: no push under it.
  get how() { return this.view.mode === "diff" ? "" : this.push || (this.bare ? "n" : ""); },
  get pushing() { return this.scope === "folder" ? this.push : this.how === "n" ? "" : this.how; },
  get vkey() { return this.key() + (this.how ? "|" + this.how : ""); },
  // A film scan or an 8-bit TIFF: the encoder has a distance of its own for its master. The list of photos may learn it after the photo was opened.
  get treat() { const p = this.photo, s = !p || p.copy || p.kind !== "tiff" ? "" : this.item?.treat || p.treat; return s === "scan" || s === "8bit" ? s : ""; },
  get scan() { return this.treat === "scan" ? scansOf([this.item?.treat ? this.item : this.photo]) : null; },
  // Nothing is open any more: other photos, or their passing files are gone.
  fresh() {
    this.was = this.item?.id; Several.forget();
    this.photo = null; this.opening = null; this.results.clear(); this.about.clear(); this.worst = -1; Blind.leave(); Sheet.clear();
    if (this.scope !== "photo") this.scope = "photo";
    this.setArea(null); this.view.open(null); this.strip(); this.paint();
  },
  get item() { const id = (this.photo?.id || this.opening || "").split("@")[0]; return App.photos?.items.find(i => i.id === id); },

  // --- the three ways to look: this photo, its small copy, twelve of the folder

  setScope(s) {
    if (s === this.scope && App.screen === "compare") return;
    const was = this.scope, at = this.item;
    Blind.leave(); if (s === "folder") Several.forget();
    this.scope = s;
    if (s === "folder") { this.d = this.suit(this.d, this.stops, this.onlyJpegs ? this.jpegs ?? 0 : null); this.view.latch(false); Sheet.show(); return; }
    if (was === "folder") Sheet.hide();
    if (at && this.photo?.id === this.asId(at.id)) { this.d = this.suit(this.d, stopsFor([at]), this.own(at)); this.paint(); this.view.resize(); this.view.draw(); this.choose(this.d); }
    else { const i = at || Photos.usable()[0]; if (i) this.open(i.id); else this.paint(); }
  },

  // The size and the sharpening are Convert's own: one set for both screens.
  // Another copy is only made when the choosing has come to rest.
  setRecipe(change) {
    Object.assign(Convert.opts.phone, change);
    if (change.d != null) { this.d = change.d; this.wished = null; }
    this.paint();
    clearTimeout(this.recipeTimer);
    this.recipeTimer = setTimeout(() => this.recipe(), 400);
  },
  recipe() {
    const id = this.item?.id;
    if (this.scope !== "copy" || App.screen !== "compare" || !id) return;
    if ((this.opening || this.photo?.id) !== this.asId(id)) this.open(id); else if (this.photo) this.choose(this.d);
  },
  async setBare(on) {
    const p = this.photo;
    if (on && Several.on) this.mode("hold");                  // (there a held picture shows its own original)
    if (!on || !p?.copy || p.copy.sharpen === "none") { if (this.bare) { this.bare = false; this.view.want(this.vkey); this.paint(); this.mode(this.view.mode); } return; }
    if (!p.bare) {
      p.baring = true; this.paint();
      try { await post("bare", { id: p.id }); p.bare = true; } catch (e) { if (e.key !== "err.overtaken") toast(e); } finally { p.baring = false; }
      if (p !== this.photo || !p.bare) { this.paint(); return; }
    }
    this.bare = true; if (this.view.mode === "diff") this.mode("hold");
    this.view.want(this.vkey); this.paint(); this.ask(); this.mode(this.view.mode);
  },

  // From Convert: this distance on a photo, or on its small copy as chosen there.
  lookAt(d, scope) {
    if (this.scope === "folder") Sheet.hide();
    const i = this.item || Photos.usable()[0];
    const jpeg = scope !== "copy" && i?.kind === "jpeg";
    this.wished = jpeg ? this.wished ?? this.d : null; this.d = d; this.scope = scope; this.typed = i && !stopsFor([i]).includes(d) ? d : null;
    if (jpeg) this.jpegs = d;
    if (!i) return;
    const same = this.photo && !this.opening && this.photo.id === this.asId(i.id);
    go("compare");
    if (same) { this.paint(); this.choose(d); } else this.open(i.id, null, true);
  },
  asId(id) { const o = Convert.opts.phone; return this.scope === "copy" ? `${id}@${o.long}-${o.sharpen}` : id; },

  setPush(how) {
    this.push = how;
    if (this.scope === "folder") { Sheet.pictures(); this.pushed(); return; }
    this.view.want(this.vkey); this.pushed(); this.paint(); this.ask();
  },
  // The button switches its number on and off, the small arrow beside it chooses another one.
  setUp(k) { this.up = k; this.setPush(k + (lifted(this.push) ? "s" : "")); },
  pushed() {                                                  // said on the picture as long as it is on
    const pick = $("#push-n"), sig = App.lang + this.up;
    $("#push [data-push=e]").textContent = t("push.e", { n: UP[this.up] });
    if (pick.dataset.sig !== sig) { pick.dataset.sig = sig; pick.replaceChildren(...Object.keys(UP).map(k => el("option", { value: k, selected: k === this.up }, t("push.e", { n: UP[k] })))); }
    for (const b of $$("#push button")) { const on = !!(b.dataset.push === "e" ? upOf(this.push) : lifted(this.push)); b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); }
    const how = this.pushing;
    $("#pushed").hidden = Several.on || !how || (this.scope !== "folder" && !this.photo);
    $("#compare").classList.toggle("pushed", !!how);
    const burnt = !!how && this.scope !== "folder" && !Blind.on && this.view.burnt > 0.7, far = UP[upOf(how)] >= FAR && !Blind.on, says = [App.lang, how, burnt, far, Blind.on, this.hunting].join();
    if (how && $("#pushed").dataset.says !== says) {
      $("#pushed").dataset.says = says;
      $("#pushed").replaceChildren(el("b", {}, pushSays(how)), " ", t(Blind.on ? "push.both" : "push.both_verdict"), ...(burnt ? [el("small", {}, t("push.burnt"), this.hunting ? gap() : " ", this.hunting ? t("cmp.hard_wait") : el("button", { class: "link", onclick: () => this.toHard() }, t("cmp.hard")))] : far ? [el("small", {}, t("push.far"))] : []));
    }
    $("#push").inert = this.view.mode === "diff" && this.scope !== "folder"; $("#push").classList.toggle("off", $("#push").inert);
    if (Several.on) { this.hint(); Several.renew(); }
  },

  // --- opening ----------------------------------------------------------------

  get stops() {
    const i = this.item || this.photo;
    if (this.scope !== "folder") return stopsFor(i ? [i] : []);
    const l = stopsFor(this.sources());
    return l === OF_JPEG && !Photos.usable().every(isJpeg) ? REDUCED : l;      // other JXLs are ticked with the JPEGs
  },
  // From a TIFF at 0.1 to a JPEG: its own distance, 0 as recommended until somebody chooses another for one. To another file
  // that has lost already: its closest step. Back at a TIFF: 0.1 again, or what was chosen for one: what was chosen for a JPEG
  // is no wish for a TIFF.
  suit(d, stops = this.stops, own = null) {
    const last = this.wished ?? d, to = own ?? this.nearest(last, stops);
    this.wished = to === last ? null : last;
    return to;
  },
  // A step of the TIFFs' list that this one has not: its closest one with loss.
  nearest(d, stops) { return !STOPS.includes(d) || stops.includes(d) || d === this.typed ? d : stops.slice(1).reduce((a, b) => (Math.abs(b - d) < Math.abs(a - d) - 1e-9 ? b : a)); },
  // at: a place of the folder's view, looked at as it was shown there, or as close as the JPEG's steps are.
  own(i, at) { return i?.kind !== "jpeg" || this.scope === "copy" ? null : at ? this.nearest(this.d, OF_JPEG) : this.jpegs ?? 0; },

  // at: {x, y}, a place to begin with, at 100 %. exact: the distance is asked for, whatever the file.
  async open(id, at, exact) {
    const it = App.photos?.items.find(i => i.id === id);
    if (!it) return;
    if (this.scope === "folder") { this.scope = "photo"; Sheet.hide(); }
    const same = this.item?.id === id, eye = this.eye, from = same && this.photo && !eye.fitting && !at ? { x: eye.x / this.photo.w, y: eye.y / this.photo.h, k: eye.scale } : null;
    const o = Convert.opts.phone, copy = this.scope === "copy" ? { long: o.long, sharpen: o.sharpen } : null, as = this.asId(id);
    if (this.photo?.id === as || this.opening === as) { go("compare"); if (at && this.photo) { this.choose(this.d); this.goTo(at); } else this.paint(); return; }
    Blind.leave(); Several.pause();
    this.opening = as;
    if (!exact) this.d = this.suit(this.d, stopsFor([it]), this.own(it, at));
    go("compare");
    if (from || !same) this.from = from;                      // the same place in the next copy of it
    this.photo = null; this.bare = false; this.bad = ""; this.results.clear(); this.about.clear(); this.worst = -1; this.setArea(null);
    this.view.open(null);
    this.curtain(it, copy);
    this.strip(); this.paint();
    try {
      const p = await post("open", { id, copy, turn: Sheet.turn });
      if (this.opening !== as) return;
      this.photo = p;
      $("#nav img").src = thumb(id);
      for (const r of p.results) this.results.set(this.key(r.d, r.e), r);
      for (const [d, e, n] of p.about) this.about.set(this.key(d, e), n);
      this.view.open(p);                                     // drawn() takes the small picture away
      if (at) this.goTo(at);
      else if (this.from && this.from.k > this.view.scale) { this.view.fitting = false; this.view.fly(this.from.x * p.w, this.from.y * p.h, this.from.k, 0); }
      this.from = null; Several.resume();
      this.choose(this.d);
    } catch (e) {
      if (this.opening !== as) return;
      Several.wished = false; $("#loading").hidden = true; const its = !["prog.stopped", "cmp.saved_again", "run.no_folder"].includes(e.key);      // is it the photo's own fault?
      if (e.key === "cmp.saved_again") this.lost = id;
      if (!copy && its) it.ok = false; this.bad = t(e.key) + (its ? " " + it.name : "");
      $("#badge").hidden = true; emit("chosen");
    }
    finally { if (this.opening === as) { this.opening = null; this.strip(); this.paint(); this.view.draw(); } }
  },

  // The small picture stands where the photo is going to be, so the photo only
  // gets sharp. It goes when the original is really on the screen.
  curtain(it, copy) {
    const box = $("#loading"), im = $("img", box), r = $("#view").getBoundingClientRect(), small = copy?.long ? Math.min(1, copy.long / Math.max(it.w, it.h, 1)) : 1;
    box.hidden = false; im.src = thumb(it.id); im.hidden = !it.w; $("p span", box).textContent = t(copy ? "cmp.opening_copy" : "cmp.opening");
    const k = it.w ? Math.min((r.width - 40) / it.w, (r.height - 40) / it.h, small / devicePixelRatio) : 0;
    im.style.width = it.w * k + "px"; im.style.height = it.h * k + "px";
  },

  goTo(at) {
    this.eye.fitting = false;
    this.eye.fly(at.x, at.y, 1, 0);
    this.frame([at.x - 128, at.y - 128, at.x + 128, at.y + 128], "worst", true);
  },

  // Once in the program's life: the gesture everything here is about.
  coach() {
    const s = App.state.settings, v = this.view;
    if (!s.hinted && v.holding && v.shown) { s.hinted = true; post("settings", { hinted: true }).catch(() => 0); }
    $("#coach").hidden = s.hinted || !this.photo || !v.shown || v.mode !== "hold" || v.marking || Blind.on;
  },

  async ask() {
    if (!this.photo) return;
    const r = this.r, body = { id: this.photo.id, d: this.d, e: this.e, how: Several.on ? "" : this.pushing, turn: Sheet.turn };
    if (Several.on) Several.ask(true); else if (!r?.full || this.how) body.view = this.view.view();      // (the grid makes its own parts, and pushes them itself)
    try { this.take(await post("want", body)); } catch (e) {
      if (e.key === "work.lost" && this.photo?.id === body.id) { const id = this.item.id; toast(e); this.fresh(); this.open(id); } else if (!["work.lost", "prog.moved", "prog.stopped"].includes(e.key)) toast(e);      // (those two are said by programs.js)
    }
  },

  choose(d) {
    const fine = Programs.fine && (this.scope === "folder" ? App.kinds.size === 1 && App.kinds.has("tiff") : this.kindNow === "tiff" && this.scope !== "copy");
    d = cleanDistance(d, fine);
    const other = d !== this.d;
    if (other) {
      const jpeg = this.kindNow === "jpeg";
      this.wished = jpeg ? this.wished ?? this.d : null; this.typed = this.stops.includes(d) ? null : d; if (jpeg) this.jpegs = d;
    }
    this.d = d;
    if (this.scope === "folder") { Sheet.ask(); this.paint(); this.askEstimate(); this.remember(); return; }
    if (other) this.worst = this.worst >= 0 ? 0 : -1;
    this.view.latch(false);                                  // a new result is asked for: it has to be seen
    this.view.want(this.vkey); if (Several.on) Several.chosen();
    this.paint(); this.ask(); this.askEstimate(); this.areaScore(); this.remember();
  },

  remember() {                                                // the next start begins here
    clearTimeout(this.saveTimer);
    const s = App.state.settings, d = this.wished ?? this.d;
    if (d <= USEFUL && (s.d !== d || s.e !== this.e)) this.saveTimer = setTimeout(() => { s.d = d; s.e = this.e; post("settings", { d: s.d, e: s.e }).catch(() => 0); }, 800);
  },

  take(r) {                                                   // news of a result
    const k = this.key(r.d, r.e), old = this.results.get(k);
    this.results.set(k, { ...old, ...r });
    if (r.full !== old?.full || (r.parts?.length || 0) !== (old?.parts?.length || 0) || JSON.stringify(r.parts) !== JSON.stringify(old?.parts))
      for (const x of [k, k + "|n"]) this.view.refresh(x, r.full);
    if (k === this.key() && r.size && !old?.size) this.askEstimate();
    if (k === this.key() && r.score != null && old?.score == null) this.areaScore();
    if (r.score != null && old?.score == null) this.askMap();
    Several.news(r); this.paint();
  },

  // --- the panel -----------------------------------------------------------------

  paint() {
    const p = this.photo, item = this.item, many = this.scope === "folder";
    press($("#scope"), "scope", this.scope); $("#scope").hidden = !App.photos || !Photos.usable().length;
    $("#scope [data-scope=folder]").disabled = Photos.usable().length < 2;
    $("#compare").classList.toggle("folder", many); $("#compare").classList.toggle("resized", this.scope === "copy"); $("#sheet").hidden = !many; $("#others").hidden = !many;
    this.pushed(); this.kindLine(); $(".how").textContent = t(this.kindNow === "jpeg" ? "cmp.how_jpeg" : this.kindNow === "jxl" ? "cmp.how_jxl" : "cmp.how_sub");
    this.resize();
    if (many) { $("#bar").inert = $("#cmp-panel").inert = false; this.ladder(); this.exact(); Sheet.paint(); this.useButton(); return; }
    $("#cmp-none").hidden = !!(p || this.opening); $("#cmp-none p").textContent = this.bad || t("cmp.none"); $("#bar").inert = !p || !!Several.round; $("#cmp-panel").inert = !!Several.round || !p && this.scope !== "copy";      // another size can be chosen while one is made
    this.ladder(); this.exact(); this.cost(); this.card();
    const r = this.r, w = r?.worst || [], b = $("#worst-go");
    const how = this.pushing, hard = how && p?.hard?.[how], at = hard?.length && this.hard?.how === how ? this.hard.i : -1;      // with a push on it goes where that shows a loss first
    b.disabled = !p || (how ? !!this.hunting : !!r?.unmeasured || (r?.score != null && !w.length)); b.dataset.tip = how ? "tip.hard" : "tip.worst";
    b.textContent = how ? (this.hunting ? t("cmp.hard_wait") : at >= 0 ? t("cmp.hard_n", { i: at + 1, n: hard.length }) : t("cmp.hard")) : this.worst >= 0 && w.length ? t("cmp.worst_n", { i: this.worst + 1, n: w.length, s: Math.floor(w[this.worst][2]) }) : t("cmp.worst");
    b.classList.toggle("wait", how ? !!this.hunting : !!this.flyWhenKnown);
    $("#worst-prev").hidden = $("#worst-next").hidden = !(how ? at >= 0 && hard.length > 1 : this.worst >= 0 && w.length > 1);
    this.useButton();
    this.hint();
    $("#verdict").replaceChildren(...(p ? [this.verdict(p, r), Blind.beside(p, r)].filter(Boolean) : []));
    this.badge();
  },

  // --- is a step any good? Said by the sizes that were measured, never by a list

  get onlyJpegs() { return !!App.kinds && App.kinds.size === 1 && App.kinds.has("jpeg"); },
  // Two estimates of a folder: as masters, where a JPEG is kept whole, or as copies made of the pixels.
  ek(d = this.d, copies = this.onlyJpegs && d > 0, e = this.e) { return this.key(d, e) + (copies ? "c" : "") + [...App.kinds]; },
  measured(d) {
    if (!d && this.scope === "folder" && this.onlyJpegs) return this.packed();
    return (this.scope === "folder" ? this.estimates[this.ek(d)]?.r : this.results.get(this.key(d)))?.size || 0;
  },
  // About how large it would be, until it is made (guess.py): only ever shown, nothing is decided by it.
  guessed(d) { const r = this.scope !== "folder" && this.results.get(this.key(d)); return r?.size || r?.state === "error" ? 0 : (this.scope !== "folder" && this.about.get(this.key(d))) || 0; },
  packed() { return this.sources().reduce((a, i) => a + i.size, 0) * 0.8; },          // JPEGs without loss, about
  // The size that costs no quality at all: the file as it is, or step 0.
  // {size, by}: by "zero", or "own" (only for what is compressed already).
  free() {
    const p = this.photo, many = this.scope === "folder", all = many ? this.sources().reduce((a, i) => a + i.size, 0) : 0;
    const zero = this.measured(0), own = many ? (this.onlyJpegs ? all : 0) : p && !p.copy && p.kind !== "tiff" ? p.size : 0;
    return zero && (!own || zero <= own) ? { size: zero, by: "zero" } : own ? { size: own, by: "own" } : null;
  },
  // Why a step brings nothing: "zero", "own", or "" when it does (or nobody knows yet).
  idle(d, size = this.measured(d), free = this.free()) { return size && free && size >= free.size && (d > 0 || free.by === "own") ? free.by : ""; },
  get kindNow() { return this.scope === "folder" ? (this.onlyJpegs ? "jpeg" : "") : this.scope === "copy" ? "copy" : (this.photo || this.item)?.kind || ""; },
  // A JPEG, or a JXL that holds one, itself and not a smaller copy of it.
  get ofJpeg() { return this.kindNow === "jpeg" || this.kindNow === "jxl" && this.stops === OF_JPEG; },
  // Is this JPEG smaller packed? Said only when it is known, so never of a folder: its size is an estimate.
  get smaller() { const size = this.scope === "photo" && this.measured(0); return size > 0 && size < (this.photo?.size || 0); },
  // A rare JPEG that no script can pack: Convert makes nothing of it.
  get odd() { return this.scope === "photo" && this.kindNow === "jpeg" && UNPACKABLE.test(this.results.get(this.key(0))?.error || ""); },
  // What is recommended for this kind of photo, as Convert and the scripts have it by themselves (docs/guide_archive_tiffs.md,
  // docs/guide_jpeg_archive.md): [the distance, why in a word], or null where nothing is, or where it is not known yet.
  get best() {
    const p = this.photo || this.item, k = this.kindNow;
    const free = i => i.kind !== "tiff" || i.treat === "8bit" || i.treat === "scan" && scansOf([i]).d === 0;       // is kept without loss, whatever the distance
    if (this.scope === "folder") return this.onlyJpegs ? [0, ""] : this.sources().length && this.sources().every(free) ? [0, ""] : [0.1, "tiff"];
    if (k === "copy" || !p || this.odd || this.idle(0)) return null;              // (a rare JPEG that can't be packed, or a file that gets no smaller)
    if (k === "jpeg") return [0, ""];
    if (k === "png") return [0, "png"];
    if (k !== "tiff") return null;
    if (this.treat === "8bit") return [0, "8bit"];
    if (this.treat === "scan") return this.scan.d === 0 ? [0, this.scan.guess ? "" : "scan"] : null;       // (another distance was chosen for scans: that is said below)
    return App.photos?.done && p.bits > 8 ? [0.1, "tiff"] : null;                  // until all are read it may turn out to be a scan
  },
  // One quiet line above it all: which kind of photo this is, and what is recommended for it.
  kindLine() {
    const p = this.photo || this.item, k = this.kindNow, best = this.best, box = $("#cmp-kind");
    box.hidden = !p || this.scope !== "photo";
    if (box.hidden) return;
    const is = this.treat === "scan" ? t(this.scan.guess ? "cmp.is.scan_q" : "cmp.is.scan") : k === "tiff" ? (p.bits ? t("cmp.is.tiff", { n: p.bits }) : "TIFF") : k === "jxl" && this.item?.treat === "jpeg" ? t("cmp.is.packed") : k.toUpperCase();
    box.replaceChildren(el("b", {}, is), best ? ` · ${t("cmp.best", { d: best[0] ? dist(best[0]) : t("cmp.best0") })}${best[1] && " · " + t("cmp.best." + best[1])}` : "");
  },
  // The mark beside the name of the step that is recommended: filled where hardly anything speaks for another one, a JPEG's 0.
  // Read aloud it is "Lossless, recommended".
  mark(d, why) { return !why && this.best?.[0] === d && el("em", { class: "rec" + (this.kindNow === "jpeg" ? " strong" : "") }, el("span", {}, comma()), t("cmp.recommended")); },
  stepSays(d, why) {
    const k = this.kindNow, near = d === 0.05 || d === 0.1 || d === 0.3;
    if (why) return [t(why === "zero" ? "gain.over_zero" : k === "jpeg" ? "gain.over_jpeg" : "gain.over_own"), t(this.scope === "folder" ? "gain.none_all" : "gain.none")];
    if (!d && this.odd) return [t("d.0.odd"), t("d.0.odd.m")];
    // A master is made from the original: a JPEG, a JXL or a smaller copy never becomes one.
    if (!d && k === "jpeg") return [t("d.0.jpeg"), t(this.smaller ? "d.0.jpeg.less" : "d.0.jpeg.m")];
    const own = near && k !== "tiff" && k !== "png" && k ? `d.${d}.near` : !d && (k === "copy" || k === "jxl") ? "d.0." + k : "";
    if (own) return [t(own), t(own + ".m")];
    // The verdict decides by this photo: where it finds more than the words say, they step back.
    const score = this.scope !== "folder" ? this.results.get(this.key(d))?.score : null;
    // Of a file that has lost already nobody knows how large a step comes out before it is made: no word of a lighter one.
    return [t(d === 0.1 ? "d.0.1.master" : d === 0.5 && this.ofJpeg ? "d.0.5.jpeg" : "d." + d), t(score != null && score < PROMISED[d] ? "d.harder" : d === 2 && k === "copy" ? "d.2.copy.m" : `d.${d}` + (this.stops !== STOPS && [0.7, 5, 10, 15].includes(d) ? ".lost.m" : ".m"))];
  },
  why() {                                                     // the sentence under the sizes, for a step that brings nothing
    const free = this.free(), by = this.idle(this.d), k = this.kindNow;
    if (!by) return null;
    const words = k === "jpeg" ? (by === "zero" ? t("gain.jpeg_zero", { a: bytes(free.size) }) : t("gain.jpeg_own")) + gap() + t("gain.jpeg") : by === "own" ? t(k === "jxl" ? "gain.jxl" : "gain.own") : t("gain.zero", { a: bytes(free.size) });
    return el("div", { class: "why" }, el("p", {}, words), by === "zero" && el("button", { class: "link", onclick: () => this.choose(0) }, t("gain.go")));
  },
  sized: (size, whole) => { const p = (size / whole - 1) * 100; return Math.abs(p) < 0.5 ? t("cost.same") : p < 0 ? t("cost.saved", { p: num(-p, p < -99 ? 1 : 0) }) : t("cost.bigger", { p: num(p) }); },

  useButton() {
    const b = $("#use"), copy = this.scope === "copy", k = this.kindNow, by = this.idle(this.d), odd = this.odd, stay = k === "jxl" && by === "own";
    const p = this.photo, r = this.r, kept = this.scope !== "folder" && !!r?.kept, jxl = this.scope !== "folder" && (this.photo ? this.item : null)?.kind === "jxl";
    // What Convert would leave alone is known by its own command, so for a JXL the button waits for that.
    $("#use-note").hidden = !(this.d > USEFUL) || !(p || this.scope === "folder"); $("#use-note").textContent = t("cv.too_far");
    const no = this.scope !== "folder" && r?.state === "error" || jxl && !r?.size, scan = this.scope === "photo" && p ? this.scan : null, at = scan?.d ?? this.d, always = this.scope === "photo" && p && (k === "png" || scan?.d === 0 || (this.treat === "8bit" && this.d <= 0.1));      // a master without loss, whatever the distance
    this.packing = k === "jpeg" && (!this.d || !!by);                // no gain, or step 0: the JPEG itself, packed
    b.disabled = odd || stay || kept || no || (copy && !this.photo);
    b.textContent = t(odd ? "cmp.use_odd" : kept ? "cmp.use_kept" : stay ? "cmp.use_stay" : this.packing ? (this.scope === "folder" ? "cmp.use_packs" : "cmp.use_pack") : copy ? (this.d ? "cmp.use_copy" : "cmp.use_copy0") : k === "jpeg" || k === "jxl" ? (this.d ? "cmp.use_srgb" : "cmp.use_srgb0") : always || !at ? "cmp.use_lossless" : "cmp.use", { d: at ? dist(at) : t("d.0") });
  },

  // The size and the sharpening, when a resized copy is looked at.
  resize() {
    const box = $("#resize"), p = this.photo, o = Convert.opts.phone;
    box.hidden = this.scope !== "copy";
    if (box.hidden || !o) return;
    const sharp = o.sharpen !== "none" && p?.copy?.sharpen === o.sharpen, i = this.item, small = !!i?.w && Math.max(i.w, i.h) <= o.long;
    const sig = [App.lang, o.long, o.sharpen, this.d === Convert.phone.d, Convert.other, sharp, small, this.bare, !!p?.baring, i?.id, o.icc].join();
    if (box.dataset.sig === sig) return;                      // a size that is being typed is left alone
    box.dataset.sig = sig;
    fill(box, el("h2", {}, t("cv.size")), Convert.sizes(o.long, v => this.setRecipe({ long: v })), small && el("p", { class: "note" }, t("cv.small_one", { n: Math.max(i.w, i.h) })),
      el("h2", {}, t("cv.sharpen")), Convert.sharpenings(o.sharpen, v => this.setRecipe({ sharpen: v })),
      el("label", { class: "check bare", "data-tip": "tip.bare" }, el("input", { type: "checkbox", checked: this.bare || !!p?.baring, disabled: !sharp || !!p?.baring, onchange: e => this.setBare(e.target.checked) }), el("i"), el("span", {}, t(p?.baring ? "cmp.baring" : "cmp.bare")), p?.baring && el("i", { class: "spin" })),
      Convert.recipeLine({ ...o, d: this.d }, () => this.setRecipe(Convert.phone)), o.icc !== "srgb" && el("p", { class: "note", id: "cmp-srgb" }, t("mo.cmp_srgb")));
  },

  card() {                                                    // how a JXL was made: only when asked
    const box = $("#cmp-card"), it = this.photo && this.item?.kind === "jxl" ? this.item : null, sig = it?.id + App.lang;
    box.hidden = !it;
    if (box.open && it && box.dataset.of !== sig) { box.dataset.of = sig; $("div", box).replaceChildren(Card.of(it)); }
  },

  ladder() {
    const box = $("#ladder"), many = this.scope === "folder", list = many ? this.sources() : null, stops = this.stops, lossy = this.ofJpeg, steps = stops.join() + lossy;
    // The bars are shares of the original files, or of the largest result when one is larger still.
    const sizes = stops.map(d => this.measured(d)), free = this.free(), whole = Math.max(1, ...sizes, many ? list.reduce((a, i) => a + i.size, 0) : this.photo?.copy ? 0 : this.photo?.size || 0);
    if (box.dataset.steps !== steps) {
      const first = !box.dataset.steps;
      box.dataset.steps = steps;
      box.replaceChildren(...stops.map(d => el("button", { role: "radio", "data-d": d, "data-tip": d > USEFUL && "tip.artifacts", onclick: () => this.choose(d) },
        el("b"), el("span", { class: "n" }), el("span", { class: "s" }), el("span", { class: "m" }), el("i", {}, el("u")))));
      if (lossy) box.firstElementChild.after(el("p", { role: "presentation" }));       // 0 is the JPEG itself; below it stand the copies of it
      if (first) box.addEventListener("keydown", e => {
        const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
        if (!step) return;
        e.preventDefault(); e.stopPropagation(); this.stepStop(step); $(`#ladder [data-d="${this.d}"]`)?.focus();
      });
    }
    let any = false;
    if (lossy) $("p", box).textContent = t("cmp.with_loss");
    let says = "";
    const lines = $$("button", box);
    lines.forEach((b, i) => {
      const d = stops[i], isOn = d === this.d, r = many ? this.estimates[this.ek(d)]?.r : this.results.get(this.key(d)), why = this.idle(d, sizes[i], free), [name, more] = this.stepSays(d, why), mark = this.mark(d, why), n = $(".n", b), sig = name + (mark ? mark.className + mark.textContent : "");
      any ||= isOn; if (isOn) says = more;
      b.classList.toggle("on", isOn); b.setAttribute("aria-checked", isOn); if (isOn) b.setAttribute("aria-describedby", "step-says"); else b.removeAttribute("aria-describedby"); b.tabIndex = isOn ? 0 : -1;
      $("b", b).textContent = dist(d); if (n.dataset.sig !== sig) { n.dataset.sig = sig; n.replaceChildren(...(mark ? [el("span", {}, name), mark] : [name])); } $(".m", b).textContent = more; b.classList.toggle("idle", !!why);
      // The size without loss takes the longest, so it is made last of all; until then the line says so.
      const about = this.guessed(d), s = $(".s", b), later = !d && !isOn && !sizes[i] && !about && !many && !!this.photo && this.meanwhile && r?.state !== "error" && r?.state !== "running";
      // The word itself has no room beside every name, and a name that breaks would move the list: it stands over the numbers, once.
      const text = about ? "≈ " + bytes(about) : sizes[i] ? bytes(sizes[i]) : r?.state === "error" ? "–" : later ? t("cmp.later") : "";
      if (s.dataset.says !== text + App.lang) { s.dataset.says = text + App.lang; s.replaceChildren(...(about ? [el("abbr", { "aria-label": t("cmp.about", { a: "" }) }, "≈"), text.slice(1)] : [text])); }
      s.classList.toggle("later", later); if (about) s.dataset.tip = "tip.about"; else delete s.dataset.tip;
      b.classList.toggle("has", !!(sizes[i] || about)); b.classList.toggle("about", !!about);
      b.classList.toggle("run", many ? isOn && Sheet.busy : r?.state === "running" && !r.size);
      $("u", b).style.width = (sizes[i] || about ? Math.min(100, Math.max(0.8, 100 * (sizes[i] || about) / whole)) : 0) + "%";
    });
    if (!any) lines[2].tabIndex = 0;
    $("#about-key").hidden = !$(".about", box);
    if (this.stops === STOPS && this.d && this.d <= 0.5) $("#step-says").dataset.tip = "tip.stands"; else delete $("#step-says").dataset.tip;      // (what "up to so many stops" was measured by)
    $("#step-says").replaceChildren(...(says ? [el("b", {}, dist(this.d)), " " + says] : []));                      // below the list: in it, a click would move the lines under the pointer
    // Empty places nobody fills: one link does it, for this photo.
    $("#all-steps").hidden = many || !this.photo || !!this.opening || this.meanwhile || stops.every((d, i) => sizes[i] || d === this.d || this.results.get(this.key(d))?.state === "error");
  },

  // Are the other distances worked out while one is looked at? (ahead.py; the choice is in Settings)
  get meanwhile() { return App.ahead.on || (!!this.photo && App.ahead.all === this.photo.id); },
  ahead() {
    const a = App.ahead, now = $("#ahead-now");
    press($("#set-ahead"), "v", a.choice);
    now.hidden = a.choice !== "auto"; now.textContent = t(a.on ? "ahead.yes" : "ahead.no." + a.why, { n: Math.round(a.s || 0) });
  },

  stepStop(s) {
    const stops = this.stops, i = stops.findIndex(d => d >= this.d - 1e-9), at = i < 0 ? stops.length : i, onStop = stops[at] === this.d;
    const to = stops[s > 0 ? at + (onStop ? 1 : 0) : at - 1];
    if (to !== undefined) this.choose(to);
  },

  // The slider is finer where the eye is: 0, then 0.05 to the end by even ratios.
  toSlider: d => (d === 0 ? 0 : d < 0.05 ? 4 : 6 + 94 * Math.log(d / 0.05) / Math.log(MAX_D / 0.05)),
  fromSlider: x => (x < 3 ? 0 : 0.05 * (MAX_D / 0.05) ** (Math.max(0, x - 6) / 94)),
  exact() {
    const s = $("#d-range"), n = $("#d-num");
    if (document.activeElement !== s || !this.sliding) s.value = this.toSlider(this.d);
    if (document.activeElement !== n) n.value = dist(this.d);
    s.style.setProperty("--at", s.value + "%");
    s.setAttribute("aria-valuetext", dist(this.d));
  },

  cost() {
    const p = this.photo, r = this.r, out = [], size = p?.size || 0;
    if (p) {
      const i = this.item, small = p.copy && i?.w && Math.max(i.w, i.h) <= p.copy.long_side;
      out.push(el("dl", {},
        el("div", {}, el("dt", {}, t(p.copy ? "cost.photo" : "cost.original")), el("dd", {}, bytes(size))),
        el("div", {}, el("dt", {}, t(p.copy ? "cost.copied" : "cost.result")), el("dd", { class: "now" }, r?.size ? bytes(r.size) : r?.state === "error" ? "–" : [this.guessed(this.d) ? el("span", { class: "about", "data-tip": "tip.about" }, t("cmp.about", { a: bytes(this.guessed(this.d)) })) : "", el("i", { class: "spin" })]))));
      if (r?.size) out.push(el("p", { class: "saved" }, this.sized(r.size, size)), r.kept ? el("div", { class: "why kept" }, el("p", {}, t("cmp.kept") + gap() + whyKept(r.kept))) : this.why());
      out.push(p.copy ? el("p", { class: "folder" }, t(p.copy.sharpen === "none" ? "cost.copy_plain" : "cost.copy", { n: Math.max(p.w, p.h) }) + (small ? gap() + t("cv.small_one", { n: Math.max(p.w, p.h) }) : "")) : this.folderLine());
      out.push(el("p", { class: "facts", title: p.own_profile && p.own_profile !== p.profile ? p.own_profile : false }, [`${num(p.w)} × ${num(p.h)}`, t("cost.bits", { n: p.bits }), p.profile === "?" ? t("col.all.unknown") : p.profile || t("cost.no_profile")].join("  ·  ")), this.treat && el("p", { class: "note treat" }, this.scan ? scanSays("v.scan", this.scan) : t("v." + this.treat)));
    }
    $("#cost").replaceChildren(...out.filter(Boolean));
  },

  sources: () => Photos.usable().filter(i => i.kind !== "jxl"),
  folderLine() {
    const list = this.sources();
    if (list.length < 2 || (this.scope !== "folder" && (this.photo.kind === "jxl" || (this.photo.kind === "jpeg" && !this.onlyJpegs)))) return null;      // among TIFFs the sum is of masters, and this is a copy
    const x = this.estimates[this.ek()];
    if (x === undefined || (x && !x.r)) return el("p", { class: "folder" }, t("cost.folder_wait", { n: list.length }));
    return el("p", { class: "folder", "data-tip": "tip.estimate" }, t("cost.folder", { n: x.n, a: bytes(x.r.size), b: bytes(x.in) }));
  },

  // The words are those SSIMULACRA 2 gives its own scale.
  level: s => (s >= 90 ? "none" : s >= 80 ? "hard" : s >= 70 ? "maybe" : "yes"),
  verdict(p, r) {
    if (r?.state === "error") return el("p", { class: "verdict bad" }, t("v.error"), el("small", { title: r.error }, why(r.error)), NO_ROOM.test(r.error) && Settings.link());
    if (r?.unmeasured) return el("p", { class: "verdict bad" }, t("v.unmeasured"), el("small", {}, r.unmeasured));
    if (r?.score == null) return el("p", { class: "verdict wait" }, el("i", { class: "spin" }), t(r?.measuring ? "v.measuring" : "v.wait"));
    const k = r.identical ? (p.kind === "jpeg" ? "jpeg" : "same") : this.level(r.score), notes = [];
    if (!r.identical) notes.push(t("v.score", { s: Math.floor(r.score) }));
    if (this.odd) notes.push(t("v.odd"));
    if (this.area && this.area.score != null && !r.identical) notes.push(t("v.area_" + this.level(this.area.score), { s: Math.floor(this.area.score) }));
    if (p.kind === "png" && !p.copy && this.d > 0) notes.push(t("v.png"));
    return el("div", { class: "verdict " + k, "data-tip": r.identical ? "tip.same" : "tip.verdict" }, el("p", {}, t("v." + k)), notes.map(n => el("small", {}, n)));
  },

  askEstimate() {
    clearTimeout(this.estTimer);
    const many = this.scope === "folder", copies = this.onlyJpegs && this.d > 0, k = App.kinds && this.ek();
    if (this.scope === "copy" || !(many || this.photo) || this.sources().length < 2) return;
    if (many ? this.estimates[k]?.r : this.estimates[k]?.exact || !this.r?.size) return;      // after this photo's own true size
    this.estTimer = setTimeout(() => post("estimate", { d: this.d, e: this.e, kinds: [...App.kinds], copies, scan: Convert.opts.masters.scan }).catch(() => 0), 500);
  },

  // --- on the photo -----------------------------------------------------------------

  badge() {
    const v = this.view, b = $("#badge"), p = this.photo;
    this.coach();
    b.hidden = !p || Blind.on;
    if (Blind.on) { $("#view").classList.remove("original"); Blind.looked(); }
    if (!p || Blind.on) { $("#working").hidden = true; return; }
    const [d, e] = (v.shown || "|").split("|").map(Number);
    const what = v.shown ? v.visible : "original", bare = (v.shown || "").endsWith("|n");
    const name = d === 0 ? t("d.0") : t("cmp.distance", { d: dist(d) });
    b.dataset.what = what;
    const map = what === "diff" && v.lens === "map", there = v.map?.key === v.shown;
    $("#view").classList.toggle("original", what === "original" && v.holding);
    $("b", b).textContent = what === "original" ? t(bare ? "cmp.bared" : v.latched ? "cmp.latched" : "cmp.original") : map ? t(there ? "cmp.map_on" : "cmp.map_wait") : what === "diff" ? t("cmp.diff_on", { n: GAINS[$("#gain input").value - 1] }) : t("cmp.result");
    $("span", b).textContent = what === "original" ? "" : name + (e !== this.e ? ` · ${t("cmp.effort")} ${e}` : "");
    b.hidden = what === "split";
    $("#split .l").textContent = t(bare ? "cmp.bared" : "cmp.original");
    $("#split .r").textContent = `${t("cmp.result")} · ${name}`;
    const r = this.r, late = v.next !== v.shown || v.blank;
    $("#working").hidden = !late || r?.state === "error";
    if (late) $("#working span").textContent = t(v.shown && v.next === v.shown ? "cmp.this_part" : v.next.split("|").slice(0, 2).join() === (v.shown || "").split("|").slice(0, 2).join() ? (this.pushing ? "push.making" : "cmp.this_part") : "cmp.making", { d: this.d ? dist(this.d) : t("d.0") });
  },

  drawn() {                                                    // things that follow the photo
    const v = this.eye, p = this.photo;
    if (!p) return;
    if (!Several.on && !v.bare && !this.opening) $("#loading").hidden = true;
    const pc = v.scale * 100, fit = v.fitting;
    $("#where").textContent = `${num(pc, pc < 10 ? 1 : 0)}%`;
    for (const b of $$("#zooms button")) b.classList.toggle("on", b.dataset.zoom === "fit" ? fit : !fit && Math.abs(v.scale - b.dataset.zoom) < 0.001);
    const view = v.view(), nav = $("#nav"), small = view[2] - view[0] < p.w * 0.98 || view[3] - view[1] < p.h * 0.98;
    nav.hidden = !small;
    if (small) {
      const [mw, mh] = Several.on ? Several.nav : [168, 132], k = Math.min(mw / p.w, mh / p.h);
      nav.style.width = p.w * k + "px"; nav.style.height = p.h * k + "px";
      Object.assign($("i", nav).style, { left: view[0] * k + "px", top: view[1] * k + "px", width: Math.max(4, (view[2] - view[0]) * k) + "px", height: Math.max(4, (view[3] - view[1]) * k) + "px" });
    }
    if (Several.on) return;
    const f = $("#frame"), a = this.framed;
    f.hidden = !a;
    if (a) {
      const [x0, y0] = v.toScreen(a.rect[0], a.rect[1]), [x1, y1] = v.toScreen(a.rect[2], a.rect[3]);
      Object.assign(f.style, { left: x0 + "px", top: y0 + "px", width: x1 - x0 + "px", height: y1 - y0 + "px" });
    }
    if (v.mode === "split") { $("#split").style.left = v.split * 100 + "%"; $("#split").setAttribute("aria-valuenow", Math.round(v.split * 100)); }
    if (v.blank !== this.wasBlank) { this.wasBlank = v.blank; this.badge(); }
    if (this.pushing) this.pushed();                         // (what is on the screen now may be burnt out)
  },

  mode(m) {
    if (m === "many") return Several.show();
    const v = this.view;
    Several.wished = false; Several.hide();
    if (m !== v.mode) v.latch(false);
    v.mode = m;
    press($("#modes"), "mode", m); press($("#lens"), "lens", v.lens);
    $("#split").hidden = m !== "split"; $("#lens").hidden = m !== "diff"; $("#gain").hidden = m !== "diff" || v.lens !== "raw";
    v.gain = GAINS[$("#gain input").value - 1]; $("#gain output").textContent = "×" + v.gain;
    this.hint(); this.askMap();
    if (this.photo && v.next && v.next !== this.vkey) { v.want(this.vkey); this.ask(); }
    v.draw(); this.badge(); this.pushed();
  },
  hint() {                                                      // the difference has its words on the photo, not beside the tools
    if (Several.on) { $("#hint").textContent = t(UP[upOf(this.pushing)] >= FAR ? "push.far" : "sv.hint"); $("#legend").hidden = true; return; }
    const v = this.view, diff = v.mode === "diff" && !v.marking, [a, bar, b] = $("#legend").children, map = v.lens === "map";
    $("#hint").textContent = diff ? "" : t("hint." + (v.marking ? "mark" : v.mode) + (this.how === "n" && !v.marking ? ".bare" : ""));
    a.textContent = t(map ? "legend.less" : "hint.diff"); b.textContent = map ? t("legend.more") : ""; bar.hidden = !map;
    $("#legend").hidden = !diff || !this.photo;
  },

  // The map of the result on the screen, when it is there and somebody looks at it.
  async askMap() {
    const v = this.view, k = v.shown, p = this.photo;
    if (!p || !k || v.mode !== "diff" || v.lens !== "map" || v.map?.key === k || this.results.get(k)?.score == null || this.mapping === k) return;
    this.mapping = k;
    const [d, e] = k.split("|").map(Number);
    try {
      const m = new Uint8Array(await post("map", { id: p.id, d, e }));
      if (p === this.photo && k === v.shown && m.length) { v.setMap(k, m); this.badge(); }
    } catch (x) { toast(x); }
    finally { this.mapping = null; }
    if (v.shown !== k) this.askMap();
  },

  frame(rect, cls, passing, kind) {
    clearTimeout(this.frameTimer);
    $("#frame span").textContent = kind ? t("place." + kind) : "";
    this.framed = rect ? { rect } : null;
    $("#frame").className = cls || "";
    if (rect && passing) this.frameTimer = setTimeout(() => $("#frame").classList.add("gone"), 1700);
    this.view.draw();
  },

  // --- the worst part -------------------------------------------------------------------

  // Where the photo shows a loss first after the push that is on (gui/places.py): looked for once, some seconds.
  async hunt() {
    const p = this.photo, how = this.pushing;
    if (!p || !how) return null;
    if (p.hard?.[how]) return p.hard[how];
    if (this.hunting) return null;
    this.hunting = how; this.paint();
    try { (p.hard ||= {})[how] = (await post("hard", { id: p.id, how })).places; } catch (e) { if (e.key !== "err.overtaken") toast(e); } finally { this.hunting = ""; this.paint(); }
    return p === this.photo && how === this.pushing ? p.hard?.[how] || null : null;
  },
  // byItself: nobody asked for it, so it stays where it is when somebody has looked elsewhere meanwhile.
  async toHard(step = 0, byItself = false) {
    const w = await this.hunt(), how = this.pushing;
    if (!w || byItself && Several.looked) return;
    if (!w.length) { if (Several.on) return Several.noHard(); toast(t("cmp.hard_none")); return this.toWorst(step, true); }
    const i = this.hard?.how === how && this.hard.of === this.photo.id ? (this.hard.i + step + w.length) % w.length : 0, [x, y] = w[i];
    this.hard = { how, i, of: this.photo.id };
    this.eye.fitting = false;
    this.eye.fly(x, y, Math.max(2, Math.min(4, this.eye.scale)), 480);
    this.frame([x - 128, y - 128, x + 128, y + 128], "worst", true);
    this.paint();
  },
  toWorst(step = 0, plain = false) {
    if (this.pushing && !plain) return this.toHard(step);
    const w = this.r?.worst || [];
    if (!this.photo) return;
    if (!w.length) { this.flyWhenKnown = this.r?.score == null; this.paint(); return; }
    this.flyWhenKnown = false;
    this.worst = this.worst < 0 ? 0 : (this.worst + step + w.length) % w.length;
    const [x, y] = w[this.worst];
    this.eye.fitting = false;
    this.eye.fly(x, y, Math.max(1, Math.min(4, this.eye.scale > 1.001 ? this.eye.scale : 1)), 480);
    this.frame([x - 128, y - 128, x + 128, y + 128], "worst", true, w[this.worst][3]);
    this.paint();
  },

  // --- the user's own area -----------------------------------------------------------------

  marking(on) {
    this.view.marking = on; this.coach();
    $("#mark").classList.toggle("on", on || !!this.area); $("#mark").setAttribute("aria-pressed", on);
    $("#gl").classList.toggle("marking", on);
    this.hint();
  },
  setArea(rect) {
    this.area = rect ? { rect, score: null } : null;
    $("#mark span").textContent = t(rect ? "cmp.unmark" : "cmp.mark");
    this.frame(rect, "area"); this.marking(false);
    if (rect) {
      const k = Math.min(this.view.c.width / (rect[2] - rect[0]), this.view.c.height / (rect[3] - rect[1])) * 0.86;
      this.view.fitting = false;
      this.view.fly((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2, k > 1 ? Math.min(8, Math.floor(k)) : k, 420);
      this.areaScore();
    } else this.paint();
  },
  async areaScore() {
    if (!this.area || !this.photo || this.r?.score == null) return;
    const a = this.area, k = this.key();
    const s = (await post("region", { id: this.photo.id, d: this.d, e: this.e, rect: a.rect.map(Math.round) })).score;
    if (a === this.area && k === this.key()) { a.score = s; this.paint(); }
  },
  markStart(e) {
    const c = this.view.c, a = this.view.toPhoto(e.clientX, e.clientY), box = $("#rubber"), p = this.photo;
    const cl = q => [Math.min(p.w, Math.max(0, q[0])), Math.min(p.h, Math.max(0, q[1]))];
    let rect = null;
    c.setPointerCapture(e.pointerId);
    const move = m => {
      const [u, v] = [cl(a), cl(this.view.toPhoto(m.clientX, m.clientY))];
      rect = [Math.min(u[0], v[0]), Math.min(u[1], v[1]), Math.max(u[0], v[0]), Math.max(u[1], v[1])];
      const s = this.view.toScreen(rect[0], rect[1]), z = this.view.toScreen(rect[2], rect[3]);
      box.hidden = false;
      Object.assign(box.style, { left: s[0] + "px", top: s[1] + "px", width: z[0] - s[0] + "px", height: z[1] - s[1] + "px" });
    };
    c.addEventListener("pointermove", move);
    c.addEventListener("pointerup", () => {
      c.removeEventListener("pointermove", move); box.hidden = true;
      if (rect && rect[2] - rect[0] >= 32 && rect[3] - rect[1] >= 32) this.setArea(rect); else this.marking(false);
    }, { once: true });
  },

  // --- the other photos ----------------------------------------------------------------------

  strip() {
    const list = Photos.usable(), box = $("#strip"), now = this.item?.id;
    const folded = App.state.settings.fold ?? innerHeight < 760;
    box.hidden = list.length < 2 || folded; $("#fold").hidden = list.length < 2;
    $("#fold").classList.toggle("up", folded); $("#fold").dataset.tip = folded ? "strip.unfold" : "strip.fold"; $("#fold").setAttribute("aria-expanded", !folded); $("#fold").setAttribute("aria-label", t($("#fold").dataset.tip));
    const sig = (App.photos?.id || "") + [...(App.kinds || [])] + list.length;
    if (box.dataset.sig !== sig) {
      box.dataset.sig = sig;
      this.stripSeen?.disconnect();
      this.stripSeen = new IntersectionObserver(es => { for (const e of es) if (e.isIntersecting) { e.target.firstChild.src ||= thumb(e.target.dataset.id); this.stripSeen.unobserve(e.target); } }, { root: box, rootMargin: "400px" });
      box.replaceChildren(...list.map(i => el("button", { "data-id": i.id, title: i.name, onclick: () => this.open(i.id) }, el("img", { alt: i.name, draggable: "false", onload: e => e.target.classList.add("in"), onerror: e => e.target.parentNode.remove() }))));
      for (const b of box.children) this.stripSeen.observe(b);
    }
    for (const b of box.children) b.classList.toggle("on", b.dataset.id === now);
    $(".on", box)?.scrollIntoView({ block: "nearest", inline: "center", behavior: calm.matches ? "auto" : "smooth" });
  },
  other(step) {
    const list = Photos.usable(), i = list.findIndex(x => x.id === this.item?.id);
    if (list[i + step]) this.open(list[i + step].id);
  },

  keys(e) {
    const v = this.eye;
    if (Blind.on) return Blind.keys(e);
    if (Several.on && Several.key(e)) return;
    if (e.key.toLowerCase() === "g" && !e.ctrlKey && !e.altKey && Photos.usable().length > 1) { e.preventDefault(); return this.setScope(this.scope === "folder" ? "photo" : "folder"); }
    if (this.scope === "folder") return Sheet.keys(e);
    if (!this.photo || e.altKey) return;
    if (e.ctrlKey) {
      if (e.key === "ArrowRight") this.other(1); else if (e.key === "ArrowLeft") this.other(-1);
      else if (e.key === "0") v.fit(); else if (e.key === "=" || e.key === "+") v.zoomTo(v.scale * 1.5); else if (e.key === "-") v.zoomTo(v.scale / 1.5);
      return;
    }
    const onSlider = e.target.matches("input[type=range], #ladder button, #split, .seg button[role=radio]"), pan = 90;
    const k = e.key.toLowerCase();
    if (k === " " && e.target.closest("button, summary")) return;      // the keyboard is on a button: it is pressed
    if (k === " ") { if (!e.repeat) { v.spaceHeld = true; v.hold(true); } e.preventDefault(); return; }
    if (k.startsWith("arrow") && !onSlider) { v.pan(...{ arrowleft: [pan, 0], arrowright: [-pan, 0], arrowup: [0, pan], arrowdown: [0, -pan] }[k]); e.preventDefault(); return; }
    const f = { 0: () => v.fit(), f: () => v.fit(), 1: () => v.zoomTo(1), 2: () => v.zoomTo(2), 4: () => v.zoomTo(4), "+": () => v.zoomTo(v.scale * 1.5), "=": () => v.zoomTo(v.scale * 1.5), "-": () => v.zoomTo(v.scale / 1.5),
      w: () => this.toWorst(e.shiftKey ? -1 : 1), o: () => { if (!e.repeat) v.latch(!v.latched); this.badge(); }, h: () => this.mode("hold"), s: () => this.mode("split"), v: () => this.mode("many"), d: () => (!Several.on && v.mode === "diff" ? this.lens(v.lens === "map" ? "raw" : "map") : this.mode("diff")), m: () => { if (!Several.on) $("#mark").click(); },
      "[": () => this.stepStop(-1), "]": () => this.stepStop(1), pageup: () => this.stepStop(-1), pagedown: () => this.stepStop(1),
      p: () => this.nextPush(e.shiftKey), b: () => Blind.start(),
      escape: () => { if (Several.on) return; if (v.marking) this.marking(false); else if (this.area) this.setArea(null); } }[k];
    if (f) { e.preventDefault(); f(); }
  },

  lens(k) { this.view.lens = k; this.mode("diff"); },
  // P: brighter, the shadows, both, neither. Shift+P: the next number of stops.
  nextPush(other) {
    if ($("#push").inert) return;
    const up = !!upOf(this.push), s = lifted(this.push), keys = Object.keys(UP);
    if (other) return this.setUp(up ? keys[(keys.indexOf(this.up) + 1) % keys.length] : this.up);
    this.setPush(up && s ? "" : s ? this.up + "s" : up ? "s" : this.up);
  },

  start() {
    this.d = App.state.settings.d; this.e = App.state.settings.e; $("#effort").value = this.e;
    this.view = new Viewer($("#gl"), {
      settled: () => { if (this.photo && this.scope !== "folder" && (!this.r?.full || this.how) && !this.view.ready) this.ask(); },
      changed: () => { this.badge(); this.askMap(); }, drawn: () => this.drawn(), mark: e => this.markStart(e),
    });
    if (this.view.broken) toast("err.gl");
    $("#zooms").addEventListener("click", e => { const z = e.target.dataset.zoom; if (z) z === "fit" ? this.eye.fit() : this.eye.zoomTo(+z, undefined, undefined, 260); });
    $("#modes").addEventListener("click", e => e.target.dataset.mode && this.mode(e.target.dataset.mode));
    $("#lens").addEventListener("click", e => e.target.dataset.lens && this.lens(e.target.dataset.lens));
    $("#fold").addEventListener("click", () => { const f = !$("#strip").hidden; App.state.settings.fold = f; post("settings", { fold: f }).catch(() => 0); this.strip(); });
    $("#gain input").addEventListener("input", () => this.mode("diff"));
    $("#mark").addEventListener("click", () => (this.area ? this.setArea(null) : this.marking(!this.view.marking)));
    $("#worst-go").addEventListener("click", () => this.toWorst(0));
    $("#worst-next").addEventListener("click", () => this.toWorst(1)); $("#worst-prev").addEventListener("click", () => this.toWorst(-1));
    $("#use").addEventListener("click", () => { const s = this.scope; Convert.fromCompare(this.packing ? 0 : this.d, this.e, s === "copy" ? "copy" : s === "folder" ? [...App.kinds][0] : this.photo.kind); go("convert"); });
    $("#scope").addEventListener("click", e => { const s = e.target.closest("button")?.dataset.scope; if (s) this.setScope(s); });
    $("#push").addEventListener("click", e => { const k = e.target.dataset.push, up = upOf(this.push), s = lifted(this.push) ? "s" : ""; if (k) this.setPush(k === "e" ? (up ? "" : this.up) + s : up + (s ? "" : "s")); });
    $("#push-n").addEventListener("change", e => this.setUp(e.target.value));
    // In a low window the end of the panel is out of sight, and the thin bar at its side is easily missed.
    const seen = $("#cmp-panel .scroll"), last = $("#exact"), below = () => { $("#below").hidden = !last.offsetParent || last.getBoundingClientRect().bottom <= seen.getBoundingClientRect().bottom + 1; };
    new IntersectionObserver(below, { root: seen, threshold: [0, .5, 1] }).observe(last); new ResizeObserver(below).observe(seen); seen.addEventListener("scroll", below, { passive: true });
    // The hint in the bar is whole or not there: the tips of the buttons say the same.
    const hint = $("#hint"), fits = () => hint.classList.toggle("cut", hint.scrollWidth > hint.clientWidth + 1);
    new ResizeObserver(fits).observe(hint); new MutationObserver(fits).observe(hint, { childList: true, characterData: true, subtree: true });
    $("#below").addEventListener("click", () => seen.scrollTo({ top: seen.scrollHeight, behavior: calm.matches ? "auto" : "smooth" }));
    const s = $("#d-range"), n = $("#d-num");
    s.addEventListener("input", () => { this.sliding = true; const d = Math.round(this.fromSlider(+s.value) * 100) / 100; n.value = dist(d); s.style.setProperty("--at", s.value + "%"); clearTimeout(this.slideTimer); this.slideTimer = setTimeout(() => this.choose(d), 140); });
    s.addEventListener("change", () => (this.sliding = false));
    n.addEventListener("change", () => { const d = typed(n.value); if (isFinite(d)) this.choose(d); n.value = dist(this.d); }); n.addEventListener("focus", () => n.select());
    const ef = $("#effort");
    ef.addEventListener("input", () => { $("#effort-out").textContent = ef.value; ef.style.setProperty("--at", (ef.value - 1) / 8 * 100 + "%"); });
    ef.addEventListener("change", () => { this.e = +ef.value; this.worst = -1; this.choose(this.d); });
    ef.dispatchEvent(new Event("input"));
    // the divider
    const sp = $("#split"), at = x => { const r = $("#view").getBoundingClientRect(); this.view.split = Math.min(0.99, Math.max(0.01, (x - r.left) / r.width)); this.view.draw(); };
    sp.addEventListener("pointerdown", e => { sp.setPointerCapture(e.pointerId); sp.onpointermove = m => at(m.clientX); });
    sp.addEventListener("pointerup", () => (sp.onpointermove = null)); sp.addEventListener("lostpointercapture", () => (sp.onpointermove = null));
    sp.addEventListener("keydown", e => { const s = { ArrowLeft: -0.02, ArrowRight: 0.02 }[e.key]; if (s) { this.view.split = Math.min(0.99, Math.max(0.01, this.view.split + s)); this.view.draw(); e.preventDefault(); } });
    // the little map
    const nav = $("#nav"), jump = e => { const r = nav.getBoundingClientRect(), p = this.photo, v = this.eye; v.touched?.(); v.anim = null; v.x = (e.clientX - r.left) / r.width * p.w; v.y = (e.clientY - r.top) / r.height * p.h; v._clamp(); v.draw(); };
    nav.addEventListener("pointerdown", e => { nav.setPointerCapture(e.pointerId); jump(e); nav.onpointermove = jump; });
    nav.addEventListener("pointerup", () => (nav.onpointermove = null)); nav.addEventListener("lostpointercapture", () => (nav.onpointermove = null));
    addEventListener("resize", () => { this.strip(); Sheet.layout(); });
    addEventListener("keyup", e => { const v = this.eye; if (e.key === " " && v.spaceHeld) { v.spaceHeld = false; v.hold(false); } });
    this.mode("hold");
  },

  words() { this.paint(); if (Several.on) { this.hint(); Several.words(); } else this.mode(this.view.mode); $("#mark span").textContent = t(this.area ? "cmp.unmark" : "cmp.mark"); },
};

on("ahead", a => { App.ahead = a; Compare.ahead(); if (Compare.photo) Compare.paint(); });
const askAhead = attempt(async () => emit("ahead", await post("ahead")));
on("settings", askAhead);                                    // what it means on this computer now: asked when somebody reads it
$("#set-ahead").addEventListener("click", attempt(async e => { const v = e.target.dataset.v; if (v) { await post("settings", { ahead: v }); await askAhead(); } }));
$("#all-steps").addEventListener("click", attempt(async () => emit("ahead", await post("ahead", { do: "all", id: Compare.photo.id }))));
on("size_about", r => { if (r.id === Compare.photo?.id) { Compare.about.set(Compare.key(r.d, r.e), r.size); Compare.paint(); } });
on("part", r => { if (r.id === Compare.photo?.id) { Compare.lastPart = r.ms; Compare.take(r); } });
on("part_error", r => { if (r.id === Compare.photo?.id) console.warn("part", r.error); });
on("push", r => {
  if (r.id !== Compare.photo?.id) return;
  if (r.error) return toast({ key: "push.failed", detail: r.error });
  Compare.view.refresh("o||" + r.how, false); if (r.side === "r") Compare.view.refresh(`${r.d}|${r.e}|${r.how}`, r.full);
});
on("result", r => {
  if (r.id !== Compare.photo?.id) return;
  Compare.take(r);
  if (Compare.flyWhenKnown && Compare.r?.score != null) Compare.toWorst(0, true);
  else if (Compare.worst >= 0 && Compare.key(r.d, r.e) === Compare.key() && r.score != null) Compare.paint();
});
$("#cmp-card").addEventListener("toggle", () => Compare.card());
on("estimate", x => { if (App.kinds && (x.scan ?? null) === (Convert.opts.masters?.scan ?? null)) Compare.estimates[Compare.ek(x.d, x.copies, x.e)] = x; if (Compare.photo) Compare.paint(); emit("estimated"); });
on("estimate", () => { if (Compare.scope === "folder") Compare.paint(); });
on("collection", () => { Compare.estimates = {}; Compare.fresh(); Compare.was = ""; });
on("chosen", () => Compare.strip());
// The photo that is open was saved again, or went (gui/library.py: again): nothing of the old one stays.
on("photos", p => {
  const id = (Compare.photo?.id || Compare.opening || Compare.lost || "").split("@")[0];
  if (!id || p.id !== App.photos?.id || p.items.some(i => i.id === id)) return;
  const now = p.items.find(i => i.was === id);
  Compare.estimates = {}; Compare.lost = ""; Compare.bad = ""; Compare.fresh();
  if (App.screen === "compare" && now) Compare.open(now.id); else Compare.was = now?.id;
});
page("compare", {
  start() { App.ahead = App.state.ahead; Compare.start(); Sheet.start(); },
  show() {
    if (Compare.scope === "folder") Sheet.show();
    else if (!Compare.photo && !Compare.opening) { const all = Photos.usable(), i = all.find(x => x.id === Compare.was) || all[0]; if (i) Compare.open(i.id); }
    else Compare.recipe();                                   // Convert may have another size or sharpening by now
    Compare.paint(); Compare.view.resize(); Compare.view.draw(); Several.back();
  },
  leave() { Blind.leave(); Several.left(); if (Compare.scope === "folder") Sheet.hide(); },
  words() { Compare.words(); Compare.ahead(); },
  keys: e => Compare.keys(e),
});
