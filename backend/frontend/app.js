"use strict";

const $ = (sel) => document.querySelector(sel);
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

const INK2 = css("--text-secondary");
const GRID = css("--grid");
const AXIS = css("--axis");
const S1 = css("--series-1");
const S2 = css("--series-2");
const S3 = css("--series-3");
const S4 = css("--series-4");
const INK = css("--text-primary");
const SURFACE = css("--surface-1");

const AO_FULL = 8191; // 8191 counts = 10 V ngõ ra analog PLC
let thresholds = { dancer_min: 1500, dancer_max: 3300, torque_pct_hmi_max: 50 };
let lastSamples = [];
let viewMode = null; // khi xem lại một lần nối

const fmt = (v, d = 1) =>
  v === null || v === undefined || Number.isNaN(Number(v)) ? "—" : Number(v).toFixed(d);
const timeOf = (iso) => new Date(iso).toLocaleTimeString("vi-VN", { hour12: false });
const pctOf = (v) => (v === null || v === undefined ? "—" : ((v / AO_FULL) * 100).toFixed(1));
// count ngõ ra analog → điện áp (V). Thang 8191 = 10 V.
const voltOf = (v) => (v === null || v === undefined ? null : (v / AO_FULL) * 10);
// Mô-men: 100 % = 8191 = 10 V ≈ 40 Nm động cơ; tại xe con × tỉ số 9,73 × hiệu suất 0,95.
const MOTOR_NM_FULL = 40;
const DANCER_RATIO = 9.73 * 0.95;
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

// Nhãn dữ liệu của sự kiện (API trả data: real | sim | none).
const DATA_TAG = { sim: "mô phỏng", none: "không dữ liệu" };
const dataTag = (e) =>
  DATA_TAG[e.data] ? `<span class="tag data-${e.data}" title="Quanh sự kiện không có số PLC thật">${DATA_TAG[e.data]}</span>` : "";

// Dải cảnh báo khi cửa sổ phân tích không phải toàn số PLC thật.
function qualityBanner(q) {
  if (!q || q.verdict === "real") return "";
  const text = {
    sim_only: `Toàn bộ ${q.total} mẫu quanh sự kiện là dữ liệu MÔ PHỎNG (mất PLC) — không dùng để kết luận.`,
    no_data: "Không có dữ liệu PLC quanh sự kiện — không dùng để kết luận.",
    mixed: `Có ${q.total - q.real} mẫu mô phỏng/lỗi trong ${q.total} mẫu — đã bỏ ra, chỉ phân tích ${q.real} mẫu PLC thật.`,
  }[q.verdict];
  return `<div class="dq-warn ${q.verdict}" role="alert">${text || ""}</div>`;
}
const kindWord = (k) => (k === "break" ? "lần đứt" : k === "splice" ? "lần nối" : "sự kiện");

async function getJSON(url) {
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

/* ------------------------------------------------------------------ charts */

function baseOptions(yTitle) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    animation: false,
    interaction: { mode: "index", intersect: false },
    elements: {
      line: { borderWidth: 2, tension: 0.25 },
      point: { radius: 0, hitRadius: 14 },
    },
    plugins: {
      legend: {
        labels: {
          color: INK2,
          usePointStyle: true,
          pointStyle: "line",
          boxWidth: 18,
          boxHeight: 2,
          padding: 12,
          font: { size: 11 },
        },
      },
      tooltip: {
        backgroundColor: INK,
        titleColor: SURFACE,
        bodyColor: SURFACE,
        padding: 8,
        callbacks: { label: (c) => `${c.dataset.label}: ${fmt(c.parsed.y)}` },
      },
    },
    scales: {
      x: {
        ticks: { color: INK2, maxRotation: 0, autoSkip: true, maxTicksLimit: 8, font: { size: 11 } },
        grid: { display: false },
        border: { color: AXIS },
      },
      y: {
        grace: "5%",
        title: { display: true, text: yTitle, color: INK2, font: { size: 11 } },
        ticks: { color: INK2, font: { size: 11 } },
        grid: { color: GRID },
        border: { color: AXIS },
      },
    },
  };
}

const dancerChart = new Chart($("#chart-dancer"), {
  type: "line",
  data: {
    labels: [],
    datasets: [
      { label: "Vị trí xe con (count)", data: [], borderColor: S1, backgroundColor: S1 },
      {
        label: "Ngưỡng cạn",
        data: [],
        borderColor: INK2,
        borderDash: [5, 4],
        borderWidth: 1.5,
        pointRadius: 0,
        pointHitRadius: 0,
      },
    ],
  },
  options: baseOptions("count"),
});

// Tốc độ máy (trục trái) và đường kính cuộn (trục phải): hai yếu tố ảnh hưởng lực phanh.
const speedChart = new Chart($("#chart-speed"), {
  type: "line",
  data: {
    labels: [],
    datasets: [
      { label: "Tốc độ máy (m/phút)", data: [], borderColor: S1, backgroundColor: S1, yAxisID: "y" },
      {
        label: "Đường kính cuộn (mm)",
        data: [],
        borderColor: S2,
        backgroundColor: S2,
        borderDash: [6, 3],
        yAxisID: "y2",
      },
    ],
  },
  options: (() => {
    const o = baseOptions("m/phút");
    o.scales.y.min = 0;
    o.scales.y2 = {
      position: "right",
      min: 0,
      grace: "5%",
      title: { display: true, text: "mm", color: INK2, font: { size: 11 } },
      ticks: { color: INK2, font: { size: 11 } },
      grid: { drawOnChartArea: false },
      border: { color: AXIS },
    };
    o.plugins.tooltip.callbacks.label = (c) => `${c.dataset.label}: ${fmt(c.parsed.y, 0)}`;
    return o;
  })(),
});

// Lệnh phanh A tách thành phần: VL Out = Base Out (bù đường kính) + PID (sửa theo vị trí).
const brakePartsChart = new Chart($("#chart-brake-parts"), {
  type: "line",
  data: {
    labels: [],
    datasets: [
      { label: "VL Out → phanh A", data: [], borderColor: S1, backgroundColor: S1 },
      { label: "Base Out (theo đường kính)", data: [], borderColor: S3, backgroundColor: S3, borderDash: [6, 3] },
      { label: "PID Output (theo vị trí)", data: [], borderColor: S4, backgroundColor: S4 },
    ],
  },
  options: (() => {
    const o = baseOptions("count");
    o.plugins.tooltip.callbacks.label = (c) => `${c.dataset.label}: ${fmt(c.parsed.y, 0)}`;
    return o;
  })(),
});

// Biểu đồ điện áp ngõ ra analog (0–10 V). Số > 8191 count (vd R3906 âm đọc thành
// 65535) được ghim ở mép trên V_TOP và đánh dấu "ngoài dải"; tooltip hiện giá trị thật.
const V_TOP = 10.5;
const clampV = (v) => (v === null || v === undefined ? null : Math.min(Math.max(v, 0), V_TOP));

function voltChart(canvas, lines) {
  const o = baseOptions("V");
  o.scales.y.min = 0;
  o.scales.y.max = V_TOP;
  o.scales.y.grace = 0;
  o.scales.y.afterBuildTicks = (axis) => {
    axis.ticks = [0, 2, 4, 6, 8, 10].map((value) => ({ value }));
  };
  o.plugins.tooltip.callbacks.label = (c) => {
    if (c.dataset.outRange) return `${c.dataset.label}: xem ô số`;
    const real = c.dataset.realV ? c.dataset.realV[c.dataIndex] : c.parsed.y;
    return `${c.dataset.label}: ${fmt(real, 2)} V`;
  };
  return new Chart(canvas, {
    type: "line",
    // monotone: không vẽ vọt quá giá trị thật (vd phanh 10 V không thành 10,2 V)
    data: { labels: [], datasets: lines.map((l) => ({ data: [], backgroundColor: l.borderColor, cubicInterpolationMode: "monotone", ...l })) },
    options: o,
  });
}

const brakeChart = voltChart($("#chart-brake"), [
  { label: "Phanh A → van (V)", borderColor: S1 },
  { label: "Phanh B → van (V)", borderColor: S2 },
]);

const aoChart = voltChart($("#chart-ao"), [
  { label: "Mô-men dancer → AI2 (V)", borderColor: S3 },
  { label: "Giới hạn tốc độ → AI1 (V)", borderColor: S4, borderDash: [6, 3] },
]);

function setData(chart, labels, series) {
  chart.data.labels = labels;
  chart.data.datasets.forEach((ds, i) => {
    ds.data = series[i] || [];
  });
  chart.update("none");
}

function addAnomalyDataset(chart, label) {
  chart.data.datasets.push({
    label,
    data: [],
    borderColor: css("--critical"),
    backgroundColor: css("--critical"),
    pointRadius: 4,
    pointHoverRadius: 6,
    pointStyle: "rectRot",
    showLine: false,
  });
}
addAnomalyDataset(dancerChart, "Bất thường (vị trí)");
addAnomalyDataset(speedChart, "Bất thường (tốc độ)");
addAnomalyDataset(brakePartsChart, "Bất thường (PID)");
addAnomalyDataset(brakeChart, "Bất thường (phanh)");
addAnomalyDataset(aoChart, "Bất thường (AI1/AI2)");

for (const chart of [brakeChart, aoChart]) {
  chart.data.datasets.push({
    label: "Ngoài dải 0–10 V",
    data: [],
    outRange: true,
    borderColor: css("--critical"),
    backgroundColor: css("--critical"),
    pointRadius: 5,
    pointStyle: "triangle",
    showLine: false,
  });
}

// Điểm bất thường đặt lên đúng đường tín hiệu theo mã quy tắc (analysis.detect_anomalies).
const RULE_KEY = {
  brake_sat_A: "brake_a",
  brake_jump: "brake_a",
  brake_clamp_long_A: "brake_a",
  brake_clamp_long_B: "brake_b",
  pid_reset: "pid_out",
  speed_zero: "speed_mpm",
  speed_drop: "speed_mpm",
  brake_sat_B: "brake_b",
  torque_high: "torque_ao",
  torque_jump: "torque_ao",
  speed_limit_zero: "speed_ao",
};
const ruleKey = (a) => RULE_KEY[a.rule] || "dancer_pos";

// Một biểu đồ điện áp: các đường (đã ghim 0–V_TOP), điểm bất thường, điểm ngoài dải.
function setVoltData(chart, labels, pts, keys, marks) {
  const real = keys.map((k) => pts.map((p) => voltOf(p[k])));
  const out = pts.map((_, i) => (real.some((a) => a[i] !== null && (a[i] < 0 || a[i] > 10 + 1e-9)) ? V_TOP : null));
  const markV = marks ? marks.map(voltOf) : null;
  chart.data.datasets.forEach((ds, i) => {
    ds.realV = i < keys.length ? real[i] : i === keys.length ? markV : null;
  });
  setData(chart, labels, [...real.map((a) => a.map(clampV)), markV ? markV.map(clampV) : null, out]);
}

function drawSamples(pts, anomalies = []) {
  const labels = pts.map((p) => timeOf(p.ts));
  // Cột ts trong DB chỉ lưu tới giây → hai mẫu 500 ms có thể trùng ts. Giữ mọi chỉ số
  // theo ts, rồi chọn mẫu có giá trị đúng bằng giá trị quy tắc ghi nhận (a.value).
  const idx = new Map();
  pts.forEach((p, i) => {
    if (!idx.has(p.ts)) idx.set(p.ts, []);
    idx.get(p.ts).push(i);
  });
  const mark = (keys) => {
    if (!anomalies.length) return null;
    const arr = new Array(pts.length).fill(null);
    for (const a of anomalies) {
      const k = ruleKey(a);
      const cands = idx.get(a.ts);
      if (!cands || !keys.includes(k)) continue;
      const i = cands.find((j) => pts[j][k] === a.value) ?? cands[cands.length - 1];
      if (pts[i][k] != null) arr[i] = pts[i][k];
    }
    return arr;
  };
  setData(dancerChart, labels, [
    pts.map((p) => p.dancer_pos),
    labels.map(() => thresholds.dancer_min),
    mark(["dancer_pos"]),
  ]);
  setData(speedChart, labels, [
    pts.map((p) => p.speed_mpm),
    pts.map((p) => p.diameter_mm),
    mark(["speed_mpm"]),
  ]);
  setData(brakePartsChart, labels, [
    pts.map((p) => p.out_vl),
    pts.map((p) => p.base_out),
    pts.map((p) => p.pid_out),
    mark(["pid_out"]),
  ]);
  setVoltData(brakeChart, labels, pts, ["brake_a", "brake_b"], mark(["brake_a", "brake_b"]));
  setVoltData(aoChart, labels, pts, ["torque_ao", "speed_ao"], mark(["torque_ao", "speed_ao"]));
}

/* ------------------------------------------------------------------- tiles */

function tile(label, value, unit, sub, tone, sub2) {
  return `<div class="tile ${tone || ""}">
    <div class="label">${label}</div>
    <div class="value">${value}<small>${unit || ""}</small></div>
    <div class="sub">${sub || ""}</div>${sub2 ? `
    <div class="sub">${sub2}</div>` : ""}
  </div>`;
}

// Ngõ ra analog ngoài dải 0–8191 (vd R3906 âm bị đọc thành số lớn) → tô đỏ.
const aoTone = (v) => (v != null && (v < 0 || v > AO_FULL) ? "bad" : "");

function renderAoTiles(d) {
  const tqAo = d.torque_ao;
  const motorNm = tqAo == null ? null : (tqAo / AO_FULL) * MOTOR_NM_FULL;
  const dancerNm = motorNm == null ? null : motorNm * DANCER_RATIO;
  $("#tiles-ao").innerHTML = [
    tile("Phanh A → van tỷ lệ A", fmt(voltOf(d.brake_a), 2), "V",
      `${pctOf(d.brake_a)} % · R3904 = ${fmt(d.brake_a, 0)} cnt`, aoTone(d.brake_a),
      `VL Out ${fmt(d.out_vl, 0)} = PID ${fmt(d.pid_out, 0)} + Base ${fmt(d.base_out, 0)}`),
    tile("Phanh B → van tỷ lệ B", fmt(voltOf(d.brake_b), 2), "V",
      `${pctOf(d.brake_b)} % · R3905 = ${fmt(d.brake_b, 0)} cnt`, aoTone(d.brake_b)),
    tile("Mô-men lô dancer → AI2", fmt(voltOf(tqAo), 2), "V",
      `${pctOf(tqAo)} % · R3906 = ${fmt(tqAo, 0)} cnt`, aoTone(tqAo),
      `≈ ${fmt(motorNm, 1)} Nm động cơ · ≈ ${fmt(dancerNm, 0)} Nm tại xe con`),
    tile("Giới hạn tốc độ → AI1", fmt(voltOf(d.speed_ao), 2), "V",
      `≈ ${fmt(d.speed_ao_rpm, 0)} rpm · R3907 = ${fmt(d.speed_ao, 0)} cnt`, aoTone(d.speed_ao)),
  ].join("");
}

function renderTiles(d) {
  const pos = d.dancer_pos;
  const posTone =
    pos != null && pos <= thresholds.dancer_min
      ? "bad"
      : pos != null && pos <= thresholds.dancer_min + 300
        ? "warn"
        : "";
  const tq = d.torque_pct;
  const tqTone = tq != null && tq >= thresholds.torque_pct_hmi_max ? "bad" : tq != null && tq >= 45 ? "warn" : "";

  $("#tiles").innerHTML = [
    tile("Tốc độ máy", fmt(d.speed_mpm, 0), "m/phút", `R114 · ${fmt(d.speed_raw, 0)} xung`),
    tile("Vị trí xe con", fmt(pos, 0), "", `R500 · ngưỡng cạn ${thresholds.dancer_min}`, posTone),
    tile("Đường kính cuộn", fmt(d.diameter_mm, 0), "mm", `R1004 · scale ${fmt(d.dia_scale, 0)}`),
    tile("Lực căng đặt", fmt(tq, 0), "%", `R3820 · trần ${thresholds.torque_pct_hmi_max}%`, tqTone),
  ].join("");
  renderAoTiles(d);
}

/* ---------------------------------------------------------------- alerts  */

const ICONS = { critical: "▲", serious: "▲", warning: "●", info: "ℹ" };

function renderAlerts(alerts) {
  const list = alerts || [];
  $("#alerts-count").textContent = list.length ? `${list.length} mục` : "";
  if (!list.length) {
    $("#alerts").innerHTML = `<li class="empty">Không có cảnh báo</li>`;
    return;
  }
  $("#alerts").innerHTML = list
    .map(
      (a) =>
        `<li class="${a.level}"><span class="ico" aria-hidden="true">${ICONS[a.level] || "•"}</span><span>${a.text}</span></li>`,
    )
    .join("");
}

/* ----------------------------------------------------------------- pills   */

// GĐ1 (FEAT-002): trang chi tiết vẫn là máy Sóng C; bộ chọn máy làm ở GĐ2.
const MACHINE = "SC";
const DEVICE_LABEL = { GM: "Giấy mặt", SB: "Sóng B", MB: "Mặt B", SC: "Sóng C", MC: "Mặt C" };
const pill = (label, state, value) =>
  `<span class="pill ${state}"><span class="dot"></span>${label} <b>${value}</b></span>`;

function renderPills(health, live) {
  const items = [pill("MySQL", health.db ? "ok" : "bad", health.db ? "OK" : "mất kết nối")];
  for (const [name, st] of Object.entries(health.devices || {})) {
    items.push(
      pill(
        DEVICE_LABEL[name] || name.toUpperCase(),
        st.connected ? "ok" : "bad",
        st.connected ? "kết nối" : "mất",
      ),
    );
  }
  if (live) {
    // Không còn mô phỏng: mất PLC thì báo "mất", các ô số hiện "—".
    items.push(pill("Dữ liệu", live.ok ? "ok" : "bad", live.ok ? "thật" : "mất"));
    items.push(
      pill("Chế độ", live.auto_mode === false ? "warn" : "ok", live.auto_mode === false ? "TAY" : "TỰ ĐỘNG"),
    );
    if (live.splice_sig) items.push(pill("Nối giấy", "warn", "X10 = 1"));
    if (live.ok) {
      items.push(pill("Cập nhật", "ok", timeOf(live.ts)));
    } else {
      const lastOk = Object.values(health.devices || {})
        .map((d) => d.last_ok)
        .filter(Boolean)
        .sort()
        .pop();
      items.push(pill("Đọc PLC lần cuối", "bad", lastOk ? lastOk.replace("T", " ") : "chưa có"));
    }
  }
  if (health.last_splice) items.push(pill("Nối gần nhất", "ok", health.last_splice.slice(11)));
  if (health.burst) items.push(pill("Ghi dày", "warn", "500 ms/mẫu"));
  $("#pills").innerHTML = items.join("");
}

/* ---------------------------------------------------------------- polling  */

let health = { db: false, devices: {}, burst: false };
let lastLive = null;

async function pollLive() {
  try {
    const live = await getJSON("/api/live");
    lastLive = live;
    renderTiles(live);
    renderAlerts(live.alerts);
    renderPills(health, live);
  } catch {
    renderPills(health, lastLive);
    if (!health.db) {
      $("#alerts").innerHTML = `<li class="warning">
        <span class="ico" aria-hidden="true">●</span>
        <span>Chưa nhận được dữ liệu từ API. Kiểm tra backend đã chạy và MySQL trong <code>.env</code>.</span></li>`;
    }
  }
}

async function pollHealth() {
  try {
    health = await getJSON("/api/health");
  } catch {
    health = { db: false, devices: {}, burst: false };
  }
  renderPills(health, lastLive);
}

async function refreshSamples() {
  if (viewMode) return; // đang xem lại một lần nối
  try {
    const data = await getJSON("/api/samples?minutes=15");
    lastSamples = data.points;
    drawSamples(lastSamples);
    renderTable();
  } catch {
    /* API chưa sẵn sàng */
  }
}

/* ------------------------------------------------------------ window view  */

async function openWindow(id, anomalies = null) {
  try {
    const w = await getJSON(`/api/events/${id}/window`);
    if (anomalies === null) {
      try {
        anomalies = (await getJSON(`/api/events/${id}/anomalies`)).anomalies;
      } catch {
        anomalies = [];
      }
    }
    viewMode = w.event;
    const at = w.at || {};
    const s = w.summary || {};
    $("#window-panel").hidden = false;
    $("#window-title").textContent =
      `Xem lại ${kindWord(w.event.kind)} ${w.event.ts.replace("T", " ")} · ${w.count} mẫu PLC thật`;
    $("#window-body").innerHTML = `
      ${qualityBanner(w.data_quality)}
      <div class="kv">
        <div><span>Tại thời điểm sự kiện</span>
          lực căng <b>${fmt(at.torque_pct, 0)} %</b> ·
          phanh A <b>${fmt(at.brake_a, 0)}</b> cnt (${pctOf(at.brake_a)} %) ·
          VL Out <b>${fmt(at.out_vl, 0)}</b> ·
          vị trí <b>${fmt(at.dancer_pos, 0)}</b> ·
          giới hạn tốc độ <b>${fmt(at.speed_ao, 0)}</b> cnt</div>
        <div><span>Trong ${w.pre_s}s trước → ${w.post_s}s sau</span>
          lực căng đỉnh <b>${fmt(s.max_torque_pct, 0)} %</b> ·
          phanh A đỉnh <b>${fmt(s.max_brake_a, 0)}</b> cnt ·
          mô-men AO đỉnh <b>${fmt(s.max_torque_ao, 0)}</b> cnt ·
          vị trí thấp nhất <b>${fmt(s.min_dancer_pos, 0)}</b></div>
        ${w.event.note ? `<div><span>Ghi chú</span>${esc(w.event.note)}</div>` : ""}
        ${w.post_check ? `<div><span>Quy trình 30 s</span>${w.post_check.text}</div>` : ""}
        ${w.summary && w.summary.dancer_hit_min
          ? `<div><span>Bất thường</span>Xe con tụt dưới mức cạn cho phép trong cửa sổ này</div>`
          : ""}
      </div>`;
    drawSamples(w.points, anomalies || []);
    $("#window-panel").scrollIntoView({ behavior: "smooth", block: "center" });
  } catch {
    /* API chưa sẵn sàng */
  }
}

$("#view-now").addEventListener("click", () => {
  viewMode = null;
  $("#window-panel").hidden = true;
  refreshSamples();
});

/* ----------------------------------------------------------------- events  */

const KIND_LABEL = { splice: "Nối", break: "Đứt", note: "Ghi chú" };

async function refreshEvents() {
  try {
    const data = await getJSON("/api/events?limit=40");
    const events = data.events || [];
    $("#events").innerHTML = events.length
      ? events
          .map(
            (e) => `<li>
              <span class="ts">${e.ts.replace("T", " ")}</span>
              <span class="tag ${e.kind}">${KIND_LABEL[e.kind] || e.kind}</span>
              ${dataTag(e)}
              <span class="ev-note">${esc(e.note)}</span>
              <button class="btn ghost" type="button" data-window="${e.id}">Xem lực</button>
            </li>`,
          )
          .join("")
      : `<li class="empty">Chưa có sự kiện</li>`;
  } catch {
    /* API chưa sẵn sàng */
  }
}

$("#events").addEventListener("click", (ev) => {
  const btn = ev.target.closest("[data-window]");
  if (btn) openWindow(btn.dataset.window);
});

function evMessage(text, tone = "error") {
  let el = $("#ev-msg");
  if (!el) {
    el = document.createElement("p");
    el.id = "ev-msg";
    el.setAttribute("role", "status");
    $("#ev-note").closest(".row").after(el);
  }
  el.className = `ev-msg ${tone}`;
  el.textContent = text;
  el.hidden = !text;
}

document.querySelectorAll("[data-kind]").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const kind = btn.dataset.kind;
    if (kind === "break") {
      const now = new Date().toLocaleTimeString("vi-VN", { hour12: false });
      if (!window.confirm(`Xác nhận ghi ĐỨT GIẤY lúc ${now}?`)) return;
    }
    btn.disabled = true;
    try {
      const res = await fetch("/api/events", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind, machine: MACHINE, note: $("#ev-note").value.trim() }),
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        evMessage(typeof body.detail === "string" ? body.detail : `Không ghi được sự kiện (${res.status})`);
        return;
      }
      evMessage(
        body.note && body.note.includes("[lúc ghi: mất PLC]")
          ? "Đã ghi, nhưng lúc này đang mất PLC — sự kiện không có số thật để phân tích."
          : "",
        "warn",
      );
      $("#ev-note").value = "";
      await Promise.all([refreshEvents(), refreshSamples()]);
    } catch {
      evMessage("Không gửi được tới máy chủ");
    } finally {
      btn.disabled = false;
    }
  });
});

/* -------------------------------------------------- tab bất thường nối giấy */

const PARAM_LABELS = {
  speed_mpm: "Tốc độ máy (R114, m/phút)",
  dancer_pos: "Vị trí xe con (R500)",
  diameter_mm: "Đường kính (R1004, mm)",
  torque_pct: "Lực căng % (R3820)",
  p_out: "P Out (R520)",
  pid_out: "PID Out (R528)",
  base_out: "Base Out (R544)",
  out_vl: "VL Out (R554)",
  brake_a: "Phanh A (R3904)",
  brake_b: "Phanh B (R3905)",
  torque_ao: "Mô-men → AI2 (R3906)",
  speed_ao: "Giới hạn tốc độ (R3907)",
  splice_sig: "X10 nối giấy",
  is_burst: "Ghi dày 500 ms/mẫu (30 s sau X10)",
};

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b === btn));
    $("#tab-live").hidden = btn.dataset.tab !== "live";
    $("#tab-abn").hidden = btn.dataset.tab !== "abn";
    if (btn.dataset.tab === "abn") renderAbnList();
  });
});

async function renderAbnList() {
  try {
    const data = await getJSON("/api/events?limit=60");
    const evs = (data.events || []).filter((e) => e.kind === "splice" || e.kind === "break");
    $("#abn-events").innerHTML = evs.length
      ? evs
          .map(
            (e) => `<li>
              <span class="ts">${e.ts.replace("T", " ")}</span>
              <span class="tag ${e.kind}">${KIND_LABEL[e.kind] || e.kind}</span>
              ${dataTag(e)}
              <span class="ev-note">${esc(e.note)}</span>
              <button class="btn ghost" type="button" data-abn="${e.id}">Tra cứu</button>
            </li>`,
          )
          .join("")
      : `<li class="empty">Chưa có lần nối/đứt nào trong bộ nhớ</li>`;
  } catch {
    /* API chưa sẵn sàng */
  }
}

const fmtVal = (v) => (typeof v === "boolean" ? (v ? "CÓ" : "—") : fmt(v, 0));

async function showAbnormal(id) {
  try {
    const [w, a] = await Promise.all([
      getJSON(`/api/events/${id}/window`),
      getJSON(`/api/events/${id}/anomalies`),
    ]);
    const at = a.at || w.at || {};
    const pc = a.post_check || w.post_check;
    const anomRows = a.anomalies.length
      ? `<table class="anom-table"><thead><tr>
            <th scope="col">Thời gian</th><th scope="col">Mức</th>
            <th scope="col">Điểm bất thường – lý do</th><th scope="col">Giá trị</th>
          </tr></thead><tbody>
          ${a.anomalies
            .map(
              (x) => `<tr class="${x.level}">
                <td>${timeOf(x.ts)}</td>
                <td class="lvl">${x.level === "serious" ? "NGHIÊM TRỌNG" : "CẢNH BÁO"}</td>
                <td>${x.text}</td>
                <td class="num">${x.value == null ? "" : fmt(x.value, 0)}</td>
              </tr>`,
            )
            .join("")}
        </tbody></table>`
      : `<p class="muted">Không phát hiện điểm bất thường theo các luật hiện có trong cửa sổ này.</p>`;

    $("#abn-detail").innerHTML = `
      ${qualityBanner(a.data_quality || w.data_quality)}
      <div class="kv">
        <div><span>Sự kiện</span>${w.event.ts.replace("T", " ")} ·
          ${KIND_LABEL[w.event.kind] || w.event.kind}${w.event.note ? " · " + esc(w.event.note) : ""}</div>
        ${pc ? `<div><span>Quy trình 30 s</span>${pc.text}</div>` : ""}
        <div><span>Kết quả</span>${a.total} điểm bất thường / ${a.count} mẫu PLC thật
          (${w.pre_s}s trước → ${w.post_s}s sau)</div>
      </div>
      <div class="param-grid">
        ${Object.entries(at)
          .filter(([k]) => PARAM_LABELS[k])
          .map(([k, v]) => `<div><span>${PARAM_LABELS[k]}</span><b>${fmtVal(v)}</b></div>`)
          .join("")}
      </div>
      ${anomRows}
      <div class="row" style="margin-top: 10px">
        <button class="btn" type="button" id="abn-chart">Xem trên biểu đồ (điểm đỏ)</button>
      </div>`;
    $("#abn-detail").scrollIntoView({ behavior: "smooth", block: "nearest" });
    $("#abn-chart").addEventListener("click", () => {
      document.querySelector('[data-tab="live"]').click();
      openWindow(id, a.anomalies);
    });
  } catch {
    $("#abn-detail").innerHTML = `<p class="muted">Không tải được dữ liệu sự kiện.</p>`;
  }
}

$("#abn-events").addEventListener("click", (ev) => {
  const btn = ev.target.closest("[data-abn]");
  if (btn) showAbnormal(btn.dataset.abn);
});

/* ------------------------------------------------------------------ table  */

function renderTable() {
  const rows = lastSamples.slice(-25).reverse();
  $("#table-body").innerHTML = rows
    .map(
      (p) => `<tr>
        <td>${timeOf(p.ts)}</td>
        <td>${fmt(p.speed_mpm, 0)}</td>
        <td>${fmt(p.dancer_pos, 0)}</td>
        <td>${fmt(p.torque_pct, 0)}</td>
        <td>${fmt(p.brake_a, 0)} / ${fmt(p.brake_b, 0)}</td>
        <td>${fmt(p.out_vl, 0)}</td>
        <td>${fmt(p.pid_out, 0)}</td>
      </tr>`,
    )
    .join("");
}

$("#table-toggle").addEventListener("click", (ev) => {
  const wrap = $("#table-wrap");
  const open = wrap.hidden;
  wrap.hidden = !open;
  ev.currentTarget.textContent = open ? "Ẩn" : "Hiện";
  ev.currentTarget.setAttribute("aria-expanded", String(open));
});

/* ------------------------------------------------------------------- init  */

(async function init() {
  try {
    const tags = await getJSON("/api/tags");
    if (tags.thresholds) thresholds = { ...thresholds, ...tags.thresholds };
  } catch {
    /* dùng ngưỡng mặc định */
  }
  await pollHealth();
  await Promise.all([pollLive(), refreshSamples(), refreshEvents()]);

  setInterval(pollLive, 1000);
  setInterval(pollHealth, 5000);
  setInterval(refreshSamples, 10000);
  setInterval(refreshEvents, 15000);
})();
