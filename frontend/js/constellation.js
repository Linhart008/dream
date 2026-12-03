import { ApiError, apiRequest } from "./api.js";

const form = document.querySelector("#constellation-form");
const submitButton = document.querySelector("#constellation-submit");
const statePanel = document.querySelector("#constellation-state");
const resultPanel = document.querySelector("#constellation-result");
const errorPanel = document.querySelector("#constellation-error");
const errorMessage = document.querySelector("#constellation-error-message");
const retryButton = document.querySelector("#constellation-retry");
let submitting = false;

export function initializeConstellation() {
  form.addEventListener("submit", (event) => {
    event.preventDefault();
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
  fields.city = fields.city.trim();
  fields.occupation = fields.occupation.trim();
  fields.focus = fields.focus.trim();
  submitting = true;
  submitButton.disabled = true;
  retryButton.disabled = true;
  submitButton.setAttribute("aria-busy", "true");
  submitButton.textContent = "正在生成…";
  resultPanel.hidden = true;
  errorPanel.hidden = true;
  statePanel.hidden = false;
  statePanel.dataset.state = "loading";
  statePanel.querySelector("p").textContent = "星光正在整理线索，请稍候…";

  try {
    const data = await apiRequest("/api/analysis/constellation", {
      method: "POST",
      body: fields,
    });
    renderResult(data.result);
    statePanel.hidden = true;
    errorPanel.hidden = true;
    resultPanel.hidden = false;
  } catch (error) {
    if (error instanceof ApiError && error.data?.fields) {
      for (const [fieldName, message] of Object.entries(error.data.fields)) {
        setFieldError(fieldName, message);
      }
      showState(error.message, "error");
    } else {
      showError(error instanceof ApiError ? error.message : "分析暂时未完成，请稍后重试");
    }
  } finally {
    submitting = false;
    submitButton.disabled = false;
    retryButton.disabled = false;
    submitButton.removeAttribute("aria-busy");
    submitButton.textContent = "生成太阳星座解读";
  }
}

function validateForm() {
  clearErrors();
  let valid = true;
  for (const input of form.querySelectorAll("input, select, textarea")) {
    const value = input.value;
    if (!input.checkValidity()) {
      setFieldError(input.name, validationMessage(input));
      valid = false;
    } else if (["city", "occupation", "focus"].includes(input.name) && !value.trim()) {
      setFieldError(input.name, "此字段为必填项");
      valid = false;
    }
  }
  if (!valid) showState("请检查并填写标注的必填信息。", "error");
  return valid;
}

function validationMessage(input) {
  if (input.validity.valueMissing) return "此字段为必填项";
  if (input.name === "birthDate" && input.validity.rangeUnderflow) return "日期不能早于 1970-01-01";
  if (input.name === "birthDate" && input.validity.rangeOverflow) return "日期不能晚于 2010-12-31";
  if (input.name === "birthTime" && input.validity.badInput) return "时间格式须为 00:00–23:59";
  return "格式或范围不符合要求";
}

function renderResult(result) {
  resultPanel.replaceChildren();
  const sign = document.createElement("div");
  sign.className = "result-content__sign";
  appendText(sign, "span", "result-content__sign-label", "你的太阳星座");
  appendText(sign, "strong", "result-content__sign-value", result.sunSign);
  resultPanel.append(sign);

  const grid = document.createElement("div");
  grid.className = "result-content__grid";
  appendCard(grid, "性格印象", result.personality, "result-card--wide");
  appendCard(grid, "事业运势", result.careerOutlook);
  appendCard(grid, "感情运势", result.loveOutlook);
  appendCard(grid, "健康提醒", result.healthNote);
  appendCard(grid, "幸运色", result.luckyColor);
  appendCard(grid, "幸运数字", result.luckyNumber);
  appendCard(grid, "给你的小建议", result.advice, "result-card--wide");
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
