"use strict";
// The choices of Convert that a newcomer never needs, most of them under "More options", with the
// usual one chosen; "Show the command"; and the way back from History ("Do it again").
// The distance of film scans is chosen for the photos that are open: with others it is what the settings say again.
const SCANS = [0, 0.05, 0.1, 0.3, 0.5, 1];

const More = {
  names: {},                                                 // of the profile files that were chosen: "file:SUM" -> as the user knows it
  cmd: null,                                                 // {key, lines}: for which choices the command was asked
  again: null,                                               // what a past run asked for and is not so any more: {at, said, task, kinds}

  seg: (list, now, pick) => Convert.seg(list, now, pick),
  icc: o => (o.icc === "adobe" ? "Adobe RGB" : o.icc?.startsWith("file:") ? More.names[o.icc] || Convert.plan?.profile || t("mo.file") : o.icc === "own" ? t("cv.own") : "sRGB"),
  other: o => o.icc === "adobe" || !!o.icc?.startsWith("file:"),

  // --- the rows

  // A PNG: 8 or 16 bits. There is no distance and no quality to choose.
  bits(o, row) { return row(t("mo.bits"), this.seg([8, 16].map(n => [n, t("mo.bits.n", { n })]), o.bits, v => Convert.set("bits", v)), t("mo.png" + o.bits)); },

  // The colours of the smaller copies: the two usual ones where they were, a third one beside them once it was chosen below.
  colours(o, row) {
    const own = o.format !== "jpeg", other = this.other(o);
    if (!own && !other) return null;
    const list = [["srgb", "sRGB"], ...(own ? [["own", t("cv.own")]] : []), ...(other ? [[o.icc, this.icc(o)]] : [])];
    return row(t("cv.colours"), this.seg(list, o.icc, v => Convert.set("icc", v)), other ? t("mo.dull") + (o.format === "jxl" ? gap() + t("mo.no_compare") : "") : t(o.icc === "own" ? "cv.own_sub" : "cv.srgb_sub") + (o.icc === "own" && o.format === "jxl" ? gap() + t("mo.no_compare") : ""));
  },
  otherColours(o, row) {
    const file = !!o.icc?.startsWith("file:");
    return row(t("mo.colours"), el("div", { class: "seg", id: "mo-colours" }, el("button", { class: o.icc === "adobe" ? "on" : "", "aria-pressed": o.icc === "adobe", onclick: () => Convert.set("icc", o.icc === "adobe" ? "srgb" : "adobe") }, "Adobe RGB"),
      file && el("button", { class: "on", "aria-pressed": true, onclick: () => Convert.set("icc", "srgb") }, this.icc(o)),
      el("button", { "aria-pressed": false, id: "mo-file", onclick: attempt(() => this.pick()) }, t(file ? "mo.file.other" : "mo.file"))), t("mo.colours.sub"));
  },
  async pick() {
    const r = await post("profile", { title: t("mo.pick_icc") });
    if (r.cancelled) return;
    this.names[r.icc] = r.name;
    Convert.set("icc", r.icc);
  },

  // --- what is chosen in the fold, and the way back from it

  // The names of the choices under "More options" that are other than usual. What was left to the settings counts by what they say.
  odd() {
    const o = Convert.opts[Convert.task], usual = App.state.defaults[Convert.task], a = App.about || {}, set = { bits: a.tiff?.bits || 16, pack: a.tiff?.pack || "zip", preview: a.tiff?.preview || "yes", turned: a.turned || "original" };
    const is = { icc: () => this.other(o) && !this.other(usual), scan: () => o.scan != null && o.scan !== a.scan_distance, beside: () => o.beside && !this.no_beside() };
    return (this.fold || []).filter(k => (is[k] ? is[k]() : k in set ? (o[k] || set[k]) !== set[k] : o[k] !== usual[k]));
  },
  usual() {
    const o = Convert.opts[Convert.task], usual = App.state.defaults[Convert.task], had = this.odd();
    for (const k of had) o[k] = usual[k];
    if (had.includes("scan")) Compare.estimates = {};
    Convert.other_now = null; Convert.render();
    $("#cv details summary")?.focus({ preventScroll: true });
  },
  // Beside the name of the fold, open or closed.
  tally() {
    const box = $("#more-odd"), n = this.odd().length;
    if (!box) return;
    if (!n) return box.replaceChildren();
    renew(box, el("span", { id: "more-n" }, t("mo.odd", { n })), el("button", { class: "link", id: "more-usual", onclick: e => { e.preventDefault(); e.stopPropagation(); this.usual(); } }, t("mo.usual")));
  },

  // A photo that was turned in the camera, as JPEG. Only of photos that were JPEGs; every other copy is upright.
  turned(o, row) {
    if (o.format !== "jpeg" || !["jpeg", "jxl"].some(k => Convert.kinds.has(k))) return null;
    const set = App.about?.turned || "original";
    return row(t("mo.turned"), this.seg(["original", "upright"].map(k => [k, t("mo.turned." + k)]), o.turned || set, v => Convert.set("turned", v === set ? "" : v)), t("mo.turned.sub"));
  },

  // The TIFF that comes back. Until something is chosen it is what jxl-photo's settings say, and that is shown as chosen.
  tiff(o, row) {
    const set = App.about?.tiff || {}, bits = o.bits || set.bits || 16, pack = o.pack || set.pack || "zip";
    return [row(t("mo.bits"), this.seg([16, 8].map(n => [n, t("mo.bits.n", { n })]), bits, v => Convert.set("bits", v)), t("mo.tiff" + bits)),
      row(t("mo.pack"), this.seg([["zip", "ZIP"], ["lzw", "LZW"], ["none", t("mo.pack.none")]], pack, v => Convert.set("pack", v)), t(`mo.pack.${pack}.why`)), this.preview(o, row, set.preview || "yes")];
  },
  // Its small preview. Where the menu took it away only the menu brings it back: the scripts have no word for that.
  preview(o, row, set) {
    const seg = this.seg([["yes", t("yes")], ["no", t("no")]], o.preview || set, v => Convert.set("preview", v === "no" ? v : ""));
    if (set === "no") $("button", seg).disabled = true;
    return row(t("mo.preview"), seg, t(set === "no" ? "mo.preview.menu" : "mo.preview.sub"));
  },
  eight: o => (o.bits || App.about?.tiff?.bits) === 8,

  // The distance of film scans, where there are some, or may be. Above 0 the one sentence stands there, whoever chose it.
  scans(o, row) {
    const list = Convert.sources.filter(i => i.kind === "tiff"), set = App.about ? App.about.scan_distance : 0;
    if (!list.length || set != null && App.photos.done && !list.some(i => i.treat === "scan")) return null;
    const now = o.scan ?? set, all = now == null || SCANS.includes(now) ? SCANS : [...SCANS, now].sort((a, b) => a - b), name = d => (App.words["d." + d] ? t("d." + d) : "");
    return row(t("mo.scan"), el("div", { class: "pick" }, el("select", { id: "mo-scan", "aria-label": t("mo.scan"), onchange: e => { const v = e.target.value === "same" ? null : +e.target.value; Convert.set("scan", v === set ? null : v); } },
      set == null && el("option", { value: "same", selected: now == null }, t("mo.scan_same")), all.map(d => el("option", { value: d, selected: d === now }, `${dist(d)}  ${name(d)}`)))), (now ?? o.d) > 0 ? el("span", { class: "warn", id: "mo-scan-warn" }, t("mo.scan_warn")) : t("mo.scan_sub"));
  },
  // The same sentence in the panel, when some of the photos are scans.
  scanWarn(p) {
    if (p.task !== "masters" || !p.kinds.tiff) return null;
    if (App.about && App.about.scan_distance == null && p.opts.scan == null) return p.opts.d > 0 ? t("says.scan_same") + gap() + t("mo.scan_warn") : null;
    return (p.scans?.n || p.looking) && (p.opts.scan ?? p.scans?.d ?? App.about?.scan_distance) > 0 ? t("mo.scan_warn") : null;
  },

  // The original beside a JXL that could not keep everything.
  no_beside() { const way = Ways.way?.n; return way === 0 || way === 8 ? "mo.beside_there" : way === 3 || way === 4 ? "mo.beside_again" : ""; },
  beside(o, row) {
    const no = this.no_beside();
    const seg = this.seg([[false, t("mo.beside.off")], [true, t("mo.beside.on")]], o.beside && !no, v => Convert.set("beside", v));
    if (no) for (const b of $$("button", seg)) b.disabled = true;
    return row(t("mo.beside"), seg, t(no || "mo.beside_sub"));
  },
  // The way was changed: that row says something else now.
  placed() {
    const box = $("#mo-beside"), o = Convert.opts[Convert.task];
    if (box && "beside" in o) { renew(box, ...this.beside(o, Convert.row).childNodes); this.tally(); }
  },

  // --- the words of the panel

  // What the run does to the copies besides, where the page has it only in a row that may be closed.
  shapes(p) {
    const l = sharpOf(p.opts.sharpen);
    return [l && t("says.sharp_own", { a: exactly(l[0]), b: exactly(l[1]), c: exactly(l[2]) }), p.opts.turned && (p.kinds.jpeg || p.kinds.jxl) && t("says.turned." + p.opts.turned)];
  },

  // Copies as PNG, or in colours of one's own choice. Null: the usual sentences say it.
  says(p, what) {
    const o = p.opts;
    if (!COPY_TASKS.includes(p.task) || o.format !== "png" && !this.other(o)) return null;
    const file = t("says.file." + o.format + (o.format === "png" ? o.bits : ""), { n: p.todo }), px = o.long ? t("says.file.px", { px: o.long }) : "";
    const d = o.format === "png" ? t("d.0") : o.format === "jpeg" ? t("says.file.q", { n: o.quality }) : o.d ? t("cmp.distance", { d: dist(o.d) }) : t("d.0");
    return t("says.copies", { n: p.todo, what, file, c: o.icc === "own" ? t("says.file.own") : this.icc(o), px, d });
  },
  coloursTo(p, c, line, a, grey) {
    const b = this.icc(p.opts), kinds = c.names.length + !!c.unknown + !!c.reading;
    if (!kinds) return c.none ? line(t("says.col.to_none", { b }), grey) : line(t("says.col.grey"));
    const say = kinds > 1 || !c.names.length ? "to_many" : c.names[0][0] === b ? "to_same" : "to";
    return line(t("says.col." + say, { a, b }), c.none && t("says.col.none_too", { n: c.none }), grey);
  },
  // What is there already is not looked at again: a run that was ended by force, or one from before this was chosen, may have left it without its original.
  besideSays: p => (p.opts.beside ? [p.todo && t("says.beside", { a: bytes(p.in_size) }), (p.exists_n || p.prove) && t("says.beside_there")].filter(Boolean).join(gap()) : null),

  // --- the end

  result(r) {
    const b = r.beside;
    if (!b) return null;
    return [b.n ? Convert.list(t("res.beside", { n: b.n, a: bytes(b.bytes) }), b.rows) : !b.not_n && r.ok ? el("p", { class: "note", id: "run-beside" }, t("res.beside_none")) : null,
      b.not_n ? Convert.list(t("res.beside_not", { n: b.not_n }), b.not, x => t("res.beside_" + x.state)) : null];
  },

  // --- the command

  key: () => JSON.stringify([Convert.task, Convert.opts[Convert.task], Convert.asked_for, Ways.way, App.photos?.id, App.photos?.turn, Convert.plan?.sign]),
  command() {
    const p = Convert.plan, open = this.cmd?.key === this.key() && !Convert.waiting ? this.cmd : null;
    const link = el("button", { class: "link", id: "cmd-show", "aria-expanded": !!open, onclick: attempt(async () => { if (open) { this.cmd = null; return this.redraw(); } const key = this.key(), a = await post("command", { task: Convert.task, opts: Convert.opts[Convert.task], ...Convert.asked_for, way: Ways.way }); this.cmd = { key, lines: a.lines, lang: App.lang }; this.redraw(); $("#cmd-text")?.scrollIntoView({ block: "nearest" }); }) }, t(open ? "cmd.hide" : "cmd.show"));
    if (!open) return [link];
    const text = open.lines.map(l => (typeof l === "string" ? l : "# " + t(l[0], { a: l[1] }))).join("\n");
    if (!text) return [link, el("small", {}, t("cmd.none"))];
    return [link, el("small", {}, t("cmd.what")), el("pre", { class: "out", id: "cmd-text", tabindex: 0 }, text), el("button", { class: "plain", id: "cmd-copy", onclick: attempt(async e => {
      const b = e.currentTarget || $("#cmd-copy");
      try { await navigator.clipboard.writeText(text + "\n"); } catch { getSelection().selectAllChildren($("#cmd-text")); document.execCommand("copy"); }
      b.textContent = t("cmd.copied"); setTimeout(() => { if (b.isConnected) b.textContent = t("cmd.copy"); }, 2000);
    }) }, t("cmd.copy"))];
  },
  redraw() { const box = $("#cv-command"); if (box) renew(box, this.command()); },

  // --- the keyboard

  // The choices are written anew after each one, and there may be more or fewer of them then: the keyboard stays on
  // the same control, known by its name, else by its row and its place in that. A function that puts it back.
  stay(box) {
    const e = document.activeElement, all = r => (r.matches("summary") ? [r] : $$("button, input, select", r)), of = x => x.closest(".line, .tasks, #cv-command, summary");
    const name = r => (r.matches(".line") ? "line " + ($(".label", r)?.textContent || "") : r.id || r.classList[0] || r.nodeName), row = box.contains(e) && of(e);
    if (!row) return () => 0;
    const at = all(row).indexOf(e), is = name(row), id = e.id, same = () => $$(".line, .tasks, #cv-command, summary", box).find(r => name(r) === is);
    e.blur();                                                // (nothing is to happen to a neighbour meanwhile)
    return () => { const l = same() ? all(same()) : []; (id && document.getElementById(id) || l[Math.min(at, l.length - 1)])?.focus({ preventScroll: true }); };
  },

  // --- "Do it again"

  // The photos, the way and the choices of a past conversion; the button is still the user's.
  async redo(run) {
    const a = await post("again", { run });
    Photos.set(a.photos);                                    // (all that was chosen for other photos is gone with it)
    if (a.kinds.length) { App.kinds = new Set(a.kinds); App.byHand = new Set(a.made); App.kindsTouched = true; }
    Convert.task = a.task; Convert.touched = true; Convert.showSetup = true; Convert.typing = Convert.other = false;
    Convert.opts[a.task] = { ...App.state.defaults[a.task], ...a.opts };
    Ways.way = a.way; Ways.mark = a.way?.mark || ""; Ways.touched = true;
    this.again = { at: a.at, said: a.said, task: a.task, kinds: a.kinds, id: a.photos.id };
    Photos.render();
    App.screen === "convert" ? Convert.render() : go("convert");
    if (this.odd().length) $("#cv details").open = true;     // what was chosen under "More options" is seen
  },
  // Its card stays chosen until it is known what lies there; then it is said when that work is not possible.
  waits() { return this.again?.id === App.photos?.id && !App.photos?.done; },
  check() {
    const a = this.again;
    if (!a || a.id !== App.photos?.id || !App.photos.done || a.checked) return;
    a.checked = true;
    if (a.kinds.length && !a.kinds.some(k => App.photos.kinds[k])) {
      a.said.push(["again.kinds", { a: listed(a.kinds.map(k => t("kind." + k))) }]);
      App.kindsTouched = false; Photos.set(App.photos);
    } else if (!Convert.tasks.includes(a.task)) a.said.push(["again.task", { a: t("task." + a.task) }]);
  },
  redone() {
    const a = this.again, show = v => Object.fromEntries(Object.entries(v).map(([k, x]) => [k, typeof x === "number" && ["a", "b"].includes(k) ? exactly(x) : { zip: "ZIP", lzw: "LZW", none: t("mo.pack.none") }[x] ?? x]));
    if (!a || a.id !== App.photos?.id) return null;
    return el("div", { class: "note mine", id: "cv-again" }, el("p", {}, t("again.is", { a: when(a.at) })), a.said.map(([k, v]) => el("p", {}, t(k, show(v)))));
  },
};
// What leaves something out of the files, or turns them, is chosen for the photos that are open too.
on("collection", () => {
  More.again = More.cmd = null;
  for (const [task, k] of [["masters", "scan"], ["tiff", "preview"], ...COPY_TASKS.map(c => [c, "turned"])]) if (Convert.opts[task]) Convert.opts[task][k] = App.state.defaults[task][k];
});
// What the settings say of film scans and TIFFs is known a moment after the start, or anew when they were changed: then the panel says it.
on("about", a => { if (App.about?.menu?.set !== a.menu?.set) Compare.estimates = {}; App.about = a; if (App.screen === "convert" && Convert.showSetup && !Convert.busy) Convert.render(); });
on("run", r => { if (r.state !== "done") More.again = null; });
