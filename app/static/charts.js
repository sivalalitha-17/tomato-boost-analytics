// Small SVG charts shared by both pages. All text goes in through textContent.
const NS = "http://www.w3.org/2000/svg";

export function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined) e.setAttribute(k, v);
  }
  e.append(...kids.filter((k) => k !== null && k !== undefined));
  return e;
}
function svg(tag, attrs = {}, text) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  return e;
}

export const fmt = {
  int: (x) => Math.round(x).toLocaleString("en-IN"),
  inr: (x) => {
    const a = Math.abs(x);
    if (a >= 1e7) return "₹" + (x / 1e7).toFixed(2) + " crore";
    if (a >= 1e5) return "₹" + (x / 1e5).toFixed(2) + " lakh";
    return "₹" + Math.round(x).toLocaleString("en-IN");
  },
  inr2: (x) => "₹" + x.toFixed(2),
  pct: (x) => (x * 100).toFixed(2) + "%",
  pct1: (x) => (x * 100).toFixed(1) + "%",
  x: (x) => x.toFixed(2) + "x",
  date: (s) => new Date(s + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short" }),
};
export const show = (f, v) => (v === null || v === undefined ? "–" : f(v));

const tip = el("div", { id: "tip", role: "status", hidden: "" });
document.body.append(tip);
function showTip(title, lines, x, y) {
  tip.replaceChildren(el("div", { class: "t" }, title),
    ...lines.map(([v, k]) => el("div", {}, el("b", {}, v), " " + k)));
  tip.hidden = false;
  const r = tip.getBoundingClientRect();
  tip.style.left = Math.max(8, Math.min(x + 14, innerWidth - r.width - 8)) + "px";
  tip.style.top = Math.max(8, y - r.height - 12) + "px";
}
const hideTip = () => { tip.hidden = true; };
function hover(target, title, lines, on = () => {}, off = () => {}) {
  target.setAttribute("tabindex", "0");
  target.setAttribute("role", "img");
  target.setAttribute("aria-label", title + ": " + lines.map(([v, k]) => v + " " + k).join(", "));
  target.addEventListener("pointermove", (e) => { on(); showTip(title, lines, e.clientX, e.clientY); });
  target.addEventListener("pointerleave", () => { off(); hideTip(); });
  target.addEventListener("focus", () => {
    const r = target.getBoundingClientRect(); on(); showTip(title, lines, r.x + r.width / 2, r.y + 20);
  });
  target.addEventListener("blur", () => { off(); hideTip(); });
}

function ticks(max, n = 4) {
  if (!(max > 0)) return [0, 1];
  const raw = max / n, p = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw * 0.999);
  const out = [];
  for (let i = 0; i * step < max + step * 0.999; i++) out.push(i * step);
  return out;
}
const topRound = (x, y, w, h, r = 4) => {
  r = Math.min(r, h, w / 2);
  return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
};

function frame(box, max, axisFmt, height = 220) {
  const W = Math.max(280, box.clientWidth), m = { l: 56, r: 44, t: 14, b: 26 };
  const s = svg("svg", { viewBox: `0 0 ${W} ${height}`, height });
  const t = ticks(max), top = t[t.length - 1];
  const y = (v) => height - m.b - (v / top) * (height - m.t - m.b);
  for (const v of t) {
    s.append(svg("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), stroke: v ? "var(--grid)" : "var(--axis)" }));
    s.append(svg("text", { x: m.l - 8, y: y(v) + 4, "text-anchor": "end" }, axisFmt(v)));
  }
  return { s, W, H: height, m, y };
}
function weekLabels(f, data, x, text = (d) => d.week, room = 34) {
  const every = Math.max(1, Math.ceil(data.length / ((f.W - 100) / room)));
  data.forEach((d, i) => {
    if (i % every === 0) f.s.append(svg("text", { x: x(i), y: f.H - 8, "text-anchor": "middle" }, text(d)));
  });
}
const weekTitle = (d) => `Week ${d.week}, from ${fmt.date(d.start)}`;

// Weekly columns; pass several series to stack them (first series sits at the bottom).
export function columns(box, data, series, axisFmt, marker, axisLabel) {
  const total = (d) => series.reduce((a, s) => a + d[s.key], 0);
  const f = frame(box, Math.max(...data.map(total)), axisFmt);
  const band = (f.W - f.m.l - f.m.r) / data.length, w = Math.min(24, band - 2);
  const x = (i) => f.m.l + band * (i + 0.5);
  data.forEach((d, i) => {
    const g = svg("g");
    let base = 0;
    const live = series.filter((s) => d[s.key] > 0);
    live.forEach((s, k) => {
      const y1 = f.y(base), y0 = f.y(base + d[s.key]), last = k === live.length - 1;
      const h = Math.max(1, y1 - y0 - (k ? 2 : 0));
      g.append(last ? svg("path", { d: topRound(x(i) - w / 2, y0, w, h), fill: s.color })
        : svg("rect", { x: x(i) - w / 2, y: y0, width: w, height: h, fill: s.color }));
      base += d[s.key];
    });
    const hit = svg("rect", { class: "hit", x: x(i) - band / 2, y: f.m.t, width: band, height: f.H - f.m.t - f.m.b });
    hover(hit, weekTitle(d), series.map((s) => [s.fmt(d[s.key]), s.label]),
      () => g.setAttribute("opacity", ".75"), () => g.removeAttribute("opacity"));
    f.s.append(g, hit);
  });
  if (marker) {
    const i = data.findIndex((d) => d.week === marker.week);
    if (i >= 0) {
      const mx = x(i) - band / 2;
      f.s.append(svg("line", { x1: mx, x2: mx, y1: 2, y2: f.H - f.m.b, stroke: "var(--ink-2)", "stroke-width": 1.5, "stroke-dasharray": "6 4", "pointer-events": "none" }));
      const flip = mx > f.W * 0.7;
      f.s.append(svg("text", { class: "strong", x: mx + (flip ? -6 : 6), y: 10, "text-anchor": flip ? "end" : "start" }, marker.label));
    }
  }
  if (axisLabel) weekLabels(f, data, x, axisLabel, 60); else weekLabels(f, data, x);
  box.replaceChildren(f.s);
}

export function line(box, data, key, label, valueFmt, axisFmt, opts = {}) {
  const pts = data.map((d, i) => ({ d, i, v: d[key] })).filter((p) => p.v !== null);
  if (!pts.length) { box.replaceChildren(el("p", { class: "note" }, "Not enough spend in this selection to show a trend.")); return; }
  const f = frame(box, Math.max(...pts.map((p) => p.v)), axisFmt);
  const band = (f.W - f.m.l - f.m.r) / data.length, x = (i) => f.m.l + band * (i + 0.5);
  f.s.append(svg("path", { d: pts.map((p, k) => (k ? "L" : "M") + x(p.i) + "," + f.y(p.v)).join(""),
    fill: "none", stroke: "var(--series-1)", "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
  const end = pts[pts.length - 1];
  const dot = (p) => svg("circle", { cx: x(p.i), cy: f.y(p.v), r: 4, fill: "var(--series-1)", stroke: "var(--surface)", "stroke-width": 2 });
  f.s.append(dot(end), svg("text", { class: "strong", x: x(end.i) + 9, y: f.y(end.v) + 4 }, valueFmt(end.v)));
  const cross = svg("line", { y1: f.m.t, y2: f.H - f.m.b, stroke: "var(--axis)", visibility: "hidden" }), mark = dot(end);
  mark.setAttribute("visibility", "hidden");
  f.s.append(cross, mark);
  pts.forEach((p) => {
    const hit = svg("rect", { class: "hit", x: x(p.i) - band / 2, y: f.m.t, width: band, height: f.H - f.m.t - f.m.b });
    hover(hit, (opts.title || weekTitle)(p.d), [[valueFmt(p.v), label]], () => {
      cross.setAttribute("x1", x(p.i)); cross.setAttribute("x2", x(p.i)); cross.setAttribute("visibility", "visible");
      mark.setAttribute("cx", x(p.i)); mark.setAttribute("cy", f.y(p.v)); mark.setAttribute("visibility", "visible");
    }, () => { cross.setAttribute("visibility", "hidden"); mark.setAttribute("visibility", "hidden"); });
    f.s.append(hit);
  });
  if (opts.axis) weekLabels(f, data, x, opts.axis, opts.room); else weekLabels(f, data, x);
  box.replaceChildren(f.s);
}

export function hbars(box, data, metric, selected) {
  const d = data.filter((r) => r[metric.key] !== null).sort((a, b) => b[metric.key] - a[metric.key]);
  const W = Math.max(280, box.clientWidth), row = 30, longest = Math.max(...d.map((r) => r.name.length)), left = Math.min(W * 0.45, Math.max(100, longest * 7 + 12)), right = 84, H = d.length * row + 4;
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, height: H }), max = Math.max(...d.map((r) => r[metric.key])) || 1;
  d.forEach((r, i) => {
    const y = i * row + 6, w = Math.max(2, (r[metric.key] / max) * (W - left - right)), c = Math.min(4, w);
    const on = !selected || selected === r.name;
    s.append(svg("text", { class: on ? "strong" : "", x: left - 10, y: y + 13, "text-anchor": "end" }, r.name));
    const b = svg("path", { d: `M${left},${y}H${left + w - c}Q${left + w},${y} ${left + w},${y + c}V${y + 18 - c}Q${left + w},${y + 18} ${left + w - c},${y + 18}H${left}Z`,
      fill: on ? "var(--series-1)" : "var(--muted-mark)" });
    const hit = svg("rect", { class: "hit", x: 0, y: i * row, width: W, height: row });
    hover(hit, r.name, [[metric.fmt(r[metric.key]), metric.label], ...(r.spend === undefined ? [] : [[fmt.inr(r.spend), "spend"], [fmt.int(r.clicks), "clicks"]])],
      () => b.setAttribute("opacity", ".75"), () => b.removeAttribute("opacity"));
    s.append(b, svg("text", { class: "strong", x: left + w + 8, y: y + 13 }, metric.fmt(r[metric.key])), hit);
  });
  s.append(svg("line", { x1: left, x2: left, y1: 0, y2: H, stroke: "var(--axis)" }));
  box.replaceChildren(s);
}

export function table(cols, data) {
  return el("div", { class: "scroll" }, el("table", {},
    el("thead", {}, el("tr", {}, ...cols.map((c) => el("th", { class: c.fmt ? "n" : "", scope: "col" }, c.label)))),
    el("tbody", {}, ...data.map((r) => el("tr", {}, ...cols.map((c) => el("td", { class: c.fmt ? "n" : "" },
      c.fmt ? show(c.fmt, r[c.key]) : c.get ? c.get(r) : String(r[c.key]))))))));
}
export const asTable = (cols, data) => el("details", {}, el("summary", {}, "Show as table"), table(cols, data));
export const tile = (k, v, d) => el("div", { class: "tile" }, el("div", { class: "k" }, k), el("div", { class: "v" }, v), d ? el("div", { class: "d" }, d) : null);

export function card(title, note, draw, ...extra) {
  const box = el("div", { class: "chart" });
  const c = el("section", { class: "card" }, el("h2", {}, title), note ? el("p", { class: "note" }, note) : null, box, ...extra);
  c.redraw = () => draw(box);
  return c;
}
export function mount(root, nodes) {
  root.replaceChildren(...nodes);
  const redraw = () => root.querySelectorAll(".card").forEach((c) => c.redraw && c.redraw());
  redraw();
  onresize = redraw;
}
export async function get(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`The server returned an error (${r.status}).`);
  return r.json();
}
export function fail(root, e) {
  root.classList.remove("loading");
  root.replaceChildren(el("section", { class: "card" }, el("h2", {}, "Could not load the data"),
    el("p", { class: "note" }, e.message + " Reload the page to try again.")));
}
