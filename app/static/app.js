const form = document.querySelector("#quote-form");
const submitButton = document.querySelector("#submit-button");
const emptyState = document.querySelector("#empty-state");
const loadingState = document.querySelector("#loading-state");
const resultState = document.querySelector("#result-state");
const errorState = document.querySelector("#error-state");

const examples = {
  matched: "Installer 2 mélangeurs Hansgrohe Talis S 100 chromés sans vidage. Prévoir 3 heures de travail.",
  ambiguous: "Remplacer un mélangeur Hansgrohe Talis E 110. Prévoir 2 heures de travail.",
  held: "Remplacer un joint HNBR Optipress 15 mm et un adoucisseur 40L. Prévoir 2 heures de travail.",
};

const chf = (value) =>
  new Intl.NumberFormat("fr-CH", { style: "currency", currency: "CHF" }).format(value);

const escapeHtml = (value = "") =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");

function setState(name) {
  emptyState.classList.toggle("hidden", name !== "empty");
  loadingState.classList.toggle("hidden", name !== "loading");
  resultState.classList.toggle("hidden", name !== "result");
  errorState.classList.toggle("hidden", name !== "error");
}

function renderLine(line) {
  if (line.status === "matched") {
    return `
      <article class="line-item">
        <div class="line-top">
          <b>${line.quantity} × ${escapeHtml(line.catalog_name)}</b>
          <span class="line-price">${chf(line.line_material_cost_chf)}</span>
        </div>
        <p class="line-meta">
          ${escapeHtml(line.supplier)} · réf. <strong>${escapeHtml(line.reference)}</strong> ·
          ${chf(line.unit_price_chf)} / ${escapeHtml(line.unit)} ·
          <a href="${escapeHtml(line.source_url)}" target="_blank" rel="noopener">source ↗</a>
        </p>
      </article>`;
  }

  const knownReference = line.reference
    ? `<p class="line-meta">${escapeHtml(line.supplier)} · réf. <strong>${escapeHtml(line.reference)}</strong></p>`
    : "";
  const candidates = line.candidates?.length
    ? `<div class="candidate-list">Candidats : ${line.candidates
        .map((candidate) => `${escapeHtml(candidate.supplier)} ${escapeHtml(candidate.reference)}`)
        .join(" · ")}</div>`
    : "";
  return `
    <article class="line-item held">
      <div class="line-top">
        <b>${line.quantity} × ${escapeHtml(line.requested_description)}</b>
        <span class="line-price">À VÉRIFIER</span>
      </div>
      ${knownReference}
      <p class="review-reason">${escapeHtml(line.review_message)}</p>
      ${candidates}
    </article>`;
}

function renderQuote(quote) {
  document.querySelector("#quote-id").textContent = quote.quote_id;
  const status = document.querySelector("#quote-status");
  const complete = quote.status === "complete";
  status.textContent = complete ? "Complet" : `${quote.held_items_count} à vérifier`;
  status.className = `status-pill ${complete ? "complete" : "partial"}`;
  document.querySelector("#parser-note").textContent = quote.parser_note || "";
  document.querySelector("#line-items").innerHTML = quote.lines.map(renderLine).join("");

  const totals = quote.totals;
  document.querySelector("#materials-catalog").textContent = chf(totals.materials_catalog_chf);
  document.querySelector("#materials-margin").textContent = chf(totals.materials_margin_chf);
  document.querySelector("#labor-total").textContent = `${chf(totals.labor_chf)} (${totals.labor_hours} h)`;
  document.querySelector("#travel-total").textContent = chf(totals.travel_chf);
  document.querySelector("#subtotal").textContent = chf(totals.subtotal_ex_vat_chf);
  document.querySelector("#vat-total").textContent = chf(totals.vat_chf);
  document.querySelector("#grand-total").textContent = chf(totals.total_inc_vat_chf);
  document.querySelector("#pdf-link").href = quote.pdf_url;
}

document.querySelectorAll("[data-example]").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelector("#request-text").value = examples[button.dataset.example];
    document.querySelector("#labor-hours").value = "";
  });
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  setState("loading");
  submitButton.disabled = true;

  const hoursValue = document.querySelector("#labor-hours").value;
  const payload = {
    request_text: document.querySelector("#request-text").value,
    labor_hours: hoursValue === "" ? null : Number(hoursValue),
    include_travel: document.querySelector("#include-travel").checked,
  };

  try {
    const response = await fetch("/api/quotes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail?.[0]?.msg || data.detail || "Erreur serveur");
    }
    renderQuote(data);
    setState("result");
  } catch (error) {
    document.querySelector("#error-message").textContent = error.message;
    setState("error");
  } finally {
    submitButton.disabled = false;
  }
});

