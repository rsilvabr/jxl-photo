"use strict";
// Settings, "Programs": which libjxl, ExifTool and ImageMagick jxl-photo runs,
// and the programs of one's own. For nearly everybody it is one line. What can be
// chosen, jxl-photo says itself (gui/programs.py); here are the words.
const Programs = {
  s: { known: false, gone: null, fine: false, talk: null },   // what the server knows without asking anybody
  v: null, sync: "", tag: null, bad: "", open: {},            // jxl-photo's own answer (it takes some seconds); which folds are open
  adding: "libjxl", linking: false,

  get fine() { return this.s.fine; },
  get busy() { return !!this.s.talk?.busy; },
  get working() { return Convert.busy || !!Today.s?.busy; },
  ver: r => ({ libjxl: "libjxl", masters: "libjxl", exiftool: "ExifTool", magick: "ImageMagick" }[r.program || r.place] + (r.version ? " " + r.version : "")),
  // Nothing on the page says more than jxl-photo did: gone, or there and something else.
  gone(g) { return g.name ? t(/not there now|not found|does not hold/.test(g.why) ? "prog.gone" : "prog.changed", { a: g.name }) : t(/gives no answer/.test(g.why) ? "prog.no_answer" : "prog.unread"); },
  its: s => (s ? el("small", { class: "its out" }, t("prog.its_words", { a: s })) : null),

  async load(again = false) {
    const n = this.asked = (this.asked || 0) + 1;
    this.looking = true; this.render();
    try {
      const r = await post("programs", { do: "look", again });
      if (n === this.asked) { const { view, sync, ...s } = r; this.v = view; this.sync = sync; this.take(s); }
    } catch (e) { if (n === this.asked) this.v = { problem: t(e.key || "err.internal") }; }
    finally { if (n === this.asked) { this.looking = false; this.render(); } }
  },

  // News of the server: a question, a step, a program that is gone or back.
  take(r) {
    const was = this.s, talked = was.talk?.busy && !r.talk?.busy;
    this.s = r;
    if (r.known && !r.fine) {                                  // a distance that went with its libjxl: the nearest there is, and that is said
      const lost = [Compare, Convert.opts.masters].filter(o => o?.d > 0 && o.d < 0.05), seen = was.fine && lost.length;
      for (const o of lost) o.d = cleanDistance(o.d);
      if (seen) { toast(t("prog.no_fine", { a: dist(0.01), b: dist(0.05) })); if (App.screen === "convert" && Convert.showSetup && !Convert.busy) Convert.render(); }
    }
    strips();
    if (App.screen === "settings") { this.render(); if (talked || !!was.gone !== !!r.gone) this.load(); } else this.v = talked ? null : this.v;
    if (r.talk?.ask && !was.talk?.ask && App.screen === "settings") $("#prog-ask button")?.focus({ preventScroll: true });
  },

  // One change. It never waits here: what comes of it is news (above).
  async act(b) {
    this.bad = "";
    try { const r = await post("programs", b); if (!r.cancelled) { this.linking = this.over = false; this.take(r); } }
    catch (e) { this.bad = t(e.key || "err.internal") + (e.detail ? ` (${e.detail})` : ""); }
    this.render();
  },
  usual(place) { this.act({ do: "usual", place }); if (App.screen !== "settings") Settings.open("tools"); },

  render() {
    if (App.screen !== "settings") return;
    fill($("#prog-box"), this.line(), this.talk(), this.bad && el("p", { class: "note bad", id: "prog-bad", role: "alert" }, this.bad), this.v?.rows && this.others());
    fill($("#opt-box"), this.optional(), this.thumbs());
  },

  // --- the one line

  line() {
    const v = this.v, g = this.s.gone, off = this.busy || this.working, again = el("button", { class: "link", id: "prog-again", disabled: this.looking, onclick: () => this.load(true) }, t("prog.again"));
    if (g) return el("div", { class: "note mine", id: "prog-gone" }, el("p", {}, this.gone(g)), this.its(g.why),
      el("div", { class: "links" }, !/gives no answer/.test(g.why) && el("button", { class: "plain", id: "prog-usual", disabled: off, onclick: () => this.usual(g.place) }, t(g.name ? "prog.recommended" : "prog.new_list")), again));
    if (!v) return el("p", { class: "note busy" }, el("i", { class: "spin" }), t("prog.looking"));
    if (!v.rows) return el("div", { class: "note bad", id: "prog-line" }, el("p", {}, t("prog.no_answer")), this.its(v.problem), again);
    const names = listed(["libjxl", "exiftool", "magick"].map(p => this.ver(v.rows.find(r => r.place === p)))), say = el("small", {}, t("prog.with", { a: v.version, b: names }));
    if (v.missing.length) return el("div", { class: "note mine", id: "prog-line" }, el("p", {}, t("prog.missing", { a: listed(v.missing.map(m => this.ver({ program: m.program }))), b: bytes(v.missing.reduce((a, m) => a + m.size, 0)) })),
      el("div", { class: "links" }, el("button", { class: "plain", id: "prog-get", disabled: off || !v.can, onclick: () => this.act({ do: "prepare" }) }, t("prog.get")), again), !v.can && el("p", { class: "sub" }, t("prog.cannot")));
    const ill = v.rows.find(r => !r.ok);
    if (ill) return el("div", { class: "note bad", id: "prog-line" }, el("p", {}, t("prog.broken", { a: this.ver(ill) })), this.its(ill.why), again);
    const m = v.rows[0], masters = m.same ? null : el("small", {}, t("prog.masters_with", { a: this.ver(m) })), blind = (App.about?.missing || []).filter(x => ["butteraugli_main", "ssimulacra2"].includes(x));
    if (blind.length || App.about?.broken) return el("div", { id: "prog-line" }, blind.length ? el("p", { class: "note bad" }, t("prog.blind", { a: listed(blind) })) : null, say, masters);
    return el("div", { id: "prog-line", class: "all" }, el("p", {}, tick(), el("b", {}, t("prog.all"))), say, masters);
  },

  // --- a change under way: its steps, its question, its end

  talk() {
    const k = this.s.talk;
    if (!k || (!k.busy && this.over)) return null;
    if (k.ask) return this.question(k);
    if (k.busy) return el("div", { class: "note busy talk", id: "prog-talk", role: "status" }, el("i", { class: "spin" }), el("div", {}, el("p", {}, t("prog.t." + k.what), k.part ? " " + (k.part.b ? t("prog.part", { a: bytes(k.part.a), b: bytes(k.part.b) }) : bytes(k.part.a)) : ""),
      k.part?.b ? el("div", { class: "track" }, el("i", { style: `width:${k.part.x * 100}%` })) : null, el("button", { class: "link", id: "prog-stop", onclick: () => this.act({ do: "stop" }) }, t("prog.stop"))));
    const o = k.over;                                         // "done" is the server's word, never said beside a warning
    return el("div", { class: "note talk" + (o.why ? " bad" : ""), id: "prog-over", role: "status" }, el("p", {}, t("prog.end." + o.word)), this.its(o.why),
      el("button", { class: "link", onclick: () => { this.over = true; this.render(); } }, t("prog.ok")));
  },

  // The name of a question, and the words for it. What has no words of its own is
  // asked all the same, with jxl-photo's sentence below.
  which(q) {
    const s = q.q.replace("setup.", "");
    if (s === "confirm") return q.action === "forget" ? "forget" : /is not the version/.test(q.text) ? "untested" : "other";
    if (s === "use") return /for masters\?/.test(q.text) ? "use_masters" : "use";
    return ["prepare", "download", "unknown_archive", "place", "failed", "folder", "new_list", "base_folder"].includes(s) ? s : "other";
  },
  question(k) {
    const q = k.ask, w = this.which(q), yes = App.words[`ask.${w}.yes`] ? w : "use", send = x => this.act({ do: "answer", n: q.n, ...x });
    const how = (h, words) => el("button", { class: "plain", "data-how": h, onclick: () => (h === "link" ? (this.linking = !this.linking, this.render()) : send({ how: h, title: t(h === "folder" ? "prog.pick_folder" : "prog.pick_file", { a: this.ver({ program: k.program }) }) })) }, t(words));
    const no = el("button", { class: "plain", "data-answer": "no", onclick: () => (w === "failed" || w === "folder" ? this.act({ do: "stop" }) : send({ answer: q.kind === "choose" ? "0" : false })) }, t(w === "failed" || w === "folder" ? "prog.stop" : "ask.no"));
    const ways = w === "failed" || w === "folder"
      ? [w === "failed" && el("button", { class: "plain", "data-answer": "t", onclick: () => send({ answer: "t" }) }, t("ask.failed.again")), how("link", "ask.failed.link"), how("file", "ask.failed.file"), how("folder", "prog.folder"), no]
      : q.kind === "choose" ? [...q.options.filter(o => o.key && o.key !== "0").map(o => el("button", { class: "plain", "data-answer": o.key, onclick: () => send({ answer: o.key }) }, App.words[`ask.${w}.${o.key}`] ? t(`ask.${w}.${o.key}`) : o.text)), no]
        : [no, el("button", { class: "plain", "data-answer": "yes", onclick: () => send({ answer: true }) }, t(`ask.${yes}.yes`))];
    const title = w === "unknown_archive" && !k.calls ? "ask.unknown_archive.none" : "ask." + w, coarse = w === "use_masters" && this.coarse(/libjxl [\d.]+/.exec(q.text)?.[0]);
    return el("div", { class: "note mine talk", id: "prog-ask", role: "group", "aria-label": t(title, { a: k.calls }) }, el("p", {}, el("b", {}, t(title, { a: k.calls }))), App.words[`ask.${w}.why`] && el("p", {}, t(`ask.${w}.why`)), coarse && [el("p", {}, t("prog.masters_only")), el("p", {}, coarse)],
      this.its(q.text), el("div", { class: "links" }, ways), this.linking && (w === "failed" || w === "folder") && this.link(x => send({ how: "link", link: x })));
  },
  coarse: name => (name ? t("prog.finer", { a: name, d1: dist(0.01), d5: dist(0.05) }) : ""),
  link(use) {
    const i = el("input", { type: "text", id: "prog-link", maxlength: 1990, spellcheck: "false", "aria-label": t("prog.link.label"), placeholder: "https:" + "//", onkeydown: e => { if (e.key === "Enter") use(i.value); } });
    return el("div", { class: "typed-link" }, el("small", {}, t("prog.link.label")), i, el("button", { class: "plain", id: "prog-link-go", onclick: () => use(i.value) }, t("prog.link.go")));
  },

  // --- other versions

  fold(id, title, ...kids) { return el("details", { id, open: !!this.open[id], ontoggle: e => { this.open[id] = e.target.open; } }, el("summary", {}, title), kids); },
  others() {
    const v = this.v, off = this.busy || this.working || !v.can, tested = v.rows.every(r => r.version === v.tested[r.place === "masters" ? "libjxl" : r.place].version);
    return this.fold("prog-other", t("prog.other"), el("p", { class: "intro" }, t(tested ? "prog.other.why" : "prog.other.path")),
      !v.can && el("p", { class: "note" }, t("prog.cannot")), this.working && el("p", { class: "note" }, t("prog.wait")),
      v.rows.map(r => el("div", { class: "line", "data-place": r.place }, el("div", { class: "label" }, el("b", {}, t("prog.p." + r.place)), el("small", {}, t(`prog.p.${r.place}.why`))), el("div", { class: "ctl" },
        el("p", { class: "out" }, this.ver(r), el("small", {}, "  ·  " + t(r.same ? "prog.same" : "prog.from." + r.from))), r.folder && el("p", { class: "sub out" }, r.folder), !r.ok && this.its(r.why), v.can && this.choices(r, off)))),
      el("div", { class: "links" }, v.any && el("button", { class: "plain", id: "prog-all", disabled: off, onclick: () => this.usual() }, t("prog.usual_all"))),
      v.can && this.add(off), el("p", { class: "intro" }, t("prog.scope")), this.sync && el("p", { class: "note", id: "prog-sync" }, t("prog.sync_" + this.sync)));
  },
  // What a place can run: as it comes, or a version of the list that is there and fits.
  choices(r, off) {
    const unit = r.place === "masters" ? "libjxl" : r.place, list = this.v.list.filter(e => e.program === unit), usual = !list.some(e => e.in_use.includes(r.place));
    const pick = (on, words, go, dead, ...more) => el("div", { class: "pick-one" }, el("button", { role: "radio", "aria-checked": String(on), class: on ? "on" : "", disabled: off || dead, onclick: () => !on && go() }, el("i", {}), el("span", {}, words)), more);
    return this.fold("prog-c-" + r.place, t("prog.change"), el("div", { role: "radiogroup", "aria-label": t("prog.p." + r.place) },
      pick(usual, t(r.place === "masters" ? "prog.usual.masters" : this.v.rows.some(x => x.from === "own") ? "prog.usual.own" : "prog.usual.path"), () => this.usual(r.place)),
      list.map(e => pick(e.in_use.includes(r.place), [this.ver(e), e.ok ? "" : ` (${t("prog.not_there")})`].join(""), () => this.act({ do: "use", place: r.place, id: e.id }), !e.ok || (e.masters_only && r.place !== "masters"),
        e.masters_only && [el("small", {}, t("prog.masters_only")), r.place === "masters" && el("small", {}, this.coarse(this.ver(e)))], el("small", { class: "out" }, e.folder), el("button", { class: "link quiet", "data-forget": e.id, disabled: off, onclick: () => this.act({ do: "forget", id: e.id }) }, t("prog.forget")))),
      !list.length && el("small", {}, t("prog.none_listed"))));
  },
  add(off) {
    const go = x => this.act({ do: "add", program: this.adding, ...x }), name = this.ver({ program: this.adding });
    return this.fold("prog-add", t("prog.add"), el("p", { class: "intro" }, t("prog.add.why")),
      el("div", { class: "typed" }, el("small", {}, t("prog.add.which")), Convert.seg([["libjxl", "libjxl"], ["exiftool", "ExifTool"], ["magick", "ImageMagick"]], this.adding, k => { this.adding = k; this.render(); })),
      this.adding === "libjxl" && el("p", { class: "note" }, "0.11.2: ", t("prog.masters_only"), gap(), this.coarse("libjxl 0.11.2")),
      el("div", { class: "links" }, el("button", { class: "plain", "data-add": "folder", disabled: off, onclick: () => go({ how: "folder", title: t("prog.pick_folder", { a: name }) }) }, t("prog.folder")), el("button", { class: "plain", "data-add": "file", disabled: off, onclick: () => go({ how: "file", title: t("prog.pick_file", { a: name }) }) }, t("prog.file")),
        el("button", { class: "plain", "data-add": "link", disabled: off, onclick: () => { this.linking = !this.linking; this.render(); $("#prog-link")?.focus(); } }, t("prog.linked"))),
      this.linking && !this.busy && this.link(x => go({ how: "link", link: x })));
  },

  // --- optional programs: photo-origin-tag

  async tagged(b) {
    if (this.tagging) return;
    this.tagging = true; this.tagBad = ""; this.render();
    try { const r = await post("origin", b); if (!r.cancelled) this.tag = r; } catch (e) { this.tagBad = t(e.key || "err.internal") + (e.detail ? ` (${e.detail})` : ""); }
    finally { this.tagging = false; this.render(); }
  },
  optional() {
    const o = this.tag, off = this.tagging, pick = el("button", { class: "plain", id: "tag-pick", disabled: off, onclick: () => this.tagged({ do: "pick", title: t("tag.pick_title") }) }, t(o?.path ? "tag.pick_other" : "tag.pick"));
    return this.fold("prog-own", t("tag.fold"), el("div", { class: "line" }, el("div", { class: "label" }, el("b", {}, t("tag.name_")), el("small", {}, t("tag.what"))), el("div", { class: "ctl" },
      o?.path && el("p", { class: "out", id: "tag-at" }, o.path), o?.path && el("p", { class: o.ready ? "sub" : "note bad", id: "tag-say" }, t(o.ready ? "tag.ready" : o.why || "tag.silent", { a: o.version })),
      el("div", { class: "links" }, o?.why === "tag.changed" && el("button", { class: "plain", id: "tag-allow", disabled: off, onclick: () => this.tagged({ do: "allow", sha: o.sha }) }, t("tag.allow")), pick, o?.path && el("button", { class: "link", id: "tag-forget", disabled: off, onclick: () => this.tagged({ do: "forget" }) }, t("tag.forget"))),
      o?.path && ["again", "trio"].map(k => el("label", { class: "note most", "data-tag": k }, el("input", { type: "checkbox", checked: !!o[k], disabled: off, onchange: e => this.tagged({ do: "options", [k]: e.target.checked }) }), el("i", { "aria-hidden": "true" }), el("span", {}, t("tag.opt_" + k), el("small", {}, t(`tag.opt_${k}_sub`))))),
      off && el("p", { class: "note busy" }, el("i", { class: "spin" }), t("tag.wait")), this.tagBad && el("p", { class: "note bad", id: "tag-bad", role: "alert" }, this.tagBad))));
  },

  // Small pictures in Explorer: a line only when the program brings what makes them (gui/thumbs.py: view).
  // A button only where it is known what it would change.
  thumbs() {
    const s = this.v?.thumbs, off = this.thumbing || this.working;
    if (!s) return null;
    const press = (id, what, words) => el("button", { class: "plain", id, disabled: off, onclick: () => this.thumbed(what) }, t(words));
    return el("div", { class: "line", id: "thumbs" }, el("div", { class: "label" }, el("b", {}, t("thumbs.name")), el("small", {}, t("thumbs.why"))), el("div", { class: "ctl" }, el("p", { id: "thumbs-now", role: "status" }, t("thumbs." + s.state)),
      el("div", { class: "links" }, s.state === "on" && s.older && press("thumbs-new", "on", "thumbs.turn_new"), s.state === "on" && press("thumbs-off", "off", "thumbs.turn_off"), ["off", "windows"].includes(s.state) && press("thumbs-on", "on", "thumbs.turn_on")),
      s.state === "on" && el("small", {}, t("thumbs.kept")), this.working && ["on", "off", "windows"].includes(s.state) && el("p", { class: "note" }, t("prog.wait")),
      this.thumbBad && el("p", { class: "note bad", id: "thumbs-bad", role: "alert" }, this.thumbBad)));
  },
  async thumbed(what) {
    if (this.thumbing) return;
    this.thumbing = true; this.thumbBad = ""; this.render();
    try { const r = await post("thumbs", { do: what }); if (this.v) this.v.thumbs = r.thumbs; } catch (e) { this.thumbBad = t(e.key || "err.internal") + (e.detail ? ` (${e.detail})` : ""); if (e.key === "thumbs.changed") this.load(); }
    finally { this.thumbing = false; this.render(); }
  },

  show() { this.over = !this.busy; this.load(); if (!this.tag) this.tagged({}); },
};

// --- above every page: a program that is gone, and a new version (that one only where one begins)

const News = {
  s: { off: "", new: "", later: false },                      // the server says it when the page begins to listen
  take(s) { this.s = s; strips(); this.render(); },
  async act(what) { try { this.take(await post("news", { do: what })); } catch (e) { toast(e); } },
  says(n) { return [t("news.out", { a: n.new, b: App.state.version }), " ", el("button", { class: "link", "data-news": "open", onclick: () => this.act("open") }, t("news.what"))]; },
  render() {
    const n = this.s, s = App.state.settings, off = n.off === "menu" || n.off === "computer", yes = !off && s.news;
    fill($("#news-box"), n.new ? el("p", { class: "note mine", id: "news-here" }, this.says(n)) : null,
      el("div", { class: "line" }, el("div", { class: "label" }, el("b", {}, t("news.set")), el("small", {}, t("news.set.why"))), el("div", { class: "ctl" },
        el("div", { class: "seg", id: "set-news", role: "group" }, [[true, "yes"], [false, "no"]].map(([v, w]) => el("button", { class: yes === v ? "on" : "", "aria-pressed": String(yes === v), "data-v": String(v), disabled: off, onclick: attempt(async () => { s.news = v; this.take(await post("news", { do: v ? "on" : "off" })); }) }, t(w)))),
        off && el("p", { class: "note" }, t("news." + n.off)))));
  },
};

function strips() {
  const g = Programs.s.gone, n = News.s, box = $("#strips");
  fill(box, g && App.screen !== "settings" && el("div", { class: "strip", id: "strip-gone", role: "alert" }, el("p", {}, Programs.gone(g)), g.name && el("button", { class: "link", disabled: Programs.busy || Programs.working, onclick: () => Programs.usual(g.place) }, t("prog.recommended")), el("button", { class: "link", onclick: () => Settings.open("tools") }, t("prog.see"))),
    n.new && !n.later && App.screen === "photos" && el("div", { class: "strip", id: "strip-news", role: "status" }, el("p", {}, News.says(n)), el("button", { class: "link quiet", onclick: () => News.act("later") }, t("news.later"))));
}

on("programs", e => {
  const { t: _, moved, ...s } = e;
  Programs.take(s);
  if (!moved) return;                                         // what was open was made with the copy before
  const id = Compare.item?.id;
  Compare.estimates = {}; Compare.fresh();
  if (App.screen === "compare" && id) Compare.open(id);
  if (App.screen === "convert" && !Convert.busy && Convert.showSetup) Convert.render();
});
on("news", e => { const { t: _, ...s } = e; News.take(s); });
{
  let was = "";
  const look = () => { const now = String(Programs.working); if (now !== was) { strips(); Programs.render(); } was = now; };
  on("run", look); on("today", look);
  // A drive that is plugged in again is only noticed by looking.
  addEventListener("focus", () => { if (Programs.s.gone && !Programs.busy) Programs.load(); });
}
