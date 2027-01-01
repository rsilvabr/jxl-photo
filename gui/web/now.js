"use strict";
// What Sync is doing now, above everything else on its page: a number, a bar
// and a time that can be read from across the room. The numbers are the
// server's (progress.py). It is built once and then only its words change, so
// nothing in it jumps.
const Now = {
  box: null,

  get r() { return Today.s?.routine; },
  get works() { return !!(Today.s?.busy && this.r); },
  // After a run that wrote, its end stays until the user goes back to the presets.
  get ended() { const r = this.r; return !!(r && !Today.s.busy && !r.dry && r.done && r.at !== Go.seen); },
  get shown() { return this.works || this.ended; },

  build() {
    this.box = $("#td-now");
    const p = c => el("p", { class: c });
    this.box.append(el("div", {}, el("p", { class: "step", role: "status" }, el("b"), el("span"), el("em")), el("h1", {}, el("b", {}, el("i", { "aria-hidden": "true" }), el("u")), el("span")),
      el("div", { class: "track", role: "progressbar", "aria-valuemin": 0, "aria-valuemax": 100 }, el("i")), p("time"), p("more"), el("ol", { class: "parts" })));
  },
  put(css, text) { const e = $(css, this.box); if (e.textContent !== text) e.textContent = text; },

  render() {
    if (!this.box) this.build();
    const box = this.box, r = this.r;
    box.hidden = !this.shown || !Today.s.folder || !!Today.s.problem;
    if (box.hidden) return;
    const v = this.ended ? this.over(r) : this.work(r), bar = $(".track", box);
    box.className = v.look && "is-" + v.look;
    this.put(".step b", v.name); this.put(".step span", v.place); $(".step span", box).title = v.place; this.put(".step em", r.dry ? t("now.look") : "");
    // The width of the largest number is kept free (the unseen i), so what
    // follows the number stands still.
    this.put("h1 i", v.n == null ? v.big : num(v.n)); this.put("h1 u", v.big); this.put("h1 span", v.of);
    this.put(".time", v.time); this.put(".more", v.more.filter(Boolean).join("  ·  "));
    $("i", bar).style.width = v.x * 100 + "%";
    bar.setAttribute("aria-label", [v.name, v.place].filter(Boolean).join(comma())); bar.setAttribute("aria-valuenow", Math.floor(v.x * 100));
    bar.setAttribute("aria-valuetext", [`${v.big} ${v.of}`.trim(), v.time].filter(Boolean).join(". "));
    this.parts(r);
  },

  // The whole run: its steps, done, at work and waiting. No percentage: what the
  // later steps have to do is only known when the ones before them have ended.
  parts(r) {
    const box = $(".parts", this.box), some = r.steps.length > 1;
    box.hidden = !some;
    if (!some) return;
    if (r.tour) return this.places(box, r.tour.folders);
    if (box.children.length !== r.steps.length) box.replaceChildren(...r.steps.map(() => el("li", {}, el("i", {}, el("u")), el("span"))));
    r.steps.forEach((s, i) => {
      const li = box.children[i], at = this.works && i === r.i && !s.result, how = s.result ? (Go.fine(s.result) ? "good" : r.dry && s.result.say === "empty" || ["good", "nothing", "some", "off", "left"].includes(s.result.say) ? "left" : "bad") : at ? "at" : "wait";
      if (li.dataset.how !== how + s.name) { li.dataset.how = how + s.name; li.className = how; $("span", li).replaceChildren(...(how === "good" ? [tick()] : []), s.name); }
      li.title = s.name + ": " + this.word(s, how); li.setAttribute("aria-label", li.title);
      $("u", li).style.width = (s.result ? (how === "bad" && !["look", "empty"].includes(s.result.say) ? this.x(r, s) : 1) : at || (this.ended && i === r.i) ? this.x(r, s) : 0) * 100 + "%";
    });
  },
  // Folder by folder: the folders in their place.
  places(box, all) {
    if (box.children.length !== all.length) box.replaceChildren(...all.map(() => el("li", {}, el("i", {}, el("u")), el("span"))));
    all.forEach((f, i) => {
      const li = box.children[i], at = f.state === "at", how = f.state === "done" ? (f.good ? "good" : f.off.length && !f.held.length && !f.need ? "left" : "bad") : at && this.works ? "at" : "wait";
      if (li.dataset.how !== how + f.src) { li.dataset.how = how + f.src; li.className = how; $("span", li).replaceChildren(...(how === "good" ? [tick()] : []), f.name); }
      li.title = f.name + ": " + (how === "bad" || how === "left" ? Go.lacks(f).join(comma()) : t(how === "good" ? "now.done" : how === "at" ? "run2.now" : "run2.waiting")); li.setAttribute("aria-label", li.title);
      $("u", li).style.width = f.x * 100 + "%";
    });
  },
  x: (r, s) => (r.bar?.name === s.name ? r.bar.x : 0),
  word: (s, how) => (s.result?.off ? Go.became(s.result, s.first) : how === "good" || how === "left" ? t("now.done") : how === "bad" ? Go.became(s.result, s.first) || t("now.see") : t(how === "at" ? "run2.now" : "run2.waiting")),

  // Where a list has more than one folder, two counts and no more: the photos of
  // the folder at work, and the folders that are left. The bar stays the step's.
  each: r => r.steps.some(s => Today.by.get(s.name)?.rows.length > 1),
  // A folder is what the card calls one: an event, whatever lines the list has of it.
  rows: p => (p ? Lines.of(p).filter(x => !x.off).length : 1),
  after(r) {
    if (r.tour) return r.tour.waits ? t("now.after", { n: r.tour.waits }) : t("now.after_none");
    const later = r.steps.slice(r.i + 1).map(s => Today.by.get(s.name)).filter(Boolean), p = Today.by.get(r.steps[r.i].name), on = (p?.lines || []).filter(x => !x.off), unit = x => x.unit || x.key, work = on.findIndex(x => ["check", "work"].includes(x.now?.s));
    const at = work >= 0 ? work : Math.max(r.bar?.row || 1, 1) - 1, here = new Set(on.slice(at + 1).map(unit).filter(u => u !== (on[at] && unit(on[at])))).size;
    const n = here + later.reduce((a, p) => a + this.rows(p), 0);
    return n ? t(later.some(p => p.first) ? "now.after_about" : "now.after", { n }) : t("now.after_none");
  },

  // What is off is said as long as it works, too.
  work(r) {
    const v = this.at(r), says = Switch.counted(r.steps.map(s => s.name));
    return says ? { ...v, more: [...v.more, says] } : v;
  },
  at(r) {
    const s = r.steps[r.i], many = r.steps.length > 1, bar = r.bar, l = r.now, f = l?.folder ? Lines.called(l) : "", of = bar?.kind, folder = bar && bar.rows > 1 && bar.row ? t("run2.folder", { i: bar.row, n: bar.rows }).toLowerCase() : "";
    const v = { name: s.name, place: [many && t("run2.step", { i: r.i + 1, n: r.steps.length }).toLowerCase(), of !== "folders" && folder].filter(Boolean).join(comma()), x: bar?.x || 0, look: !bar || bar.check ? "check" : "", big: t(l?.row ? "now.checking" : "now.preparing"), of: "", n: null, time: "", more: [] };
    if (r.phase === "tag" || r.asks) return Tag.now(r, v);
    const each = this.each(r), here = bar?.here;
    const tour = r.tour, end = tour ? tour.i === tour.folders.length - 1 && !tour.waits : r.i === r.steps.length - 1;
    if (tour) { v.name = tour.folders[tour.i].name; v.place = [t("run2.folder", { i: tour.i + 1, n: tour.folders.length }).toLowerCase(), "  ·  " + s.name, t("run2.step", { i: r.i + 1, n: r.steps.length }).toLowerCase()].join(comma()).replace(comma() + "  ·", "  ·"); }
    if (each) {
      if (!tour) v.place = [f, this.after(r)].filter(Boolean).join(comma());
      if (here && !bar.check) { v.big = num(here[1]); v.n = here[2]; v.of = t(here[0] === "passed" ? "now.of_passed" : "run.of", { n: here[2] }); }
    } else if (of === "photos" || of === "here" || of === "passed") {
      v.big = num(bar.a); v.n = bar.n;
      v.of = t(of === "photos" ? (bar.sure ? "run.of" : "now.of_least") : of === "passed" ? (bar.rows > 1 ? "now.of_passed_here" : "now.of_passed") : bar.rows > 1 ? "now.of_here" : "run.of", { n: bar.n });
    } else if (of === "folders") { v.big = t("now.folder", { i: bar.a }); v.of = t("now.folder_of", { n: bar.n }); }
    if (r.stopping) { v.look = "stop"; v.time = t(l || r.phase === "running" ? "run2.stopping" : "today.stopping"); return v; }
    if (s.result) { v.look = ""; v.time = upper(this.word(s, Go.fine(s.result) || ["some", "off", "left"].includes(s.result.say) ? "good" : "bad")); }
    else if (r.phase === "first") v.time = t("run2.first", { a: s.first });
    else if (!l) v.time = t("run2.before");
    else if (!l.row) v.time = t("run2.starting", { a: s.name });
    else if (bar.check) {
      v.time = l.step ? t("run2.checking", { f, a: num(l.step[0]), n: l.step[1] }) : t("run2.found", { f });
      v.more = r.dry ? [s.last && t("now.last", { t: this.about(s.last) })] : [t("now.photos_after")];
    } else {
      // Between two words of the server the time runs on here. When none came
      // for long (the computer slept) nothing is said until the next one.
      const since = (Date.now() - Today.at) / 1000, left = bar.left == null || since > 20 ? null : Math.max(0, bar.left - since), last = end;
      v.time = left == null ? (of === "passed" ? t("now.so_far", { n: bar.made }) : each ? t("now.at_work") : t("now.making", { f })) : left < 60 ? t(bar.scope === "folder" ? "now.soon_folder" : last ? "now.soon" : "now.soon_step") : t(bar.scope === "folder" ? "run2.left" : last ? "run.left" : "now.left_step", { t: this.about(left), n: left < 90 ? 1 : 2 });
      v.more = [bar.rate && of !== "passed" && t("now.rate", { n: bar.rate < 9.5 ? Math.round(bar.rate * 10) / 10 : Math.round(bar.rate) }), left >= 600 && bar.steady && bar.scope === "step" && this.moment(left, last)];
    }
    return v;
  },
  // "About" is not to the minute.
  about(s) { const to = s < 60 ? 10 : s < 1200 ? 60 : s < 10800 ? 300 : 600; return duration(Math.max(to, Math.round(s / to) * to)); },
  moment(left, last) {
    const d = new Date(Math.round((Date.now() + left * 1000) / 3e5) * 3e5);
    return t(last ? "now.ends" : "now.ends_step", { n: App.lang === "pt" ? d.getHours() : 0, h: d.toLocaleTimeString(locale(), { hour: "numeric", minute: "2-digit" }) });
  },

  // The end, in one word; the panel beside it tells the rest.
  over(r) {
    const w = r.word, through = r.steps.filter(s => ["good", "some", "left", "nothing", "look", "empty"].includes(s.result?.say)).length, good = w === "good", done = good || ["some", "off", "left", "look", "gaps"].includes(w), begun = Go.begun(r), sum = Switch.sum(r);
    return { name: sum.a < sum.n && done ? t("sw.of", { a: num(sum.a), n: sum.n }) : r.steps.length > 1 ? t("now.steps", { i: through, n: r.steps.length }) : r.steps[0].name, place: "", big: t(good ? "now.end" : done ? "now.end_see" : !begun ? "end.over_start" : w === "stopped" ? "today.stopped" : "now.end_not").replace(/\.$/, ""),
      of: "", n: null, x: done ? 1 : r.bar?.x || 0, look: good ? "good" : done ? "see" : "not", time: good ? "" : w === "off" ? t("end.off") : t(w === "look" ? "now.see_look" : "now.see"), more: [] };
  },

  // The same numbers for the bar at the bottom of the other screens, and for
  // the title of a window that is a browser's.
  short() {
    const r = this.r, v = this.work(r);
    return [t(r.dry ? "bar.looking" : "bar.updating"), [v.name, v.place].filter(Boolean).join(comma()), r.bar && `${v.big} ${v.of}`.trim(), v.time];
  },
  title() {
    if (Convert.busy) return;
    const r = this.r, n = r?.steps.length, b = r?.bar;
    document.title = !this.works ? programName() : [Math.floor((b?.x || 0) * 100) + "%", ["photos", "here", "passed"].includes(b?.kind) && `${b.a}/${b.n}`, r.steps[r.i].name + (n > 1 ? ` (${r.i + 1}/${n})` : ""), programName()].filter(Boolean).join(" - ");
  },
};
setInterval(() => { if (Now.works && App.screen === "today") Now.render(); }, 1000);
