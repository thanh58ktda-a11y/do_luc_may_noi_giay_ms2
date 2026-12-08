"use strict";

const $ = (sel) => document.querySelector(sel);
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

const INK2 = css("--text-secondary");
const GRID = css("--grid");
const AXIS = css("--axis");
const S1 = css("--series-1");
const S2 = css("--series-2");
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

const torqueChart = new Chart($("#chart-torque"), {
  type: "line",
  data: {
    labels: [],
    datasets: [
      { label: "Lực căng đặt (%)", data: [], borderColor: S2, backgroundColor: S2 },
      {
        label: "Trần HMI (%)",
        data: [],
        borderColor: INK2,
        borderDash: [5, 4],
        borderWidth: 1.5,
        pointRadius: 0,
        pointHitRadius: 0,
      },
    ],
  },
  options: baseOptions("%"),
});

const brakeChart = new Chart($("#chart-brake"), {
  type: "line",
  data: {
    labels: [],
    datasets: [
      { label: "Phanh A (count)", data: [], borderColor: S1, backgroundColor: S1 },
      { label: "Phanh B (count)", data: [], borderColor: S2, backgroundColor: S2 },
    ],
  },
  options: baseOptions("count"),
});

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
addAnomalyDataset(torqueChart, "Bất thường (lực căng)");
addAnomalyDataset(brakeChart, "Bất thường (phanh)");

function drawSamples(pts, anomalies = []) {
  const labels = pts.map((p) => timeOf(p.ts));
  const idx = new Map(pts.map((p, i) => [p.ts, i]));
  const mark = (key) => {
    const arr = new Array(pts.length).fill(null);
    for (const a of anomalies) {
      const i = idx.get(a.ts);
      if (i !== undefined && pts[i][key] != null) arr[i] = pts[i][key];
    }
    return arr;
  };
  setData(dancerChart, labels, [
    pts.map((p) => p.dancer_pos),
    labels.map(() => thresholds.dancer_min),
    anomalies.length ? mark("dancer_pos") : null,
  ]);
  setData(torqueChart, labels, [
    pts.map((p) => p.torque_pct),
    labels.map(() => thresholds.torque_pct_hmi_max),
    anomalies.length ? mark("torque_pct") : null,
  ]);
  setData(brakeChart, labels, [
    pts.map((p) => p.brake_a),
    pts.map((p) => p.brake_b),
    anomalies.length ? mark("brake_a") : null,
  ]);
}

/* ------------------------------------------------------------------- tiles */

function tile(label, value, unit, sub, tone) {
  return `<div class="tile ${tone || ""}">
    <div class="label">${label}</div>
    <div class="value">${value}<small>${unit || ""}</small></div>
    <div class="sub">${sub || ""}</div>
  </div>`;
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
    tile("Phanh A", fmt(d.brake_a, 0), "cnt", `${pctOf(d.brake_a)}% thang 10 V`),
    tile("Phanh B", fmt(d.brake_b, 0), "cnt", `${pctOf(d.brake_b)}% thang 10 V`),
    tile("VL Out (lệnh phanh A)", fmt(d.out_vl, 0), "cnt", `PID ${fmt(d.pid_out, 0)} + Base ${fmt(d.base_out, 0)}`),
    tile("Giới hạn tốc độ servo", fmt(d.speed_ao_rpm, 0), "rpm", `R3907 = ${fmt(d.speed_ao, 0)} cnt`),
  ].join("");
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

const DEVICE_LABEL = { plc: "PLC", vfd: "Biến tần" };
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
    items.push(pill("Dữ liệu", live.sim ? "warn" : "ok", live.sim ? "mô phỏng" : "thật"));
    items.push(
      pill("Chế độ", live.auto_mode === false ? "warn" : "ok", live.auto_mode === false ? "TAY" : "TỰ ĐỘNG"),
    );
    if (live.splice_sig) items.push(pill("Nối giấy", "warn", "X10 = 1"));
    items.push(pill("Cập nhật", "ok", timeOf(live.ts)));
  }
  if (health.last_splice) items.push(pill("Nối gần nhất", "ok", health.last_splice.slice(11)));
  if (health.burst) items.push(pill("Burst", "warn", "20 Hz"));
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
    $("#window-title").textContent = `Xem lại lần nối ${w.event.ts.replace("T", " ")} · ${w.count} mẫu`;
    $("#window-body").innerHTML = `
      <div class="kv">
        <div><span>Tại lúc X10 = 1</span>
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
        ${w.event.note ? `<div><span>Ghi chú</span>${w.event.note}</div>` : ""}
        ${w.post_check ? `<div><span>Quy trình 30 s</span>${w.post_check.text}</div>` : ""}
        ${w.summary && w.summary.dancer_hit_min
          ? `<div><span>Bất thường</span>Xe con chạm ngưỡng cạn trong cửa sổ này</div>`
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
              <span class="ev-note">${e.note || ""}</span>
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

document.querySelectorAll("[data-kind]").forEach((btn) => {
  btn.addEventListener("click", async () => {
    btn.disabled = true;
    try {
      await fetch("/api/events", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind: btn.dataset.kind, note: $("#ev-note").value.trim() }),
      });
      $("#ev-note").value = "";
      await Promise.all([refreshEvents(), refreshSamples()]);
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
  is_burst: "Ghi dày 20 Hz",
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
              <span class="ev-note">${e.note || ""}</span>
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
      <div class="kv">
        <div><span>Sự kiện</span>${w.event.ts.replace("T", " ")} ·
          ${KIND_LABEL[w.event.kind] || w.event.kind}${w.event.note ? " · " + w.event.note : ""}</div>
        ${pc ? `<div><span>Quy trình 30 s</span>${pc.text}</div>` : ""}
        <div><span>Kết quả</span>${a.total} điểm bất thường / ${a.count} mẫu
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
