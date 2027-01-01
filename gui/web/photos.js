"use strict";
// The first screen: pick photos, see what was found.
const KINDS = ["tiff", "jpeg", "png", "jxl"];
const TAGS = { tiff: "TIFF", jpeg: "JPEG", png: "PNG", jxl: "JXL" };      // on each photo, by the kind the program works with

const Photos = {
  chosen() { return App.photos ? App.photos.items.filter(i => App.kinds.has(i.kind)) : []; },
  usable() { return this.chosen().filter(i => i.ok); },

  set(p) {
    // The news of a quick folder can overtake the answer that opened it.
    if (this.news?.id === p.id) p = this.news;
    const fresh = !App.photos || App.photos.id !== p.id;
    App.photos = p;
    const have = KINDS.filter(k => p.kinds[k]);
    // Some turn out to be made here only later, when they were read (gui/results.py: waiting).
    const left = p.items.filter(i => i.kind === "tiff" && i.from != null).length, news = left !== this.left;
    this.left = left;
    if (fresh || (!App.kindsTouched && (!p.done || news))) {
      // JXLs beside the TIFFs they came from are results, not sources.
      // (A TIFF that was made from one of the JXLs is a result itself: then the JXLs stay.)
      App.kinds = new Set(have.filter(k => !(k === "jxl" && p.items.some(i => i.kind === "tiff" && i.from == null))));
      App.kindsTouched = false; App.byHand = new Set();
    }
    if (fresh) emit("collection", p);
    this.render();
    emit("chosen");
  },

  render() {
    const p = App.photos;
    $("#empty").hidden = !!p; $("#grid").hidden = $("#grid-bar").hidden = $("#found").hidden = !p;
    if (!p) return this.recent();
    this.grid(); this.panel();
  },

  recent() {
    const r = App.state.settings.recent;
    $("#recent").hidden = !r.length;
    $("#recent ul").replaceChildren(...r.slice(0, 5).map(x => el("li", {},
      el("button", { onclick: attempt(async () => Photos.set(await post("recent", { n: x.n }))) },
        el("b", {}, x.name), el("span", {}, x.path)))));
  },

  grid() {
    const p = App.photos, list = this.chosen(), box = $("#grid"), sig = p.id + "/" + (p.turn || 0) + [...App.kinds] + App.lang + list.length;
    if (box.dataset.sig !== sig) {
      if (box.dataset.of !== p.id) { box.dataset.of = p.id; Grid.clear(); clearTimeout(this.late); this.late = setTimeout(() => Grid.start(), 1500); }
      box.dataset.sig = sig;
      const groups = [];
      for (const i of list) { if (groups.at(-1)?.folder !== i.folder) groups.push({ folder: i.folder, name: p.folders > 1 ? i.folder || p.label : "", items: [] }); groups.at(-1).items.push(i); }
      Grid.show(groups, i => this.cell(i));
      if (Grid.started) { Grid.started = false; Grid.start(); }
    } else { const now = new Map(list.map(i => [i.id, i])); for (const g of Grid.groups) g.items = g.items.map(i => now.get(i.id) || i); Grid.layout(); }      // only facts changed
    for (const i of list) this.caption(Grid.cells.get(i.id), i);
    if (p.done || list.some(i => i.w)) Grid.start();
  },

  cell(i) {
    // The ending is a piece of its own: without room for it the name loses it first (photos.css); the label says the same.
    const dot = i.name.lastIndexOf("."), cut = dot > 0 ? dot : i.name.length;
    const c = el("button", { class: "cell", "data-id": i.id, onclick: () => { if ((App.photos.items.find(x => x.id === i.id) || i).ok) Compare.open(i.id); } },
      el("span", { class: "pic", title: i.name }, el("img", { alt: "", draggable: "false", decoding: "async", onload: e => { Grid.drawn(e.target); }, onerror: () => { const now = App.photos.items.find(x => x.id === i.id) || i; if (!now.unread) { now.unread = true; clearTimeout(this.again); this.again = setTimeout(() => this.panel(), 200); } this.caption(Grid.cells.get(i.id), now); } })),
      el("span", { class: "named", title: i.name }, el("span", { class: "name" }, el("span", {}, i.name.slice(0, cut)), el("span", {}, i.name.slice(cut))), el("span", { class: "tag " + i.kind }, TAGS[i.kind])), el("span", { class: "facts" }));
    this.caption(c, i);
    return c;
  },

  caption(c, i) {
    if (!c) return;
    const can = i.ok && !i.unread, mp = can && i.w ? num(i.w * i.h / 1e6, i.w * i.h < 1e7 ? 1 : 0) + " MP" : "", mb = can ? bytes(i.size) : t("photos.cannot");
    // The bits: as the header names them, and only where they say something. Of a file that is damaged behind its header, nothing.
    // A JXL first says how its picture is stored, when that is sure (gui/jxlhead.py); of a lossy one the bits would mean nothing.
    // A TIFF says when it is a film scan to the encoder (treat: gui/probe.py, kinds), which then has a distance of its own for it.
    const jxl = i.kind === "jxl", how = !can ? "" : jxl ? (i.treat === "jpeg" ? "jpeg_in" : i.stored) : i.kind === "tiff" && i.treat === "scan" ? "film" : "", word = how ? t("photos." + how + (how === "film" && i.guess ? "_q" : "")) : "";
    const n = i.bits && i.kind !== "jpeg" && !(i.ok && i.unread) && (!jxl || how === "lossless") ? i.bits : 0, made = how === "lossy" && Array.isArray(i.made) ? i.made : null, bits = n ? t(word ? "photos.and_bits" : "photos.bits", { n }) : made ? t("photos.and_d", { d: String(+made[0].toFixed(4)) }) : "";
    // Of a lossy JXL the distance (with a point in every language, as cjxl takes it), when the file itself proves it (gui/probe.py: made); "?": there is a note, and nothing confirms it.
    const why = how === "film" ? scanSays("photos.film.why", scansOf([i])) : how !== "lossy" ? how && t(`photos.${how}.why`) : made ? t("photos.lossy.why", { d: exactly(made[0]) }) + (made[1] > 1 ? gap() + t("photos.lossy.times", { n: made[1] }) : "") : i.made === "?" ? t("photos.lossy.unsure") : "";
    const own = can ? coloursOf([i]) : null, colours = own && !own.reading ? t("col.line", { a: coloursSay(own) }) : "", tip = [i.name, colours].filter(Boolean).join("\n");
    for (const x of $$(".pic, .named", c)) if (x.title !== tip) x.title = tip;
    const said = [i.name, TAGS[i.kind], word, n ? t("photos.bits", { n }) : made ? t("photos.d", { d: exactly(made[0]) }) : "", [mp, mb].filter(Boolean).join("  "), colours].filter(Boolean).join(comma());      // whole, and each thing once
    if (c.said !== said + why) {
      c.said = said + why; c.setAttribute("aria-label", said);
      $(".facts", c).replaceChildren(el("span", { class: "much", title: [mp, mb].filter(Boolean).join(comma()) }, mp && el("span", { class: "mp" }, mp), el("span", { class: "mb" }, mb)),
        ...(word ? [el("span", { class: "stored " + i.kind, title: why || false }, el("span", { class: "word" }, word), bits && el("span", { class: "bits " + i.kind }, bits))] : bits ? [el("span", { class: "bits " + i.kind }, bits)] : []));
      $(".facts", c).classList.toggle("worded", !!word);
    }
    c.classList.toggle("bad", !i.ok || !!i.unread);
  },

  panel() {
    const p = App.photos, list = this.chosen(), size = list.reduce((a, i) => a + i.size, 0);
    const notes = [];
    const sum = k => KINDS.reduce((a, x) => a + (App.kinds.has(x) && p.kinds[x] ? p.kinds[x][k] : 0), 0);
    if (sum("jpeg")) notes.push(t("photos.jpegs_inside", { n: sum("jpeg") }));
    if (sum("scan")) notes.push(scanSays("photos.scans", scansOf(list)));
    const doubt = list.filter(i => i.ok && i.doubt).length;                   // a scan that an editor saved again names the editor, and no camera (gui/probe.py: kinds)
    if (sum("scan")) notes.push(t(doubt ? "photos.doubt" : "photos.scans.more", { n: doubt }));
    const one = p.items.length === 1 && p.done && list.length === 1 && list[0].ok ? list[0] : null;
    if (one?.treat === "8bit") notes.push(t("v.8bit"));
    const bad = list.filter(i => !i.ok || i.unread).length;                   // also what only its thumbnail showed
    if (bad) notes.push(t("photos.bad", { n: bad }));
    if (p.other) notes.push(t(p.is_folder ? "photos.other" : "photos.other_picked", { n: p.other }));
    if (p.aside) notes.push(t("photos.aside"));
    if (p.kept) notes.push(t("photos.kept", { n: p.kept }));
    if (p.kept_jxl) notes.push(t("photos.kept_jxl", { n: p.kept_jxl }));
    if (p.unread) notes.push(t("photos.unread", { n: p.unread }));
    if (p.capped) notes.push(t("photos.capped"));
    const can = this.usable().length > 0;
    fill($("#found"), 
      el("div", { class: "scroll" },
        el("h2", { class: "path", title: p.root }, p.label),
        el("p", { class: "big" }, el("b", {}, num(list.length)), " ", t("photos.photos", { n: list.length })),
        el("p", { class: "sub" }, bytes(size) + (p.folders > 1 ? "  ·  " + t("photos.in_folders", { n: p.folders }) : "")),
        el("div", { class: "kinds" }, KINDS.filter(k => p.kinds[k]).map(k => el("label", { class: "check" },
          el("input", { type: "checkbox", checked: App.kinds.has(k), onchange: e => { if (e.target.checked) { App.kinds.add(k); App.byHand.add(k); } else { App.kinds.delete(k); App.byHand.delete(k); } App.kindsTouched = true; Photos.render(); emit("chosen"); } }),
          el("i"), el("span", {}, t("kind." + k)), el("b", {}, num(p.kinds[k].n)), el("small", {}, bytes(p.kinds[k].size))))),
        list.some(i => i.ok) && el("p", { class: "sub", id: "found-colours" }, t("col.line", { a: coloursSay(coloursOf(list.filter(i => i.ok))) })),
        notes.map(n => el("p", { class: "note" }, n)),
        one?.kind === "jxl" && el("div", { class: "one" }, el("h2", {}, t("card.title")), Card.of(one)),
        !p.scanned && el("p", { class: "note busy" }, el("i", { class: "spin" }), t("photos.looking")),
        p.scanned && !p.items.length && el("p", { class: "note" }, t("photos.nothing"))),
      el("div", { class: "foot" },
        el("button", { class: "primary", disabled: !can, onclick: () => Compare.open(Photos.usable()[0].id) }, t("photos.compare")),
        el("button", { class: "plain", disabled: !can, onclick: () => go("convert") }, t("photos.convert")),
        el("div", { class: "links" }, el("button", { class: "link", "data-pick": "folder" }, t("photos.another_folder")), el("button", { class: "link", "data-pick": "files" }, t("photos.another_files")))));
  },
};

document.addEventListener("click", attempt(async e => {
  const b = e.target.closest("[data-pick]");
  if (!b || Photos.picking) return;
  Photos.picking = true;
  try {
    const kind = b.dataset.pick, r = await post("pick", { kind, title: t(kind === "folder" ? "photos.pick_folder" : "photos.pick_files") });
    if (!r.cancelled) { Photos.set(r); go("photos"); }
  } finally { Photos.picking = false; }
}));

// A drop anywhere on the window.
{
  let depth = 0;
  const veil = $("#dropping"), files = e => [...(e.dataTransfer?.types || [])].includes("Files");
  addEventListener("dragenter", e => { e.preventDefault(); if (files(e) && ++depth) veil.hidden = false; });
  addEventListener("dragleave", e => { if (files(e) && --depth <= 0) { depth = 0; veil.hidden = true; } });
  addEventListener("dragover", e => { e.preventDefault(); e.dataTransfer.dropEffect = files(e) ? "copy" : "none"; });
  addEventListener("drop", attempt(async e => {
    e.preventDefault(); depth = 0; veil.hidden = true;
    const dropped = e.dataTransfer?.files, names = [...(dropped || [])].map(f => f.name);
    if (!names.length) return;
    // A page never learns a file's folder; the program's window does, from the files themselves.
    if (App.state.own) chrome.webview.postMessageWithAdditionalObjects("dropped", dropped);
    if (Pages[App.screen]?.drop) return Pages[App.screen].drop(names);
    Photos.set(await post("drop", { names })); go("photos");
  }));
  addEventListener("dragstart", e => e.preventDefault());
}

// Which JXLs are lossless, piece by piece after the rest, and the distance of a lossy one after its picture (gui/library.py: _word): only their captions change.
on("words", w => {
  for (const p of new Set([Photos.news, App.photos])) if (p?.id === w.id) for (const i of p.items) if (w.words[i.id]) {
    const was = i.colour;
    [i.stored, i.bits, i.made, i.colour, i.grey] = w.words[i.id];
    if (p !== App.photos) continue;
    Photos.caption(Grid.cells.get(i.id), i);
    if (i.colour !== was) { clearTimeout(Photos.later); Photos.later = setTimeout(() => { Photos.panel(); emit("colours"); }, 200); }
  }
});
on("photos", p => { Photos.news = p; if (App.photos && p.id === App.photos.id) Photos.set(p); });
page("photos", {
  begin(state) { if (state.photos) Photos.set(state.photos); },
  show: () => Photos.render(),
  words() { delete $("#grid").dataset.sig; Photos.render(); },
  keys(e) {
    const k = e.key.toLowerCase();
    if ((e.ctrlKey || e.metaKey) && App.photos && ["+", "=", "-", "0"].includes(k)) Grid.size(k === "0" ? 0 : Grid.h * (k === "-" ? 1 / 1.15 : 1.15));
  },
});
