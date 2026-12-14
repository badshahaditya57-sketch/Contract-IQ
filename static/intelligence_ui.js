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
    const langs = caps.ocr?.languages || [];
    el("ciOcrAvailability").textContent = caps.ocr_runtime_available
      ? "Advanced OCR ready: scanned PDFs and photos · " + langs.join(" + ") +
        " · rotation, cleanup and confidence checks. Verify important words against the scan."
      : "OCR engine is not installed on this server. Text-based PDF/DOCX/TXT files still work; scanned PDFs and images require the OCR Docker runtime.";
    const hindi = el("ciOcrLanguage").querySelector('option[value="eng+hin"]');
    hindi.disabled = !langs.includes("hin");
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
    const label = (ref.act || "Indian Contract Act, 1872") + " · Section " +
      ref.section + " — " + (ref.section_title || ref.title || "Source passage");
    const link = add("a", label);
    const url = ref.source_url || ref.url || "";
    try {
      const parsed = new URL(url);
      link.href = parsed.protocol === "https:" &&
        (parsed.hostname === "indiacode.nic.in" || parsed.hostname === "www.indiacode.nic.in")
        ? parsed.href : "https://www.indiacode.nic.in/";
    } catch { link.href = "https://www.indiacode.nic.in/"; }
    link.rel = "noopener noreferrer";
    link.target = "_blank";
    row.append(link);
    if (ref.citation_id) row.append(add("p", "Citation: [" + ref.citation_id + "]", "ci-citation-label"));
    if (ref.excerpt) row.append(add("p", ref.excerpt.slice(0, 700), "ci-excerpt"));
    row.append(add("p", "Source: India Code official PDF · Historical version: " +
      (ref.version || "unknown") + " · Independently verify current text and applicability.", "subtitle"));
    return row;
  };

  fetch("/api/rag/coverage", {cache:"no-store"}).then(async res => {
    if (!res.ok) throw Error("Index unavailable");
    const data = await res.json();
    const names = data.indexed_acts.map(x => x.title).join(", ");
    el("ciRagCoverage").textContent = "Indexed: " + (names || "No Acts") +
      " · " + data.indexed_sections + " sections · " + data.passage_count +
      " passages. Only the displayed Acts are covered; full-text transcriptions need independent verification.";
  }).catch(() => el("ciRagCoverage").textContent =
    "The statutory corpus is unavailable. Rule-based screening is unaffected.");

  async function searchLegal() {
    const query = el("ciLegalQuery").value.trim();
    const target = el("ciLegalResults");
    target.replaceChildren();
    if (query.length < 3) {
      target.append(add("p", "Enter a legal question or clause keyword (at least 3 characters)."));
      return;
    }
    el("ciLegalSearch").disabled = true;
    target.append(add("p", "Searching indexed statutory passages…"));
    try {
      const response = await fetch("/api/rag/search?q=" + encodeURIComponent(query), {cache: "no-store"});
      const data = await response.json();
      if (!response.ok) throw Error(data.detail || "Lookup failed");
      target.replaceChildren();
      if (!data.results.length) target.append(add("p",
        "No relevant indexed statute passage found. This does not mean no law applies."));
      else data.results.forEach(ref => target.append(formatReference(ref)));
      target.append(add("p", data.disclaimer, "subtitle"));
    } catch {
      target.replaceChildren(add("p", "Could not retrieve statutory passages. Contract screening remains available."));
    } finally {
      el("ciLegalSearch").disabled = false;
    }
  }

  async function askLegal() {
    const query = el("ciLegalQuery").value.trim();
    const target = el("ciRagAnswer");
    target.replaceChildren();
    if (query.length < 8) {
      target.append(add("p", "Enter a complete question of at least 8 characters."));
      return;
    }
    const button = el("ciRagAsk");
    button.disabled = true;
    target.append(add("p", "Preparing a quote-backed summary from indexed law…"));
    try {
      const response = await fetch("/api/rag/ask", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({question: query, use_llm: false})
      });
      const data = await response.json();
      if (!response.ok) throw Error(data.detail || "Source-backed answer failed");
      target.replaceChildren(add("h4", data.mode === "abstain" ?
        "Insufficient indexed evidence" : "Extractive statutory research summary"));
      target.append(add("p", data.answer, "ci-ai-answer"));
      if (data.citations?.length) {
        target.append(add("h4", "Auditable citations"));
        data.citations.forEach(ref => target.append(formatReference(ref)));
      }
      target.append(add("p", "Not legal advice. Confirm current official legislation, commencement, amendments, jurisdiction and judicial interpretation.", "subtitle"));
    } catch (err) {
      target.replaceChildren(add("p", err.message || "Research summary unavailable."));
    } finally { button.disabled = false; }
  }
  el("ciLegalSearch").addEventListener("click", searchLegal);
  el("ciRagAsk").addEventListener("click", askLegal);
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
    const details = Array.isArray(data.ocr_details) ? data.ocr_details : [];
    const quality = el("ciOcrQuality");
    const grid = el("ciOcrPages");
    grid.replaceChildren();
    note.hidden = pages.length === 0;
    quality.hidden = details.length === 0;
    if (pages.length) note.textContent = "Advanced OCR analyzed " + pages.length +
      (pages.length === 1 ? " page" : " pages") +
      ". Verify extracted contract wording before relying on any risk flag.";
    for (const item of details) {
      const card = add("div", undefined, "ci-ocr-page");
      card.append(add("strong", "Page " + item.page + " · " + item.confidence.toFixed(1) +
        " / 100 recognizer confidence"));
      card.append(add("p", item.word_count + " recognized words · " + item.language +
        " · " + item.method + " · rotation " + item.rotation_corrected + "°" +
        (item.deskew_degrees ? " · deskew " + item.deskew_degrees + "°" : ""), "subtitle"));
      for (const warning of item.warnings || []) {
        card.append(add("p", "Review required: " + warning, "ci-ocr-warning"));
      }
      grid.append(card);
    }
    const finding = data.findings?.find(item => item.evidence?.length);
    el("ciAiExcerpt").value = finding?.evidence?.[0]?.quote?.slice(0,1500) || "";
    el("ciAiConsent").checked = false;  // Never carry consent between analyses.
    el("ciAiResults").replaceChildren();
    el("ciLegalResults").replaceChildren();
    el("ciRagAnswer").replaceChildren();
    // Do not prefill the research field: users should enter a clean question.
    el("ciLegalQuery").value = "";
    updateAiButton();
  });
})();