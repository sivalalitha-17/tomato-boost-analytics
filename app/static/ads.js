import { el, fmt, show, columns, line, hbars, table, asTable, tile, card, mount, get, fail } from "./charts.js";

const METRICS = [
  { key: "roas", label: "credited ROAS", name: "Credited ROAS", fmt: fmt.x },
  { key: "ctr", label: "CTR", name: "CTR", fmt: fmt.pct },
  { key: "conversion", label: "conversion", name: "Conversion", fmt: fmt.pct },
  { key: "cpc", label: "cost per click", name: "Cost per click", fmt: fmt.inr2 },
  { key: "spend", label: "spend", name: "Spend", fmt: fmt.inr },
];
const MIN_SPEND = 5000; // a weekly ratio on less spend than this is mostly noise
const form = document.getElementById("filters"), root = document.getElementById("content");
let latest = 0, data = null;

const cap = (n) => (n >= 1e5 ? "₹" + n / 1e5 + "L" : n >= 1e3 ? "₹" + n / 1e3 + "K" : "₹" + n);
const sums = [{ key: "spend", label: "Spend", fmt: fmt.inr }, { key: "clicks", label: "Clicks", fmt: fmt.int },
  { key: "ctr", label: "CTR", fmt: fmt.pct }, { key: "conversion", label: "Conversion", fmt: fmt.pct },
  { key: "roas", label: "Credited ROAS", fmt: fmt.x }, { key: "cpc", label: "Cost per click", fmt: fmt.inr2 }];

function campaigns(rows) {
  let sort = "spend", down = true, all = false;
  const holder = el("div");
  const cols = [{ key: "name", label: "Restaurant" }, { key: "city", label: "City" }, { key: "cuisine", label: "Cuisine" },
    { key: "spend", label: "Spend", fmt: fmt.inr }, { key: "clicks", label: "Clicks", fmt: fmt.int }, { key: "bid", label: "Bid", fmt: fmt.inr2 },
    { key: "ctr", label: "CTR", fmt: fmt.pct }, { key: "conversion", label: "Conversion", fmt: fmt.pct }, { key: "roas", label: "Credited ROAS", fmt: fmt.x }];
  function draw() {
    const sorted = [...rows].sort((a, b) => {
      const c = typeof a[sort] === "string" ? a[sort].localeCompare(b[sort]) : (a[sort] ?? -1) - (b[sort] ?? -1);
      return down ? -c : c;
    });
    const head = el("tr", {}, ...cols.map((c) => el("th", { class: c.fmt ? "n" : "", scope: "col", "aria-sort": sort === c.key ? (down ? "descending" : "ascending") : null },
      el("button", { type: "button", onclick: () => { down = sort === c.key ? !down : !!c.fmt; sort = c.key; draw(); } },
        c.label + (sort === c.key ? (down ? " ↓" : " ↑") : "")))));
    const body = sorted.slice(0, all ? undefined : 10).map((r) => el("tr", {}, ...cols.map((c) => el("td", { class: c.fmt ? "n" : "" },
      c.key === "name" ? el("a", { href: "/restaurant?id=" + encodeURIComponent(r.restaurant_id) }, r.name) : c.fmt ? show(c.fmt, r[c.key]) : r[c.key]))));
    holder.replaceChildren(el("div", { class: "scroll" }, el("table", {}, el("thead", {}, head), el("tbody", {}, ...body))),
      ...(rows.length > 10 ? [el("button", { class: "more", type: "button", onclick: () => { all = !all; draw(); } }, all ? "Show 10" : `Show all ${rows.length}`)] : []));
  }
  draw();
  return holder;
}

function render() {
  const d = data, t = d.total, f = new FormData(form), metric = METRICS.find((m) => m.key === f.get("metric")), inc = d.incremental;
  if (!t.clicks) {
    mount(root, [el("section", { class: "card" }, el("h2", {}, "No Boost activity in this selection"),
      el("p", { class: "note" }, "Boost started on 1 June in Bengaluru, Hyderabad, Pune and Chennai, and on 27 July in the other cities. Choose later weeks or another city."))]);
    return;
  }
  const weekly = d.weekly.map((w) => ({ ...w, roas: w.spend >= MIN_SPEND ? w.roas : null }));
  const nodes = [
    el("section", { class: "card compare" },
      el("div", {}, el("h2", {}, "Extra sales Boost caused, per ₹1 spent"), el("div", { class: "hero" }, fmt.inr2(inc.value)),
        el("p", { class: "note" }, `Likely between ${fmt.inr2(inc.ci_low)} and ${fmt.inr2(inc.ci_high)}. Measured once, in the four early cities in weeks 9–16. The filters do not change it.`)),
      el("div", {}, el("h2", {}, "Sales credited to Boost, per ₹1 spent"), el("div", { class: "second" }, fmt.inr2(t.roas)),
        el("p", { class: "note" }, "Orders within 24 hours of a click, which is how sales reports ROAS. Many of these customers would have ordered anyway."))),
    el("div", { class: "tiles" }, tile("Ad spend", fmt.inr(t.spend)), tile("Impressions", fmt.int(t.impressions)), tile("Clicks", fmt.int(t.clicks)),
      tile("CTR", fmt.pct(t.ctr)), tile("Conversion", fmt.pct(t.conversion), "clicks that led to an order"), tile("Cost per click", fmt.inr2(t.cpc))),
    el("div", { class: "grid-2" },
      card("Ad spend by week", null, (b) => columns(b, d.weekly, [{ key: "spend", label: "spend", color: "var(--series-1)", fmt: fmt.inr }], cap), asTable([{ key: "week", label: "Week" }, ...sums], d.weekly)),
      card("Credited ROAS by week", weekly.some((w) => w.roas === null) ? "Weeks with less than ₹5,000 of spend are left out." : null,
        (b) => line(b, weekly, "roas", "credited ROAS", fmt.x, (v) => v + "x"), asTable([{ key: "week", label: "Week" }, { key: "roas", label: "Credited ROAS", fmt: fmt.x }], weekly))),
    el("div", { class: "grid-2" },
      card(metric.name + " by city", f.get("city") ? "Every city is shown, with your selection highlighted." : null, (b) => hbars(b, d.cities, metric, f.get("city")), asTable([{ key: "name", label: "City" }, ...sums], d.cities)),
      card(metric.name + " by cuisine", f.get("cuisine") ? "Every cuisine is shown, with your selection highlighted." : null, (b) => hbars(b, d.cuisines, metric, f.get("cuisine")), asTable([{ key: "name", label: "Cuisine" }, ...sums], d.cuisines))),
    el("section", { class: "card" }, el("h2", {}, "Payment failure alerts"),
      el("p", { class: "note" }, "Days when one city, app version and payment method failed far more often than normal. The cuisine filter does not apply."),
      d.alerts.length ? table([
        { label: "Where", get: (r) => el("span", { class: "status" }, `${r.city}, ${r.platform} ${r.app_version}, ${r.payment_method}`) },
        { label: "Dates", get: (r) => `${fmt.date(r.first_day)} – ${fmt.date(r.last_day)}` },
        { key: "failed", label: "Failed orders", fmt: fmt.int }, { key: "orders", label: "Orders", fmt: fmt.int },
        { key: "rate", label: "Failure rate", fmt: fmt.pct1 }, { key: "normal_rate", label: "Normal rate", fmt: fmt.pct1 }], d.alerts)
        : el("p", { style: "margin-top:10px" }, "No alerts in this selection.")),
    el("section", { class: "card" }, el("h2", {}, "Campaigns"), el("p", { class: "note" }, "Select a column heading to sort, or a restaurant to open its page."), campaigns(d.campaigns)),
  ];
  mount(root, nodes);
}

async function load() {
  const f = new FormData(form), id = ++latest;
  root.classList.add("loading");
  try {
    const q = new URLSearchParams([...f].filter(([k]) => k !== "metric"));
    const d = await get("/api/ads?" + q);
    if (id !== latest) return;
    data = d;
    render();
    root.classList.remove("loading");
  } catch (e) { if (id === latest) fail(root, e); }
}

form.addEventListener("change", (e) => {
  const a = form.week_from, b = form.week_to;
  if (+a.value > +b.value) (e.target === a ? b : a).value = e.target.value;
  if (e.target.name === "metric" && data) render(); else load();
});
form.addEventListener("submit", (e) => e.preventDefault());

try {
  const o = await get("/api/options");
  for (const w of o.weeks) {
    form.week_from.append(el("option", { value: w.week }, `${w.week} (${fmt.date(w.start)})`));
    form.week_to.append(el("option", { value: w.week }, `${w.week} (to ${fmt.date(w.end)})`));
  }
  form.week_to.value = o.weeks[o.weeks.length - 1].week;
  o.cities.forEach((c) => form.city.append(el("option", {}, c)));
  o.cuisines.forEach((c) => form.cuisine.append(el("option", {}, c)));
  METRICS.forEach((m) => form.metric.append(el("option", { value: m.key }, m.name)));
  await load();
} catch (e) { fail(root, e); }
