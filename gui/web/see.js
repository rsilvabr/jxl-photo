"use strict";
// From a row of Sync to its photos: they open in Photos, as another folder does
// (gui/see.py). It switches nothing, and works for what is off too: that is how
// single photos of an event are made.
const See = {
  at: "",

  // A small button beside the one for Explorer. of: () => [the preset, its units or null for all, how it is called].
  button(of) {
    const b = el("button", { class: "ico see", tabindex: -1, "data-tip": "see.tip", onclick: () => this.open(...of()) });
    b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.500" y="5" width="17" height="14" rx="1.500"/><path d="M3.500 16l4.700-4.600 3.600 3.400 3-2.700 5.700 5"/><circle cx="15.400" cy="9.200" r="1.300"/></svg>';
    return b;
  },
  open: attempt(async (name, keys, called) => {
    if (See.at) return;                                       // one at a time: the photos of the last one would win
    const say = () => toast(t("see.at", { a: called }));
    See.at = name; say();
    const again = setInterval(say, 8000);                     // a drive may take its time: never without a word
    try {
      const r = await post("see", { name, keys });
      $("#toast").hidden = true;
      Photos.set(r);
      const left = [r.gone && t("see.some_gone", { n: r.gone }), r.part && t("see.some_unread")].filter(Boolean).join(gap());
      if (App.screen === "today") { go("photos"); if (left) toast(left); } else if (App.screen !== "photos") toast([t("see.done", { a: called }), left].filter(Boolean).join(gap()));
    } finally { clearInterval(again); See.at = ""; }
  }),
};
