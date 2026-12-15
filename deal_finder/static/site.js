"use strict";

const form = document.querySelector("#shopping-form");
const queryInput = document.querySelector("#shopping-query");
const searchLabel = document.querySelector("#search-label");
const luckyButton = document.querySelector("#lucky-button");
const luckyLabel = document.querySelector("#lucky-label");
const results = document.querySelector("#search-results");
const resultsTitle = document.querySelector("#results-title");
const resultQuery = document.querySelector("#result-query");
const resultPolicy = document.querySelector("#result-policy");
const searchStatus = document.querySelector("#search-status");
const chartPanel = document.querySelector("#price-chart");
const chartList = document.querySelector("#price-chart-list");
const chartScale = document.querySelector("#chart-scale");
const resultGrid = document.querySelector("#result-grid");
const priceNote = document.querySelector("#price-note");
const sortControl = document.querySelector("#sort-control");
const sortSelect = document.querySelector("#result-sort");
const savedDialog = document.querySelector("#saved-dialog");
const saveCount = document.querySelector("#save-count");
const savedGrid = document.querySelector("#saved-grid");
const announcement = document.querySelector("#announcement");
const storageKey = "deal-finder.saved.v1";
const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const svgNamespace = "http://www.w3.org/2000/svg";

let activeSearch;
let recommended = [];
let saved = loadSaved();

function element(tag, className, content) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (content) node.textContent = content;
  return node;
}

function icon(name) {
  const svg = document.createElementNS(svgNamespace, "svg");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(svgNamespace, "use");
  use.setAttribute("href", "#icon-" + name);
  svg.append(use);
  return svg;
}

function httpsUrl(value) {
  if (typeof value !== "string") return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" && !url.username && !url.password ? url.href : null;
  } catch {
    return null;
  }
}

function positiveCents(value) {
  return Number.isSafeInteger(value) && value > 0;
}

function isListing(item) {
  return item && typeof item.product === "string" && typeof item.retailer === "string" &&
    typeof item.reason === "string" && positiveCents(item.price_cents) && Boolean(httpsUrl(item.url));
}

function loadSaved() {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey));
    return Array.isArray(stored) ? stored.filter(isListing) : [];
  } catch {
    return [];
  }
}

function updateCount() {
  saveCount.textContent = String(saved.length);
  saveCount.hidden = saved.length === 0;
}

function saveButtonState(button, pressed) {
  button.setAttribute("aria-pressed", pressed);
  button.title = pressed ? "Remove saved pick" : "Save pick";
}

function toggleSaved(item, fromDialog, button) {
  const wasSaved = saved.some((entry) => entry.url === item.url);
  const index = saved.findIndex((entry) => entry.url === item.url);
  saved = wasSaved ? saved.filter((entry) => entry.url !== item.url) : [item, ...saved];
  try {
    localStorage.setItem(storageKey, JSON.stringify(saved));
    announcement.textContent = wasSaved ? "Removed " + item.product : "Saved " + item.product;
  } catch {
    announcement.textContent = "Your browser couldn’t save this change for next time.";
  }
  updateCount();
  if (fromDialog) {
    renderSaved();
    const remainingButtons = savedGrid.querySelectorAll("button");
    const nextButton = remainingButtons[Math.min(index, remainingButtons.length - 1)];
    (nextButton || savedDialog.querySelector(".dialog-header button")).focus();
    for (const resultButton of resultGrid.querySelectorAll("button[data-product-url]")) {
      if (resultButton.dataset.productUrl === item.url) saveButtonState(resultButton, false);
    }
  } else {
    saveButtonState(button, !wasSaved);
  }
}

function appendPrice(prices, label, value, className) {
  const price = element("div");
  price.append(element("dt", null, label), element("dd", className, value));
  prices.append(price);
}

function predictedPrice(item) {
  const estimate = item.estimated_price_cents;
  return positiveCents(estimate) ? estimate : item.price_cents;
}

function productPricing(item) {
  const pricing = element("div", "product-pricing");
  const prices = element("dl", "product-prices");
  const estimate = predictedPrice(item);
  appendPrice(prices, "Listed price", currency.format(item.price_cents / 100), "product-price");
  appendPrice(prices, "Predicted price", currency.format(estimate / 100), "estimated-price");
  pricing.append(prices);
  if (item.estimate_basis === "listed_price" || !positiveCents(item.estimated_price_cents)) {
    pricing.append(element("p", "estimate-source", "Listed-price baseline · limited evidence"));
    return pricing;
  }

  const difference = estimate - item.price_cents;
  const amount = currency.format(Math.abs(difference) / 100);
  let description = "Matches prediction";
  if (difference > 0) description = amount + " below prediction";
  if (difference < 0) description = amount + " above prediction";
  const comparison = element("p", "price-difference", description);
  if (difference > 0) comparison.classList.add("below-estimate");
  pricing.append(comparison);
  if (item.estimate_basis === "model") {
    pricing.append(element("p", "estimate-source", "Model estimate · limited evidence"));
  }

  if (!Array.isArray(item.price_comparisons)) return pricing;
  const sources = element("ul");
  for (const quote of item.price_comparisons) {
    const url = httpsUrl(quote?.url);
    if (!url || !positiveCents(quote.price_cents)) continue;
    const host = new URL(url).hostname.replace(/^www\./, "");
    const source = element("li");
    const link = element("a", null, host);
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.setAttribute("aria-label", host + " comparable listing (opens in a new tab)");
    source.append(link, element("span", null, currency.format(quote.price_cents / 100)));
    sources.append(source);
  }
  if (sources.childElementCount) {
    const evidence = element("details", "price-evidence");
    const label = sources.childElementCount === 1 ? "1 comparable listing · limited evidence" :
      sources.childElementCount + " comparable listings";
    evidence.append(element("summary", null, label), sources);
    pricing.append(evidence);
  }
  return pricing;
}

function productCard(item, fromDialog = false) {
  const card = element("article", "product-card");
  const photoUrl = httpsUrl(item.image_url);
  if (photoUrl) {
    const photo = element("img", "product-photo");
    photo.alt = "";
    photo.loading = "lazy";
    photo.decoding = "async";
    photo.referrerPolicy = "no-referrer";
    photo.addEventListener("error", () => photo.remove(), { once: true });
    photo.src = photoUrl;
    card.append(photo);
  }
  const top = element("div", "product-top");
  const labels = element("div", "product-labels");
  labels.append(element("span", "product-seller", item.retailer));
  if (!fromDialog && typeof item.within_budget === "boolean") {
    const status = item.budget_pick ? "Budget pick" : item.within_budget ? "Within budget" : "Over budget";
    labels.append(element("span", item.within_budget ? "budget-badge" : "budget-badge over-budget", status));
  }
  top.append(labels);
  const bookmark = element("button", "icon-button");
  bookmark.type = "button";
  bookmark.dataset.productUrl = item.url;
  bookmark.setAttribute("aria-label", "Save " + item.product);
  saveButtonState(bookmark, saved.some((entry) => entry.url === item.url));
  bookmark.append(icon("bookmark"));
  bookmark.addEventListener("click", () => toggleSaved(item, fromDialog, bookmark));
  top.append(bookmark);

  const footer = element("div", "product-footer");
  const link = element("a", "store-link", item.retailer === "Amazon" ? "View on Amazon" : "View listing");
  link.href = item.url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.setAttribute("aria-label", "View " + item.product + " at " + item.retailer + " (opens in a new tab)");
  link.append(icon("external"));
  footer.append(link);

  card.append(top, element("h3", null, item.product), element("p", null, item.reason), productPricing(item), footer);
  return card;
}

function renderSaved() {
  savedGrid.replaceChildren(...saved.map((item) => productCard(item, true)));
  if (saved.length === 0) {
    savedGrid.append(element("p", "search-notice", "Use the bookmark on a recommendation to save it here."));
  }
}

function chartBar(label, kind, price, maximum) {
  const line = element("div", "chart-bar");
  const meter = element("meter", "chart-meter chart-meter-" + kind);
  meter.max = maximum;
  meter.value = price;
  meter.setAttribute("aria-hidden", "true");
  const amount = element("span", "chart-amount");
  amount.append(element("span", "sr-only", label + " "), currency.format(price / 100));
  line.append(meter, amount);
  return line;
}

function renderPriceChart(items) {
  const highestPrice = Math.max(...items.map((item) => Math.max(item.price_cents, predictedPrice(item))));
  const tick = Math.max(1, 10 ** (Math.floor(Math.log10(highestPrice)) - 1));
  const maximum = Math.ceil(highestPrice / tick) * tick;
  chartScale.textContent = currency.format(0) + " to " + currency.format(maximum / 100) + " USD";
  chartList.replaceChildren(...items.map((item, index) => {
    const row = element("li", "chart-row");
    const name = element("a", "chart-product", item.product);
    name.href = "#pick-" + index;
    const bars = element("div", "chart-bars");
    bars.append(chartBar("Listed", "listed", item.price_cents, maximum),
      chartBar("Predicted", "predicted", predictedPrice(item), maximum));
    row.append(name, bars);
    return row;
  }));
  chartPanel.hidden = false;
}

function renderResults() {
  const ordered = [...recommended];
  if (sortSelect.value === "value") {
    ordered.sort((first, second) => (predictedPrice(second) - second.price_cents) -
      (predictedPrice(first) - first.price_cents));
  }
  if (sortSelect.value === "price-low") ordered.sort((first, second) => first.price_cents - second.price_cents);
  if (sortSelect.value === "price-high") ordered.sort((first, second) => second.price_cents - first.price_cents);
  const budgetPicks = ordered.filter((item) => item.budget_pick).length;
  const allOverBudget = ordered.length > 0 && ordered.every((item) => item.within_budget === false);
  resultPolicy.hidden = sortSelect.value !== "recommended" || resultGrid.classList.contains("result-grid-lucky") ||
    (!budgetPicks && !allOverBudget);
  if (!resultPolicy.hidden) {
    const label = budgetPicks === 1 ? " budget pick" : " budget picks";
    const remainder = ordered.length > budgetPicks ? " first. Other picks follow by price gap." : " shown.";
    resultPolicy.textContent = allOverBudget ? "All matching picks are above your budget." : budgetPicks + label + remainder;
  }
  resultGrid.replaceChildren(...ordered.map((item, index) => {
    const card = productCard(item);
    card.id = "pick-" + index;
    card.tabIndex = -1;
    return card;
  }));
  if (ordered.length > 0) renderPriceChart(ordered);
}

function showStatus(message, { loading = false, action, onAction } = {}) {
  searchStatus.replaceChildren();
  searchStatus.hidden = !message;
  if (!message) return;
  if (loading) {
    const spinner = element("span", "spinner");
    spinner.setAttribute("aria-hidden", "true");
    searchStatus.append(spinner);
  }
  searchStatus.append(element("span", null, message));
  if (action) {
    const button = element("button", null, action);
    button.type = "button";
    button.addEventListener("click", onAction);
    searchStatus.append(button);
  }
}

async function search(query, mode) {
  if (activeSearch?.query === query && activeSearch.mode === mode) return;
  activeSearch?.controller.abort();

  const cheapest = mode === "cheapest";
  const controller = new AbortController();
  activeSearch = { query, mode, controller };
  const timeout = setTimeout(() => controller.abort(), 85000);
  const retry = { action: "Try again", onAction: () => search(query, mode) };

  results.hidden = false;
  resultsTitle.textContent = cheapest ? "Lowest price we found" : "Your picks";
  resultQuery.textContent = query || "Everyday items";
  resultPolicy.hidden = true;
  recommended = [];
  resultGrid.replaceChildren();
  resultGrid.classList.toggle("result-grid-lucky", cheapest);
  chartPanel.hidden = true;
  chartList.replaceChildren();
  sortSelect.value = "recommended";
  sortControl.hidden = true;
  priceNote.hidden = true;
  searchLabel.textContent = cheapest ? "Find my picks" : "Searching…";
  luckyLabel.textContent = cheapest ? "Checking prices…" : "I’m feeling lucky";
  showStatus(cheapest ? "Comparing prices for the cheapest match…" : "Looking for products that fit your request…", { loading: true });
  resultsTitle.focus({ preventScroll: true });
  results.scrollIntoView({ block: "start" });

  try {
    const response = await fetch("/api/recommend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, mode }),
      signal: controller.signal,
    });
    const data = await response.json();
    if (activeSearch?.controller !== controller) return;
    if (!response.ok) {
      const message = typeof data.error === "string" ? data.error : "Search is temporarily unavailable.";
      showStatus(message, retry);
      return;
    }
    if (!Array.isArray(data.recommendations)) throw new Error("Invalid recommendations");
    recommended = data.recommendations.filter(isListing);
    if (recommended.length === 0) {
      const message = cheapest ? "We couldn’t find a priced match. Try a broader search or adjust your budget." :
        "We couldn’t find a priced match. Try a broader product name or fewer requirements.";
      showStatus(message, {
        action: "Edit search",
        onAction: () => queryInput.focus(),
      });
      return;
    }

    showStatus("");
    renderResults();
    sortControl.hidden = recommended.length < 2;
    priceNote.hidden = false;
    announcement.textContent = recommended.length + (recommended.length === 1 ? " pick found." : " picks found.");
  } catch {
    if (activeSearch?.controller !== controller) return;
    const message = controller.signal.aborted
      ? "This search took too long."
      : "We couldn’t reach product search.";
    showStatus(message, retry);
  } finally {
    clearTimeout(timeout);
    if (activeSearch?.controller === controller) {
      activeSearch = undefined;
      searchLabel.textContent = "Find my picks";
      luckyLabel.textContent = "I’m feeling lucky";
    }
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const query = queryInput.value.trim();
  const mode = event.submitter === luckyButton ? "cheapest" : "recommended";
  if (query.length < 3 && !(mode === "cheapest" && query.length === 0)) {
    queryInput.setCustomValidity("Enter at least three characters to describe what you’re shopping for.");
    queryInput.reportValidity();
    return;
  }
  search(query, mode);
});
queryInput.addEventListener("input", () => queryInput.setCustomValidity(""));
document.querySelectorAll("[data-query]").forEach((button) => {
  button.addEventListener("click", () => {
    queryInput.setCustomValidity("");
    queryInput.value = button.dataset.query;
    form.requestSubmit();
  });
});
document.querySelector(".saved-trigger").addEventListener("click", () => {
  renderSaved();
  savedDialog.showModal();
});
sortSelect.addEventListener("change", renderResults);
window.addEventListener("storage", (event) => {
  if (event.key !== storageKey && event.key !== null) return;
  saved = loadSaved();
  updateCount();
  if (savedDialog.open) renderSaved();
  for (const button of resultGrid.querySelectorAll("button[data-product-url]")) {
    saveButtonState(button, saved.some((item) => item.url === button.dataset.productUrl));
  }
});
updateCount();
