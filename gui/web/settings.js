"use strict";
// Settings: every choice of this window, each with a sentence that says what it
// is for. Where the passing files go is work.py's; here are only its words.
const Settings = {
  w: null, back: "", bad: "",

  render() { this.box(); this.load(); Said.box(); Said.load(); Pace.settings(); Programs.show(); News.render(); Care.show(); Events.settings(); this.at(); },
  load: attempt(async () => { const n = Settings.asked = (Settings.asked || 0) + 1, w = await post("work"); if (n === Settings.asked) { Settings.w = w; Settings.box(); if (w.sync && Settings.of !== Today.s?.folder) { Settings.of = Today.s?.folder; Settings.can = false; Settings.asks(); } } }),

  // do: "pick", "usual" or "empty". What is wrong with a folder is said beside the choice.
  async act(what) {
    if (this.doing) return;
    this.doing = what; this.bad = ""; this.done = ""; this.box();
    try {
      const was = this.w?.used || 0, w = await post("work", { do: what, title: t("work.pick_title") });
      if (!w.cancelled) {
        this.asked++; this.w = w;
        this.done = what === "empty" ? t("work.emptied", { a: bytes(Math.max(0, was - w.used)) }) : t(what === "pick" ? "work.picked" : "work.is_usual");
        Compare.fresh();                                     // what was open there had its files in the old place
      }
    } catch (e) { this.bad = t(e.key || "err.internal") + (e.detail && e.key !== "work.busy" ? `\n${e.detail}` : ""); }
    finally { this.doing = ""; this.box(); }
  },

  box() {
    const w = this.w, box = $("#work-box");
    $("#data-at").textContent = w?.data || "";
    if (!w) return fill(box, el("p", { class: "note busy" }, el("i", { class: "spin" })));
    const off = !!this.doing || w.busy, line = (name, why, ...ctl) => el("div", { class: "line" }, el("div", { class: "label" }, el("b", {}, name), why && el("small", {}, why)), el("div", { class: "ctl" }, ctl));
    const wait = k => this.doing === k && el("i", { class: "spin" });
    fill(box,
      line(t("work.where"), t("work.where.why"),
        el("p", { class: "out", id: "work-at" }, w.at),
        el("p", { class: "sub" }, [w.usual ? t("work.usual_one") : t("work.yours"), w.free && t("work.free", { a: bytes(w.free), b: w.drive }), w.turns === true ? t("work.hdd") : w.turns === false ? t("work.ssd") : ""].filter(Boolean).join("  ·  ")),
        w.why && el("p", { class: "note mine", id: "work-fell" }, t("work.fell", { a: w.chosen }) + gap() + t(w.why)),
        el("div", { class: "links" }, el("button", { class: "plain", id: "work-pick", disabled: off, onclick: () => this.act("pick") }, t(w.chosen ? "work.other" : "work.pick"), wait("pick")),
          w.chosen && el("button", { class: "link", id: "work-usual", disabled: off, onclick: () => this.act("usual") }, t("work.to_usual"))),
        this.bad && el("p", { class: "note bad out", id: "work-bad", role: "alert" }, this.bad), this.done && el("p", { class: "note", id: "work-done", role: "status" }, this.done)),
      line(t("work.used"), t("work.used.why"),
        el("p", { class: "out", id: "work-used" }, w.used ? bytes(w.used) : t("work.none"), w.theirs ? el("small", {}, " " + t("work.theirs", { a: bytes(w.theirs) })) : null),
        el("div", { class: "links" }, el("button", { class: "plain", id: "work-empty", disabled: off || !w.used, onclick: () => this.act("empty") }, t("work.empty"), wait("empty")),
          el("button", { class: "link", onclick: attempt(() => post("reveal", { what: "work" })) }, t("work.show"))),
        w.busy && el("p", { class: "note" }, t("work.busy"))),
      w.sync && this.sync(w.sync, line));
  },

  // The two folders of the user's own jxl-photo: to be seen here, changed there.
  sync(s, line) {
    const places = k => s[k].map(x => el("div", { class: "place" },
      el("p", { class: "out" }, x.path || t(`work.${k}.none`)),
      el("p", { class: "sub" }, [s[k].length > 1 && listed(x.presets), x.path && !x.there && t("work.not_there"), x.free && t("work.free", { a: bytes(x.free), b: x.drive })].filter(Boolean).join("  ·  "))));
    return [el("h3", {}, t("work.sync")), el("p", { class: "intro" }, t("work.sync.why")),
      s.reading && !s.n ? el("p", { class: "note busy" }, el("i", { class: "spin" }), t("today.reading"))
        : [line(t("work.staging"), t("work.staging.why"), places("staging")), line(t("work.temp"), t("work.temp.why"), places("temp")),
          this.can ? line(t("fold.one"), t("fold.one.why"), el("button", { class: "plain", id: "fold-pick", disabled: !!this.doing || this.w.busy, onclick: () => this.one() }, t("fold.pick"), this.doing === "one" && el("i", { class: "spin" })), this.oneSaid && el("p", { class: "note out" + (this.oneBad ? " bad" : ""), id: "fold-said", role: "status" }, this.oneSaid), el("small", {}, t("fold.bat")))
            : el("details", { class: "how-to" }, el("summary", {}, t("work.change")), el("ol", {}, ["work.change.1", "work.change.2", "work.change.3"].map(k => el("li", {}, t(k)))))]];
  },

  // Both in one go: only with a jxl-photo that knows how (gui/folders.py).
  async one() {
    this.doing = "one"; this.oneSaid = ""; this.box();
    try { const r = await post("folders", { do: "pick", title: t("fold.pick_title") }); if (!r.cancelled) { this.oneBad = false; this.oneSaid = t("fold.done", { a: r.at }); } }
    catch (e) { this.oneBad = true; this.oneSaid = t(e.key || "err.internal") + (e.detail ? `\n${e.detail}` : ""); }
    finally { this.doing = ""; this.load(); }
  },
  async asks() { try { this.can = (await post("folders", { do: "ask" })).can; } catch { this.can = false; } this.box(); },

  // A line on another page that leads here: to the folder for passing files.
  link: () => el("button", { class: "link", onclick: () => Settings.open("work") }, t("work.go")),
  open(part) { go("settings"); this.to(part); },
  to(part) { const s = $("#st-" + part); $("#st").scrollTop = s.offsetTop; this.at(part); },
  at(part) {                                                 // which part one is at
    const st = $("#st"), all = $$("#st > section"), end = st.scrollTop + st.clientHeight >= st.scrollHeight - 4;
    const now = part || (end ? all.at(-1) : all.findLast(s => s.offsetTop <= st.scrollTop + 60) || all[0]).id.slice(3);
    for (const b of $$("#st-nav button")) { const on = b.dataset.to === now; b.classList.toggle("on", on); on ? b.setAttribute("aria-current", "true") : b.removeAttribute("aria-current"); }
  },
};

$("#st").addEventListener("scroll", () => { if (performance.now() - (Settings.jumped || 0) > 300) Settings.at(); }, { passive: true });
$("#st-nav").addEventListener("click", e => { const p = e.target.dataset.to; if (p) { Settings.jumped = performance.now(); Settings.to(p); } });
$("#open-logs").addEventListener("click", attempt(() => post("reveal", { what: "logs" })));
$("#open-menu").addEventListener("click", attempt(() => post("menu")));
$("#open-data").addEventListener("click", attempt(() => post("reveal", { what: "data" })));
// The chosen folder can't be used just now: another one took over, and that is said once.
on("work", w => { if (w.why) toast(t("work.fell", { a: w.chosen }) + gap() + t(w.why)); if (App.screen !== "compare") Compare.fresh(); if (App.screen === "settings") Settings.load(); });
// A run begins or ends, or another jxl-photo folder was read: what is said here changes with it.
{
  let was = "";
  const look = () => { const s = Today.s, now = [Convert.busy, s?.busy, s?.reading, s?.folder, s?.presets.length].join(); if ((now !== was || Settings.w?.sync?.reading) && App.screen === "settings") { Settings.load(); Said.load(); } was = now; };      // (its answer may have come while they were read)
  on("run", look); on("today", look);
}

function about() {
  // Which version is which: the window's own, and that of the user's folder, which may be another.
  const a = App.about, s = Today.s, own = App.state.version, his = s?.folder && !s.own && !s.problem && s.version;
  $(".version").textContent = own;
  // Without a folder of one's own there is one version, and the line above names it.
  $("#versions").replaceChildren(...(!his && (!a?.version || a.version === own) ? [] : [["ver.window", own], ["ver.scripts", a?.version], ["ver.sync", his]]).filter(x => x[1]).map(([k, v]) => el("div", {}, el("dt", {}, t(k)), el("dd", {}, v))));
  $("#versions-differ").hidden = !his || !a?.version || his === a.version;
  $("#about").textContent = a?.broken ? t("about.broken") : "";      // (what is missing, the line below says: programs.js)
  $("#about").classList.toggle("bad", !!a?.broken);
}
on("about", a => { App.about = a; about(); Programs.render(); if (a.broken || a.missing?.length) toast([a.broken && t("about.broken"), a.missing?.length && t("about.missing", { a: a.missing.join(comma()) })].filter(Boolean).join(periods())); });

$("#set-lang").addEventListener("click", e => { const v = e.target.dataset.v; if (v) { language(v); post("settings", { lang: v }); } });
$("#set-theme").addEventListener("click", e => { const v = e.target.dataset.v; if (v) { theme(v); post("settings", { theme: v }); } });
$("#set-around").addEventListener("click", e => { const v = e.target.dataset.v; if (v) { App.state.settings.around = v; theme(document.documentElement.dataset.theme); post("settings", { around: v }); } });
$("#set-text").addEventListener("click", e => { const v = e.target.dataset.v; if (v) { textSize(v === "large"); post("settings", { large: v === "large" }); } });

page("settings", {
  begin: () => about(),
  show(from) { Settings.back = from; Settings.render(); emit("settings"); },
  words() { about(); if (App.screen === "settings") Settings.render(); },
  escape: () => go(Settings.back || "photos"),
});
