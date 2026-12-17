/* Extended Overview: API-grounded fictional preview, no stored customer analytics. */
(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const create = (tag, className, value) => {
    const e = document.createElement(tag);
    if (className) e.className = className;
    if (value !== undefined) e.textContent = String(value);
    return e;
  };
  let activeReview = null;
  let currentPreview = null;
  let previewSource = "fictional";

  function makeMetric(label, value, note, longValue = false) {
    const item = create("div", "ov-metric");
    item.append(create("span", "", label), create("strong", longValue ? "ov-metric-type" : "", value), create("small", "", note));
    return item;
  }

  function updateMetrics(data) {
    const root = byId("ovMetricGrid");
    root.replaceChildren(
      makeMetric("Matched patterns", data.findings.length, "Configured rule categories"),
      makeMetric("High-priority flags", data.counts.High, "Potentially significant text matches"),
      makeMetric("Text segments scanned", data.segments, "Split for pattern screening"),
      makeMetric("Likely agreement type", data.contract_type || "Unclassified", "Heuristic classification", true)
    );
  }

  function updateSeverity(data) {
    const track = byId("ovSeverityTrack");
    const legend = byId("ovSeverityLegend");
    const total = data.findings.length;
    track.replaceChildren();
    legend.replaceChildren();
    for (const severity of ["High", "Medium", "Low"]) {
      const count = Number(data.counts[severity] || 0);
      if (count > 0) {
        const part = create("div", "ov-severity-part ov-severity-" + severity.toLowerCase());
        part.style.width = (count / total * 100) + "%";
        track.append(part);
      }
      const item = create("span", "ov-legend-item");
      item.append(create("i", "ov-dot ov-dot-" + severity.toLowerCase()), create("span", "", severity + ": " + count));
      legend.append(item);
    }
    track.setAttribute("aria-label", total ? "Pattern categories: " + ["High","Medium","Low"].map(x => x + " " + data.counts[x]).join(", ") : "No rule categories matched; this does not mean the contract is safe");
    if (!total) track.append(create("div", "ov-empty-track"));
  }

  function updatePriority(data) {
    const root = byId("ovPriorityQueue");
    root.replaceChildren();
    for (const finding of data.findings.slice(0, 4)) {
      const item = create("button", "ov-priority-item");
      item.type = "button";
      item.append(
        create("span", "ov-priority-indicator ov-priority-" + finding.severity.toLowerCase()),
        create("span", "ov-priority-body"),
        create("span", "ov-priority-arrow", "↗")
      );
      item.children[1].append(create("strong", "", finding.title), create("small", "", finding.category + " · " + finding.severity + " priority"));
      item.onclick = () => openSection("risk");
      root.append(item);
    }
    if (!data.findings.length) root.append(create("p", "ov-note", "No configured rules matched. Manual legal review remains necessary."));
  }

  function updateCommercial(data) {
    const root = byId("ovCommercialTerms");
    root.replaceChildren();
    const fields = [
      ["Monetary amounts", (data.financials.amounts || []).map(x => "₹" + x).slice(0, 2)],
      ["Percentage terms", (data.financials.percentages || []).slice(0, 2)],
      ["Time periods", (data.financials.periods || []).slice(0, 2)]
    ];
    for (const [label, values] of fields) {
      const line = create("div", "ov-commercial-item");
      line.append(create("span", "", label), create("strong", "", values.join(", ") || "Not detected"));
      root.append(line);
    }
  }

  function display(data, source) {
    currentPreview = data;
    previewSource = source;
    byId("ovDataLabel").textContent = source === "fictional" ? "FICTIONAL SAMPLE" : "CURRENT SESSION REVIEW";
    byId("ov-demo-title").textContent = source === "fictional" ? "A clearer view of every clause." : "Your contract, made clearer.";
    updateMetrics(data);
    updateSeverity(data);
    updatePriority(data);
    updateCommercial(data);
  }

  function navigate(target) {
    // Trigger the existing navigation button so the video controller also
    // pauses/resumes the cinematic banner when switching sections.
    const button = document.querySelector('.nav[data-page="' + target + '"]');
    if (button) button.click();
    else nav(target);
  }

  async function openSection(target, focusChecklist = false) {
    if (target === "analyze" && !focusChecklist) { navigate("analyze"); return; }
    if (target === "compare") { navigate("compare"); return; }
    if (!activeReview) {
      await demo(); // Reuse the existing sample workflow; no separate or invented results.
      if (!activeReview) return;
    }
    navigate(target);
    if (focusChecklist) {
      const checklist = byId("reviewChecklist");
      if (checklist) checklist.scrollIntoView({behavior: "smooth", block: "start"});
    }
  }

  window.addEventListener("contractiq:analysis", event => {
    activeReview = event.detail;
    display(event.detail, (event.detail.invoiceDemo || event.detail.filename === "Fictional Vendor Agreement") ? "fictional" : "session");
  });

  byId("ovOpenSample").onclick = () => openSection("risk");
  byId("ovOpenRisk").onclick = () => openSection("risk");
  byId("ovOpenFinance").onclick = () => openSection("finance");
  byId("ovTryChecklist").onclick = () => openSection("analyze", true);
  byId("ovExploreCompare").onclick = () => openSection("compare");
  document.querySelectorAll("[data-ov-target]").forEach(b => b.onclick = () => openSection(b.dataset.ovTarget));

  fetch("/api/sample", {cache: "no-store"}).then(async response => {
    if (!response.ok) throw Error("Sample unavailable");
    const data = await response.json();
    if (!activeReview) display(data, "fictional");
  }).catch(() => {
    if (!currentPreview) {
      const root = byId("ovMetricGrid");
      root.replaceChildren(create("p", "ov-note", "Demo preview is temporarily unavailable. Use Explore sample analysis to retry."));
      byId("ovPriorityQueue").replaceChildren(create("p", "ov-note", "Demo data unavailable."));
      byId("ovCommercialTerms").replaceChildren(create("p", "ov-note", "Demo data unavailable."));
    }
  });
})();