"use strict";
// "Several": one place of the photo in several pictures at once, the original among them (gui/several.py). One x, y and scale
// for all of them, so they move and zoom together by themselves; the graphics card draws each in its own rectangle.
const PART = 256, PART_MOST = 2048 * 2048;                    // photo pixels: a tile's side, and the most of a part (several.py: GRID, MOST)

class Panes extends Viewer {
  list = []; w = 1; h = 1; cols = 1;                          // [{which, ref}]: "key|effort|push" of the picture and of its original; screen pixels of each
  head = 32; gap = 8; edge = 4;                               // the words over a picture, between two, around all
  heard = new Map(); done = []; down = -1; heldOn = false;
  solo = -1; quietly = false; veiled = false;                 // the one that fills the place; a blind round: no original by a press, and nothing at all until all stand

  // --- where they stand. All of it in whole pixels of the screen: a picture between two of them would be softened.

  shape(n) {                                                  // the columns that make the largest pictures
    const k = this.dpr || devicePixelRatio, W = this.c.width - 2 * this.edge, H = this.c.height - 2 * this.edge, gap = Math.round(this.gap * k), head = Math.round(this.head * k);
    let best = null;
    for (let c = 1; c <= n; c++) {
      const rows = Math.ceil(n / c), w = Math.floor((W - gap * (c - 1)) / c), h = Math.floor((H - gap * (rows - 1)) / rows) - head, size = Math.min(w, h * 1.6) * Math.min(h, w * 1.15) * Math.min(1, w / k / Several.LEAST) ** 2;      // (narrower than that the name and the size have no room)
      if (w > 40 && h > 40 && (!best || size > best.size)) best = { c, w, h, size, gap, head };
    }
    return best;
  }
  set(list) { this.list = list; this.arrange(); this.draw(); }
  arrange() {
    const s = this.shape(this.solo >= 0 ? 1 : this.list.length || 1); if (!s) return;
    if (s.w !== this.w || s.h !== this.h) this.done = [];      // of these nothing was drawn yet
    this.cols = s.c; this.w = s.w; this.h = s.h; this.gapPx = s.gap; this.headPx = s.head;
    if (this.photo) { if (this.fitting) { this.scale = this._fit(); this.x = this.photo.w / 2; this.y = this.photo.h / 2; } this._clamp(); }
    this.hooks.placed();
  }
  at(i) { if (this.solo >= 0) i = 0; return [this.edge + (i % this.cols) * (this.w + this.gapPx), this.edge + Math.floor(i / this.cols) * (this.h + this.headPx + this.gapPx) + this.headPx]; }
  resize(quiet) {
    const r = this.c.parentNode.getBoundingClientRect(), k = devicePixelRatio, q = Sheet.grid; if (!r.width || !r.height) return;
    const up = x => Math.ceil(x / q - 1e-6) * q, down = x => Math.floor(x / q + 1e-6) * q, ox = up(r.left * k) - r.left * k, oy = up(r.top * k) - r.top * k, w = down(r.width * k - ox), h = down(r.height * k - oy), sig = [w, h, ox, oy, k].join();
    if (sig === this.sized) return;
    this.sized = sig; this.dpr = k; this.left = ox / k; this.top = oy / k;
    Object.assign(this.c.style, { left: ox / k + "px", top: oy / k + "px", width: w / k + "px", height: h / k + "px" });
    if (w !== this.c.width || h !== this.c.height) { this.c.width = w; this.c.height = h; }
    this.hooks.sized(); this.arrange();
    if (!quiet) { this._render(); this._settle(); }
  }

  // --- what Viewer knows of its canvas is here what one picture shows

  _fit() { return Math.min(this.w / this.photo.w, this.h / this.photo.h, 1); }
  _clamp() {
    if (!this.photo) return;
    for (const [a, full, n] of [["x", this.photo.w, this.w], ["y", this.photo.h, this.h]]) { const half = n / this.scale / 2; this[a] = half * 2 >= full ? full / 2 : Math.min(full - half, Math.max(half, this[a])); }
  }
  origin() { return [Math.round(this.w / 2 - this.x * this.scale), Math.round(this.h / 2 - this.y * this.scale)]; }
  _spot(cx, cy) { const r = this.c.getBoundingClientRect(), k = devicePixelRatio; return [(cx - r.left) * k, (cy - r.top) * k]; }
  pane(cx, cy) { const [x, y] = this._spot(cx, cy); return this.list.findIndex((_, i) => { if (this.solo >= 0 && i !== this.solo) return false; const [a, b] = this.at(i); return x >= a && x < a + this.w && y >= b - this.headPx && y < b + this.h; }); }
  _off(cx, cy) { const i = this.pane(cx, cy); if (cx == null || i < 0) return [0, 0]; const [x, y] = this._spot(cx, cy), [a, b] = this.at(i); return [x - a - this.w / 2, y - b - this.h / 2]; }
  toPhoto(cx, cy) { const [x, y] = this._off(cx, cy); return [this.x + x / this.scale, this.y + y / this.scale]; }
  view() { const [ox, oy] = this.origin(), s = this.scale, p = this.photo; return [Math.max(0, -ox / s), Math.max(0, -oy / s), Math.min(p.w, (this.w - ox) / s), Math.min(p.h, (this.h - oy) / s), this.level()]; }
  zoomTo(scale, cx, cy, ms = 160) {                           // the point under the pointer stays where it is, in every picture
    scale = Math.max(this.least, scale); this.touched();
    this.fitting = !this.least && scale <= this._fit() * 1.001;
    if (this.fitting) return this.fit(ms > 0);
    const [sx, sy] = this._off(cx, cy);
    this.fly(0, 0, scale, ms, { px: this.x + sx / this.scale, py: this.y + sy / this.scale, sx, sy });
  }
  pan(dx, dy) { this.touched(); super.pan(dx, dy); }
  fit(move) { this.touched(); super.fit(move); }
  touched() { Compare.flyWhenKnown = false; Several.looked = true; }      // somebody looks around: no place comes flying any more

  // --- drawing. Far out only whole files are shown ("w", their tiles as Viewer's); nearer the part in view ("c").

  get whole() { const v = this.view(); return (v[2] - v[0]) * (v[3] - v[1]) > PART_MOST * (this.solo >= 0 ? 2 : 1); }
  _key(which, l, x, y, sys = this.whole ? "w" : "c") { return `${which}/${sys}${l}/${x}/${y}`; }
  _cells(l) {
    const v = this.view(), g = this.whole ? PART << l : PART, out = [];
    if (v[2] <= v[0] || v[3] <= v[1]) return out;
    for (let y = Math.floor(v[1] / g); y * g < v[3]; y++) for (let x = Math.floor(v[0] / g); x * g < v[2]; x++) out.push([x, y]);
    return out;
  }
  // The tile for a cell: this zoom's own, else the next best that is there. [tile, photo pixels a side, is it this zoom's own?]
  _find(which, whole, l, x, y) {
    const top = this.photo.levels - 1, get = (k, a, b, sys) => { const v = this.tiles.get(this._key(which, k, a, b, sys)); if (v) v.used = this.tick; return v?.tex ? v : null; };
    let v = get(l, x, y, whole ? "w" : "c");
    if (v) return [v, whole ? PART << l : PART, true];
    if (!whole) for (const k of [l + 1, l - 1, l + 2, l - 2]) if (k >= 0 && k <= top && (v = get(k, x, y, "c"))) return [v, PART, false];
    for (let k = whole ? l + 1 : 0; k <= top; k++) { const s = whole ? k - l : k; if ((v = get(k, x >> s, y >> s, "w"))) return [v, PART << k, false]; }
    return null;
  }
  orig(i) { return !this.quietly && (this.latched || this.heldOn && (this.spaceHeld || this.down === i)); }

  _render() {
    const gl = this.gl, c = this.c; if (!gl) return;
    if (this.dpr !== devicePixelRatio) this.resize(true);    // the window went to another screen
    this.tick++; gl.disable(gl.SCISSOR_TEST); gl.viewport(0, 0, c.width, c.height); gl.clearColor(...(this.background || [.13, .13, .13]), 1); gl.clear(gl.COLOR_BUFFER_BIT);
    if (!this.photo || !this.list.length) return;
    const u = this.u, p = this.photo, whole = this.whole, l = this.level(), cells = this._cells(l), g = whole ? PART << l : PART, [ox, oy] = this.origin(), s = this.scale, sharp = s >= 1 ? gl.NEAREST : gl.LINEAR;
    const stands = q => cells.length > 0 && cells.every(([x, y]) => this._find(q.which, whole, l, x, y)?.[2]);
    if (this.quietly) this.veiled = !this.list.every(stands);      // before anything is drawn: all at once or not at all, who comes last would give itself away
    gl.enable(gl.SCISSOR_TEST); gl.uniform2f(u.size, this.w, this.h); this.done = [];
    this.list.forEach((q, i) => {
      const [a, b] = this.at(i), below = c.height - b - this.h, which = this.orig(i) ? q.ref : q.which;
      gl.viewport(a, below, this.w, this.h); gl.scissor(a, below, this.w, this.h);
      let here = cells.length > 0;
      const draws = (this.solo < 0 || this.solo === i) && !(this.quietly && this.veiled);
      if (!draws) here = stands(q);
      else for (const [x, y] of cells) {
        let f = this._find(which, whole, l, x, y); const mine = !!f;
        if (!f?.[2]) here = false;
        f ||= this._find(q.ref, whole, l, x, y) || this._find("o|0|", whole, l, x, y);      // until it is made: the original, dimmed and striped
        if (!f) continue;
        const [v, G] = f, X = x * g, Y = y * g, w = Math.min(g, p.w - X), h = Math.min(g, p.h - Y);
        gl.uniform4f(u.box, ox + X * s, oy + Y * s, w * s, h * s); gl.uniform4f(u.part, (X % G) / G, (Y % G) / G, w / G, h / G);
        gl.uniform1i(u.mode, mine ? 1 : 0); gl.uniform1i(u.missing, mine ? 0 : 1);
        for (const unit of [0, 1]) { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, v.tex); if (v.filter !== sharp) { gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, sharp); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, sharp); v.filter = sharp; } }
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      }
      this.done[i] = here;
    });
    gl.disable(gl.SCISSOR_TEST);
    this.hooks.drawn();
    for (const which of new Set(this.list.flatMap(q => [q.ref, q.which]))) {
      const list = cells.filter(([x, y]) => { const k = this._key(which, l, x, y), v = this.tiles.get(k); return (!v || v.old) && !this.asked.has(k); }), many = whole ? 48 : Math.min(256, 48 << 2 * l);
      for (let i = 0; i < list.length; i += many) this._ask(which, l, list.slice(i, i + many));
    }
  }
  get ready() { return this.list.length > 0 && this.list.every((_, i) => this.done[i]); }

  // Something new can be fetched for one picture, whatever push it is shown with.
  news(key, e, kind) {
    const id = `${key}|${e}|`; this.heard.set(id, { n: (this.heard.get(id)?.n || 0) + 1, kind });
    for (const [k, v] of this.tiles) if (k.startsWith(id)) { if (!v.kind) this.tiles.delete(k); else if (v.kind < kind) v.old = true; }
    this.draw();
  }
  async _ask(which, l, list) {
    const photo = this.photo, whole = this.whole, keys = list.map(([x, y]) => this._key(which, l, x, y)), [key, e, how] = which.split("|"), id = `${key}|${e}|`, before = this.heard.get(id)?.n;
    keys.forEach(k => this.asked.add(k));
    try {
      const buf = new Uint8Array(await post("several_tiles", { id: photo.id, key, e: +e || 7, how, l, whole, tiles: list }));
      if (photo !== this.photo) return;
      const gl = this.gl, T = whole ? PART : PART >> l, size = T * T * 3, now = this.heard.get(id);
      let at = list.length;
      gl.activeTexture(gl.TEXTURE0);
      keys.forEach((k, i) => {
        const kind = buf[i], old = this.tiles.get(k);
        if (!kind) { if (old) old.old = false; else if (now?.n === before) this.tiles.set(k, { kind: 0, used: this.tick }); return; }      // (made in the meantime: it is asked for again)
        const tex = old?.tex || gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, T, T, 0, gl.RGB, gl.UNSIGNED_BYTE, buf, at);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        at += size;
        const v = { tex, kind, used: this.tick, filter: 0, size, old: kind < (now?.kind || 0) };
        if (key === "o" && how) { let n = 0, all = 0; for (let j = at - size; j < at; j += 183, all++) n += buf[j] + buf[j + 1] + buf[j + 2] >= 762; v.white = n / all; }
        this.tiles.set(k, v);
      });
      this._forget(); this.draw();
    } catch (x) { if (photo === this.photo) console.warn("several_tiles", x.key || x); }
    finally { keys.forEach(k => this.asked.delete(k)); }
  }
  _forget() {
    let room = 300 << 20;
    for (const [k, v] of [...this.tiles].sort((a, b) => b[1].used - a[1].used)) { room -= v.size || 0; if (room < 0 && v.used < this.tick - 2) this._drop(x => x === k); }
  }
  get burnt() {
    const q = this.photo && this.list.find(x => x.which === x.ref && x.ref !== "o|0|"); if (!q) return 0;
    const l = this.level(), all = this._cells(l).map(([x, y]) => this.tiles.get(this._key(q.ref, l, x, y))?.white).filter(x => x != null);
    return all.length ? all.reduce((a, b) => a + b, 0) / all.length : 0;
  }

  // --- gestures, beside Viewer's: a held picture shows its original, one that is only clicked is chosen

  _which() { const on = this.pressed || this.latched; this.heldOn = this.pressed; this.holding = on; this._render(); this.hooks.changed(); }
  _gestures() {
    const c = this.c;
    c.addEventListener("pointerdown", e => { this.down = this.pane(e.clientX, e.clientY); this.from = [e.clientX, e.clientY, e.timeStamp]; }, true);
    c.addEventListener("click", e => { const f = this.from; if (f && Math.hypot(e.clientX - f[0], e.clientY - f[1]) < 4 && e.timeStamp - f[2] < 250 && this.down >= 0) this.hooks.pick(this.down); });
    c.addEventListener("dblclick", e => { e.stopImmediatePropagation(); if (this.photo && this.down >= 0) this.hooks.twice?.(this.down); }, true);
    super._gestures();
    new ResizeObserver(() => this.resize()).observe(c.parentNode);
  }
}

const Several = {
  on: false, v: null, wished: false, joined: [], large: "", round: null, soon: false, looked: false, sizes: {}, failed: new Map(), short: new Set(), cells: new Map(),

  // What is shown at first. A file that has lost already gets steps of its own, and no JPEG: that would be a second loss of its kind.
  FIRST: { master: [0.05, 0.1, 0.3, 0.5, 1, 2, "j100"], copy: [0.05, 0.1, 0.3, 0.5, 1, 2], jpeg: [0.5, 1, 2, 5, 10], lost: [0.3, 0.5, 1, 2, 5, 10] },
  SMALL: { master: [0.1, 0.3, 0.5, 1, 2], copy: [0.1, 0.3, 0.5, 1, 2] },      // where each would be narrower than LEAST
  LEAST: 200, MOST: 12,
  get group() { const i = Compare.item; return Compare.scope === "copy" ? "copy" : !i ? "master" : isJpeg(i) ? "jpeg" : hasLost(i) ? "lost" : "master"; },
  isD: k => typeof k === "number",
  order: list => [...new Set(list)].sort((a, b) => (Several.isD(a) ? a : 1e3 - +a.slice(1)) - (Several.isD(b) ? b : 1e3 - +b.slice(1))),

  // The set somebody chose for this kind of photo, or the first one.
  get mine() { return App.state.settings.several?.[this.group]; },
  get jpegs() { return ["master", "copy"].includes(this.group); },

  // The pictures: the original as it is (only beside a push), the original, then the others.
  pictures() {
    if (this.round) return this.round.list;
    const how = Compare.push, mine = this.mine, first = mine || this.FIRST[this.group], all = list => (how ? 2 : 1) + list.length, narrow = this.v.shape(all(first))?.w / devicePixelRatio < this.LEAST;
    let keys = narrow && !mine ? this.SMALL[this.group] || first : first, plain = !!how && (!narrow || !!mine);
    keys = this.order([...keys, ...this.joined]);
    if (keys.length > this.MOST) keys = keys.filter(k => !this.isD(k) || this.joined.includes(k) || k !== this.near(keys, Compare.d));
    const pic = (key, how, id = String(key)) => { const d = this.isD(key), e = d ? Compare.e : 0; return { id, key: String(key), how, d: d ? key : null, which: `${key}|${e}|${how}`, ref: `o|0|${how}` }; };
    return [...(plain ? [pic("o", "", "plain")] : []), pic("o", how), ...keys.map(k => pic(k, how))];
  },
  // What stands beside another one now: the list and which of it fills the place.
  lay(list) { const v = this.v; v.list = list; v.solo = this.large ? list.findIndex(q => q.id === this.large) : -1; if (v.solo < 0 && this.large) { this.stop(); this.large = ""; } },
  near: (keys, d) => keys.filter(k => Several.isD(k) && k !== d).reduce((a, b) => (Math.abs(b - d) < Math.abs(a - d) ? b : a)),

  // --- coming and going

  start() {
    const cv = $("#gl2");
    this.v = new Panes(cv, { settled: () => this.ask(), changed: () => this.caps(), drawn: () => this.drawn(), placed: () => this.caps(), sized: () => { if (this.v?.list.length) this.lay(this.pictures()); }, mark: () => 0, pick: i => this.pick(i), twice: i => this.enlarge(this.v.list[i].id) });
    this.v.background = Compare.view.background;
    if (this.v.broken) toast("err.gl");
    addEventListener("resize", () => { if (this.on) this.v.resize(); });      // (another scale of the screen leaves the box as large as it was)
  },
  show(opened) {
    const c = Compare, b = c.view, p = c.photo;
    if (this.on || Blind.on || c.scope === "folder") return;
    if (!p || c.opening && !opened) { this.wished = true; return; }
    this.wished = false;
    if (c.bare) c.setBare(false);
    if (b.mode !== "hold") c.mode("hold");
    c.marking(false); b.latch(false);
    this.on = true; b.asleep = true;
    $("#compare").classList.add("several"); $("#several").hidden = false; $("#several").append($("#nav"));
    if (!this.v) this.start();
    const v = this.v;
    if (v.photo !== p) { v._drop(() => true); v.asked.clear(); v.heard.clear(); v.photo = p; this.failed.clear(); this.short.clear(); this.sizes = {}; }
    v.latched = v.pressed = v.heldOn = v.holding = false; v.anim = null; v.fitting = false;
    v.resize(true); this.joined = []; this.join(); this.lay(this.pictures()); v.arrange(); this.tools();
    press($("#modes"), "mode", "many"); c.hint(); c.pushed();
    if (b.fitting) this.begin(); else { v.scale = Math.max(b.scale, v._fit()); v.x = b.x; v.y = b.y; v._clamp(); v.draw(); }
    c.paint(); c.ask();
    $("#gl2").focus({ preventScroll: true });
  },
  // From the whole photo there is nothing to see side by side: it goes where a loss shows first.
  begin() {
    const c = Compare, v = this.v, p = c.photo;
    v.scale = Math.max(2, v._fit()); v.x = p.w / 2; v.y = p.h / 2; v._clamp(); this.looked = false;
    if (c.pushing) c.toHard(0, true); else if (c.r?.worst?.length) c.toWorst(); else c.flyWhenKnown = c.r?.score == null;
    v.draw();
  },
  hide(quiet) {
    if (!this.on) return;
    const c = Compare, b = c.view, v = this.v;
    this.end(true); this.stop(); this.menu(); this.large = ""; this.soon = false;
    this.saved = null; this.on = false; b.asleep = false; clearTimeout(this.timer);
    $("#compare").classList.remove("several"); $("#several").hidden = true; $("#view").append($("#nav")); $("#several-note").hidden = true;
    post("several", { do: "rest", id: v.photo?.id }).catch(() => 0); this.sig = "";
    press($("#modes"), "mode", b.mode);
    if (quiet) return;
    b.resize(true); b.fitting = v.fitting; if (v.fitting) b.fit(false); else b.fly(v.x, v.y, v.scale, 0);
    b.want(c.vkey); c.paint(); c.ask();
  },
  pause() { if (this.on) { this.hide(true); this.wished = true; } },      // another photo is opened: afterwards it is here again
  resume() { if (this.wished) this.show(true); },
  forget() { this.hide(true); this.wished = false; },
  left() { if (this.on) { this.end(); this.stop(); this.menu(); post("several", { do: "rest", id: this.v.photo.id }).catch(() => 0); this.sig = ""; } },      // another page of the window
  back() { if (this.on) { this.v.resize(true); this.v.draw(); this.ask(true); } },

  // The distance that is chosen in the list has its picture here too, whatever the set.
  join() { const d = Compare.d; if (d && !this.joined.includes(d) && !(this.mine || this.FIRST[this.group]).includes(d)) this.joined = [d]; },
  chosen() { this.join(); this.renew(); },
  renew() { this.lay(this.pictures()); this.v.arrange(); this.v.draw(); this.caps(); this.tools(); },
  pick(i) { const q = this.v.list[i]; if (this.round) return this.away(q); if (q?.d) Compare.choose(q.d); },

  // --- which ones: the name of each is a button, "Another" beside them. Remembered for each kind of photo.

  get keys() { return [...new Set(this.v.list.filter(q => q.key !== "o").map(q => q.d ?? q.key))]; },
  keep(list) {
    const s = App.state.settings, all = { ...s.several };
    if (list) all[this.group] = this.order(list.filter(k => !this.joined.includes(k))).slice(0, this.MOST); else delete all[this.group];      // (one that only joined because it is chosen is no wish for the next photo)
    s.several = all; post("settings", { several: all }).catch(() => 0);
    this.menu(); this.join(); this.renew(); this.ask(true);
  },
  put(k, old) { const l = this.keys; if (old != null) this.joined = this.joined.filter(d => d !== old); if (!l.includes(k)) this.keep([...l.filter(x => x !== old), k]); else this.menu(); },
  // Out with it. The distance that is chosen has its picture here always: then the nearest is chosen.
  out(k) {
    const l = this.keys.filter(x => x !== k); if (!l.length) return;
    this.joined = this.joined.filter(d => d !== k);
    if (k === Compare.d) { const ds = l.filter(this.isD); if (!ds.length) return; Compare.d = this.near(ds, k); this.keep(l); Compare.choose(Compare.d); } else this.keep(l);
  },
  // of: the picture whose name was pressed; null: another one beside them. Without anything: it is closed.
  menu(by, of) {
    const box = $("#several-menu"), was = !box.hidden && this.by; if (!was && !by) return;
    if (!by) { const back = box.contains(document.activeElement); box.hidden = true; box.replaceChildren(); if (back && was.isConnected) was.focus({ preventScroll: true }); return; }
    if (was === by) return this.menu();
    this.by = by;
    const old = of ? of.d ?? of.key : null, have = this.keys, full = !of && have.length >= this.MOST, fine = Programs.fine && this.group === "master" && Compare.kindNow === "tiff", steps = [...new Set([...stopsFor(Compare.item ? [Compare.item] : []).slice(1), ...this.FIRST[this.group].filter(this.isD)])].sort((a, b) => a - b);
    const button = (k, says) => el("button", { disabled: have.includes(k), class: k === old ? "on" : "", onclick: () => this.put(k, old) }, says);
    const n = el("input", { type: "text", inputmode: "decimal", size: 5, maxlength: 5, "aria-label": t("cmp.exact"), value: of?.d ? dist(of.d) : "" }), go = () => { const d = cleanDistance(typed(n.value), fine); if (d > 0) this.put(d, old); else n.select(); };
    n.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); go(); } });
    box.setAttribute("aria-label", t(of ? "sv.change" : "sv.another"));
    box.replaceChildren(el("h2", {}, of ? t("sv.instead", { a: this.name(of) }) : t("sv.another")),
      ...(full ? [el("p", {}, t("sv.full", { n: this.MOST }))] : [el("div", { class: "picks" }, steps.map(d => button(d, dist(d)))), this.jpegs && el("div", { class: "picks" }, [100, 95, 90].map(q => button("j" + q, "JPEG " + q))),
        el("div", { class: "typed" }, el("label", {}, t("cmp.exact")), n, el("button", { class: "plain", onclick: go }, "OK"))].filter(Boolean)),
      el("div", { class: "low" }, of ? el("button", { class: "link", disabled: have.length < 2, onclick: () => this.out(old) }, t("sv.out")) : "", this.mine ? el("button", { class: "link", onclick: () => this.keep(null) }, t("sv.first")) : ""));
    this.place(box, by); $("button:enabled, input", box)?.focus({ preventScroll: true });
  },
  place(box, by) {
    box.hidden = false;
    const a = $("#several").getBoundingClientRect(), b = by.getBoundingClientRect(), w = box.offsetWidth, h = box.offsetHeight;
    box.style.left = Math.max(6, Math.min(a.width - w - 6, b.left - a.left)) + "px"; box.style.top = Math.max(6, Math.min(a.height - h - 6, b.bottom - a.top + 4)) + "px";
  },

  // --- one after another: one of them fills the place, and the next one takes it at the same pixels

  enlarge(id = this.v.list.find(q => q.d === Compare.d && q.d != null)?.id || this.v.list.find(q => q.which === q.ref && (q.how || !Compare.push)).id) {
    if (this.round) return;
    if (this.large) this.stop();
    const v = this.v, at = v.x + "|" + v.y, was = this.large ? this.small : { x: v.x, y: v.y };
    this.large = this.large ? "" : id; this.menu(); this.renew();
    if (this.large) this.small = { ...was, at: v.x + "|" + v.y }; else if (was?.at === at) { v.x = was.x; v.y = was.y; v._clamp(); }      // at the edge of the photo a large picture can't look as far out as a small one
    this.ask(true);
  },
  step(n) {
    const l = this.v.list.filter(q => q.id === this.large || !(q.key === "o" && !q.how && Compare.push)), i = l.findIndex(q => q.id === this.large); if (i < 0) return;      // (the dark one is left out: the change of the light would be all there is to see)
    this.large = l[(i + n + l.length) % l.length].id; this.renew();
  },
  play() {
    if (this.playing) return this.stop();
    if (!this.large) this.enlarge();
    this.playing = setInterval(() => { const v = this.v, no = this.missing(); if (!v.holding && v.list.every((q, i) => v.done[i] || no.includes(q))) this.step(1); }, 1000); this.tools();
  },
  stop() { if (this.playing) { clearInterval(this.playing); this.playing = 0; if (this.on) this.tools(); } },

  // --- the blind round: all are shuffled and only numbered, the original once more among them. Nothing on the page says which is which.

  // Pictures that will not come here as things are: it failed, there is no memory for it, or, far out, its file is not made yet.
  missing() {
    const v = this.v, c = Compare;
    return v.list.filter((q, i) => !v.done[i] && (this.failed.has(this.its(q)) || this.short.has(this.its(q)) || v.whole && q.d != null && !c.results.get(c.key(q.d))?.size));
  },
  its: q => q.which.slice(0, q.which.lastIndexOf("|")),
  nameless() {
    const c = Compare, v = this.v; if (this.round || !v.photo) return;
    if (!v.ready || v.pending || v.anim) {                    // it begins when all stand, or not at all
      const no = v.pending || v.anim ? [] : this.missing();
      this.soon = !no.length; this.note(); if (this.soon) v.draw(); else toast(t(no.length === 1 ? "sv.r_one" : "sv.r_some", { a: listed(no.map(this.name)) }));
      return;
    }
    this.soon = false;
    this.stop(); this.menu(); this.large = "";
    const first = v.list.find(q => q.which === q.ref && (q.how || !Compare.push)), rest = [...v.list.filter(q => q.key !== "o"), { ...first, twin: true }];
    if (rest.length < 3) return toast(t("sv.few"));
    for (let i = rest.length - 1; i > 0; i--) { const j = Math.floor(crypto.getRandomValues(new Uint32Array(1))[0] / 2 ** 32 * (i + 1)); [rest[i], rest[j]] = [rest[j], rest[i]]; }
    this.was = { x: v.x, y: v.y, s: v.scale };
    this.round = { list: [first, ...rest].map((q, i) => ({ ...q, id: "n" + i, n: i })), out: new Set(), told: false, seen: false, late: [] };
    v.quietly = v.veiled = true; v.latched = v.pressed = v.heldOn = v.holding = false;
    $("#compare").classList.add("testing"); $("#bar").inert = $("#cmp-panel").inert = true;
    this.words(); this.renew(); this.ask(true); $("#gl2").focus({ preventScroll: true });
  },
  away(q) { const r = this.round; if (!q?.n || r.told || this.v.veiled) return; r.out.has(q.n) ? r.out.delete(q.n) : r.out.add(q.n); this.caps(); this.tools(); },
  tell() { if (!this.round?.seen || this.v.veiled) return; this.round.told = true; this.words(); this.v.quietly = this.v.veiled = false; this.v.draw(); this.caps(); this.tools(); $("#several-bar button")?.focus({ preventScroll: true }); },
  // What these eyes said, in one or two sentences.
  verdict() {
    const r = this.round, all = r.list.slice(1), names = l => listed(this.sorted(l).map(q => (q.d == null ? "JPEG " + q.key.slice(1) : dist(q.d)))), out = all.filter(q => r.out.has(q.n) && !q.twin), left = all.filter(q => !r.out.has(q.n) && !q.twin), twin = all.find(q => q.twin);
    return [out.length ? t("sv.r_out", { a: names(out) }) : t("sv.r_none"), out.length && left.length && t("sv.r_left", { a: names(left) }), r.out.has(twin.n) && t("sv.r_twin")].filter(Boolean).join(gap());
  },
  sorted: l => [...l].sort((a, b) => (a.d ?? 1e3 - +a.key.slice(1)) - (b.d ?? 1e3 - +b.key.slice(1))),
  end(quiet) {
    if (!this.round) return;
    const v = this.v, late = this.round.late; this.round = null; for (const r of late) v.news(r.key, r.e, r.kind); v.quietly = v.veiled = false;
    $("#compare").classList.remove("testing"); $("#bar").inert = !Compare.photo; $("#cmp-panel").inert = !Compare.photo && Compare.scope !== "copy";
    if (!quiet) { this.renew(); this.ask(true); $("#gl2").focus({ preventScroll: true }); }
  },

  // --- as a picture file. Each pixel of the photo a whole square: so at 100 %, 200 % and so on, never between them or below.

  saveBox(by) {
    const box = $("#several-menu"), v = this.v, z = Math.max(1, Math.round(v.scale)), small = el("input", { type: "checkbox", checked: this.small_ !== false });
    if (this.round || !v.photo) return;
    if (!box.hidden) { const again = this.by === by; this.menu(); if (again) return; }
    this.by = by; this.stop(); box.setAttribute("aria-label", t("sv.save"));
    const go = el("button", { class: "primary", onclick: () => { this.small_ = small.checked; this.menu(); this.save(z); } }, t("sv.save_go"));
    box.replaceChildren(...[el("h2", {}, t("sv.save")), v.scale < 0.999 && el("p", {}, t("sv.save_far")), Math.abs(v.scale - z) > 0.001 && el("p", {}, t("sv.save_at", { z: num(z * 100) })),
      el("label", { class: "check" }, small, el("i"), el("span", {}, t("sv.save_small"))), go, el("p", { class: "note" }, t("sv.save_note"))].filter(Boolean));
    this.place(box, by); go.focus({ preventScroll: true });
  },
  async save(z) {
    const c = Compare, v = this.v, p = v.photo, how = Compare.push, list = v.list, name = q => (this.size(q)?.[0] ?? "") + (q.d == null && q.key !== "o" ? " · " + t("sv.8bit") : "");
    if (v.scale !== z) v.zoomTo(z, undefined, undefined, 0);
    const q1 = list.find(q => q.how), light = !q1 ? "" : t(list[0].how ? "sv.pic_all" : "sv.pic_but", { a: this.bright(q1, 999) });
    const says = list.map(q => [this.name(q), this.bright(q, 999), name(q)]), about = says.some(s => s[2].includes("≈")), k = v.dpr;
    const head = [t("sv.pic_title", { z: num(z * 100) }), light, `${num(p.w)} × ${num(p.h)} · ${t("cost.bits", { n: p.bits })} · ${t("sv.pic_sizes")}` + (about ? gap() + t("sv.pic_about") : ""), `${programName()} · {libjxl} · ${t("cmp.effort").toLowerCase()} ${c.e}`];
    this.saving = true; this.saved = null; this.tools();
    try {
      const r = await post("several_save", { id: p.id, e: c.e, items: list.map(q => [q.key, q.how]), says, head, x: v.x, y: v.y, scale: z, w: Math.max(v.w, v.w / k), h: v.h, small: this.small_ !== false, title: t("sv.save"), name: t("sv.save_name") });
      if (!r.cancelled) { this.saved = r; clearTimeout(this.forgetSaved); this.forgetSaved = setTimeout(() => { this.saved = null; if (this.on) this.tools(); }, 20000); }
    } catch (e) { toast(e); } finally { this.saving = false; if (this.on) { this.tools(); this.ask(true); } }
  },

  // --- the line below the pictures

  tools() {
    const box = $("#several-bar"), r = this.round, sig = [App.lang, this.large, !!this.playing, r && r.told, r?.out.size, r && !r.told && this.v.veiled, this.keys?.length, !!this.saving, this.saved?.name].join(), tool = (id, s, f, on) => el("button", { class: "tool" + (on ? " on" : ""), "data-line": id, "data-tip": `tip.sv_${id}`, "aria-pressed": on, onclick: e => f(e.currentTarget) }, t(s));
    if (box.dataset.sig === sig) return;
    box.dataset.sig = sig; box.className = r ? "nameless" : "";
    const line = r ? (r.told ? [el("p", { role: "status" }, this.verdict()), el("button", { class: "plain", onclick: () => { this.end(true); this.renew(); this.nameless(); } }, t("eyes.again")), el("button", { class: "primary", onclick: () => this.end() }, t("blind.close"))]
      : [el("p", {}, t("sv.r_ask")), el("button", { class: "link", onclick: () => this.end() }, t("blind.leave")), el("button", { class: "primary", disabled: this.v.veiled, onclick: () => this.tell() }, t("sv.r_show"))])
      : [tool("another", "sv.another", b => this.menu(b, null)), tool("one", "sv.one", () => this.enlarge(), !!this.large), this.large ? tool("play", this.playing ? "sv.stop" : "sv.play", () => this.play(), !!this.playing) : "", tool("blind", "sv.blind", () => this.nameless()), tool("save", this.saving ? "sv.saving" : "sv.save_b", b => !this.saving && this.saveBox(b)),
        this.saved ? el("p", { role: "status", class: "saved" }, t("sv.saved", { a: this.saved.name }), " ", el("button", { class: "link", onclick: () => post("reveal", { what: "comparison" }).catch(toast) }, t("sv.saved_show")), this.saved.photos && gap() + t("sv.saved_photos")) : el("p", {}, this.large ? t("sv.says_one") : "")];
    renew(box, ...line);
  },
  // Keys that are the grid's own. True: this one was.
  key(e) {
    const k = e.key.toLowerCase(), cell = e.target.closest?.(".cell"), q = cell && this.v.list.find(x => x.id === cell.dataset.id), on = !!e.target.closest?.("button"), r = this.round, menu = !$("#several-menu").hidden, done = f => { e.preventDefault(); f?.(); return true; };
    if (menu) { if (k === "escape") return done(() => this.menu()); if ($("#several-menu").contains(e.target)) return true; }
    if (r) {
      if (k === "escape") return done(() => this.end());
      if (k.startsWith("arrow") && e.target.matches("input")) return true;
      if (cell && (k === "enter" || k === " " || k === "delete")) return done(() => { if (!e.repeat) this.away(q); });
      return !(["+", "=", "-", "1", "2", "4"].includes(k) || k.startsWith("arrow")) || e.ctrlKey ? (k === "tab" || on || done()) : false;
    }
    if (e.ctrlKey && k === "s") return done(() => { if (!e.repeat && !this.saving) this.saveBox($("#several-bar [data-line=save]")); });
    if (e.ctrlKey || e.altKey) return false;
    if (cell && k === "enter") return done(() => this.pick(this.v.list.indexOf(q)));
    if (cell && k === "delete" && q.key !== "o") return done(() => { const i = this.v.list.indexOf(q); this.out(q.d ?? q.key); $$("#several .cell button")[Math.min(i, this.v.list.length - 1)]?.focus({ preventScroll: true }); });
    if (cell && k === "arrowdown" && q.key !== "o") return done(() => this.menu(e.target, q));
    if (k === "escape" && this.soon) return done(() => { this.soon = false; this.note(); });
    if (k.startsWith("arrow") && e.target.matches("input[type=range], #ladder button, .seg button[role=radio]")) return false;      // that one's own
    if (this.large && (k === "arrowleft" || k === "arrowright")) return done(() => { this.stop(); this.step(k === "arrowleft" ? -1 : 1); });
    if (this.large && k === "escape") return done(() => this.enlarge());
    if (k === "l") return done(() => this.enlarge());
    if (k === "b") return done(() => this.nameless());
    return false;
  },

  // Asked at rest, and when there is something better. Whoever asks again for what is on its way stops nothing.
  async ask(again) {
    const v = this.v, p = v?.photo;
    if (!this.on || !p || p !== Compare.photo || !v.list.length) return;
    if (v.ready && !again) return;
    const chosen = q => (q.key === "o" ? 0 : q.d === Compare.d ? 1 : q.d == null ? 2 : 3), items = [...v.list].sort((a, b) => chosen(a) - chosen(b)).map(q => [q.key, q.how]), body = { id: p.id, e: Compare.e, items, view: v.view(), whole: v.whole, still: !!this.round, turn: Sheet.turn }, sig = JSON.stringify(body);
    if (sig === this.sig && !again) return;
    this.sig = sig;
    try { const r = await post("several", body); if (p === v.photo) { Object.assign(this.sizes, r.sizes); this.caps(); } } catch (e) {
      if (p === Compare.photo && !["work.lost", "prog.moved", "prog.stopped", "cmp.saved_again", "err.gone"].includes(e.key)) toast(e);      // (those are said by Compare.ask, which asked too)
    }
  },
  heard(r) {
    const v = this.v; if (!this.on || r.id !== v.photo?.id) return;
    if (r.size) this.sizes[r.key] = r.size;
    const id = `${r.key}|${r.e}`;
    if (r.short) { this.short.add(id); clearTimeout(this.anew); this.anew = setTimeout(() => this.ask(true), 8000); }      // there may be room again
    else if (r.error) this.failed.set(id, r.error);
    if (r.short || r.error) v.draw(); else { this.failed.delete(id); this.short.delete(id); if (this.round && r.kind === 2) this.round.late.push(r); v.news(r.key, r.e, this.round ? Math.min(1, r.kind) : r.kind); }      // (in a blind round nothing that stands is replaced)
    this.caps();
  },
  // A size, an estimate; and a file that is finished takes the place of the part.
  news(r) {
    if (!this.on) return;
    this.caps();
    if (!this.round && r?.size && r.state === "done" && v_has(this.v.list, r.d)) { clearTimeout(this.timer); this.timer = setTimeout(() => this.ask(true), 250); }
  },

  // --- the words over the pictures

  name: q => (q.key === "o" ? t("cmp.original") : q.d == null ? "JPEG " + q.key.slice(1) : "JXL " + dist(q.d)),
  // How bright: said on each, so that what was made brighter and what is as it is are never taken for one another.
  bright(q, w) { const up = UP[upOf(q.how)], s = lifted(q.how), wide = w > 320; return !q.how ? (Compare.push ? t("sv.as_is") : "") : [up && (wide ? t("push.e", { n: up }) : "+" + up), s && (!up || w > 280) && t("push.s")].filter(Boolean).join(" · "); },      // (where there is no room for both, the shadows are said by their button and to a reader)
  // [the size, is it only about so large?], or null as long as nobody knows.
  size(q) {
    const c = Compare, p = c.photo;
    if (q.key === "o") return p.copy ? [""] : [bytes(p.size)];
    if (q.d == null) return this.sizes[q.key] ? [bytes(this.sizes[q.key])] : null;
    const r = c.results.get(c.key(q.d)), n = c.about.get(c.key(q.d));
    return r?.size ? [bytes(r.size)] : r?.state === "error" ? ["–"] : n ? ["≈ " + bytes(n), true] : null;
  },
  caps() {
    const v = this.v, r = this.round, secret = r && !r.told; if (!this.on || !v?.photo || !v.list.length) return;
    const k = v.dpr, w = v.w / k, ids = v.list.map(q => q.id).join(), box = $("#several-caps");
    if (box.dataset.ids !== ids) {
      const at = document.activeElement?.closest?.(".cell")?.dataset.id, old = this.cells;
      this.cells = new Map(v.list.map(q => [q.id, old.get(q.id) || this.cell(q)]));
      box.dataset.ids = ids; box.replaceChildren(...this.cells.values());
      if (at) this.cells.get(at)?.querySelector("button")?.focus({ preventScroll: true });
    }
    v.list.forEach((q, i) => {
      const e = this.cells.get(q.id), [a, b] = v.at(i), orig = v.orig(i), name = orig || secret && !i ? t("cmp.original") : secret ? String(q.n) : this.name(q), bright = this.bright(q, w), size = secret || orig && q.key !== "o" ? [""] : this.size(q), away = r?.out.has(q.n), bad = !secret && !v.done[i] && (this.failed.get(this.its(q)) || v.whole && this.short.has(this.its(q)) && t("sv.short")), now = !r && q.d != null && q.d === Compare.d;
      e.hidden = v.solo >= 0 && v.solo !== i;
      Object.assign(e.style, { left: v.left + a / k + "px", top: v.top + (b - v.headPx) / k + "px", width: w + "px", height: (v.h + v.headPx) / k + "px" });
      e.className = ["cell", away && "away", !secret && q.d != null && !orig && "jxl", now && "now", q.how ? "up" : "", orig && q.key !== "o" && "orig", w < 280 && "tight", size?.[1] && "about", bad && "bad"].filter(Boolean).join(" ");
      const b_ = $("button", e), [n, h, s, x, u] = b_.children, says = [name, bright, size?.[0] ?? "", !size, away, v.solo].join("|");
      if (e.dataset.says !== says) { e.dataset.says = says; n.textContent = name; h.textContent = bright; s.textContent = away ? t(r.told ? "sv.r_was" : "sv.r_away") : v.solo >= 0 && !r ? [size?.[0], `${v.solo + 1}/${v.list.length}`].filter(Boolean).join(" · ") : size?.[0] ?? ""; }
      x.hidden = secret ? !v.veiled : away || !!bad || (!!size && v.done[i] !== false); u.style.display = r || q.key === "o" ? "none" : "";
      b_.setAttribute("aria-label", [secret && i ? t("sv.r_n", { n: q.n }) : this.name(q), this.bright(q, 999), size?.[0], away && t("sv.r_away")].filter(Boolean).join(comma())); b_.setAttribute("aria-pressed", r ? !!away : now); if (!r && q.key !== "o") b_.setAttribute("aria-haspopup", "dialog"); else b_.removeAttribute("aria-haspopup");
      if (r) delete b_.dataset.tip; else b_.dataset.tip = q.key === "o" ? "tip.sv_o" : q.d == null ? "tip.sv_j" : "tip.sv_d";
      $("p", e).textContent = bad ? (this.failed.has(this.its(q)) ? t("sv.failed") : bad) : ""; $("p", e).title = bad || "";
    });
    this.note();
  },
  cell(q) {
    return el("div", { class: "cell", "data-id": q.id }, el("button", { onclick: e => { const now = this.v.list.find(x => x.id === q.id); if (this.round) this.away(now); else if (now?.key !== "o") this.menu(e.currentTarget, now); } }, el("b"), el("em"), el("span"), el("i", { class: "spin" }), el("u")), el("p"));
  },
  // One sentence over the pictures, when they do not speak for themselves.
  note() {
    const c = Compare, v = this.v, box = $("#several-note"), how = c.pushing, far = v.whole && v.list.some((q, i) => q.d != null && !v.done[i] && !c.results.get(c.key(q.d))?.size);
    const link = (s, f) => el("button", { class: "link", onclick: f }, t(s)), burnt = !!how && v.burnt > 0.5, k = [App.lang, c.hunting, burnt, far, c.meanwhile, !!this.round, this.soon].join();
    if (box.dataset.k === k) return;
    box.dataset.k = k; box.hidden = !!this.round || !c.hunting && !this.soon && !burnt && !far;
    box.replaceChildren(...(this.round ? [] : this.soon ? [el("i", { class: "spin" }), el("span", {}, t("sv.r_soon"))] : c.hunting ? [el("i", { class: "spin" }), el("span", {}, t("cmp.hard_wait"))] : burnt ? [el("span", {}, t("push.burnt")), link("cmp.hard", () => c.toHard())] : far ? [el("span", {}, t("sv.far")), c.meanwhile ? "" : link("cmp.all", () => $("#all-steps").click())] : []));
  },
  drawn() {
    const v = this.v, r = this.round; Compare.drawn();
    if (r && !r.told && !v.veiled) r.seen = true;
    if (r && !r.told && v.veiled && this.missing().length) { const no = this.missing(); this.end(); toast(t("sv.r_over", { a: listed(no.map(this.name)) })); return; }
    if (this.soon && !v.pending && !v.anim && (v.ready || this.missing().length)) return this.nameless();
    const k = v.done.map(Number).join("") + v.burnt.toFixed(1) + v.whole + v.veiled; if (k !== this.drew) { this.drew = k; this.caps(); if (r) this.tools(); }
  },

  // A photo without a dark place with detail, and a push on: a place where the push leaves something to see.
  async noHard() {
    const c = Compare, p = c.photo, how = c.pushing, at = [...(c.r?.worst || []).map(w => [w[0], w[1]]), ...[[.5, .5], [.25, .25], [.75, .25], [.25, .75], [.75, .75]].map(([x, y]) => [x * p.w, y * p.h])];
    const [q] = (await post("several_place", { id: p.id, how, places: at.slice(0, 12) })).places;
    if (!this.on || p !== c.photo || how !== c.pushing) return;
    toast(t(q ? "sv.no_hard" : "sv.no_place"));
    if (q) { this.v.fitting = false; this.v.fly(q[0], q[1], Math.max(2, Math.min(4, this.v.scale)), 480); }
  },
  // The little map lies in the empty place behind the last picture, or, small, in the corner of that one.
  get nav() { const v = this.v, k = devicePixelRatio, free = v.list.length % v.cols > 0, f = free ? 0.8 : 0.28; return [Math.min(168, v.w / k * f), Math.min(132, v.h / k * f)]; },
  words() { $("#gl2").setAttribute("aria-label", t(this.round && !this.round.told ? "sv.r_ask" : "cmp.many")); this.menu(); if (this.on) this.tools(); if (this.v) { $("#several-note").dataset.k = ""; this.caps(); } },
};
const v_has = (list, d) => list.some(q => q.d === d);
on("several", r => Several.heard(r));
addEventListener("pointerdown", e => { if (!$("#several-menu").hidden && !e.target.closest("#several-menu") && Several.by !== e.target.closest("button")) Several.menu(); }, true);
$("#several-menu").addEventListener("keydown", e => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); Several.menu(); } });
on("size_about", () => Several.news());
