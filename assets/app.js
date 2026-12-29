/* Modular client-side controller for the Autonomous RFx Normalization Engine. */
window.RFxApp = (function () {
  "use strict";

  const { MASTER_SKUS, VENDORS, ARTIFACTS, FX_USD_INR, generateNormalizedData } = window.RFxData;

  let matrixData = [];
  let spendChart = null;
  let toastTimer = null;

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatINR(val) {
    return "₹" + Math.round(val).toLocaleString("en-IN");
  }

  function showToast(message) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = message;
    el.classList.add("visible");
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("visible"), 2600);
  }

  function populateCategories() {
    const sel = document.getElementById("cat-filter");
    if (!sel) return;
    const cats = Array.from(new Set(MASTER_SKUS.map((s) => s.category))).sort();
    sel.innerHTML = `<option value="ALL">All Categories</option>` +
      cats.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
  }

  function renderArtifacts() {
    const grid = document.getElementById("artifact-grid");
    if (!grid) return;
    grid.innerHTML = ARTIFACTS.map((item) => `
      <div class="artifact-card">
        <div>
          <div class="artifact-head">
            <div>
              <div class="artifact-name">${escapeHtml(item.title)}</div>
              <div class="artifact-file">${escapeHtml(item.file)}</div>
            </div>
            <span class="chip ${escapeHtml(item.chip)}">${escapeHtml(item.tag)}</span>
          </div>
          <p class="artifact-desc" style="margin-top:6px;">${escapeHtml(item.desc)}</p>
        </div>
        <button class="btn btn-secondary btn-sm" type="button" data-download="${escapeHtml(item.file)}">
          Download Spec
        </button>
      </div>
    `).join("");

    grid.querySelectorAll("[data-download]").forEach((btn) => {
      btn.addEventListener("click", () => downloadMockFile(btn.getAttribute("data-download")));
    });
  }

  function renderMatrixTable() {
    const tbody = document.getElementById("matrix-tbody");
    const countEl = document.getElementById("matrix-count");
    if (!tbody) return;

    const filterText = (document.getElementById("sku-filter")?.value || "").trim().toLowerCase();
    const cat = document.getElementById("cat-filter")?.value || "ALL";

    const filtered = matrixData.filter((row) => {
      const catOk = cat === "ALL" || row.category === cat;
      const textOk =
        !filterText ||
        row.sku.toLowerCase().includes(filterText) ||
        row.name.toLowerCase().includes(filterText) ||
        row.category.toLowerCase().includes(filterText);
      return catOk && textOk;
    });

    if (countEl) {
      countEl.textContent = `${filtered.length} / ${matrixData.length} SKUs`;
    }

    tbody.innerHTML = filtered.map((row) => {
      const v5Cell = row.v5 !== null
        ? `₹${row.v5.toFixed(2)} <span class="muted mono" style="font-size:0.68rem;">($${row.v5_usd.toFixed(2)})</span>`
        : `<span class="chip chip-coral">OOS</span>`;

      return `
        <tr>
          <td><span class="badge-sku">${escapeHtml(row.sku)}</span></td>
          <td class="td-name">${escapeHtml(row.name)}</td>
          <td class="muted">${escapeHtml(row.uom)}</td>
          <td class="mono">${row.vol}</td>
          <td class="muted mono">₹${row.baseline.toFixed(2)}</td>
          <td class="mono ${row.l1_vendor === "v1" ? "cell-l1" : ""}">₹${row.v1.toFixed(2)}</td>
          <td class="mono ${row.l1_vendor === "v2" ? "cell-l1" : ""}">₹${row.v2.toFixed(2)}</td>
          <td class="mono ${row.l1_vendor === "v3" ? "cell-l1" : ""}">₹${row.v3.toFixed(2)}</td>
          <td class="mono ${row.l1_vendor === "v4" ? "cell-l1" : ""}">₹${row.v4.toFixed(2)}</td>
          <td class="mono ${row.l1_vendor === "v5" ? "cell-l1" : ""}">${v5Cell}</td>
          <td><span class="chip chip-teal">₹${row.l1_rate.toFixed(2)} · ${escapeHtml(VENDORS[row.l1_vendor].short)}</span></td>
          <td><button class="btn btn-secondary btn-sm" type="button" data-audit="${escapeHtml(row.sku)}">Proof</button></td>
        </tr>
      `;
    }).join("");

    tbody.querySelectorAll("[data-audit]").forEach((btn) => {
      btn.addEventListener("click", () => openAuditModal(btn.getAttribute("data-audit")));
    });
  }

  function updateKPIs() {
    const totalBaseline = matrixData.reduce((acc, r) => acc + r.baseline * r.vol, 0);
    const totalUnits = matrixData.reduce((acc, r) => acc + r.vol, 0);
    const totalL1 = matrixData.reduce((acc, r) => acc + r.l1_rate * r.vol, 0);
    const v2Gross = matrixData.reduce((acc, r) => acc + r.v2 * r.vol, 0);
    const v2Disc = totalUnits > 1500 ? v2Gross * 0.05 : 0;
    const v2Net = v2Gross - v2Disc;
    const netSavings = totalBaseline - totalL1;
    const pctSavings = totalBaseline > 0 ? ((netSavings / totalBaseline) * 100).toFixed(1) : "0.0";

    document.getElementById("kpi-baseline").textContent = formatINR(totalBaseline);
    document.getElementById("kpi-units").textContent = `${totalUnits.toLocaleString("en-IN")} total units/kg/m`;
    document.getElementById("kpi-single-l1").textContent = formatINR(v2Net);
    document.getElementById("kpi-single-sub").textContent = `Beta net after ${v2Disc > 0 ? "5% disc" : "no disc"}`;
    document.getElementById("kpi-split-opt").textContent = formatINR(totalL1);
    document.getElementById("kpi-savings-chip").textContent = `${pctSavings}% saved`;
    document.getElementById("kpi-savings-sub").textContent = `Net savings ${formatINR(netSavings)}`;
  }

  function updateOptimization() {
    const maxAllocEl = document.getElementById("slider-max-alloc");
    const minItemsEl = document.getElementById("slider-min-items");
    const includeFootnote = document.getElementById("chk-footnote")?.checked ?? true;

    const maxAlloc = parseInt(maxAllocEl?.value || "80", 10);
    const minItems = parseInt(minItemsEl?.value || "5", 10);

    document.getElementById("val-max-alloc").textContent = `${maxAlloc}%`;
    document.getElementById("val-min-items").textContent = `${minItems} SKUs`;

    const vendorSpend = { v1: 0, v2: 0, v3: 0, v4: 0, v5: 0 };
    const vendorLines = { v1: 0, v2: 0, v3: 0, v4: 0, v5: 0 };
    let v2DiscountSaving = 0;

    matrixData.forEach((row) => {
      const chosen = row.l1_vendor;
      let rate = row.l1_rate;
      if (includeFootnote && chosen === "v2") {
        v2DiscountSaving += rate * 0.05 * row.vol;
        rate *= 0.95;
      }
      vendorSpend[chosen] += rate * row.vol;
      vendorLines[chosen] += 1;
    });

    const totalSpend = Object.values(vendorSpend).reduce((a, b) => a + b, 0) || 1;
    const summaryEl = document.getElementById("opt-recommendation");
    summaryEl.innerHTML = Object.keys(VENDORS)
      .map((k) => {
        const share = Math.round((vendorSpend[k] / totalSpend) * 100);
        return `<div><strong>${escapeHtml(VENDORS[k].short)}:</strong> ${vendorLines[k]} SKUs &middot; ${formatINR(vendorSpend[k])} (${share}%)</div>`;
      })
      .join("") +
      (includeFootnote
        ? `<div style="margin-top:8px;color:#187574;font-weight:500;">5% Vendor 2 footnote active — saves ${formatINR(v2DiscountSaving)} extra.</div>`
        : `<div style="margin-top:8px;color:#6B6F7E;">Vendor 2 5% footnote excluded from this run.</div>`);

    renderSpendChart(vendorSpend);
  }

  function renderSpendChart(vendorSpend) {
    const canvas = document.getElementById("spendChart");
    if (!canvas || typeof Chart === "undefined") return;
    if (spendChart) spendChart.destroy();

    spendChart = new Chart(canvas.getContext("2d"), {
      type: "doughnut",
      data: {
        labels: Object.keys(VENDORS).map((k) => VENDORS[k].short),
        datasets: [
          {
            data: Object.keys(VENDORS).map((k) => Math.round(vendorSpend[k])),
            backgroundColor: ["#1C1C1E", "#4262FF", "#00B473", "#FFD02F", "#FF9999"],
            borderColor: "#FFFFFF",
            borderWidth: 2
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        cutout: "58%",
        plugins: {
          legend: {
            position: "bottom",
            labels: {
              color: "#555A6A",
              font: { family: "Inter", size: 12 },
              boxWidth: 12,
              padding: 12
            }
          }
        }
      }
    });
  }

  function switchTab(tabId, triggerBtn) {
    document.querySelectorAll(".tab-btn").forEach((btn) => btn.classList.remove("active"));
    document.querySelectorAll(".view-panel").forEach((panel) => panel.classList.remove("active"));
    if (triggerBtn) triggerBtn.classList.add("active");
    document.getElementById(tabId)?.classList.add("active");
    if (tabId === "tab-optimizer") {
      setTimeout(updateOptimization, 40);
    }
  }

  function openModal(id) {
    document.getElementById(id)?.classList.add("active");
  }

  function closeModal(id) {
    document.getElementById(id)?.classList.remove("active");
  }

  function openAuditModal(skuCode) {
    const item = matrixData.find((x) => x.sku === skuCode);
    if (!item) return;

    document.getElementById("modal-sku-badge").textContent = item.sku;
    const body = document.getElementById("modal-body-content");
    const v5Trace = item.v5 !== null
      ? `Quoted $${item.v5_usd.toFixed(2)} &times; ${FX_USD_INR.toFixed(2)} = <strong>₹${item.v5.toFixed(2)}</strong>`
      : `<span style="color:#600000;font-weight:600;">OUT OF STOCK — Unquoted in email</span>`;

    body.innerHTML = `
      <div class="summary-box">
        <div style="font-weight:600;color:#050038;font-size:0.92rem;">${escapeHtml(item.name)}</div>
        <div class="muted" style="margin-top:2px;">
          Category: <strong>${escapeHtml(item.category)}</strong> &middot;
          UOM: <strong>${escapeHtml(item.uom)}</strong> &middot;
          Qty: <strong>${item.vol}</strong> &middot;
          Baseline: <strong>₹${item.baseline.toFixed(2)}</strong>
        </div>
      </div>

      <div class="proof-list">
        <div class="proof-item">
          <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
            <strong>Vendor 1 · Excel</strong>
            <span class="chip chip-teal">99%</span>
          </div>
          Rate: <strong>₹${item.v1.toFixed(2)}</strong><br/>
          <span class="muted">Custom headers normalized; excludes 18% GST.</span>
        </div>
        <div class="proof-item">
          <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
            <strong>Vendor 2 · PDF</strong>
            <span class="chip chip-teal">98%</span>
          </div>
          Rate: <strong>₹${item.v2.toFixed(2)}</strong><br/>
          <span class="muted">Vector table; eligible for 5% PO footnote (&gt;1,500 qty).</span>
        </div>
        <div class="proof-item">
          <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
            <strong>Vendor 3 · Word</strong>
            <span class="chip chip-teal">96%</span>
          </div>
          Rate: <strong>₹${item.v3.toFixed(2)}</strong><br/>
          <span class="muted">Prose SLA: 100% warranty, 3% freight extra.</span>
        </div>
        <div class="proof-item">
          <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
            <strong>Vendor 4 · Photos</strong>
            <span class="chip chip-yellow">94%</span>
          </div>
          Rate: <strong>₹${item.v4.toFixed(2)}</strong><br/>
          <span class="muted">2-part angled rate card; perspective unwarped.</span>
        </div>
        <div class="proof-item ${item.v5 === null ? "oos" : ""}" style="grid-column:1 / -1;">
          <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
            <strong>Vendor 5 · USD Email</strong>
            <span class="chip ${item.v5 === null ? "chip-coral" : "chip-orange"}">${item.v5 === null ? "OOS" : "FX"}</span>
          </div>
          ${v5Trace}
        </div>
      </div>
    `;

    openModal("audit-modal");
  }

  function exportCSV() {
    const header = "SKU,Description,Category,UOM,Volume,Baseline (INR),Vendor 1,Vendor 2,Vendor 3,Vendor 4,Vendor 5,L1 Vendor,L1 Rate (INR)\n";
    const rows = matrixData.map((r) => [
      `"${r.sku}"`,
      `"${r.name.replace(/"/g, '""')}"`,
      `"${r.category}"`,
      `"${r.uom}"`,
      r.vol,
      r.baseline,
      r.v1,
      r.v2,
      r.v3,
      r.v4,
      r.v5 ?? "OOS",
      `"${VENDORS[r.l1_vendor].name}"`,
      r.l1_rate
    ].join(","));

    const blob = new Blob([header + rows.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `RFx_Normalized_Matrix_${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    showToast("Exported normalized matrix CSV");
  }

  function downloadMockFile(filename) {
    const content = `Autonomous RFx Engine Artifact: ${filename}\nGenerated: ${new Date().toISOString()}\nCatalog: 30 Packaging SKUs\n`;
    const blob = new Blob([content], { type: "text/plain;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    showToast(`Downloaded ${filename}`);
  }

  function sendCopilotQuery(preset) {
    const input = document.getElementById("copilot-input");
    const query = (preset ?? input?.value ?? "").trim();
    if (!query) return;

    const chat = document.getElementById("chat-messages");
    const userBubble = document.createElement("div");
    userBubble.className = "chat-bubble user";
    userBubble.textContent = query;
    chat.appendChild(userBubble);
    if (input && !preset) input.value = "";
    chat.scrollTop = chat.scrollHeight;

    const botBubble = document.createElement("div");
    botBubble.className = "chat-bubble assistant";
    botBubble.textContent = "Analyzing normalized matrix...";
    chat.appendChild(botBubble);
    chat.scrollTop = chat.scrollHeight;

    setTimeout(() => {
      const q = query.toLowerCase();
      const totalBaseline = matrixData.reduce((a, r) => a + r.baseline * r.vol, 0);
      const totalUnits = matrixData.reduce((a, r) => a + r.vol, 0);
      const totalL1 = matrixData.reduce((a, r) => a + r.l1_rate * r.vol, 0);
      const v2Gross = matrixData.reduce((a, r) => a + r.v2 * r.vol, 0);
      const v2Disc = totalUnits > 1500 ? v2Gross * 0.05 : 0;
      const oosRows = matrixData.filter((r) => r.v5 === null);

      let html = "";
      if (q.includes("footnote") || q.includes("vendor 2") || q.includes("discount")) {
        html = `<strong>Vendor 2 Volume Footnote:</strong><br/>Total volume is <strong>${totalUnits.toLocaleString("en-IN")}</strong> units/kg/m (&gt;1,500 threshold). The 5% discount reduces Beta Box's single-vendor total by <strong>${formatINR(v2Disc)}</strong> (net ${formatINR(v2Gross - v2Disc)}).`;
      } else if (q.includes("stock") || q.includes("oos") || q.includes("vendor 5")) {
        html = `<strong>Vendor 5 OOS &amp; FX Summary:</strong><br/>USD quotes normalized at ₹${FX_USD_INR.toFixed(2)}/USD. Missing (${oosRows.length} SKUs):<br/>` +
          oosRows.map((r) => `&bull; <code>${escapeHtml(r.sku)}</code>: ${escapeHtml(r.name)}`).join("<br/>");
      } else if (q.includes("split") || q.includes("save") || q.includes("optimal")) {
        const saved = totalBaseline - totalL1;
        const pct = ((saved / totalBaseline) * 100).toFixed(1);
        html = `<strong>Split-Award Result:</strong><br/>Baseline: ${formatINR(totalBaseline)} &middot; Pure L1 Split: <strong>${formatINR(totalL1)}</strong> (saves <strong>${formatINR(saved)} / ${pct}%</strong>).`;
      } else {
        const winCounts = {};
        matrixData.forEach((r) => {
          const name = VENDORS[r.l1_vendor].short;
          winCounts[name] = (winCounts[name] || 0) + 1;
        });
        const breakdown = Object.entries(winCounts)
          .sort((a, b) => b[1] - a[1])
          .map(([k, v]) => `${escapeHtml(k)}: ${v} SKUs`)
          .join(" &middot; ");
        html = `<strong>Portfolio Summary (${matrixData.length} SKUs, ${totalUnits.toLocaleString("en-IN")} units):</strong><br/>L1 wins: ${breakdown}. Click <em>Proof</em> on any row for verbatim audit traces.`;
      }

      botBubble.innerHTML = html;
      chat.scrollTop = chat.scrollHeight;
    }, 280);
  }

  function reshuffle() {
    matrixData = generateNormalizedData();
    renderMatrixTable();
    updateKPIs();
    updateOptimization();
    showToast("Market noise refreshed — KPIs and allocations updated");
  }

  function bindEvents() {
    // Clear ephemeral API key on every load
    const keyInput = document.getElementById("ai-api-key");
    if (keyInput) keyInput.value = "";

    document.getElementById("btn-guide")?.addEventListener("click", () => openModal("guide-modal"));
    document.getElementById("btn-recalc")?.addEventListener("click", reshuffle);
    document.getElementById("btn-export")?.addEventListener("click", exportCSV);
    document.getElementById("sku-filter")?.addEventListener("input", renderMatrixTable);
    document.getElementById("cat-filter")?.addEventListener("change", renderMatrixTable);
    document.getElementById("slider-max-alloc")?.addEventListener("input", updateOptimization);
    document.getElementById("slider-min-items")?.addEventListener("input", updateOptimization);
    document.getElementById("chk-footnote")?.addEventListener("change", updateOptimization);
    document.getElementById("btn-send-chat")?.addEventListener("click", () => sendCopilotQuery());
    document.getElementById("copilot-input")?.addEventListener("keydown", (e) => {
      if (e.key === "Enter") sendCopilotQuery();
    });

    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab, btn));
    });

    document.querySelectorAll("[data-preset]").forEach((btn) => {
      btn.addEventListener("click", () => sendCopilotQuery(btn.dataset.preset));
    });

    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
    });

    document.querySelectorAll(".modal-overlay").forEach((overlay) => {
      overlay.addEventListener("click", (e) => {
        if (e.target === overlay) overlay.classList.remove("active");
      });
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        document.querySelectorAll(".modal-overlay.active").forEach((m) => m.classList.remove("active"));
      }
    });
  }

  function init() {
    populateCategories();
    renderArtifacts();
    bindEvents();
    matrixData = generateNormalizedData();
    renderMatrixTable();
    updateKPIs();
    updateOptimization();
  }

  return { init };
})();

window.addEventListener("DOMContentLoaded", () => window.RFxApp.init());
