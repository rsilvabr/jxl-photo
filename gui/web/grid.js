"use strict";
// The photos of the first screen: rows that fill the width, every photo in its
// own shape, nothing cut. A few photos grow until the page is used; many are
// smaller, and the page scrolls. What one looks at stays where it is when the
// window, the size or the list changes.
const Grid = {
  GAP: 14, UNDER: 18, EDGE: 18,                              // between photos; under a row; around all (app.css)
  LEAST: 84,                                                 // the narrowest place: a name needs some room
  get least() { return this.LEAST + (App.lang === "ja" && document.documentElement.classList.contains("large") ? 10 : 0); },      // (元 JPEG に戻せる in larger text is never cut)
  LOW: 80, HIGH: 1200,                                       // of a row (server.py: LEAST, MOST)
  LARGER: [720, 1440, 2400],                                 // pictures there are besides the small one (library.py: SIZES)
  cells: new Map(), spots: [], groups: [], h: 0, cur: "",

  // --- the rows: numbers only ----------------------------------------------------------

  // The height at which photos of these shapes fill a width. One that would be
  // too narrow gets the least width, with its picture whole in it.
  fit(shapes, width) {
    let left = width - this.GAP * (shapes.length - 1), rest = shapes;
    for (;;) {
      const h = left / rest.reduce((a, r) => a + r, 0), wide = rest.filter(r => r * h >= this.least);
      if (wide.length === rest.length) return h;
      left -= this.least * (rest.length - wide.length); rest = wide;
      if (!rest.length || left <= 0) return rest.length ? 1 : Infinity;
    }
  },
  // [{from, to, h}] for rows of about `h`. The last one is not blown up to fill the width.
  rows(shapes, width, h) {
    const out = [];
    for (let from = 0, n = shapes.length; from < n;) {
      let to = from, now = Infinity, before = Infinity;
      while (to < n && now > h) { before = now; now = this.fit(shapes.slice(from, ++to), width); }
      if (now <= h && before < Infinity && before / h < h / now) { to--; now = before; }       // without the last one it is nearer
      const last = to === n && now > h * 1.25;
      out.push({ from, to, h: last ? h : Math.min(now, h * 1.4) });
      from = to;
    }
    return out;
  },
  // How high the rows are when nobody chose: the largest with which all is on the page.
  best(groups, width, height, under, heads, most) {
    const many = Math.min(230, Math.max(120, width * 0.18), most), all = groups.flat();
    if (all.reduce((a, r) => a + r, 0) * many * many > width * height * 1.3) return many;     // far too many for one page
    let best = 0, area = 0, tries = 0;
    for (let h = Math.min(height - under, most); h >= many && tries < 16; h *= 0.975) {
      let tall = heads, sum = 0;
      for (const g of groups) for (const r of this.rows(g, width, h)) { tall += r.h + under + this.UNDER; for (let i = r.from; i < r.to; i++) sum += g[i] * r.h * r.h; }
      if (tall - this.UNDER > height) continue;
      tries++;
      if (sum > area) { area = sum; best = h; }
    }
    return best || many;
  },

  // --- the page --------------------------------------------------------------------------

  get box() { return $("#grid"); },
  shape(i) { const c = this.cells.get(i.id), im = c && $("img", c); return Math.min(12, Math.max(1 / 12, i.w && i.h ? i.w / i.h : im?.naturalWidth ? im.naturalWidth / im.naturalHeight : 1.5)); },

  clear() { this.seen?.disconnect(); this.box.replaceChildren(); this.box.scrollTop = 0; this.cells = new Map(); this.spots = []; this.kept = this.held = null; this.started = false; this.cur = ""; },

  // These photos, group by group: [{name, items}]. Cells that are there already stay.
  show(groups, make) {
    const keep = this.anchor(), old = this.cells;
    this.cells = new Map(); this.groups = [];
    this.seen ??= new IntersectionObserver(es => this.load(es), { root: this.box, rootMargin: "600px" });
    const out = [];
    for (const g of groups) {
      if (g.name) out.push(el("h3", {}, g.name));
      const box = el("div", { class: "cells" });
      for (const i of g.items) { const c = old.get(i.id) || make(i); this.cells.set(i.id, c); c.tabIndex = -1; box.append(c); }
      this.groups.push({ box, items: g.items }); out.push(box);
    }
    this.box.replaceChildren(...out);
    for (const [id, c] of old) if (!this.cells.has(id)) this.seen.unobserve(c);
    if (!this.cells.has(this.cur)) this.cur = this.cells.keys().next().value || "";
    const c = this.cells.get(this.cur); if (c) c.tabIndex = 0;
    this.sig = ""; this.layout(keep);
  },

  // The photo that has to stay where it is: the one with the keyboard on it if it can be seen, else the first on the page.
  anchor() {
    const box = this.box, top = box.scrollTop, on = this.spots.find(s => s.c === document.activeElement);
    if (!this.spots.length || !box.clientHeight) return this.kept || null;
    if (this.held && Math.abs(top - this.put) < 1) return this.held;       // nobody scrolled since: the same photo again, however often the window changes
    const s = on && on.y + on.h > top && on.y < top + box.clientHeight ? on : top > 0 ? this.spots.find(s => s.y + s.h > top) : null;
    return s && (s.y < top ? { id: s.id, y: 0, part: (top - s.y) / s.h } : { id: s.id, y: s.y - top });
  },

  // keep: {id, y, part}: this photo stays `y` below the top; part: how far down in it.
  layout(keep = this.anchor()) {
    const box = this.box, W = box.clientWidth - 2 * this.EDGE, H = box.clientHeight - 2 * this.EDGE;
    if (W < 50 || !this.cells.size) { this.kept = keep; return; }
    this.kept = null;
    const shapes = this.groups.map(g => g.items.map(i => this.shape(i))), chosen = App.state.settings.grid, dpr = devicePixelRatio;
    const probe = el("div", { class: "cell probe" }, el("span", { class: "pic" }), el("span", { class: "name" }, "x"), el("span", { class: "facts" }, "x"));
    box.append(probe); const under = probe.offsetHeight; probe.remove();
    const sig = [W, H, chosen, under, dpr, shapes.map(s => s.map(r => r.toFixed(3)).join()).join("|")].join("/");
    if (sig === this.sig) return;
    this.sig = sig;
    // Nothing is drawn larger than its own pixels only to fill a page.
    const known = this.groups.flatMap(g => g.items).filter(i => i.h), most = known.length ? Math.max(160, ...known.length > 300 ? [this.HIGH] : known.map(i => i.h / dpr)) : this.HIGH;
    const heads = $$("h3", box).reduce((a, x) => a + x.offsetHeight + parseFloat(getComputedStyle(x).marginTop) + parseFloat(getComputedStyle(x).marginBottom), 0) + (this.groups.length - 1) * this.UNDER;
    const h = this.h = chosen || this.best(shapes, W, H, under, heads, Math.min(this.HIGH, most));
    const px = x => Math.floor(x * dpr) / dpr, at = [];
    this.groups.forEach((g, k) => {
      let y = 0;
      const rows = this.rows(shapes[k], W, h);
      for (const r of rows) {
        let x = 0;
        const tall = px(r.h);
        for (let i = r.from; i < r.to; i++) {
          const wide = Math.max(this.least, shapes[k][i] * r.h), c = this.cells.get(g.items[i].id);
          c.style.cssText = `left:${px(x)}px;top:${y}px;width:${px(wide)}px;height:${tall + under}px`; $(".pic", c).style.height = tall + "px"; c.classList.toggle("narrow", shapes[k][i] * r.h < wide - 1);
          at.push({ id: g.items[i].id, c, g: k, x, y, w: wide, h: tall + under, long: Math.min(Math.max(tall, shapes[k][i] * tall), Math.max(wide, tall)) });
          x += wide + this.GAP;
        }
        y += tall + under + this.UNDER;
      }
      g.box.style.height = Math.max(0, y - this.UNDER) + "px";
    });
    const tops = this.groups.map(g => g.box.offsetTop);
    for (const s of at) s.y += tops[s.g];
    this.spots = at; this.by = new Map(at.map(s => [s.id, s]));
    const s = keep && this.by.get(keep.id);
    if (s) box.scrollTop = s.y - keep.y + (keep.part || 0) * s.h;
    this.held = s ? keep : null; this.put = box.scrollTop;
    this.control(); this.soon();
  },

  // --- the pictures: the small one at once, then one as large as it is shown -----------------

  want(s) { const need = s.long * devicePixelRatio; return need <= 360 * 1.1 ? 0 : this.LARGER.find(x => x >= need * 0.95) || this.LARGER.at(-1); },
  start() {                                                    // when the shapes are known, or it takes too long
    if (this.started) return;
    this.started = true; for (const c of this.cells.values()) this.seen.observe(c);
  },
  load(es) {
    for (const e of es) {
      const c = e.target, im = $("img", c), s = this.by?.get(c.dataset.id);
      if (e.isIntersecting) { if (!im.src && s) { const n = this.want(s); im.src = thumb(c.dataset.id) + (n ? "&then=" + n : ""); } }
      else if (c.size && this.box.offsetParent) { c.size = 0; im.src = thumb(c.dataset.id); }     // far away the small one is enough: thousands of large ones fill the memory
    }
  },
  // A small picture has rounded sides: within that it takes the photo's exact shape.
  drawn(im) {
    const p = im.parentElement;
    im.classList.add("in"); im.classList.toggle("exact", Math.abs(im.naturalWidth / im.naturalHeight * p.offsetHeight / Math.max(1, p.offsetWidth) - 1) < 0.015); this.soon();
  },
  soon() { clearTimeout(this.timer); this.timer = setTimeout(() => this.sharpen(), 140); },
  // Two at a time, only what is on the screen now, from the top.
  sharpen() {
    const box = this.box, top = box.scrollTop, end = top + box.clientHeight;
    if (!box.offsetParent) return;
    this.making ??= new Set();
    for (const s of this.spots) {
      if (this.making.size >= 2) return;
      if (s.y > end) return;
      const im = $("img", s.c), n = this.want(s);
      if (s.y + s.h < top || n <= (s.c.size || 0) || s.c.failed || this.making.has(s.id) || !im.naturalWidth) continue;
      const big = new Image(), src = thumb(s.id) + "&s=" + n;
      this.making.add(s.id); big.src = src;
      big.decode().then(() => { if (this.cells.get(s.id) === s.c && this.started) { im.src = src; s.c.size = n; } }, () => { s.c.failed = true; }).finally(() => { this.making.delete(s.id); this.sharpen(); });
    }
  },

  // --- how large ----------------------------------------------------------------------------

  control() {
    const r = $("#grid-size"), v = Math.log(Math.min(this.HIGH, Math.max(this.LOW, this.h)) / this.LOW) / Math.log(this.HIGH / this.LOW) * 100, own = !App.state.settings.grid;
    if (document.activeElement !== r || own) r.value = v;
    r.style.setProperty("--at", v + "%"); r.setAttribute("aria-valuetext", num(Math.round(this.h)));
    $("#grid-fill").classList.toggle("on", own); $("#grid-fill").setAttribute("aria-pressed", own);
  },
  size(h, keep) {                                              // 0: as large as the page allows
    App.state.settings.grid = h ? Math.round(Math.min(this.HIGH, Math.max(this.LOW, h))) : 0;
    this.layout(keep); this.control();
    clearTimeout(this.saving); this.saving = setTimeout(() => post("settings", { grid: App.state.settings.grid }).catch(() => 0), 500);
  },
  // Ctrl and the wheel: what is under the pointer stays under it, for as long as one turns.
  wheel(e) {
    if (!e.ctrlKey || !this.spots.length) return;
    const y = e.clientY - this.box.getBoundingClientRect().top, now = performance.now();
    if (!this.turning || now - this.turned > 500) {
      const id = e.target.closest?.(".cell")?.dataset.id, s = this.by.get(id);
      this.turning = s ? { id, y, part: Math.min(1, Math.max(0, (this.box.scrollTop + y - s.y) / s.h)) } : this.anchor();
    }
    this.turned = now;
    this.size(this.h * Math.exp(-Math.sign(e.deltaY) * Math.min(0.24, Math.abs(e.deltaY) / 800)), this.turning);
  },

  // --- the keyboard: one stop for the Tab key, the arrows inside -------------------------------

  to(id, focus = true) {
    const c = this.cells.get(id);
    if (!c) return;
    const old = this.cells.get(this.cur); if (old) old.tabIndex = -1;
    this.cur = id; c.tabIndex = 0;
    if (focus) { c.focus({ preventScroll: true }); c.scrollIntoView({ block: "nearest" }); }
  },
  key(e) {
    const c = e.target.closest?.(".cell"), n = c ? this.spots.findIndex(s => s.c === c) : -1;
    if (n < 0 || e.ctrlKey || e.altKey) return;
    const s = this.spots[n], mid = s.x + s.w / 2, near = step => {                        // the next row up or down, the photo nearest to this one
      let i = n; while (this.spots[i] && this.spots[i].y === s.y) i += step;
      if (!this.spots[i]) return n;
      const y = this.spots[i].y; let best = i;
      for (; this.spots[i]?.y === y; i += step) if (Math.abs(this.spots[i].x + this.spots[i].w / 2 - mid) < Math.abs(this.spots[best].x + this.spots[best].w / 2 - mid)) best = i;
      return best;
    };
    const to = { ArrowRight: () => n + 1, ArrowLeft: () => n - 1, ArrowDown: () => near(1), ArrowUp: () => near(-1), Home: () => 0, End: () => this.spots.length - 1 }[e.key];
    if (!to) return;
    e.preventDefault();
    this.to(this.spots[Math.min(this.spots.length - 1, Math.max(0, to()))].id);
  },
};

$("#grid").addEventListener("wheel", e => Grid.wheel(e), { passive: true });
$("#grid").addEventListener("scroll", () => Grid.soon(), { passive: true });
$("#grid").addEventListener("keydown", e => Grid.key(e));
$("#grid").addEventListener("focusin", e => { const id = e.target.dataset?.id; if (id && id !== Grid.cur) Grid.to(id, false); });
$("#grid-size").addEventListener("input", e => Grid.size(Grid.LOW * (Grid.HIGH / Grid.LOW) ** (e.target.value / 100)));
$("#grid-fill").addEventListener("click", () => Grid.size(0));
new ResizeObserver(() => { cancelAnimationFrame(Grid.frame); Grid.frame = requestAnimationFrame(() => { Grid.layout(); Grid.soon(); }); }).observe($("#grid"));
