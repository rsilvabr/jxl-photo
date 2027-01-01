"use strict";
// The hardest places of the folder: twelve photos that differ, each shown pixel
// for pixel where the distance is easiest to see. Press and hold one: its
// original. Space: all the originals. A click opens that photo at that place.
const Sheet = {
  s: null, cells: new Map(), held: false,
  turn: 1,                                                   // counted at each way in and out: a late request of the last turn stops nothing
  get busy() { return this.s?.state === "choosing" || !!this.s?.tiles.some(x => !x.spot && !x.error); },

  show() {
    go("compare"); this.turn++;
    Compare.paint(); this.layout(); this.ask();
    Compare.askEstimate();
  },
  hide() { this.hold(false); $("#sheet").hidden = true; this.turn++; post("sheet", { do: "rest", turn: this.turn }).catch(() => 0); },
  clear() { this.s = null; this.cells.clear(); $("#tiles").replaceChildren(); },

  async ask(others = false) {
    if (!App.photos) return;
    try { this.take(await post("sheet", { turn: this.turn, d: Compare.d, e: Compare.e, kinds: [...App.kinds], others })); } catch (e) { toast(e); }
  },

  take(s) {
    if (Compare.scope !== "folder" || s.d !== Compare.d || s.e !== Compare.e) return;       // news of a distance left behind
    if (s.round < this.s?.round && s.of === this.s.of) return;
    this.s = s;
    const ids = s.tiles.map(x => x.id).join();
    if ($("#tiles").dataset.ids !== ids) {
      const old = this.cells;
      this.cells = new Map(s.tiles.map(x => [x.id, old.get(x.id) || this.cell(x)]));
      $("#tiles").dataset.ids = ids; $("#tiles").replaceChildren(...[...this.cells.values()].map(c => c.box));
      this.layout();
    }
    Compare.paint(); this.pictures();
  },

  // --- one place ---------------------------------------------------------------------

  cell(x) {
    const box = el("button", { class: "tile", "data-id": x.id }, el("img", { alt: "", src: thumb(x.id), draggable: "false" }), el("canvas", { class: "r" }), el("canvas", { class: "o" }), el("b", { class: "cap" }), el("i", { class: "spin" }), el("span", { class: "say" }));
    const c = { box, id: x.id, made: "", want: "" };
    let timer = null, held = false;
    const end = () => { clearTimeout(timer); box.classList.remove("held"); this.say(c); };
    box.addEventListener("pointerdown", e => {
      if (e.button) return;
      held = false; box.setPointerCapture(e.pointerId);
      timer = setTimeout(() => { held = true; box.classList.add("held"); this.say(c); }, 160);
    });
    for (const n of ["pointerup", "pointercancel", "lostpointercapture"]) box.addEventListener(n, end);
    box.addEventListener("click", () => { if (held) { held = false; return; } this.open(x.id); });
    return c;
  },
  open(id) {
    const x = this.s?.tiles.find(y => y.id === id);
    if (!x || x.error) return;
    Compare.scope = "photo"; this.hide(); Compare.open(id, x.spot && { x: x.spot.x, y: x.spot.y });
  },

  // The browser keeps places in 64ths of its own pixel. At 125 % only every
  // fifth screen pixel is one of those; a picture anywhere else is softened.
  get grid() { const k = devicePixelRatio; for (let q = 1; q <= 16; q++) if (Math.abs(q / k * 64 - Math.round(q / k * 64)) < 1e-6) return q; return 1; },

  // Which columns make the largest tiles, all on that grid.
  layout() {
    const box = $("#tiles"), n = this.s?.tiles.length > 1 || this.s?.state !== "choosing" ? this.s?.tiles.length || 12 : Math.min(12, this.s.of || 12);
    if ($("#sheet").hidden || !n) return;
    const k = devicePixelRatio, r = box.getBoundingClientRect(), q = this.grid, down = x => Math.floor(x / q + 1e-6) * q, up = x => Math.ceil(x / q - 1e-6) * q, gap = up(7 * k), ox = up(r.left * k) - r.left * k, oy = up(r.top * k) - r.top * k, W = r.width * k - ox, H = r.height * k - oy;
    let best = null;
    for (let c = 1; c <= n; c++) {
      const rows = Math.ceil(n / c), w = down((W - gap * (c - 1)) / c), h = down((H - gap * (rows - 1)) / rows), size = Math.min(w, h * 1.5, 1024) * Math.min(h, w * 1.5, 1024);
      if (w > 60 && h > 60 && (!best || size > best.size)) best = { c, w, h, size };
    }
    if (!best) return;
    this.w = best.w; this.h = best.h;
    [...this.cells.values()].forEach((c, i) => {
      Object.assign(c.box.style, { left: ((i % best.c) * (best.w + gap) + ox) / k + "px", top: (Math.floor(i / best.c) * (best.h + gap) + oy) / k + "px", width: best.w / k + "px", height: best.h / k + "px" });
      c.box.classList.toggle("tight", best.w / k < 230);
    });
    clearTimeout(this.again); this.again = setTimeout(() => this.pictures(), 60);
  },

  key() { return [this.s.d, this.s.e, Compare.push, this.w, this.h].join("|"); },
  pictures() {
    if (Compare.scope !== "folder" || !this.s) return;
    for (const x of this.s.tiles) {
      const c = this.cells.get(x.id), key = this.key();
      if (c?.made === key) c.want = "";                      // it is there already: what is still on its way comes too late
      if (c && x.spot && c.made !== key && c.want !== key) this.picture(c, x, key);
      if (c) this.say(c, x);
    }
  },
  async picture(c, x, key) {
    c.want = key;
    try {
      const b = await post("picture", { id: x.id, d: this.s.d, e: this.s.e, w: Math.min(1024, this.w), h: Math.min(1024, this.h), how: Compare.push });
      if (c.want !== key || !b.byteLength) return;
      const [w, h] = new Uint16Array(b, 0, 2), k = devicePixelRatio, q = this.grid, n = w * h * 4, W = w - w % q, H = h - h % q, mid = (a, x) => Math.floor((a - x) / 2 / q) * q / k + "px";
      ["o", "r"].forEach((side, i) => {
        const cv = $("canvas." + side, c.box);
        cv.width = W; cv.height = H;
        Object.assign(cv.style, { width: W / k + "px", height: H / k + "px", left: mid(this.w, W), top: mid(this.h, H) });
        cv.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(b, 4 + i * n, n), w, h), 0, 0);
      });
      const px = new Uint8Array(b, 4, n);
      let white = 0;
      for (let i = 0; i < n; i += 404) white += px[i] + px[i + 1] + px[i + 2] >= 762;
      c.burnt = !!Compare.push && white > n / 404 * 0.9;                       // a push leaves nothing to see there
      c.made = key; c.box.classList.add("in");
      this.say(c, x);
    } catch (e) { if (e.key !== "err.gone") toast(e); }
    finally { if (c.want === key) { c.want = ""; if (this.s && c.made === key && key !== this.key()) this.pictures(); } }
  },

  // The words on a tile: why this photo, and what its place is like.
  about(x) {
    const end = x.why && x.why !== "iso" ? t("why12." + x.why + (x.why === "scan" && x.guess ? "_q" : "")) : "", iso = x.iso ? "ISO " + num(x.iso).replace(/[.,]/g, "") : "";
    return [iso || (end ? "" : x.camera), end || (iso ? x.camera : "")].filter(Boolean).join(" · ") || x.name;
  },
  say(c, x = this.s?.tiles.find(y => y.id === c.id)) {
    if (!x) return;
    const orig = this.held || c.box.classList.contains("held"), now = c.made.startsWith(`${Compare.d}|${Compare.e}|`), hard = this.hardest()?.id === x.id;
    c.box.classList.toggle("old", !now && !x.error); c.box.classList.toggle("bad", !!x.error); c.box.classList.toggle("hardest", hard); c.box.classList.toggle("orig", orig && now);
    $(".cap", c.box).textContent = orig && now ? t("cmp.original") : this.about(x);
    $(".spin", c.box).hidden = now || !!x.error;
    $(".say", c.box).textContent = x.error ? t("sheet.bad") : x.spot && now ? (c.burnt ? t("sheet.burnt") : this.s.d ? `${t("place." + x.spot.kind)} · ${Math.floor(x.spot.score)}` : t("place." + x.spot.kind)) : "";
    c.box.title = x.error || x.name;
    c.box.setAttribute("aria-label", x.name + comma() + this.about(x) + (x.spot ? comma() + Math.floor(x.spot.score) : ""));
  },
  hold(on) {
    if (this.held === on) return;
    this.held = on; $("#sheet").classList.toggle("held", on);
    for (const c of this.cells.values()) this.say(c);
  },

  // --- what they say together -------------------------------------------------------------

  hardest() { const l = this.s?.tiles.filter(x => x.spot) || []; return this.s?.d && !this.busy && l.length > 1 ? l.reduce((a, b) => (b.spot.score < a.spot.score ? b : a)) : null; },

  paint() {
    const s = this.s, at = Compare.d, now = s && s.d === at && s.e === Compare.e, made = now ? s.tiles.filter(x => x.spot) : [], n = s?.tiles.length || 0;
    $("#sheet-of").textContent = !s || !n || (s.state === "choosing") ? t("sheet.choosing") : t(n === s.of ? "sheet.all" : "sheet.of", { n, of: s.of });
    const sizes = made.map(x => x.spot.size).filter(Boolean).sort((a, b) => a - b), est = Compare.estimates[Compare.ek()], out = [];
    if (at && sizes.length > 1) out.push(el("p", { class: "spread" }, t("sheet.sizes", { a: bytes(sizes[0]), b: bytes(sizes[sizes.length - 1]), m: bytes(sizes[sizes.length >> 1]) })));
    if (est?.r && est.in) out.push(el("p", { class: "saved" }, Compare.sized(est.r.size, est.in)), Compare.why());
    const scans = scansOf(made), jpegs = Compare.onlyJpegs ? 0 : made.filter(x => /\.jpe?g$/i.test(x.name)).length;
    $("#cost").replaceChildren(...[...out, Compare.folderLine(), scans.n && scans.d !== at ? el("p", { class: "folder" }, scanSays("sheet.scans", scans)) : null, at && jpegs ? el("p", { class: "folder" }, t("sheet.jpegs", { n: jpegs })) : null].filter(Boolean));
    $("#verdict").replaceChildren(this.verdict(now, made, n));
    const b = $("#others"), rest = s && s.of > n;
    b.hidden = !rest; b.disabled = !s || s.state === "choosing"; if (rest) b.textContent = t(s.left ? "sheet.others" : "sheet.again", { n: Math.min(12, s.left || s.of) });
    $("#sheet-hint").textContent = t("sheet.hint");
    for (const c of this.cells.values()) this.say(c);
  },

  verdict(now, made, n) {
    const s = this.s;
    if (s?.state === "failed") return el("p", { class: "verdict bad" }, t("sheet.failed"));
    if (!now || !n || s.state === "choosing" || this.busy) return el("p", { class: "verdict wait" }, el("i", { class: "spin" }), !now || !n || s.state === "choosing" ? t("sheet.choosing") : t("sheet.busy", { i: made.length, n }));
    if (!made.length) return el("p", { class: "verdict bad" }, t("sheet.failed"));
    if (!s.d) return el("p", { class: "verdict same" }, t("sheet.same"));
    const h = this.hardest() || made[0], fine = made.filter(x => x.spot.score >= 80).length;
    return el("div", { class: "verdict " + Compare.level(h.spot.score), "data-tip": "tip.sheet" },
      el("p", {}, t(fine === made.length ? "sheet.fine_all" : fine ? "sheet.fine" : "sheet.fine_none", { i: fine, n: made.length })),
      el("small", {}, t("sheet.hardest"), " ", el("button", { class: "link", onclick: () => this.open(h.id) }, h.name.replace(/\.\w+$/, "")), ` · ${Math.floor(h.spot.score)}${periods()}`, t("sheet.level_" + Compare.level(h.spot.score))));
  },

  keys(e) {
    if (e.altKey || e.ctrlKey) return;
    const k = e.key.toLowerCase(), box = document.activeElement?.closest?.(".tile"), all = [...this.cells.values()].map(c => c.box), i = all.indexOf(box);
    if (k === " ") { if (e.target.closest("button:not(.tile), summary")) return; e.preventDefault(); if (!e.repeat) this.hold(true); return; }
    const across = all.length ? all.filter(b => b.style.top === all[0].style.top).length : 1, step = { arrowleft: -1, arrowright: 1, arrowup: -across, arrowdown: across }[k];
    if (step && !e.target.matches("input, #ladder button")) { e.preventDefault(); all[i < 0 ? 0 : Math.min(all.length - 1, Math.max(0, i + step))]?.focus(); return; }
    const f = { "[": () => Compare.stepStop(-1), "]": () => Compare.stepStop(1), pageup: () => Compare.stepStop(-1), pagedown: () => Compare.stepStop(1), p: () => Compare.nextPush(e.shiftKey), escape: () => Compare.setScope("photo") }[k];
    if (f) { e.preventDefault(); f(); }
  },

  start() {
    $("#others").addEventListener("click", () => { this.s = { ...this.s, state: "choosing", tiles: [] }; $("#tiles").dataset.ids = ""; $("#tiles").replaceChildren(); this.cells.clear(); this.ask(true); Compare.paint(); });
    new ResizeObserver(() => this.layout()).observe($("#tiles"));
    addEventListener("keyup", e => { if (e.key === " ") this.hold(false); });
    addEventListener("blur", () => this.hold(false));
  },
};
on("sheet", s => Sheet.take(s));
