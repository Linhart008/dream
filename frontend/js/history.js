import { ApiError, apiRequest } from "./api.js";

const filter = document.querySelector("#history-type");
const statePanel = document.querySelector("#history-state");
const emptyPanel = document.querySelector("#history-empty");
const errorPanel = document.querySelector("#history-error");
const errorMessage = document.querySelector("#history-error-message");
const list = document.querySelector("#history-list");
const pagination = document.querySelector("#history-pagination");
const previousButton = document.querySelector("#history-previous");
const nextButton = document.querySelector("#history-next");
const pageLabel = document.querySelector("#history-page-label");
const detailPanel = document.querySelector("#history-detail");
const detailType = document.querySelector("#history-detail-type");
const detailDate = document.querySelector("#history-detail-date");
const detailResult = document.querySelector("#history-detail-result");
let currentPage = 1;
let totalPages = 0;
let loading = false;

export function initializeHistory() {
  filter.addEventListener("change", () => {
    currentPage = 1;
    loadHistory();
  });
  previousButton.addEventListener("click", () => {
    if (currentPage > 1) {
      currentPage -= 1;
      loadHistory();
    }
  });
  nextButton.addEventListener("click", () => {
    if (currentPage < totalPages) {
      currentPage += 1;
      loadHistory();
    }
  });
  document.querySelector("#history-retry").addEventListener("click", loadHistory);
  document.querySelector("#history-detail-close").addEventListener("click", () => {
    detailPanel.hidden = true;
  });
}

export function openHistory() {
  loadHistory();
}

async function loadHistory() {
  if (loading) return;
  loading = true;
  errorPanel.hidden = true;
  emptyPanel.hidden = true;
  pagination.hidden = true;
  statePanel.hidden = false;
  statePanel.textContent = "正在读取你的历史记录…";
  previousButton.disabled = true;
  nextButton.disabled = true;
  const query = new URLSearchParams({
    type: filter.value,
    page: String(currentPage),
    pageSize: "20",
  });

  try {
    const data = await apiRequest(`/api/history?${query.toString()}`);
    currentPage = data.page;
    totalPages = data.totalPages;
    renderItems(data.items);
    statePanel.hidden = true;
    emptyPanel.hidden = data.totalItems !== 0;
    pagination.hidden = totalPages <= 1;
    pageLabel.textContent = `${currentPage} / ${totalPages}`;
    previousButton.disabled = currentPage <= 1;
    nextButton.disabled = currentPage >= totalPages;
  } catch (error) {
    list.replaceChildren();
    statePanel.hidden = true;
    emptyPanel.hidden = true;
    errorPanel.hidden = false;
    errorMessage.textContent = error instanceof ApiError ? error.message : "暂时无法读取历史记录，请稍后重试";
  } finally {
    loading = false;
  }
}

function renderItems(items) {
  list.replaceChildren();
  for (const item of items) {
    const listItem = document.createElement("li");
    listItem.className = "history-list__item";
    const button = document.createElement("button");
    button.className = "history-list__button";
    button.type = "button";
    button.addEventListener("click", () => loadDetail(item.id));
    const typeLabel = item.type === "dream" ? "周公解梦" : "星座分析";
    const typeNode = appendText(button, "span", "history-list__type", typeLabel);
    if (item.type === "dream") typeNode.classList.add("history-list__type--dream");
    const summary = item.type === "dream" ? item.result?.coreMeaning : item.result?.personality;
    appendText(button, "span", "history-list__summary", safeString(summary) || "查看已保存的解读");
    appendText(button, "time", "history-list__date", formatDate(item.createdAt));
    listItem.append(button);
    list.append(listItem);
  }
}

async function loadDetail(recordId) {
  detailPanel.hidden = false;
  detailType.textContent = "HISTORY DETAIL";
  detailDate.textContent = "";
  detailResult.replaceChildren();
  appendText(detailResult, "p", "history-state", "正在打开这条记录…");
  try {
    const item = await apiRequest(`/api/history/${encodeURIComponent(recordId)}`);
    detailType.textContent = item.type === "dream" ? "周公解梦" : "星座分析";
    detailDate.textContent = formatDate(item.createdAt);
    renderDetail(item);
  } catch (error) {
    detailResult.replaceChildren();
    appendText(
      detailResult,
      "p",
      "result-error__message",
      error instanceof ApiError ? error.message : "暂时无法打开这条记录，请重试",
    );
  }
}

function renderDetail(item) {
  detailResult.replaceChildren();
  const result = item.result || {};
  const grid = document.createElement("div");
  grid.className = "result-content__grid";
  if (item.type === "dream") {
    appendCard(grid, "核心寓意", result.coreMeaning, "result-card--wide");
    appendCard(grid, "事业角度", result.careerAngle);
    appendCard(grid, "感情角度", result.loveAngle);
    appendCard(grid, "健康角度", result.healthAngle);
    if (Array.isArray(result.suggestions)) {
      const card = document.createElement("article");
      card.className = "result-card result-card--wide";
      appendText(card, "h3", "", "给自己的几个小建议");
      const suggestions = document.createElement("ol");
      suggestions.className = "result-content__suggestions";
      for (const suggestion of result.suggestions) appendText(suggestions, "li", "", suggestion);
      card.append(suggestions);
      grid.append(card);
    }
    const ratingClass = {
      好梦: "result-content__rating--warm",
      普通: "",
      需要注意: "result-content__rating--care",
    }[result.overallRating] || "";
    appendText(grid, "span", `result-content__rating ${ratingClass}`.trim(), result.overallRating);
    appendCard(grid, "整体评价", result.overallComment, "result-card--wide");
  } else {
    appendText(grid, "span", "result-content__rating result-content__rating--warm", safeString(result.sunSign));
    appendCard(grid, "性格印象", result.personality, "result-card--wide");
    appendCard(grid, "事业运势", result.careerOutlook);
    appendCard(grid, "感情运势", result.loveOutlook);
    appendCard(grid, "健康提醒", result.healthNote);
    appendCard(grid, "幸运色", result.luckyColor);
    appendCard(grid, "幸运数字", result.luckyNumber);
    appendCard(grid, "给你的小建议", result.advice, "result-card--wide");
  }
  detailResult.append(grid);
  appendText(detailResult, "p", "result-disclaimer", result.disclaimer);
}

function appendCard(parent, title, value, modifier = "") {
  const card = document.createElement("article");
  card.className = `result-card ${modifier}`.trim();
  appendText(card, "h3", "", title);
  appendText(card, "p", "", safeString(value));
  parent.append(card);
}

function appendText(parent, tagName, className, value) {
  const element = document.createElement(tagName);
  if (className) element.className = className;
  element.textContent = safeString(value);
  parent.append(element);
  return element;
}

function safeString(value) {
  return typeof value === "string" ? value : "";
}

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "時間未知" : date.toLocaleString("zh-CN", { dateStyle: "medium", timeStyle: "short" });
}
