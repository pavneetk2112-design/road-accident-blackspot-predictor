let TOKEN = sessionStorage.getItem("tok") || "", MAP, LAYER, SPOTS = [];
const $ = s => document.querySelector(s), COL = {High: "#d93025", Medium: "#e69500", Low: "#1e9e50"};
async function api(path, opt = {}) {
  const r = await fetch(path, {...opt, headers: {"Content-Type": "application/json", Authorization: "Bearer " + TOKEN}});
  if (r.status === 401 && path !== "/api/auth/login") { logout(); throw new Error("auth"); }
  return r.json();
}
function show(p) {
  document.querySelectorAll(".page").forEach(e => e.classList.toggle("show", e.id === p));
  document.querySelectorAll("#nav button[data-p]").forEach(b => b.classList.toggle("on", b.dataset.p === p));
  if (p === "dash") loadDash(); if (p === "model") loadModel(); if (p === "pred") loadSpots();
  setTimeout(() => MAP && MAP.invalidateSize(), 100);
}
function logout() { TOKEN = ""; sessionStorage.removeItem("tok"); $("#nav").classList.add("hidden"); show("login"); }
function enter() { $("#nav").classList.remove("hidden"); show("home"); }
$("#loginBtn").onclick = async () => {
  const r = await api("/api/auth/login", {method: "POST", body: JSON.stringify({username: $("#u").value, password: $("#pw").value})});
  if (r.token) { TOKEN = r.token; sessionStorage.setItem("tok", TOKEN); $("#lerr").textContent = ""; enter(); } else $("#lerr").textContent = r.error || "Login failed";
};
$("#logout").onclick = logout;
document.querySelectorAll("#nav button[data-p]").forEach(b => b.onclick = () => show(b.dataset.p));
document.querySelectorAll("[data-go]").forEach(b => b.onclick = () => show(b.dataset.go));

function hbars(el, obj, fmt = v => v) {
  const max = Math.max(...Object.values(obj), 1);
  $(el).innerHTML = Object.entries(obj).map(([k, v]) => `<div class="row"><span class="n">${k}</span><span class="b"><i style="width:${v / max * 100}%"></i></span><span class="v">${fmt(v)}</span></div>`).join("");
}
async function loadDash() {
  const q = new URLSearchParams(); [["risk", "#fRisk"], ["road_type", "#fRoad"], ["weather", "#fWeather"]].forEach(([k, s]) => $(s).value && q.set(k, $(s).value));
  SPOTS = await api("/api/blackspots?" + q); const st = await api("/api/stats");
  $("#kTotal").textContent = st.total; ["High", "Medium", "Low"].forEach((l, i) => $(["#kHigh", "#kMed", "#kLow"][i]).textContent = SPOTS.filter(s => s.risk_level === l).length);
  if (!MAP) { MAP = L.map("map").setView([30.9, 75.85], 8); L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {attribution: "&copy; OpenStreetMap"}).addTo(MAP); LAYER = L.layerGroup().addTo(MAP); }
  LAYER.clearLayers();
  SPOTS.forEach(s => L.circleMarker([s.latitude, s.longitude], {radius: 5 + Math.min(s.accident_count, 20) / 2, color: "#fff", weight: 1, fillColor: COL[s.risk_level], fillOpacity: .85}).addTo(LAYER)
    .bindPopup(`<b>${s.name}</b><br>Risk: <b style="color:${COL[s.risk_level]}">${s.risk_level}</b><br>Accidents: ${s.accident_count} (fatal: ${s.fatal})<br>Severity index: ${s.severity_index}<br>Common weather: ${s.top_weather}<br>Road type: ${s.top_road}<br>Main cause: ${s.top_cause}`));
  drawCities(); if (!window._init) { window._init = 1; MAP.fitBounds([[29.9, 74.2], [32.6, 77.0]]); }  // open on whole Punjab
  $("#fit").onclick = () => SPOTS.length && MAP.fitBounds(L.latLngBounds(SPOTS.map(s => [s.latitude, s.longitude])).pad(.1));
  const mx = Math.max(...Object.values(st.by_time_bucket));
  $("#cTime").innerHTML = Object.entries(st.by_time_bucket).map(([k, v]) => `<div style="height:${v / mx * 100}%" title="${v}"><span>${k}</span></div>`).join("");
  $("#topList").innerHTML = SPOTS.slice(0, 8).map(s => `<li>${s.name}<span class="pill ${s.risk_level}">${s.risk_level}</span></li>`).join("");
  hbars("#cWeather", st.by_weather); hbars("#cRoad", st.by_road_type); hbars("#cSev", st.by_severity);
  const w = {}; Object.entries(st.punjab_weather_2016).forEach(([k, v]) => w[k] = v.accidents); hbars("#cState", w);
  ["#fRisk", "#fRoad", "#fWeather"].forEach(s => $(s).onchange = loadDash);
  if ($("#fCity").options.length === 1) {
    PUNJAB_CITIES.forEach((c, i) => $("#fCity").add(new Option(c[0], i)));
    $("#fCity").onchange = pickCity; $("#fShowCities").onchange = drawCities;
  }
}
let CITYL;
function drawCities() {
  if (CITYL) MAP.removeLayer(CITYL); CITYL = L.layerGroup();
  if ($("#fShowCities").checked) PUNJAB_CITIES.forEach(c => L.marker([c[1], c[2]], {icon: L.divIcon({className: "", html: "<div style='width:10px;height:10px;background:#2b6cd9;border:2px solid #fff;border-radius:50%'></div>", iconSize: [10, 10]})})
    .bindTooltip(c[0], {permanent: MAP.getZoom() >= 9, direction: "right", className: "cityLbl"}).bindPopup(`<b>${c[0]}</b><br>Reference city. No accident records for this city in the dataset.`).addTo(CITYL));
  CITYL.addTo(MAP); MAP.off("zoomend", drawCities); MAP.on("zoomend", drawCities);
}
function pickCity() {
  const v = $("#fCity").value;
  if (v === "") { MAP.fitBounds([[29.9, 74.2], [32.6, 77.0]]); $("#cityInfo").textContent = "Showing whole Punjab."; return; }
  const c = PUNJAB_CITIES[+v]; MAP.setView([c[1], c[2]], 11);
  const near = SPOTS.map(s => ({s, d: kmBetween(c[1], c[2], s.latitude, s.longitude)})).sort((a, b) => a.d - b.d);
  if (!near.length) { $("#cityInfo").textContent = "No hotspots match the current filters."; return; }
  const within = near.filter(x => x.d <= 25), hi = near.find(x => x.s.risk_level === "High");
  $("#cityInfo").innerHTML = `<b>${c[0]}</b>: ${within.length} recorded hotspot(s) within 25 km. ` +
    (hi ? `Nearest High-risk hotspot: <b>${hi.s.name}</b>, about ${hi.d.toFixed(0)} km away.` : "") +
    (within.length ? "" : " <i>The dataset has no accident records near this city.</i>");
}
async function loadSpots() {
  if ($("#pSpot").options.length > 1) return;
  (await api("/api/blackspots")).slice(0, 30).forEach(s => $("#pSpot").add(new Option(s.name + " - " + s.risk_level, s.id)));
}
$("#predBtn").onclick = async () => {
  const body = {hour: +$("#pTime").value.split(":")[0], weather: $("#pWeather").value, road_type: $("#pRoad").value, lanes: +$("#pLanes").value,
    is_weekend: +$("#pWeekend").value, temperature: +$("#pTemp").value};
  const r = await api("/api/predict", {method: "POST", body: JSON.stringify(body)});
  if (r.error) { $("#badge").textContent = r.error; return; }
  $("#badge").textContent = r.risk.toUpperCase(); $("#badge").className = "badge " + r.risk;
  const p = r.probabilities; $("#probs").className = "hb"; hbars("#probs", {Low: p.Low, Medium: p.Medium, High: p.High}, v => Math.round(v * 100) + "%");
  const sid = $("#pSpot").value; $("#spotInfo").textContent = "";
  if (sid) { const s = await api("/api/blackspots/" + sid); $("#spotInfo").textContent = `Selected hotspot historical level: ${s.risk_level} (${s.accident_count} accidents, ${s.fatal} fatal).`; }
};
async function loadModel() {
  const m = await api("/api/metrics"), names = ["Logistic Regression", "Random Forest Classifier"];
  $("#mTable").innerHTML = "<tr><th>Model</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>F1-Score</th></tr>" +
    names.map(n => `<tr><td>${n}</td><td>${m[n].accuracy}</td><td>${m[n].precision}</td><td>${m[n].recall}</td><td>${m[n].f1}</td></tr>`).join("");
  $("#mNote").textContent = `Trained on ${m.train_rows} records, tested on ${m.test_rows}. Precision/recall/F1 are weighted averages across Low, Medium and High.`;
  const c = m.confusion_matrix_rf; $("#cm").innerHTML = "<tr><th>Actual \\ Predicted</th>" + c.labels.map(l => `<th>${l}</th>`).join("") + "</tr>" +
    c.matrix.map((r, i) => `<tr><th>${c.labels[i]}</th>${r.map(v => `<td>${v}</td>`).join("")}</tr>`).join("");
  const f = {}; m.feature_importance_rf.forEach(x => f[x.feature] = x.importance); hbars("#fi", f, v => (v * 100).toFixed(1) + "%");
}
if (TOKEN) enter();
