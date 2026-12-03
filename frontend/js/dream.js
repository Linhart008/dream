import { ApiError, apiRequest } from "./api.js";

const form = document.querySelector("#dream-form");
const timeInput = document.querySelector("#dream-time");
const submitButton = document.querySelector("#dream-submit");
const statePanel = document.querySelector("#dream-state");
const resultPanel = document.querySelector("#dream-result");
const errorPanel = document.querySelector("#dream-error");
const errorMessage = document.querySelector("#dream-error-message");
const retryButton = document.querySelector("#dream-retry");
let submitting = false;

export function initializeDream() {
  updateTimeLimit();
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    updateTimeLimit();
    submitAnalysis();
  });
  retryButton.addEventListener("click", submitAnalysis);
  for (const input of form.querySelectorAll("input, select, textarea")) {
    input.addEventListener("input", () => clearFieldError(input.name));
    input.addEventListener("change", () => clearFieldError(input.name));
  }
}

async function submitAnalysis() {
  if (submitting || !validateForm()) return;
  const fields = Object.fromEntries(new FormData(form));
  const localDreamTime = new Date(fields.dreamTime);
  if (Number.isNaN(localDreamTime.getTime())) {
    setFieldError("dreamTime", "请填写有效的做梦时间");
    showState("请检查并填写标注的必填信息。", "error");
    return;
  }
  fields.dream = fields.dream.trim();
  fields.dreamTime = localDreamTime.toISOString();
  fields.occupation = fields.occupation.trim();
  fields.recentState = fields.recentState.trim();
  fields.focus = fields.focus.trim();
  submitting = true;
  submitButton.disabled = true;
  retryButton.disabled = true;
  submitButton.setAttribute("aria-busy", "true");
  submitButton.textContent = "正在聆听…";
  resultPanel.hidden = true;
  errorPanel.hidden = true;
  statePanel.hidden = false;
  statePanel.dataset.state = "loading";
  statePanel.querySelector("p").textContent = "正在认真整理梦里的线索，请稍候…";

  try {
    const data = await apiRequest("/api/analysis/dream", { method: "POST", body: fields });
    renderResult(data.result);
    statePanel.hidden = true;
    errorPanel.hidden = true;
    resultPanel.hidden = false;
  } catch (error) {
    if (error instanceof ApiError && error.data?.fields) {
      for (const [fieldName, message] of Object.entries(error.data.fields)) setFieldError(fieldName, message);
      showState(error.message, "error");
    } else {
      showError(error instanceof ApiError ? error.message : "解读暂时未完成，请稍后重试");
    }
  } finally {
    submitting = false;
    submitButton.disabled = false;
    retryButton.disabled = false;
    submitButton.removeAttribute("aria-busy");
    submitButton.textContent = "开始解读";
  }
}

function validateForm() {
  clearErrors();
  let valid = true;
  for (const input of form.querySelectorAll("input, select, textarea")) {
    if (!input.checkValidity()) {
      setFieldError(input.name, input.validity.valueMissing ? "此字段为必填项" : "格式或范围不符合要求");
      valid = false;
    }
  }
  const dreamLength = Array.from(form.elements.dream.value.trim()).length;
  if (dreamLength < 10 || dreamLength > 5000) {
    setFieldError("dream", "梦境去除首尾空白后须为 10–5000 个字符");
    valid = false;
  }
  for (const fieldName of ["occupation", "recentState", "focus"]) {
    if (!form.elements[fieldName].value.trim()) {
      setFieldError(fieldName, "此字段为必填项");
      valid = false;
    }
  }
  if (!valid) showState("请检查并填写标注的必填信息。", "error");
  return valid;
}

function updateTimeLimit() {
  const currentMinute = new Date();
  currentMinute.setSeconds(0, 0);
  const localValue = new Date(currentMinute.getTime() - currentMinute.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
  timeInput.max = localValue;
}

function renderResult(result) {
  resultPanel.replaceChildren();
  const ratingClass = {
    好梦: "result-content__rating--warm",
    普通: "",
    需要注意: "result-content__rating--care",
  }[result.overallRating] || "";
  appendText(resultPanel, "span", `result-content__rating ${ratingClass}`.trim(), result.overallRating);
  const grid = document.createElement("div");
  grid.className = "result-content__grid";
  appendCard(grid, "核心寓意", result.coreMeaning, "result-card--wide");
  appendCard(grid, "事业角度", result.careerAngle);
  appendCard(grid, "感情角度", result.loveAngle);
  appendCard(grid, "健康角度", result.healthAngle);

  const suggestionCard = document.createElement("article");
  suggestionCard.className = "result-card result-card--wide";
  appendText(suggestionCard, "h3", "", "给自己的几个小建议");
  const list = document.createElement("ol");
  list.className = "result-content__suggestions";
  for (const suggestion of result.suggestions) appendText(list, "li", "", suggestion);
  suggestionCard.append(list);
  grid.append(suggestionCard);
  appendCard(grid, "整体评价", result.overallComment, "result-card--wide");
  resultPanel.append(grid);
  appendText(resultPanel, "p", "result-disclaimer", result.disclaimer);
}

function appendCard(parent, title, value, modifier = "") {
  const card = document.createElement("article");
  card.className = `result-card ${modifier}`.trim();
  appendText(card, "h3", "", title);
  appendText(card, "p", "", value);
  parent.append(card);
}

function appendText(parent, tagName, className, value) {
  const node = document.createElement(tagName);
  if (className) node.className = className;
  node.textContent = typeof value === "string" ? value : "";
  parent.append(node);
}

function showError(message) {
  resultPanel.hidden = true;
  statePanel.hidden = true;
  errorPanel.hidden = false;
  errorMessage.textContent = message;
}

function showState(message, state) {
  errorPanel.hidden = true;
  resultPanel.hidden = true;
  statePanel.hidden = false;
  statePanel.dataset.state = state;
  statePanel.querySelector("p").textContent = message;
}

function setFieldError(fieldName, message) {
  const error = form.querySelector(`[data-error="${CSS.escape(fieldName)}"]`);
  const input = form.elements.namedItem(fieldName);
  if (error) error.textContent = message;
  input?.setAttribute("aria-invalid", "true");
}

function clearFieldError(fieldName) {
  const error = form.querySelector(`[data-error="${CSS.escape(fieldName)}"]`);
  const input = form.elements.namedItem(fieldName);
  if (error) error.textContent = "";
  input?.removeAttribute("aria-invalid");
}

function clearErrors() {
  for (const input of form.querySelectorAll("input, select, textarea")) clearFieldError(input.name);
}
