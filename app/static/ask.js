import { el, fmt, hbars, line } from "./charts.js";

const form = document.getElementById("ask"), log = document.getElementById("log"), examples = document.getElementById("examples");
const button = form.querySelector("button");
let history = [];

const isRatio = (n) => /(rate|share|ctr|pct|percent|conversion|ratio)/i.test(n);
const isMoney = (n) => /(inr|gmv|spend|revenue|aov|cpc|cost)/i.test(n);
const words = (n) => n.replace(/_inr$/, "").replaceAll("_", " ");
const number = (name) => (v) => /roas/i.test(name) ? fmt.x(v) : isRatio(name) && Math.abs(v) <= 1 ? fmt.pct(v)
  : isMoney(name) ? (Math.abs(v) < 1000 ? fmt.inr2(v) : fmt.inr(v)) : Number.isInteger(v) ? v.toLocaleString("en-IN") : v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
const cell = (name, v) => (v === null ? "–" : typeof v !== "number" ? String(v) : /(week|year|_id$)/i.test(name) ? String(v) : number(name)(v));

function drawChart(box, d) {
  const x = d.columns.indexOf(d.chart.x), y = d.columns.indexOf(d.chart.y), f = number(d.chart.y);
  if (d.chart.type === "line") {
    line(box, d.rows.map((r) => ({ label: String(r[x]), v: r[y] })), "v", words(d.chart.y), f, f,
      { title: (p) => `${words(d.chart.x)} ${p.label}`, axis: (p) => p.label, room: 64 });
  } else {
    hbars(box, d.rows.slice(0, 20).map((r) => ({ name: String(r[x]), v: r[y] })), { key: "v", label: words(d.chart.y), fmt: f });
  }
}

function result(d) {
  const kids = [el("p", { class: "answer" }, d.answer)];
  let draw = null;
  if (d.chart) {
    const box = el("div", { class: "chart" });
    kids.push(box);
    draw = () => drawChart(box, d);
  }
  if (d.rows?.length) {
    const num = d.columns.map((_, i) => d.rows.every((r) => r[i] === null || typeof r[i] === "number"));
    kids.push(el("details", {}, el("summary", {}, d.rows.length === 1 ? "Show data" : `Show data (${d.rows.length} rows)`),
      el("div", { class: "scroll" }, el("table", {},
        el("thead", {}, el("tr", {}, ...d.columns.map((c, i) => el("th", { scope: "col", class: num[i] ? "n" : "" }, words(c))))),
        el("tbody", {}, ...d.rows.map((r) => el("tr", {}, ...r.map((v, i) => el("td", { class: num[i] ? "n" : "" }, cell(d.columns[i], v))))))))));
  }
  if (d.sql) kids.push(el("details", {}, el("summary", {}, "Show SQL"), el("pre", {}, d.sql)));
  return [kids, draw];
}

async function ask(question) {
  const body = el("div", {}, el("p", { class: "note" }, "Working on it…"));
  const card = el("section", { class: "card" }, el("h2", {}, question), body);
  log.prepend(card);
  examples.hidden = true;
  button.disabled = true;
  try {
    const r = await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question, history: history.slice(-6) }) });
    const d = await r.json();
    if (!d.answer) throw new Error();
    const [kids, draw] = result(d);
    body.replaceChildren(...kids);
    if (draw) { draw(); card.redraw = draw; }
    if (d.kind !== "error") history.push({ question, answer: d.answer.slice(0, 4000) });
  } catch {
    body.replaceChildren(el("p", {}, "Something went wrong. Please ask again."));
  }
  button.disabled = false;
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const q = form.q.value.trim();
  if (!q || button.disabled) return;
  form.q.value = "";
  ask(q);
});
for (const q of ["Which city has the highest CTR?", "How did ad spend change week by week?", "What happened to Kolkata in week 21?", "How much of ROAS did Boost actually cause?"]) {
  examples.append(el("button", { type: "button", class: "more", onclick: () => { if (!button.disabled) ask(q); } }, q));
}
onresize = () => log.querySelectorAll(".card").forEach((c) => c.redraw && c.redraw());
