"use strict";
// What every page has around it. The pages say of themselves what has to be
// known here (core.js: page).
function go(screen) {
  const from = App.screen;
  if (from === screen) return;
  Pages[from]?.leave?.(screen);
  App.screen = screen;
  for (const s of $$(".screen")) s.hidden = s.id !== screen;
  for (const b of $$("#rail [data-go]")) { b.classList.toggle("on", b.dataset.go === screen); b.setAttribute("aria-selected", b.dataset.go === screen); }
  Pages[screen]?.show?.(from);
  strips();
  runbar();
}

function theme(v) {
  document.documentElement.dataset.theme = v;
  const around = App.state.settings.around || (v === "light" ? "light" : "dark");
  document.documentElement.dataset.around = around; press($("#set-around"), "v", around);
  const css = getComputedStyle(document.documentElement);
  Compare.view.background = css.getPropertyValue("--surround").match(/\d+/g).slice(0, 3).map(x => x / 255);
  $("meta[name=theme-color]").content = css.getPropertyValue("--rail").trim();
  if (Several.v) { Several.v.background = Compare.view.background; Several.v.draw(); }
  Compare.view.draw(); press($("#set-theme"), "v", v);
}
function textSize(large) { document.documentElement.classList.toggle("large", large); press($("#set-text"), "v", large ? "large" : "normal"); }
function language(v) {
  App.lang = v; applyWords(); press($("#set-lang"), "v", v);
  for (const p of Object.values(Pages)) p.words?.();
  Renamed.render(); InOrder.render();                        // (they are no pages: their boxes lie over all of them)
  runbar();
}

// --- what goes on, at the bottom of every other screen
function runbar() {
  const bar = $("#runbar"), b = $("button", bar), r = Convert.run, s = Today.s, look = s?.busy, on = Convert.busy ? "convert" : look ? "today" : Aside.job ? "aside" : "";
  bar.hidden = !on || App.screen === on;
  if (bar.hidden) return;
  const says = on === "convert"
    ? [taskName(r), r.at || r.source, t("bar.of", { a: num(r.done), n: r.total }), r.rate && t("run.rate", { n: Math.round(r.rate) }), r.left != null && t("run.left", { t: duration(r.left) }), r.need && t("bar.need", { n: r.need })]
    : on === "aside" ? Aside.short() : Now.short();
  b.replaceChildren(el("i", { class: "spin" }), el("span", {}, says.filter(Boolean).join("  ·  ")));
  b.dataset.go = on;
  bar.style.setProperty("--p", (on === "convert" ? r.progress : on === "aside" ? Aside.job.x : Go.r?.bar?.x || 0) * 100 + "%");
}
on("run", () => runbar());

// --- what a program's window does not do: page zoom, reload, print, menus
addEventListener("contextmenu", e => { if (!e.target.matches("input[type=text], .out")) e.preventDefault(); });
addEventListener("wheel", e => { if (e.ctrlKey) e.preventDefault(); }, { passive: false });
addEventListener("keydown", e => {
  const k = e.key.toLowerCase(), c = e.ctrlKey || e.metaKey;
  if (["f3", "f5", "f7", "f11", "f12", "browserback", "browserforward"].includes(k) || (c && "rpsfgujhdot+-=0k".includes(k) && k.length === 1) || (e.altKey && ["arrowleft", "arrowright", "home"].includes(k))) e.preventDefault();
  if (c && k === "o") { $(`#photos [data-pick=folder]`)?.click(); return; }
  if ($("#closing").open || $("#in-order").open || InOrder.job) return;
  const on = Pages[App.screen];
  if (k === "escape" && on?.escape) { on.escape(); return; }
  if (e.target.matches("input[type=text], select, textarea")) return;
  on?.keys?.(e);
}, true);
addEventListener("mouseup", e => { if (e.button === 3 || e.button === 4) e.preventDefault(); });
// After a click the keys belong to the photo again; the Tab key still reaches everything.
addEventListener("click", e => { if (App.screen === "compare" && e.detail > 0 && e.target.closest("button")) $(Several.on ? "#gl2" : "#gl").focus({ preventScroll: true }); });
// The window was closed during a run: it asks here, and closes by itself when the
// photos under way are done.
on("closing", ev => {
  const d = $("#closing");
  if (ev.finishing || d.open) return;
  const n = Convert.run?.active.length || 1, mine = Go.writes || Aside.writes;
  $("#closing h2").textContent = t(mine ? "close.title_today" : "close.title"); $("#closing-go").textContent = t(mine ? "close.go_today" : "close.go"); $("#closing-stay").textContent = t(mine ? "close.stay_today" : "close.stay");
  if (Aside.writes) $("#closing h2").textContent = t("close.title_" + Aside.job.do);
  const says = Renamed.job && !mine;
  $("#closing-cut p").textContent = t(Aside.writes ? "close.now_aside" : "close.now");      // (what is not moved or deleted now is not done by itself the next time)
  $("#closing p").textContent = Aside.writes ? t("close.text_aside") : mine ? t("close.text_today") : t("close.text", { n }); $("#closing-wait").hidden = $("#closing-cut").hidden = true; $("#closing .row").hidden = false;
  if (says) { $("#closing-cut p").textContent = t("close.now_aside"); const of = Renamed.job.of; $("#closing h2").textContent = t(of === "event" ? "close.title_event" : of === "exported" ? "close.title_exported" : "close.title_renamed"); $("#closing p").textContent = t(of === "event" ? "close.text_event" : of === "exported" ? "close.text_exported" : "close.text_renamed"); $("#closing-stay").textContent = t("close.stay_today"); }
  if (InOrder.job) { $("#closing-cut p").textContent = t("close.now_aside"); $("#closing-stay").textContent = t("close.stay_today"); $("#closing h2").textContent = t("close.title_order"); $("#closing p").textContent = t("close.text_order"); }
  d.showModal();
});
on("in_order", s => { if (!s.job && !Convert.busy && !Go.writes && !Aside.writes && !Renamed.job && $("#closing").open && $("#closing-wait").hidden) $("#closing").close(); });
on("renamed", s => { if (!s.job && !Convert.busy && !Go.writes && !Aside.writes && $("#closing").open && $("#closing-wait").hidden) $("#closing").close(); });
// The question lies over the page and its "Stop now": a program that hangs would keep the window open.
// So it has one of its own, which sleeps for a moment, as there.
$("#closing-go").addEventListener("click", attempt(async () => {
  const now = $("#closing-now");
  $("#closing-wait").hidden = $("#closing-cut").hidden = false; $("#closing .row").hidden = true; now.disabled = true;
  await post("close", { do: "finish" });
  setTimeout(() => { now.disabled = false; }, 900);
}));
$("#closing-now").addEventListener("click", attempt(async () => { const b = $("#closing-now"); b.disabled = true; try { await (InOrder.job ? post("in_order", { do: "stop_now" }) : Renamed.job ? post("renamed", { do: "stop" }) : Aside.writes ? post("aside", { do: "stop_now" }) : Go.writes ? post("routine", { do: "stop_now" }) : post("control", { do: "cancel_now" })); } catch (e) { b.disabled = false; throw e; } }));
$("#closing-stay").addEventListener("click", () => $("#closing").close());
$("#closing").addEventListener("cancel", e => { if (!$("#closing-wait").hidden) e.preventDefault(); });
on("run", r => { if (r.state === "done" && $("#closing").open && $("#closing-wait").hidden) $("#closing").close(); });
on("aside", s => { if (!s.job && !Convert.busy && !Go.writes && $("#closing").open && $("#closing-wait").hidden) $("#closing").close(); });
on("today", s => { if (!s.busy && !Convert.busy && !Aside.writes && $("#closing").open && $("#closing-wait").hidden) $("#closing").close(); });
addEventListener("beforeunload", e => { if ((Convert.busy || Go.writes || Aside.writes || Renamed.job || InOrder.job) && App.state.asks_on_close) { e.preventDefault(); e.returnValue = ""; } });

document.addEventListener("click", e => { const b = e.target.closest("[data-go]"); if (b) go(b.dataset.go); });

(async () => {
  const [state, words] = await Promise.all([listen().then(() => get("state")), fetch("/strings.json?t=" + TOKEN).then(r => r.json())]);
  App.state = state; App.words = words; App.about = state.about;
  App.lang = state.settings.lang || state.system_lang;
  const all = Object.keys(Pages), begin = ids => { for (const id of ids) Pages[id].begin?.(state); };
  for (const id of all) Pages[id].start?.();
  theme(state.settings.theme); textSize(state.settings.large);
  applyWords(); press($("#set-lang"), "v", App.lang);
  // These four look at one another, so their order counts; every other page begins after them.
  const first = ["photos", "convert", "history", "today"];
  begin(first); begin(all.filter(id => !first.includes(id)));
  Renamed.set(state.renamed); Events.set(state.event);
  InOrder.set(state.in_order);
  go(state.run && state.run.state !== "done" ? "convert" : state.at && !state.photos ? "today" : state.today.folder && !state.photos ? "today" : "photos");
  Compare.words();
  hear();
  document.documentElement.dataset.ready = "1";
})();
