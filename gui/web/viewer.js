"use strict";
// The photo, drawn by the graphics card. Original and result are both there as
// tiles of the same size, so going from one to the other is one number in the
// shader: nothing moves, blinks or blurs in between.
class Viewer {
  constructor(canvas, hooks) {
    this.c = canvas; this.hooks = hooks;
    this.photo = null; this.shown = ""; this.next = "";       // result keys: "d|e", or "d|e|how" after a push; "n" there: held against the copy without sharpening
    this.x = this.y = 0; this.scale = 1; this.fitting = true;
    this.mode = "hold"; this.holding = this.latched = this.pressed = false; this.split = 0.5; this.gain = 8;
    this.test = null; this.least = 0;                         // the blind test: which side a press shows, and no smaller than this
    this.lens = "map"; this.map = null;                       // where the change shows: {key, tex}
    this.tiles = new Map(); this.asked = new Set(); this.tick = 0;
    const gl = this.gl = canvas.getContext("webgl2", { alpha: false, antialias: false, powerPreference: "high-performance" });
    if (!gl) { this.broken = true; return; }
    this._program();
    canvas.addEventListener("webglcontextlost", e => { e.preventDefault(); });
    canvas.addEventListener("webglcontextrestored", () => { this.tiles.clear(); this.asked.clear(); this.map = null; this._program(); this.hooks.changed(); this.draw(); });
    new ResizeObserver(() => this.resize()).observe(canvas);
    this._gestures();
  }

  _program() {
    const gl = this.gl, sh = (type, src) => {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      return s;
    };
    const p = gl.createProgram();
    gl.attachShader(p, sh(gl.VERTEX_SHADER, `#version 300 es
      in vec2 p; uniform vec4 box; uniform vec2 size; uniform vec4 part, spot; out vec2 uv, at;
      void main() { vec2 q = box.xy + p * box.zw; uv = part.xy + p * part.zw; at = spot.xy + p * spot.zw;
        gl_Position = vec4(q / size * 2.0 - 1.0, 0, 1); gl_Position.y = -gl_Position.y; }`));
    gl.attachShader(p, sh(gl.FRAGMENT_SHADER, `#version 300 es
      precision highp float; uniform sampler2D o, r, seen; uniform int mode; uniform float cut, gain, high; uniform bool missing;
      in vec2 uv, at; out vec4 c;
      void main() {
        vec3 a = texture(o, uv).rgb; vec3 b = missing ? a : texture(r, uv).rgb;
        bool first = mode == 1 || (mode == 2 && gl_FragCoord.x < cut);
        // The raw difference in grey: its colours would speak of colour faults that are mostly noise.
        if (mode == 3 && !missing) { vec3 d = abs(a - b); c = vec4(vec3(max(d.r, max(d.g, d.b)) * gain), 1); return; }
        // Where it shows: one tone over a dimmed photo. 0.25 to 1.3 of Butteraugli's scale, always the same.
        if (mode == 4) { float g = dot(b, vec3(.3, .6, .1)) * .42, k = clamp((texture(seen, at).r * 2.55 - .25) / 1.05, 0., 1.);
          c = vec4(mix(vec3(g), vec3(.94, .65, .23) * (.5 + g * 1.2), k), 1); return; }
        vec3 v = first ? a : b;
        if (missing && !first) { float s = step(0.5, fract((gl_FragCoord.x + gl_FragCoord.y) / 14.0));
          v = mix(vec3(dot(v, vec3(.3, .6, .1))), v, .35) * (0.52 + 0.06 * s); }
        c = vec4(v, 1);
      }`));
    gl.linkProgram(p); gl.useProgram(p);
    this.u = {};
    for (const n of ["box", "size", "part", "o", "r", "mode", "cut", "gain", "missing", "seen", "spot"]) this.u[n] = gl.getUniformLocation(p, n);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);
    const a = gl.getAttribLocation(p, "p");
    gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
    gl.uniform1i(this.u.o, 0); gl.uniform1i(this.u.r, 1); gl.uniform1i(this.u.seen, 2);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  }

  // --- what is shown -----------------------------------------------------------

  open(photo) {
    this._drop(() => true);
    this.asked.clear();
    this.photo = photo; this.shown = this.next = ""; this.anim = null; this.setMap(null); this.latch(false);
    if (photo) { this.resize(true); this.fit(false); }
    this.draw();
  }

  // The original beside a result: pushed when the result is, in the same way.
  _o(key) { const how = key.split("|")[2]; return how ? "o||" + how : "o"; }

  // The result to show, as soon as all of it that is on the screen is here.
  want(key) { this.next = key; this.draw(); }

  // Something new can be fetched for this result (all: better than what we have).
  refresh(key, whole) {
    for (const [k, v] of this.tiles) if (k.startsWith(key + "/")) { if (!v.kind) this.tiles.delete(k); else if (whole) v.old = v.kind < 2; }
    this.draw();
  }

  // The map of one result: a byte for each area of 8 x 8 photo pixels.
  setMap(key, bytes) {
    const gl = this.gl;
    if (this.map) gl?.deleteTexture(this.map.tex);
    this.map = null;
    if (!key || !gl) return;
    const w = Math.ceil(this.photo.w / 8), h = Math.ceil(this.photo.h / 8), tex = gl.createTexture();
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, w, h, 0, gl.RED, gl.UNSIGNED_BYTE, bytes);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    this.map = { key, tex, w: w * 8, h: h * 8 };
    this.draw();
  }

  _drop(test) {
    for (const [k, v] of this.tiles) if (test(k, v)) { if (v.tex) this.gl.deleteTexture(v.tex); this.tiles.delete(k); }
  }

  get visible() { return this.mode === "split" ? "split" : this.mode === "diff" ? (this.holding ? "original" : "diff") : this.holding ? "original" : "result"; }

  // --- geometry: scale is screen pixels per photo pixel, x and y the photo's
  // point at the middle of the canvas

  resize(quiet) {
    const r = this.c.getBoundingClientRect(), k = devicePixelRatio;
    if (!r.width || !r.height) return;                       // not on the screen: it keeps its measures
    const w = Math.max(1, Math.round(r.width * k)), h = Math.max(1, Math.round(r.height * k));
    if (w === this.c.width && h === this.c.height) return;
    this.c.width = w; this.c.height = h;
    if (this.fitting && this.photo) { const f = this._fit(); this.scale = f; this.x = this.photo.w / 2; this.y = this.photo.h / 2; }
    this._clamp();
    if (!quiet) { this._render(); this._settle(); }
  }

  _fit() {
    const m = 20 * devicePixelRatio;
    return Math.min((this.c.width - 2 * m) / this.photo.w, (this.c.height - 2 * m) / this.photo.h, 1);
  }

  _clamp() {
    if (!this.photo) return;
    for (const [a, full, n] of [["x", this.photo.w, this.c.width], ["y", this.photo.h, this.c.height]]) {
      const half = n / this.scale / 2;
      this[a] = half * 2 >= full ? full / 2 : Math.min(full - half * 0.6, Math.max(half * 0.6, this[a]));
    }
  }

  origin() { return [Math.round(this.c.width / 2 - this.x * this.scale), Math.round(this.c.height / 2 - this.y * this.scale)]; }
  toPhoto(cx, cy) {
    const r = this.c.getBoundingClientRect(), k = devicePixelRatio, [ox, oy] = this.origin();
    return [((cx - r.left) * k - ox) / this.scale, ((cy - r.top) * k - oy) / this.scale];
  }
  toScreen(px, py) { const [ox, oy] = this.origin(), k = devicePixelRatio; return [(px * this.scale + ox) / k, (py * this.scale + oy) / k]; }

  view() {
    const [ox, oy] = this.origin(), s = this.scale, p = this.photo;
    return [Math.max(0, -ox / s), Math.max(0, -oy / s), Math.min(p.w, (this.c.width - ox) / s), Math.min(p.h, (this.c.height - oy) / s), this.level()];
  }
  level() { return Math.max(0, Math.min(this.photo.levels - 1, Math.floor(Math.log2(1 / this.scale) + 0.01))); }

  fly(x, y, scale, ms = 380, anchor = null) {
    if (!this.photo) return;
    scale = Math.min(16, Math.max(this.least, Math.min(this._fit(), 1) * 0.999, scale));
    const from = { x: this.x, y: this.y, s: this.scale };
    if (calm.matches || document.hidden) ms = 0;
    this.goal = scale;
    this.anim = { from, to: { x, y, s: scale }, anchor, t0: performance.now(), ms };
    if (!ms) this._step(performance.now());                  // there at once: whoever asks what is on the screen hears it
    this.draw();
  }
  fit(move = true) { if (this.least) return; this.fitting = true; this.fly(this.photo.w / 2, this.photo.h / 2, this._fit(), move ? 260 : 0); this.fitting = true; }
  zoomTo(scale, cx, cy, ms = 160) {
    const r = this.c.getBoundingClientRect();
    cx ??= r.left + r.width / 2; cy ??= r.top + r.height / 2;
    const k = devicePixelRatio, at = this.toPhoto(cx, cy);
    scale = Math.max(this.least, scale);
    this.fitting = !this.least && scale <= this._fit() * 1.001;
    if (this.fitting) return this.fit(ms > 0);
    this.fly(0, 0, scale, ms, { px: at[0], py: at[1], sx: (cx - r.left) * k - this.c.width / 2, sy: (cy - r.top) * k - this.c.height / 2 });
  }
  pan(dx, dy) { this.anim = null; this.fitting = false; this.x -= dx * devicePixelRatio / this.scale; this.y -= dy * devicePixelRatio / this.scale; this._clamp(); this.draw(); }

  _step(now) {
    const a = this.anim;
    if (!a) return;
    const k = a.ms ? Math.min(1, (now - a.t0) / a.ms) : 1, e = 1 - (1 - k) ** 3;
    this.scale = k === 1 ? a.to.s : a.from.s * (a.to.s / a.from.s) ** e;
    if (a.anchor) { this.x = a.anchor.px - a.anchor.sx / this.scale; this.y = a.anchor.py - a.anchor.sy / this.scale; }
    else {
      // Move in step with the zoom, so the goal travels straight across the screen.
      const f = Math.abs(a.to.s - a.from.s) < 1e-6 ? e : (1 / this.scale - 1 / a.from.s) / (1 / a.to.s - 1 / a.from.s);
      this.x = a.from.x + (a.to.x - a.from.x) * f; this.y = a.from.y + (a.to.y - a.from.y) * f;
    }
    this._clamp();
    if (k === 1) this.anim = null;
  }

  // --- drawing --------------------------------------------------------------------

  draw() {
    if (this.pending || this.broken || this.asleep) return;   // (asleep: the grid stands in its place, several.js)
    this.pending = true;
    requestAnimationFrame(now => { this.pending = false; this._step(now); this._render(); if (this.anim) this.draw(); else this._settle(); });
  }

  _settle() {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.photo && this.hooks.settled(), 90);
  }

  _key(which, l, x, y) { return `${which}/${l}/${x}/${y}`; }
  _tile(which, l, x, y) { const v = this.tiles.get(this._key(which, l, x, y)); if (v) v.used = this.tick; return v && v.tex ? v : null; }

  _cells(l) {
    const v = this.view(), g = this.photo.tile << l, out = [];
    if (v[2] <= v[0] || v[3] <= v[1]) return out;
    for (let y = Math.floor(v[1] / g); y * g < v[3]; y++) for (let x = Math.floor(v[0] / g); x * g < v[2]; x++) out.push([x, y]);
    return out;
  }

  _render() {
    const gl = this.gl, c = this.c;
    if (!gl) return;
    this.tick++;
    const bg = this.background || [0.13, 0.13, 0.13];
    gl.viewport(0, 0, c.width, c.height); gl.clearColor(...bg, 1); gl.clear(gl.COLOR_BUFFER_BIT);
    if (!this.photo) return;
    const p = this.photo, l = this.level(), top = p.levels - 1, cells = this._cells(l);
    // The next result takes the place of the one shown all at once.
    if (this.next && this.next !== this.shown && cells.length && cells.every(([x, y]) => this._tile(this.next, l, x, y) && this._tile(this._o(this.next), l, x, y))) {
      this.shown = this.next;
      this.hooks.changed();
    }
    const u = this.u, [ox, oy] = this.origin(), s = this.scale, T = p.tile;
    gl.uniform2f(u.size, c.width, c.height);
    const map = this.lens === "map" ? this.map?.key === this.shown && this.map : null;
    gl.uniform1i(u.mode, this.holding || !this.shown ? 1 : { hold: 0, split: 2, diff: this.lens !== "map" ? 3 : map ? 4 : 0 }[this.mode]);
    if (map) { gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, map.tex); }
    gl.uniform1f(u.cut, this.split * c.width); gl.uniform1f(u.gain, this.gain);
    const sharp = s >= 1 ? gl.NEAREST : gl.LINEAR;
    const O = this._o(this.shown);
    let blank = false, bare = !cells.length;
    for (const [x, y] of cells) {
      // Both sides from the same level, always: a sharp original beside a
      // coarse result would look like a loss that is not there.
      let o = null, r = null, at = l;
      if (this.shown) for (let k = l; k <= top; k++) {
        o = this._tile(O, k, x >> (k - l), y >> (k - l)); r = this._tile(this.shown, k, x >> (k - l), y >> (k - l));
        if (o && r) { at = k; break; }
        r = null;
        if (this.tiles.get(this._key(this.shown, k, x >> (k - l), y >> (k - l)))?.kind === 0) break;    // not made here yet
      }
      if (!r) { blank = true; for (let k = l; k <= top; k++) if ((o = this._tile(O, k, x >> (k - l), y >> (k - l)))) { at = k; break; } }
      if (!o || at !== l) bare = true;
      if (!o) continue;
      const g = T << l, w = Math.min(g, p.w - x * g), h = Math.min(g, p.h - y * g), n = 1 << (at - l), G = T << at;
      gl.uniform4f(u.box, ox + x * g * s, oy + y * g * s, w * s, h * s);
      gl.uniform4f(u.part, (x % n) * g / G, (y % n) * g / G, w / G, h / G);
      if (map) gl.uniform4f(u.spot, x * g / map.w, y * g / map.h, w / map.w, h / map.h);
      gl.uniform1i(u.missing, r ? 0 : 1);
      for (const [unit, tile] of [[0, o], [1, r || o]]) {
        gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, tile.tex);
        if (tile.filter !== sharp) { gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, sharp); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, sharp); tile.filter = sharp; }
      }
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
    this.blank = blank; this.bare = bare;                     // bare: the original is not all here, or not sharp
    this.hooks.drawn();
    this._fetch(l, cells);
  }

  // --- tiles -------------------------------------------------------------------------

  _fetch(l, cells) {
    const top = this.photo.levels - 1, results = new Set([this.next, this.shown].filter(Boolean));
    const lists = [];
    for (const o of new Set(["o", ...[...results].map(r => this._o(r))])) { if (o === "o" || results.size) lists.push([o, l, cells], [o, top, [[0, 0]]]); }
    for (const r of results) { lists.push([r, l, cells]); lists.push([r, top, [[0, 0]]]); }
    for (const [which, lv, all] of lists) {
      const list = all.filter(([x, y]) => { const k = this._key(which, lv, x, y), v = this.tiles.get(k); return (!v || v.old) && !this.asked.has(k); });
      for (let i = 0; i < list.length; i += 48) this._ask(which, lv, list.slice(i, i + 48));
    }
  }

  async _ask(which, l, list) {
    const photo = this.photo, keys = list.map(([x, y]) => this._key(which, l, x, y));
    keys.forEach(k => this.asked.add(k));
    const [d, e, how = ""] = which.split("|"), body = { id: photo.id, which: d === "o" ? "o" : "r", l, tiles: list, how };
    if (d !== "o") { body.d = +d; body.e = +e; }
    try {
      const buf = new Uint8Array(await post("tiles", body));
      if (photo !== this.photo) return;
      const gl = this.gl, T = photo.tile, size = T * T * 3;
      let at = list.length;
      gl.activeTexture(gl.TEXTURE0);
      keys.forEach((k, i) => {
        const kind = buf[i], old = this.tiles.get(k);
        if (!kind) { if (!old) this.tiles.set(k, { kind: 0, used: this.tick }); else old.old = false; return; }
        const tex = old?.tex || gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, tex);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, T, T, 0, gl.RGB, gl.UNSIGNED_BYTE, buf, at);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        at += size;
        const v = { tex, kind, used: this.tick, filter: 0 };
        if (d === "o" && how) { let n = 0, all = 0; for (let j = at - size; j < at; j += 183, all++) n += buf[j] + buf[j + 1] + buf[j + 2] >= 762; v.white = n / all; }      // how much of it the push has burnt out
        this.tiles.set(k, v);
      });
      this._forget();
      this.draw();
    } catch (e) { if (photo === this.photo) console.warn("tiles", e.key || e); }
    finally { keys.forEach(k => this.asked.delete(k)); }
  }

  _forget() {
    const screen = Math.ceil(this.c.width / 256 + 1) * Math.ceil(this.c.height / 256 + 1), max = Math.max(500, screen * 10);
    if (this.tiles.size <= max) return;
    const old = [...this.tiles].filter(([, v]) => v.used < this.tick - 2).sort((a, b) => a[1].used - b[1].used).slice(0, this.tiles.size - max);
    const gone = new Set(old.map(o => o[0]));
    this._drop(k => gone.has(k));
  }

  // How much of what is on the screen the push has burnt out, 0 to 1.
  get burnt() {
    const o = this._o(this.shown), l = this.photo ? this.level() : 0, all = o === "o" || !this.photo ? [] : this._cells(l).map(([x, y]) => this.tiles.get(this._key(o, l, x, y))?.white).filter(x => x != null);
    return all.length ? all.reduce((a, b) => a + b, 0) / all.length : 0;
  }

  get ready() { const l = this.level(); return !!this.shown && this._cells(l).every(([x, y]) => this._tile(this.shown, l, x, y) && this._tile(this._o(this.shown), l, x, y)); }

  // --- gestures: a press that stays put shows the original, one that moves pans.
  // The two never fight: which one it is is decided once, and a held original
  // can then be dragged too.

  hold(on) { this.pressed = on; this._which(); }
  latch(on) { this.latched = on; this._which(); }             // kept on without a hand on it
  _which() { const on = this.test ? this.test(this.pressed) : this.pressed || this.latched; if (this.holding === on) return; this.holding = on; this._render(); this.hooks.changed(); }

  _gestures() {
    const c = this.c, WAIT = 120, SLACK = 4;
    let p = null;
    c.addEventListener("pointerdown", e => {
      if (!this.photo || e.button > 1) return;
      c.focus({ preventScroll: true });
      if (this.marking && e.button === 0) return this.hooks.mark(e);
      c.setPointerCapture(e.pointerId);
      p = { id: e.pointerId, x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, pan: e.button === 1 };
      if (e.button === 0) p.timer = setTimeout(() => { if (p && !p.pan) { p.held = true; this.hold(true); } }, WAIT);
      else e.preventDefault();
    });
    c.addEventListener("pointermove", e => {
      if (!p || e.pointerId !== p.id) return;
      if (!p.pan && Math.hypot(e.clientX - p.x0, e.clientY - p.y0) < SLACK) return;
      if (!p.pan) { p.pan = true; clearTimeout(p.timer); c.classList.add("panning"); }
      this.pan(e.clientX - p.x, e.clientY - p.y);
      p.x = e.clientX; p.y = e.clientY;
    });
    const end = e => {
      if (!p || (e.pointerId !== undefined && e.pointerId !== p.id)) return;
      clearTimeout(p.timer); if (p.held && !this.spaceHeld) this.hold(false);
      p = null; c.classList.remove("panning");
    };
    c.addEventListener("pointerup", end); c.addEventListener("pointercancel", end); c.addEventListener("lostpointercapture", end);
    addEventListener("blur", () => { this.spaceHeld = false; end({}); this.hold(false); });
    c.addEventListener("wheel", e => {
      e.preventDefault();
      if (!this.photo) return;
      const from = this.anim?.anchor ? this.goal : this.scale;
      const d = e.deltaMode === 1 ? e.deltaY * 33 : e.deltaY;
      let to = from * Math.exp(-Math.max(-240, Math.min(240, d)) * (e.ctrlKey ? 0.008 : 0.0022));
      for (const stop of [1, 2, 4]) if ((from < stop * 0.999 && to > stop) || (from > stop * 1.001 && to < stop)) to = stop;   // rest at 100, 200 and 400 %
      this.zoomTo(to, e.clientX, e.clientY, 110);
    }, { passive: false });
    c.addEventListener("dblclick", e => { if (this.photo && !this.marking && !this.least) this.scale > this._fit() * 1.01 ? this.fit() : this.zoomTo(1, e.clientX, e.clientY, 260); });
  }
}
