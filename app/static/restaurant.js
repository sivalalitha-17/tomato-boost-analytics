import { el, fmt, show, columns, table, asTable, tile, card, mount, get, fail } from "./charts.js";

const form = document.getElementById("pick"), root = document.getElementById("content");
const rough = (x) => fmt.inr(+x.toPrecision(2)); // estimates get two significant figures
let list = [], latest = 0;

function render(d) {
  const i = d.info, b = d.boost, inc = d.incremental;
  const nodes = [el("h1", { style: "margin-top:0" }, i.name),
    el("p", { class: "sub", style: "margin-bottom:20px" }, `${i.cuisine}, ${i.city}. Rated ${i.rating.toFixed(1)}. Results from 6 April to 4 October 2026.`)];
  if (b) {
    nodes.push(
      el("section", { class: "card compare" },
        el("div", {}, el("h2", {}, "Orders within 24 hours of a Boost click"), el("div", { class: "hero" }, fmt.int(b.orders)),
          el("p", { class: "note" }, `Worth ${fmt.inr(b.gmv)}. You spent ${fmt.inr(b.spend)} on Boost between ${fmt.date(i.boost_start)} and ${fmt.date(i.boost_end)}.`)),
        el("div", {}, el("h2", {}, "Sales Boost probably added"), el("div", { class: "second" }, "About " + rough(b.spend * inc.value)),
          el("p", { class: "note" }, `Likely between ${rough(b.spend * inc.ci_low)} and ${rough(b.spend * inc.ci_high)}. Some of the customers who clicked would have ordered from you anyway. ` +
            `This uses the average across restaurants on Boost, about ${fmt.inr2(inc.value)} of extra sales per ₹1 spent. It was not measured for your restaurant, so your result may differ.`))),
      el("div", { class: "tiles" }, tile("Boost spend", fmt.inr(b.spend)), tile("Times shown", fmt.int(b.impressions)), tile("Clicks", fmt.int(b.clicks)),
        tile("Cost per click", fmt.inr2(b.cpc))));
  } else {
    nodes.push(el("section", { class: "card" }, el("h2", {}, "You have not used Boost"),
      el("p", { class: "note" }, `On average, restaurants on Boost gained about ${fmt.inr2(inc.value)} of extra sales per ₹1 spent (likely between ${fmt.inr2(inc.ci_low)} and ${fmt.inr2(inc.ci_high)}).`)));
  }
  const series = b ? [{ key: "boost_orders", label: "within 24 hours of a Boost click", color: "var(--series-1)", fmt: fmt.int },
    { key: "other_orders", label: "other orders", color: "var(--muted-mark)", fmt: fmt.int }]
    : [{ key: "other_orders", label: "orders", color: "var(--series-1)", fmt: fmt.int }];
  const start = b ? d.weekly.filter((w) => w.start <= i.boost_start).pop() : null;
  const legend = b ? [el("div", { class: "legend" }, ...series.map((s) => el("span", {}, el("span", { class: "swatch", style: "background:" + s.color }), s.label[0].toUpperCase() + s.label.slice(1))))] : [];
  nodes.push(card("Delivered orders by week", null, (box) => columns(box, d.weekly, series, (v) => v, start && { week: start.week, label: "Boost starts" }, (d) => fmt.date(d.start)), ...legend,
    asTable([{ label: "Week starting", get: (w) => fmt.date(w.start) }, ...series.map((s) => ({ key: s.key, label: s.label[0].toUpperCase() + s.label.slice(1), fmt: s.fmt })), { key: "gmv", label: "Sales", fmt: fmt.inr }], d.weekly)));
  const cmp = [["Delivered orders", fmt.int, d.totals.orders, d.city.orders], ["Average order value", fmt.inr, d.totals.aov, d.city.aov],
    ["Orders cancelled", fmt.pct1, d.totals.cancel_rate, d.city.cancel_rate]];
  const bc = b ? [["Times shown that led to a click", fmt.pct, b.ctr, d.boost_city.ctr], ["Clicks that lead to an order", fmt.pct, b.conversion, d.boost_city.conversion],
    ["Cost per click", fmt.inr2, b.cpc, d.boost_city.cpc]] : [];
  const comparison = (rows) => table([{ label: "", get: (r) => r[0] }, { label: "You", key: "you", fmt: (v) => v }, { label: `${i.city} average`, key: "avg", fmt: (v) => v }],
    rows.map((r) => Object.assign([r[0]], { you: show(r[1], r[2]), avg: show(r[1], r[3]) })));
  const cards = [el("section", { class: "card" }, el("h2", {}, "Your orders compared"), el("p", { class: "note" }, `All 120 restaurants in ${i.city}.`), comparison(cmp))];
  if (b) cards.unshift(el("section", { class: "card" }, el("h2", {}, "Your ad compared"), el("p", { class: "note" }, `Restaurants using Boost in ${i.city}.`), comparison(bc)));
  nodes.push(b ? el("div", { class: "grid-2" }, ...cards) : cards[0]);
  mount(root, nodes);
}

async function load(id, push) {
  const n = ++latest;
  root.classList.add("loading");
  try {
    const d = await get("/api/restaurant/" + encodeURIComponent(id));
    if (n !== latest) return;
    form.q.value = `${d.info.name} (${d.info.id})`;
    if (push) history.pushState(null, "", "/restaurant?id=" + encodeURIComponent(id));
    render(d);
    root.classList.remove("loading");
  } catch (e) { if (n === latest) fail(root, e); }
}
function choose() {
  const q = form.q.value.trim().toLowerCase();
  if (!q) return;
  const hit = list.find((r) => `${r.name} (${r.id})`.toLowerCase() === q || r.id.toLowerCase() === q) || list.find((r) => r.name.toLowerCase().includes(q));
  form.q.setCustomValidity(hit ? "" : "No restaurant matches that name.");
  if (hit) load(hit.id, true); else form.q.reportValidity();
}
form.q.addEventListener("change", choose);
form.q.addEventListener("input", () => form.q.setCustomValidity(""));
form.q.addEventListener("focus", () => form.q.select());
form.addEventListener("submit", (e) => { e.preventDefault(); form.q.blur(); });
const fromUrl = () => new URLSearchParams(location.search).get("id");
addEventListener("popstate", () => load(fromUrl() || "RCHE093"));

try {
  list = (await get("/api/options")).restaurants;
  document.getElementById("names").append(...list.map((r) => el("option", { value: `${r.name} (${r.id})` })));
  await load(fromUrl() || "RCHE093");
} catch (e) { fail(root, e); }
