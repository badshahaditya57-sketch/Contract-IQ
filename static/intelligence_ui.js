/* Optional OCR, official section lookup, and consent-gated AI explanations.
   This file augments the existing workspace; it does not replace navigation. */
(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const add = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  };
  let aiAvailable = false;

  function updateAiButton() {
    el("ciExplain").disabled = !aiAvailable || !el("ciAiConsent").checked ||
      el("ciAiExcerpt").value.trim().length < 15;
  }
  el("ciAiConsent").addEventListener("change", updateAiButton);
  el("ciAiExcerpt").addEventListener("input", updateAiButton);

  fetch("/api/capabilities").then(async response => {
    if (!response.ok) throw Error("Capabilities unavailable");
    const caps = await response.json();
    el("ciOcrAvailability").textContent = caps.ocr_runtime_available
      ? "OCR available for scanned English-language PDF pages; verify extracted text."
      : "OCR runtime not installed on this server. Selectable-text files still work.";
    aiAvailable = Boolean(caps.llm_configured);
    el("ciAiAvailability").textContent = aiAvailable
      ? "AI API configured. An excerpt is sent only after you consent and request an explanation."
      : "AI API is not configured on this server. Rule checks and official legal lookup remain available.";
    updateAiButton();
  }).catch(() => {
    aiAvailable = false;
    el("ciOcrAvailability").textContent = "OCR capability status unavailable; scanned documents may fail.";
    el("ciAiAvailability").textContent = "AI availability unknown; rule-based screening remains available.";
    updateAiButton();
  });

  const formatReference = ref => {
    const row = add("div", undefined, "ci-law-entry");
    const link = add("a", "Section " + ref.section + " — " + ref.title);
    link.href = ref.url;
    link.rel = "noopener noreferrer";
    link.target = "_blank";
    row.append(link, add("p", "Source: " + ref.source + ". Verify full text and applicability.", "subtitle"));
    return row;
  };

  async function searchLegal() {
    const query = el("ciLegalQuery").value.trim();
    const target = el("ciLegalResults");
    target.replaceChildren();
    if (query.length < 3) {
      target.append(add("p", "Enter a legal topic or clause keyword (at least 3 characters)."));
      return;
    }
    el("ciLegalSearch").disabled = true;
    target.append(add("p", "Searching official section headings…"));
    try {
      const response = await fetch("/api/legal/retrieve?q=" + encodeURIComponent(query), {cache: "no-store"});
      const data = await response.json();
      if (!response.ok) throw Error(data.detail || "Lookup failed");
      target.replaceChildren();
      if (!data.references.length) target.append(add("p", "No matching sections in the curated index. Do not infer that no law applies."));
      else data.references.forEach(ref => target.append(formatReference(ref)));
      target.append(add("p", data.disclaimer, "subtitle"));
    } catch {
      target.replaceChildren(add("p", "Could not retrieve references. The contract screening results are unaffected."));
    } finally {
      el("ciLegalSearch").disabled = false;
    }
  }
  el("ciLegalSearch").addEventListener("click", searchLegal);
  el("ciLegalQuery").addEventListener("keydown", event => {
    if (event.key === "Enter") { event.preventDefault(); searchLegal(); }
  });

  el("ciExplain").addEventListener("click", async () => {
    const target = el("ciAiResults");
    target.replaceChildren();
    if (!el("ciAiConsent").checked) {
      target.append(add("p", "Please confirm consent before sending the selected excerpt."));
      return;
    }
    const excerpt = el("ciAiExcerpt").value.trim();
    if (!aiAvailable || excerpt.length < 15) return;
    el("ciExplain").disabled = true;
    target.append(add("p", "Requesting an explanation…"));
    try {
      const response = await fetch("/api/ai/explain", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({excerpt, consent: true, include_legal_references: true})
      });
      const data = await response.json();
      if (!response.ok) throw Error(data.detail || "The AI explanation is unavailable");
      target.replaceChildren(add("p", data.explanation, "ci-ai-answer"));
      if (data.references?.length) {
        target.append(add("h4", "Possible official research references"));
        data.references.forEach(ref => target.append(formatReference(ref)));
      }
      target.append(add("p", data.disclaimer, "subtitle"));
    } catch (error) {
      target.replaceChildren(add("p", error.message || "The AI explanation was not available."));
    } finally { updateAiButton(); }
  });

  window.addEventListener("contractiq:analysis", event => {
    const data = event.detail;
    const note = el("ciOcrNotice");
    const pages = Array.isArray(data.ocr_pages) ? data.ocr_pages : [];
    note.hidden = pages.length === 0;
    if (pages.length) note.textContent = "OCR was used on PDF " +
      (pages.length > 1 ? "pages " : "page ") + pages.join(", ") +
      ". Please verify the transcribed text against the original scanned pages.";
    const finding = data.findings?.find(item => item.evidence?.length);
    el("ciAiExcerpt").value = finding?.evidence?.[0]?.quote?.slice(0,1500) || "";
    el("ciAiConsent").checked = false;  // Never carry consent between analyses.
    el("ciAiResults").replaceChildren();
    el("ciLegalResults").replaceChildren();
    el("ciLegalQuery").value = finding?.title || "";
    updateAiButton();
  });
})();