"use strict";
// What the menu of jxl-photo has set, in words, wherever it counts: Convert's panel, a preset's card, the pages
// where a routine or a list is made, and a part of Settings with the whole of it. What counts where is found
// out by gui/options.py; a sentence is the word it gives, with what is named in it ("mn." in strings/menu.json).
const SCRIPTS = { jxl_tiff_encoder: "TIFF \u2192 JXL", jxl_tiff_decoder: "JXL \u2192 TIFF", jxl_jpeg_transcoder: "JPEG \u2194 JXL", jxl_recompressor: "JXL \u2192 JXL" };
const WORKS = { masters: "tiff2jxl", pack: "jpeg2jxl", phone: "jxl2jxl", archive_tiff: "tiff2jxl", archive_jpeg: "jpeg2jxl", derive_jxl: "jxl2jxl", export_jpeg: "jxl2jpeg", export_png: "jxl2png", restore_tiff: "jxl2tiff" };      // the parts of a routine, and the kinds of work of a list

const Said = {
  // One sentence; n: how many of the photos it is about, where that is known.
  words(x, n = 0) {
    const [k, a = "", b = ""] = x, v = y => (typeof y === "number" ? exactly(y) : y);
    return t("mn." + k, { a: v(a), b: v(b) }).trim() + (n ? ` (${t("mn.here", { n })})` : "");
  },
  // Some of them below their heading; one alone goes on in the same line.
  note(id, head, list, ...more) {
    if (!list.length) return null;
    return el("div", { class: "note mine said", id }, list.length === 1 ? el("p", {}, head + gap() + list[0] + period()) : [el("p", {}, head), el("ul", {}, list.map(x => el("li", {}, x)))], more);
  },
  see: () => el("button", { class: "link", onclick: () => Settings.open("menu") }, t("mn.see")),
  // A file that can't be read is said wherever something it holds would have been.
  damaged: (m, at) => (m?.damaged ? el("p", { class: "note bad", id: at + "-damaged" }, t("mn.damaged"), " ", Said.see()) : null),

  // Convert: what counts for the photos of this plan (gui/options.py: of_plan).
  plan(p) { return [this.damaged(App.about?.menu, "cv"), p.menu?.length ? this.note("cv-menu", t("mn.counts"), p.menu.map(([k, a, n]) => this.words([k, a], n)), this.see()) : null]; },

  // The card of a preset: what it does besides, and what of the settings file counts for it.
  preset(p, at = "td") {
    const x = p.also;
    if (p.why.length) return null;
    if (!x) return Today.s.menu ? el("p", { class: "note", id: at + "-dim" }, t("mn.dim")) : null;
    const l = x.own.map(y => this.words(y)), news = x.new.length && t("mn.new", { a: x.new.join(comma()) });
    return [this.note(at + "-also", t("mn.preset"), l), news ? el("p", { class: "note mine", id: at + "-new" }, news) : null, this.note(at + "-menu", t("mn.counts"), x.menu.map(y => this.words(y)), this.see()), this.damaged(Today.s.menu, at)];
  },
  short: p => (p.also && (p.also.own.length || p.also.menu.length || p.also.new.length) ? t("mn.card", { n: p.also.own.length + p.also.menu.length + p.also.new.length }) : ""),

  // Where something is being made that will go by them: of these kinds of work.
  works(id, kinds) {
    const m = Today.s?.menu || App.about?.menu, l = [];
    for (const y of kinds.flatMap(k => m?.works[WORKS[k]] || [])) if (!l.some(z => z.join() === y.join())) l.push(y);
    return [this.damaged(m, id), this.note(id, t("mn.counts"), l.map(y => this.words(y)), this.see())];
  },

  // --- the part of Settings

  s: null,
  load: attempt(async () => { Said.s = await post("menu_set"); Said.box(); }),
  value: v => (v === true ? t("yes") : v === false ? t("no") : v == null || v === "" ? "\u2013" : Array.isArray(v) ? v.join(comma()) : typeof v === "number" ? exactly(v) : String(v)),
  box() {
    const box = $("#menu-box"), s = this.s, two = s?.sync && s.sync.file.toLowerCase() !== s.own?.file.toLowerCase();      // (the user's own jxl-photo may have a file of its own beside it; else it is the same one)
    if (!s) return fill(box, el("p", { class: "note busy" }, el("i", { class: "spin" })));
    fill(box, this.part(s.own, "own"), two && [el("h3", {}, t("mn.sync", { a: s.folder })), this.part(s.sync, "sync")],
      el("div", { class: "line" }, el("div", { class: "label" }, el("b", {}, t("mn.change")), el("small", {}, t("mn.change.why"))), el("div", { class: "ctl" }, el("button", { class: "plain", id: "mn-open", onclick: attempt(() => post("menu")) }, t("way.menu")))));
  },
  part(m, of) {
    if (!m && !App.about) return el("p", { class: "note busy" }, el("i", { class: "spin" }));      // the scripts have not answered yet: on("about") below
    if (!m) return el("p", { class: "note" }, t("about.broken"));
    const all = m.changed.map(([script, name, value, usual], n) => ({ script, name, value, usual, class: m.said[n][0], word: m.said[n][1] })), by = new Map();
    for (const x of all) { const k = JSON.stringify([x.name, x.value, x.usual, x.word]); by.has(k) ? by.get(k).scripts.push(x.script) : by.set(k, { ...x, scripts: [x.script] }); }      // (two scripts told the same are one line)
    const rows = [...by.values()], order = ["files", "left", "names", "asked"], seen = rows.filter(x => x.class !== "speed").sort((a, b) => order.indexOf(a.class) - order.indexOf(b.class)), quick = rows.filter(x => x.class === "speed");
    const tells = x => [el("p", { class: "out" }, this.value(x.value)), el("p", { class: "sub" }, `${t("mn.usual", { a: this.value(x.usual) })}  \u00b7  ${t("mn.in_menu", { a: x.name + comma() + listed(x.scripts.map(s => SCRIPTS[s] || s)) })}`)];
    const says = x => (x.word ? upper(this.words(x.word)) + period() : t(App.words["mn.is." + x.name] ? "mn.is." + x.name : x.class === "names" ? "mn.is.names" : "mn.is.other"));
    const no = k => { const l = [...new Set(m.ignored.filter(x => x[2] === k).map(x => x[1]))]; return l.length > 0 && el("p", { class: "note", "data-ignored": k }, t("mn.ignored." + k, { a: listed(l) })); };
    return el("div", { class: "mine-of", "data-of": of }, m.damaged ? el("p", { class: "note bad" }, t("mn.damaged")) : !rows.length && el("p", { class: "note", id: of === "own" ? "mn-none" : false }, t("mn.none")),
      seen.map(x => el("div", { class: "line", "data-set": x.name }, el("div", { class: "label" }, says(x)), el("div", { class: "ctl" }, tells(x)))),
      quick.length > 0 && el("details", { class: "names" }, el("summary", {}, t("mn.speed", { n: quick.length })), el("ul", {}, quick.map(x => el("li", {}, el("b", {}, x.name), el("span", {}, `${this.value(x.value)} (${t("mn.usual", { a: this.value(x.usual) })})`))))),
      no("safety"), no("value"), no("unknown"),
      m.there && el("div", { class: "line" }, el("div", { class: "label" }, el("b", {}, t("mn.file"))), el("div", { class: "ctl" }, el("p", { class: "out" }, m.file), el("button", { class: "plain", "data-file": of, onclick: attempt(() => post("reveal", { what: "menu_file", of })) }, t("mk.show_file")))));
  },
};
on("about", a => { if (Said.s && !Said.s.own && a.menu) Said.load(); });      // (Settings was opened in the first seconds)
