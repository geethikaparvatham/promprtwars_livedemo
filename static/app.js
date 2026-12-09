/* Lost & Found Detective — SaaS Frontend Controller */

const NAV_ITEMS = [
  { id: "Dashboard", label: "Dashboard", icon: '<rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/>' },
  { id: "Report Lost Item", label: "Report Lost Item", icon: '<path d="m13.5 8.5-5 5"/><path d="m8.5 8.5 5 5"/><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>' },
  { id: "Report Found Item", label: "Report Found Item", icon: '<path d="m16 16 2 2 4-4"/><path d="M21 10V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l2-1.14"/>' },
  { id: "All Reports", label: "All Reports", icon: '<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/>' },
  { id: "AI Matches", label: "AI Matches", icon: '<path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/>' },
  { id: "Location Tracker", label: "Location Tracker", icon: '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>' },
  { id: "Ownership Verification", label: "Ownership Verification", icon: '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>' },
  { id: "Notifications", label: "Notifications", icon: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>' },
  { id: "Recovery History", label: "Recovery History", icon: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>' },
  { id: "Settings", label: "Settings", icon: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>' },
];

const LOCATIONS = ["Library", "Cafeteria", "Main Gate", "Hostel A", "Hostel B", "Sports Complex", "Lab Block", "Parking"];
const USER_ROLES = ["Campus Investigator", "Reviewer", "Admin", "Owner / Claimant", "Finder", "User"];

const state = {
  page: "Dashboard",
  profile: JSON.parse(localStorage.getItem("lfd_profile") || "null") || {
    name: "Alex Mercer",
    email: "alex.mercer@campus.edu",
    role: "Campus Investigator",
  },
  searchQuery: "",
  reportsPage: 1,
  activeMatchId: null,
  selectedZone: "Library",
  readNotifs: new Set(JSON.parse(localStorage.getItem("lfd_read_notifs") || "[]")),
};

function esc(val) {
  return String(val ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function toast(msg, isError = false) {
  const el = document.createElement("div");
  el.className = `toast${isError ? " error" : ""}`;
  el.textContent = msg;
  document.getElementById("toast-container").appendChild(el);
  setTimeout(() => el.remove(), 3500);
}

function statusBadge(status) {
  const s = (status || "open").toLowerCase();
  const map = {
    open: ["badge-blue", "●"],
    matched: ["badge-purple", "✦"],
    pending: ["badge-amber", "⧖"],
    pending_review: ["badge-amber", "⧖"],
    awaiting_handover: ["badge-blue", "⇄"],
    approved: ["badge-green", "✓"],
    recovered: ["badge-green", "✓"],
    completed: ["badge-green", "✓"],
    review: ["badge-red", "⚠"],
    rejected: ["badge-red", "✕"],
    lost: ["badge-red", "⚑"],
    found: ["badge-green", "◆"],
  };
  const [cls, sym] = map[s] || ["badge-blue", "•"];
  return `<span class="badge ${cls}" role="status"><span aria-hidden="true">${sym}</span> ${esc(s.replaceAll("_", " ").toUpperCase())}</span>`;
}

async function api(url, opts = {}) {
  const headers = new Headers(opts.headers || {});
  headers.set("X-Actor-Email", state.profile.email);
  headers.set("X-Actor-Role", state.profile.role);
  const res = await fetch(url, { ...opts, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || data.error || `Request failed (${res.status})`);
  return data;
}

function syncProfileUI() {
  const initials = state.profile.name.split(/\s+/).slice(0, 2).map((p) => p[0]?.toUpperCase() || "").join("") || "LD";
  document.getElementById("sidebar-avatar").textContent = initials;
  document.getElementById("topbar-avatar").textContent = initials;
  document.getElementById("sidebar-user-name").textContent = state.profile.name;
  document.getElementById("sidebar-user-role").textContent = state.profile.role;
  document.getElementById("dd-name").textContent = state.profile.name;
  document.getElementById("dd-role").textContent = state.profile.role;
}

async function refreshUnreadBadge() {
  try {
    const data = await api("/api/notifications");
    const unread = data.notifications.filter((n) => !state.readNotifs.has(n.id)).length;
    document.getElementById("unread-badge").textContent = String(unread);
  } catch { /* ignore */ }
}

function renderSidebar() {
  const nav = document.getElementById("sidebar-nav");
  nav.innerHTML = NAV_ITEMS.map((item) => `
    <button type="button" class="nav-item ${state.page === item.id ? "active" : ""}" data-page="${esc(item.id)}">
      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${item.icon}</svg>
      <span class="nav-label">${esc(item.label)}</span>
    </button>
  `).join("");
  nav.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => navigateTo(btn.dataset.page));
  });
}

function navigateTo(page, extra = {}) {
  state.page = page;
  Object.assign(state, extra);
  document.getElementById("topbar-breadcrumb").textContent = `Lost & Found Detective / ${page}`;
  document.getElementById("topbar-title").textContent = page;
  document.getElementById("sidebar").classList.remove("open");
  document.getElementById("sidebar-backdrop").hidden = true;
  renderSidebar();
  renderCurrentPage();
}

function openConfirmModal(title, body, onConfirm) {
  const modal = document.getElementById("confirm-modal");
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").textContent = body;
  modal.hidden = false;
  const confirmBtn = document.getElementById("modal-confirm-btn");
  const cancelBtn = document.getElementById("modal-cancel-btn");
  const cleanup = () => { modal.hidden = true; };
  cancelBtn.onclick = cleanup;
  confirmBtn.onclick = async () => { cleanup(); await onConfirm(); };
}

async function renderCurrentPage() {
  const main = document.getElementById("main-content");
  main.innerHTML = `<div class="card">Loading ${esc(state.page)}...</div>`;
  try {
    await refreshUnreadBadge();
    if (state.page === "Dashboard") await renderDashboard(main);
    else if (state.page === "Report Lost Item") renderReportForm(main, "lost");
    else if (state.page === "Report Found Item") renderReportForm(main, "found");
    else if (state.page === "All Reports") await renderAllReports(main);
    else if (state.page === "AI Matches") await renderMatches(main);
    else if (state.page === "Location Tracker") await renderLocations(main);
    else if (state.page === "Ownership Verification") await renderVerification(main);
    else if (state.page === "Notifications") await renderNotifications(main);
    else if (state.page === "Recovery History") await renderRecoveryHistory(main);
    else if (state.page === "Settings") await renderSettings(main);
  } catch (err) {
    main.innerHTML = `<div class="card"><p style="color:var(--danger);font-weight:600;">${esc(err.message)}</p></div>`;
  }
}

async function renderDashboard(main) {
  const d = await api("/api/dashboard");
  const k = d.kpis;
  const total = Math.max(1, k.total_items);
  const sb = d.status_breakdown;

  main.innerHTML = `
    <section class="kpi-grid" aria-label="Key metrics">
      <div class="card" style="margin:0"><div class="kpi-header"><span class="kpi-label">Total Lost Items</span><div class="kpi-icon badge-red">⚑</div></div><div class="kpi-value">${k.total_lost}</div><div class="kpi-meta"><span>${k.open_lost} currently open</span></div></div>
      <div class="card" style="margin:0"><div class="kpi-header"><span class="kpi-label">Total Found Items</span><div class="kpi-icon badge-blue">◆</div></div><div class="kpi-value">${k.total_found}</div><div class="kpi-meta"><span>${k.open_found} awaiting claim</span></div></div>
      <div class="card" style="margin:0"><div class="kpi-header"><span class="kpi-label">Potential AI Matches</span><div class="kpi-icon badge-purple">✦</div></div><div class="kpi-value">${k.potential_matches}</div><div class="kpi-meta"><span>Scoring &ge; 60% threshold</span>${k.avg_heuristic_score !== null ? `<span class="badge badge-purple">Avg ${k.avg_heuristic_score}%</span>` : ""}</div></div>
      <div class="card" style="margin:0"><div class="kpi-header"><span class="kpi-label">Successfully Recovered</span><div class="kpi-icon badge-green">✓</div></div><div class="kpi-value">${k.recovered}</div><div class="kpi-meta"><span>Human-approved &amp; dual-confirmed</span></div></div>
    </section>

    <div class="card" style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">
      <div><strong>Quick Actions</strong><div style="font-size:12px;color:var(--text-muted)">Start a new intake or inspect AI-scored matches</div></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;">
        <button class="btn btn-primary" onclick="navigateTo('Report Lost Item')">Report Lost Item</button>
        <button class="btn btn-secondary" onclick="navigateTo('Report Found Item')">Report Found Item</button>
        <button class="btn btn-secondary" onclick="navigateTo('AI Matches')">View AI Matches</button>
      </div>
    </div>

    <div class="dash-split">
      <div>
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
            <h3 style="margin:0">Recently Reported Items</h3>
            <button class="btn btn-secondary" onclick="navigateTo('All Reports')">View All</button>
          </div>
          ${d.recent_items.length ? `
          <div class="table-wrap"><table class="saas-table">
            <thead><tr><th>Photo</th><th>Type</th><th>Category</th><th>Location</th><th>Status</th></tr></thead>
            <tbody>${d.recent_items.map((it) => `
              <tr>
                <td>${it.image_url ? `<img class="thumb-img" src="${esc(it.image_url)}" alt="${esc(it.category || 'item')}"/>` : "—"}</td>
                <td>${statusBadge(it.type)}</td>
                <td><strong>${esc((it.category || "-").toUpperCase())}</strong><div style="font-size:11.5px;color:var(--text-muted)">${esc((it.description || "").slice(0, 50))}</div></td>
                <td>${esc(it.location || "-")}</td>
                <td>${statusBadge(it.status)}</td>
              </tr>`).join("")}
            </tbody></table></div>` : `<div class="empty-state">No items reported yet.</div>`}
        </div>

        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
            <h3 style="margin:0">AI Match Overview <span class="badge badge-purple">Heuristic Index</span></h3>
            <button class="btn btn-secondary" onclick="navigateTo('AI Matches')">Open Matches</button>
          </div>
          ${d.top_matches.length ? d.top_matches.map((m) => `
            <div style="padding:10px 0;border-bottom:1px solid #F1F5F9;">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                <strong>Match #${m.id} · ${esc(m.lost_category)} (${esc(m.lost_location)} ↔ ${esc(m.found_location)})</strong>
                <button class="btn btn-secondary" style="padding:5px 10px;font-size:12px" onclick="navigateTo('Ownership Verification',{activeMatchId:${m.id}})">Inspect</button>
              </div>
              <div class="progress-track"><div class="progress-fill" style="width:${Math.min(100, m.score)}%"></div></div>
              <div style="font-size:12px;color:var(--text-muted)">${m.score.toFixed(1)}% · ${esc(m.reason || "")}</div>
            </div>`).join("") : `<div class="empty-state">No matches computed yet.</div>`}
        </div>
      </div>

      <div>
        <div class="card">
          <h3 style="margin-top:0">Recent Activity</h3>
          ${d.recent_activity.length ? d.recent_activity.map((l) => `
            <div style="padding:8px 0;border-bottom:1px solid #F1F5F9;">
              <div style="font-size:13px;font-weight:600">${esc(l.step)}</div>
              <div style="font-size:12px;color:var(--text-secondary)">${esc(l.detail || "")}</div>
              <div style="font-size:11px;color:var(--text-muted)">${esc(l.created_at || "")}</div>
            </div>`).join("") : `<div class="empty-state">No agent activity yet.</div>`}
        </div>

        <div class="card">
          <h3 style="margin-top:0">Recovery Statistics</h3>
          ${[["Open", sb.open, "var(--primary)"], ["Matched", sb.matched, "var(--ai-purple)"], ["Recovered", sb.recovered, "var(--success)"], ["Review", sb.review, "var(--danger)"]].map(([lbl, cnt, col]) => `
            <div style="margin-bottom:10px;">
              <div style="display:flex;justify-content:space-between;font-size:12px;font-weight:600"><span>${lbl}</span><span>${cnt} (${Math.round(cnt / total * 100)}%)</span></div>
              <div class="progress-track"><div class="progress-fill" style="width:${(cnt / total * 100).toFixed(1)}%;background:${col}"></div></div>
            </div>`).join("")}
        </div>
      </div>
    </div>
  `;
}

function renderReportForm(main, type) {
  const isFound = type === "found";
  const nowIso = new Date().toISOString().slice(0, 16);
  main.innerHTML = `
    <div class="card">
      <h2 style="margin-top:0">${isFound ? "Report Found Item" : "Report Lost Item"}</h2>
      <p style="color:var(--text-muted);font-size:13.5px;margin-bottom:18px;">
        ${isFound ? "Log an item discovered on campus and add a secret detail only the owner would know." : "Report a missing item. AI extracts attributes and searches for candidate matches."}
      </p>
      <form id="intake-form">
        <div class="grid-2">
          <div class="form-group"><label class="form-label" for="rep-name">Reporter Name *</label><input id="rep-name" class="form-control" required minlength="2" placeholder="e.g. Alex Johnson" /></div>
          <div class="form-group"><label class="form-label" for="rep-email">Contact Email *</label><input id="rep-email" type="email" class="form-control" required placeholder="e.g. alex@campus.edu" /></div>
          <div class="form-group"><label class="form-label" for="rep-loc">Campus Location *</label><select id="rep-loc" class="form-control">${LOCATIONS.map((l) => `<option value="${esc(l)}">${esc(l)}</option>`).join("")}<option value="Unknown">Unknown</option></select></div>
          <div class="form-group"><label class="form-label" for="rep-dt">Date &amp; Time *</label><input id="rep-dt" type="datetime-local" class="form-control" value="${nowIso}" /></div>
        </div>
        <div class="grid-2">
          <div class="form-group"><label class="form-label" for="rep-desc">Detailed Description *</label><textarea id="rep-desc" class="form-control" rows="4" required minlength="8" placeholder="Describe color, brand, model, stickers, scratches..."></textarea></div>
          <div class="form-group"><label class="form-label" for="rep-photo">Item Photo (PNG/JPG/WEBP, max 5 MB)</label><input id="rep-photo" type="file" accept=".png,.jpg,.jpeg,.webp" class="form-control" /><img id="photo-preview" style="display:none;margin-top:10px;max-height:110px;border-radius:10px;border:1px solid var(--border)" alt="Upload preview"/></div>
        </div>
        ${isFound ? `<div class="form-group"><label class="form-label" for="rep-secret">Secret detail only the owner would know (never shown to claimants)</label><input id="rep-secret" class="form-control" placeholder="e.g. Student ID inside, dog wallpaper, GEN Z sticker..." /></div>` : ""}
        <button id="submit-report-btn" type="submit" class="btn btn-primary">${isFound ? "Submit Found Report" : "Submit Lost Report"}</button>
      </form>
    </div>
    <div id="intake-result"></div>
  `;

  document.getElementById("rep-photo").addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    const preview = document.getElementById("photo-preview");
    if (file) { preview.src = URL.createObjectURL(file); preview.style.display = "block"; }
  });

  document.getElementById("intake-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("submit-report-btn");
    btn.disabled = true; btn.textContent = "Analyzing with AI...";
    try {
      const fd = new FormData();
      fd.append("type", type);
      fd.append("reporter_name", document.getElementById("rep-name").value);
      fd.append("contact_email", document.getElementById("rep-email").value);
      fd.append("location", document.getElementById("rep-loc").value);
      fd.append("incident_dt", document.getElementById("rep-dt").value);
      fd.append("description", document.getElementById("rep-desc").value);
      if (isFound) fd.append("hidden_detail", document.getElementById("rep-secret").value);
      const file = document.getElementById("rep-photo").files?.[0];
      if (file) fd.append("photo", file);

      const res = await api("/api/reports", { method: "POST", body: fd });
      toast(`Item #${res.item_id} indexed!`);
      document.getElementById("intake-result").innerHTML = `
        <div class="card">
          <h3>AI Extraction Complete · Item #${res.item_id} <span class="badge badge-purple">${esc(res.attributes.source)}</span></h3>
          <p><strong>Category:</strong> ${esc(res.attributes.category)} · <strong>Color:</strong> ${esc(res.attributes.color)} · <strong>Brand:</strong> ${esc(res.attributes.brand)}</p>
          <p><strong>Features:</strong> ${esc(res.attributes.distinguishing_features)}</p>
          <p><strong>${res.matches_count} potential matches found</strong> (${res.high_confidence_count} &ge; 60%).</p>
          <div style="display:flex;gap:10px;flex-wrap:wrap;">
            <button class="btn btn-primary" onclick="navigateTo('AI Matches')">View AI Matches</button>
            ${res.top_match_id ? `<button class="btn btn-secondary" onclick="navigateTo('Ownership Verification',{activeMatchId:${res.top_match_id}})">Go to Verification</button>` : ""}
          </div>
        </div>
      `;
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false; btn.textContent = isFound ? "Submit Found Report" : "Submit Lost Report";
    }
  });
}

async function renderAllReports(main) {
  const params = new URLSearchParams({ page: state.reportsPage, page_size: 12 });
  if (state.searchQuery) params.set("q", state.searchQuery);
  const res = await api(`/api/reports?${params.toString()}`);

  main.innerHTML = `
    <div class="card" style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;">
      <input id="rep-search" class="form-control" style="max-width:260px" placeholder="Filter reports..." value="${esc(state.searchQuery)}" aria-label="Filter reports" />
      <select id="rep-type" class="form-control" style="max-width:140px" aria-label="Filter by type"><option value="">All Types</option><option value="lost">Lost</option><option value="found">Found</option></select>
      <select id="rep-status" class="form-control" style="max-width:150px" aria-label="Filter by status"><option value="">All Statuses</option><option value="open">Open</option><option value="matched">Matched</option><option value="recovered">Recovered</option><option value="review">Review</option></select>
      <button id="rep-apply-btn" class="btn btn-primary">Apply</button>
      <span style="margin-left:auto;font-size:12px;color:var(--text-muted)">Page ${res.page} / ${res.total_pages} (${res.total} total)</span>
    </div>
    <div id="reports-grid" class="grid-3">
      ${res.items.length ? res.items.map((it) => `
        <div class="card" style="margin:0">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
            <div>${statusBadge(it.type)} ${statusBadge(it.status)}</div>
            <span style="font-size:12px;color:var(--text-muted)">#${it.id}</span>
          </div>
          ${it.image_url ? `<img src="${esc(it.image_url)}" alt="${esc(it.category || 'item')}" style="width:100%;height:140px;object-fit:cover;border-radius:10px;margin-bottom:10px"/>` : ""}
          <strong>${esc((it.category || "Item").toUpperCase())} · ${esc(it.brand || "Unknown")}</strong>
          <div style="font-size:12px;color:var(--text-muted);margin:4px 0">📍 ${esc(it.location || "Unknown")} · ${esc(it.timestamp || "")}</div>
          <p style="font-size:13px;color:var(--text-secondary);margin:6px 0 0">${esc((it.description || "").slice(0, 110))}</p>
        </div>
      `).join("") : `<div class="empty-state">No reports match your filters.</div>`}
    </div>
    <div style="display:flex;justify-content:center;gap:12px;margin-top:16px;">
      <button id="prev-page" class="btn btn-secondary" ${res.page <= 1 ? "disabled" : ""}>← Previous</button>
      <button id="next-page" class="btn btn-secondary" ${res.page >= res.total_pages ? "disabled" : ""}>Next →</button>
    </div>
  `;

  document.getElementById("rep-apply-btn").onclick = async () => {
    state.searchQuery = document.getElementById("rep-search").value.trim();
    state.reportsPage = 1;
    const p2 = new URLSearchParams({ page: 1, page_size: 12 });
    if (state.searchQuery) p2.set("q", state.searchQuery);
    const t = document.getElementById("rep-type").value;
    const s = document.getElementById("rep-status").value;
    if (t) p2.set("item_type", t);
    if (s) p2.set("status", s);
    const r2 = await api(`/api/reports?${p2.toString()}`);
    document.getElementById("reports-grid").innerHTML = r2.items.length ? r2.items.map((it) => `
      <div class="card" style="margin:0">
        <div>${statusBadge(it.type)} ${statusBadge(it.status)}</div>
        <strong style="display:block;margin-top:8px">${esc((it.category || "Item").toUpperCase())} · ${esc(it.brand || "Unknown")}</strong>
        <div style="font-size:12px;color:var(--text-muted)">📍 ${esc(it.location || "Unknown")}</div>
        <p style="font-size:13px;color:var(--text-secondary)">${esc((it.description || "").slice(0, 110))}</p>
      </div>`).join("") : `<div class="empty-state">No reports found.</div>`;
  };
  document.getElementById("prev-page").onclick = () => { state.reportsPage = Math.max(1, res.page - 1); renderCurrentPage(); };
  document.getElementById("next-page").onclick = () => { state.reportsPage = res.page + 1; renderCurrentPage(); };
}

async function renderMatches(main) {
  const res = await api("/api/matches");
  if (!res.matches.length) {
    main.innerHTML = `<div class="empty-state"><h3>No AI matches yet</h3><p>Submit Lost and Found reports to generate matches.</p></div>`;
    return;
  }
  main.innerHTML = `
    <p style="font-size:12.5px;color:var(--text-muted);margin-top:0">Scores are heuristic indices (35% image, 30% text, 20% location, 15% time), not guaranteed probabilities.</p>
    ${res.matches.map((m) => `
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
          <h3 style="margin:0">Match #${m.id}: Lost #${m.lost_id} ↔ Found #${m.found_id} <span class="badge badge-purple">Heuristic ${m.score.toFixed(1)}%</span></h3>
          ${statusBadge(m.status)}
        </div>
        <div class="progress-track"><div class="progress-fill" style="width:${Math.min(100, m.score)}%"></div></div>
        <div class="grid-2" style="margin:12px 0;">
          <div><strong>Lost Report</strong><p style="font-size:13px">${esc(m.lost_item?.description || "")} (${esc(m.lost_item?.location || "-")})</p></div>
          <div><strong>Found Report</strong><p style="font-size:13px">${esc(m.found_item?.description || "")} (${esc(m.found_item?.location || "-")})</p></div>
        </div>
        <div class="kpi-grid" style="margin-bottom:10px">
          <div class="badge badge-blue">Image (35%): ${m.breakdown.image?.toFixed(1) || 0}</div>
          <div class="badge badge-blue">Text (30%): ${m.breakdown.text?.toFixed(1) || 0}</div>
          <div class="badge badge-blue">Location (20%): ${m.breakdown.location?.toFixed(1) || 0}</div>
          <div class="badge badge-blue">Time (15%): ${m.breakdown.time?.toFixed(1) || 0}</div>
        </div>
        <p style="font-size:13px;background:var(--primary-soft);padding:10px 12px;border-radius:10px;"><strong>Match Explanation:</strong> ${esc(m.reason)}</p>
        <button class="btn btn-primary" ${m.eligible ? "" : "disabled"} onclick="navigateTo('Ownership Verification',{activeMatchId:${m.id}})">Start Verification</button>
      </div>
    `).join("")}
  `;
}

async function renderLocations(main) {
  const res = await api(`/api/locations?zone=${encodeURIComponent(state.selectedZone)}`);
  main.innerHTML = `
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px;">
        <h3 style="margin:0">Campus Zone Proximity Tracker</h3>
        <select id="zone-select" class="form-control" style="max-width:220px" aria-label="Select campus zone">${res.locations.map((l) => `<option value="${esc(l)}" ${l === res.selected_zone ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>
      </div>
      <div class="grid-2">
        <div>
          <h4>Reports at ${esc(res.selected_zone)}</h4>
          ${res.zone_items.length ? res.zone_items.map((it) => `<div style="padding:8px 0;border-bottom:1px solid #F1F5F9">${statusBadge(it.type)} <strong>#${it.id} ${esc(it.category || "item")}</strong><div style="font-size:12px;color:var(--text-muted)">${esc(it.description || "")}</div></div>`).join("") : `<div class="empty-state">No reports at this zone.</div>`}
        </div>
        <div>
          <h4>Walking Distances from ${esc(res.selected_zone)}</h4>
          <table class="saas-table"><thead><tr><th>Zone</th><th>Distance</th><th>Lost</th><th>Found</th></tr></thead>
          <tbody>${res.distances.map((d) => `<tr><td>${esc(d.zone)}</td><td>${d.distance_m} m</td><td>${d.lost}</td><td>${d.found}</td></tr>`).join("")}</tbody></table>
        </div>
      </div>
    </div>
  `;
  document.getElementById("zone-select").onchange = (e) => { state.selectedZone = e.target.value; renderCurrentPage(); };
}

async function renderVerification(main) {
  const matchesRes = await api("/api/matches?filter_mode=eligible");
  const eligible = matchesRes.matches;
  if (!eligible.length) {
    main.innerHTML = `<div class="empty-state"><h3>No matches ready for verification</h3><p>A match needs at least 60% heuristic similarity.</p></div>`;
    return;
  }
  const matchId = state.activeMatchId && eligible.some((m) => m.id === state.activeMatchId) ? state.activeMatchId : eligible[0].id;
  state.activeMatchId = matchId;
  const v = await api(`/api/verification/${matchId}`);
  const req = v.recovery_request;
  const step = req?.status === "recovered" ? 5 : req?.status === "awaiting_handover" ? 4 : (v.verification.attempts > 0 || req?.status === "rejected" ? 3 : 2);

  main.innerHTML = `
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
        <h3 style="margin:0">Ownership Verification &amp; Human Review</h3>
        <select id="verif-match-sel" class="form-control" style="max-width:340px" aria-label="Select match to verify">${eligible.map((m) => `<option value="${m.id}" ${m.id === matchId ? "selected" : ""}>Match #${m.id} (${m.score.toFixed(1)}% · ${m.status})</option>`).join("")}</select>
      </div>
      <div class="stepper">
        ${["1. Match", "2. AI Questions", "3. Human Review", "4. Dual Handover", "5. Recovered"].map((lbl, idx) => `<div class="step-pill ${idx + 1 < step ? "done" : idx + 1 === step ? "active" : ""}">${lbl}</div>`).join("")}
      </div>

      ${req?.status === "recovered" ? `<div class="badge badge-green" style="padding:12px 16px;font-size:14px">✓ Recovery Complete — Human-approved and confirmed by both Finder and Owner!</div>` :
        req?.status === "rejected" ? `<div class="badge badge-red" style="padding:12px 16px;font-size:14px">✕ Claim rejected during human review.</div>` :
        req?.status === "awaiting_handover" ? `
          <div class="card" style="background:var(--primary-soft);border-color:var(--primary)">
            <strong>Human Review Approved — Awaiting Dual Confirmation</strong>
            <p style="font-size:13px">Pickup: ${esc(req.pickup_location)} · ${esc(req.pickup_slot)}</p>
            <div style="display:flex;gap:10px;flex-wrap:wrap;">
              <button id="confirm-finder-btn" class="btn btn-primary" ${req.finder_confirmed ? "disabled" : ""}>${req.finder_confirmed ? "Finder Confirmed ✓" : "Confirm Finder Handover"}</button>
              <button id="confirm-owner-btn" class="btn btn-primary" ${req.owner_confirmed ? "disabled" : ""}>${req.owner_confirmed ? "Owner Confirmed ✓" : "Confirm Owner Receipt"}</button>
            </div>
          </div>
        ` : `
          <form id="verif-answers-form">
            <p style="font-size:12.5px;color:var(--text-muted)">Attempts used: ${v.verification.attempts} / ${v.verification.max_attempts}. AI scores answers as advisory evidence for human review.</p>
            ${v.questions.map((q, i) => `<div class="form-group"><label class="form-label">Q${i + 1}: ${esc(q)}</label><input class="form-control verif-ans" required placeholder="Enter owner-only detail..."/></div>`).join("")}
            <button type="submit" class="btn btn-primary" ${v.verification.attempts >= v.verification.max_attempts ? "disabled" : ""}>Submit Answers for Human Review</button>
          </form>
        `}

      ${v.verification.answers?.length && req?.status !== "awaiting_handover" && req?.status !== "recovered" && req?.status !== "rejected" ? `
        <div class="card" style="margin-top:16px;background:#F8FAFC">
          <h4 style="margin-top:0">Human Review Panel <span class="badge badge-purple">Advisory: ${esc(v.verification.ai_recommendation || "pending")} (${Math.round((v.verification.confidence || 0) * 100)}%)</span></h4>
          ${v.questions.map((q, i) => `<p style="font-size:13px"><strong>Q${i + 1}:</strong> ${esc(q)}<br/><em>Answer:</em> ${esc(v.verification.answers[i] || "-")}</p>`).join("")}
          ${v.verification.hidden_detail_reference ? `<p style="font-size:13px"><strong>Secret Reference:</strong> ${esc(v.verification.hidden_detail_reference)}</p>` : ""}
          <div class="form-group"><label class="form-label">Reviewer Notes</label><input id="rev-notes" class="form-control" placeholder="Approve or reject notes..."/></div>
          <div style="display:flex;gap:10px;"><button id="rev-approve" class="btn btn-primary">Approve &amp; Initiate Recovery</button><button id="rev-reject" class="btn btn-secondary">Reject Claim</button></div>
        </div>
      ` : ""}
    </div>
  `;

  document.getElementById("verif-match-sel").onchange = (e) => { state.activeMatchId = Number(e.target.value); renderCurrentPage(); };
  document.getElementById("verif-answers-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const answers = [...document.querySelectorAll(".verif-ans")].map((i) => i.value.trim());
    try {
      await api(`/api/verification/${matchId}/answers`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ answers }) });
      toast("Answers submitted for human review!");
      renderCurrentPage();
    } catch (err) { toast(err.message, true); }
  });
  document.getElementById("rev-approve")?.addEventListener("click", async () => {
    try {
      await api(`/api/verification/${matchId}/review`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ decision: "approved", review_notes: document.getElementById("rev-notes").value }) });
      toast("Approved & recovery initiated!");
      renderCurrentPage();
    } catch (err) { toast(err.message, true); }
  });
  document.getElementById("rev-reject")?.addEventListener("click", async () => {
    try {
      await api(`/api/verification/${matchId}/review`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ decision: "rejected", review_notes: document.getElementById("rev-notes").value }) });
      toast("Claim rejected.");
      renderCurrentPage();
    } catch (err) { toast(err.message, true); }
  });
  document.getElementById("confirm-finder-btn")?.addEventListener("click", async () => {
    try { await api(`/api/verification/${matchId}/confirm-finder`, { method: "POST" }); toast("Finder handover confirmed!"); renderCurrentPage(); }
    catch (err) { toast(err.message, true); }
  });
  document.getElementById("confirm-owner-btn")?.addEventListener("click", async () => {
    try { await api(`/api/verification/${matchId}/confirm-owner`, { method: "POST" }); toast("Owner receipt confirmed!"); renderCurrentPage(); }
    catch (err) { toast(err.message, true); }
  });
}

async function renderNotifications(main) {
  const res = await api("/api/notifications");
  if (!res.notifications.length) {
    main.innerHTML = `<div class="empty-state"><h3>Inbox is empty</h3><p>Notifications for your active role/email appear here.</p></div>`;
    return;
  }
  main.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
      <span style="font-size:13px;color:var(--text-muted)">Showing ${res.notifications.length} notification(s)</span>
      <button id="mark-read-btn" class="btn btn-secondary">Mark all read</button>
    </div>
    ${res.notifications.map((n) => `
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;"><strong>${esc(n.subject)}</strong><span style="font-size:12px;color:var(--text-muted)">${esc(n.created_at)}</span></div>
        <div style="font-size:12.5px;color:var(--text-muted);margin:4px 0 8px">To: <code>${esc(n.to_email)}</code></div>
        <pre style="white-space:pre-wrap;font-family:inherit;font-size:13px;margin:0">${esc(n.body)}</pre>
      </div>
    `).join("")}
  `;
  document.getElementById("mark-read-btn").onclick = () => {
    res.notifications.forEach((n) => state.readNotifs.add(n.id));
    localStorage.setItem("lfd_read_notifs", JSON.stringify([...state.readNotifs]));
    refreshUnreadBadge();
    toast("All notifications marked read.");
  };
}

async function renderRecoveryHistory(main) {
  const res = await api("/api/recovery-history");
  main.innerHTML = `
    <div class="card">
      <h3 style="margin-top:0">Recovery &amp; Case History</h3>
      ${res.history.length ? `<div class="table-wrap"><table class="saas-table"><thead><tr><th>Match</th><th>Item</th><th>Location</th><th>Review</th><th>Finder</th><th>Owner</th><th>Status</th></tr></thead>
      <tbody>${res.history.map((r) => `<tr><td>#${r.match_id}</td><td>${esc(r.item)}</td><td>${esc(r.location)}</td><td>${esc(r.review_status)}</td><td>${r.finder_confirmed ? "Yes" : "No"}</td><td>${r.owner_confirmed ? "Yes" : "No"}</td><td>${statusBadge(r.status)}</td></tr>`).join("")}</tbody></table></div>` : `<div class="empty-state">No recovery cases yet.</div>`}
    </div>
    <div class="card">
      <h3 style="margin-top:0">Agent Execution Timeline</h3>
      <div class="timeline">${res.logs.slice(-20).reverse().map((l) => `<div class="timeline-item" style="border-left-color:var(--primary)"><strong>${esc(l.step)}</strong> ${statusBadge(l.status)}<div style="font-size:13px;margin-top:4px">${esc(l.detail)}</div><div style="font-size:11px;color:var(--text-muted)">${esc(l.created_at)}</div></div>`).join("")}</div>
    </div>
  `;
}

async function renderSettings(main) {
  const s = await api("/api/settings");
  main.innerHTML = `
    <div class="grid-2">
      <div class="card">
        <h3 style="margin-top:0">User Profile &amp; Active Role</h3>
        <form id="settings-form">
          <div class="form-group"><label class="form-label">Display Name</label><input id="set-name" class="form-control" value="${esc(state.profile.name)}"/></div>
          <div class="form-group"><label class="form-label">Email Address</label><input id="set-email" type="email" class="form-control" value="${esc(state.profile.email)}"/></div>
          <div class="form-group"><label class="form-label">Active Role</label><select id="set-role" class="form-control">${USER_ROLES.map((r) => `<option value="${esc(r)}" ${r === state.profile.role ? "selected" : ""}>${esc(r)}</option>`).join("")}</select></div>
          <button type="submit" class="btn btn-primary">Save Profile</button>
        </form>
      </div>
      <div class="card">
        <h3 style="margin-top:0">AI &amp; Matching Engine</h3>
        <p>${s.gemini_configured ? `<span class="badge badge-green">✓ Gemini API Connected</span>` : `<span class="badge badge-amber">! Local Deterministic Fallback</span>`}</p>
        <p style="font-size:13px">Weights: 35% Image · 30% Text · 20% Location · 15% Time</p>
        <p style="font-size:13px">Threshold: ${s.score_threshold}% · Human Review: Required · Max Attempts: ${s.max_attempts}</p>
        <div style="display:flex;gap:10px;margin-top:16px;flex-wrap:wrap;">
          <button id="load-demo-btn" class="btn btn-primary">Load Demo Data (12 Items)</button>
          <button id="reset-db-btn" class="btn btn-secondary">Reset Database</button>
        </div>
      </div>
    </div>
  `;
  document.getElementById("settings-form").onsubmit = (e) => {
    e.preventDefault();
    state.profile = {
      name: document.getElementById("set-name").value.trim() || "Alex Mercer",
      email: document.getElementById("set-email").value.trim() || "alex.mercer@campus.edu",
      role: document.getElementById("set-role").value,
    };
    localStorage.setItem("lfd_profile", JSON.stringify(state.profile));
    syncProfileUI();
    toast("Profile saved!");
  };
  document.getElementById("load-demo-btn").onclick = () => openConfirmModal(
    "Load Demo Dataset?",
    "This replaces current records with 12 curated demo items (6 lost, 6 found, 3 matching pairs).",
    async () => { await api("/api/demo/load", { method: "POST" }); toast("Demo data loaded!"); navigateTo("Dashboard"); }
  );
  document.getElementById("reset-db-btn").onclick = () => openConfirmModal(
    "Reset Entire Database?",
    "This permanently deletes all items, matches, verifications, notifications, and logs.",
    async () => { await api("/api/demo/reset", { method: "POST" }); toast("Database cleared."); navigateTo("Dashboard"); }
  );
}

// Init
document.getElementById("sidebar-collapse-btn").onclick = () => document.getElementById("app-shell").classList.toggle("collapsed");
document.getElementById("mobile-menu-btn").onclick = () => {
  document.getElementById("sidebar").classList.add("open");
  document.getElementById("sidebar-backdrop").hidden = false;
};
document.getElementById("sidebar-backdrop").onclick = () => {
  document.getElementById("sidebar").classList.remove("open");
  document.getElementById("sidebar-backdrop").hidden = true;
};
document.getElementById("global-search-form").onsubmit = (e) => {
  e.preventDefault();
  navigateTo("All Reports", { searchQuery: document.getElementById("global-search-input").value.trim(), reportsPage: 1 });
};
document.getElementById("topbar-bell-btn").onclick = () => navigateTo("Notifications");
document.getElementById("profile-menu-btn").onclick = () => {
  const dd = document.getElementById("profile-dropdown");
  dd.hidden = !dd.hidden;
};
document.querySelectorAll("#profile-dropdown .dropdown-item").forEach((btn) => {
  btn.onclick = () => { document.getElementById("profile-dropdown").hidden = true; navigateTo(btn.dataset.nav); };
});

syncProfileUI();
renderSidebar();
renderCurrentPage();
