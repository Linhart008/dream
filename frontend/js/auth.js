import { ApiError, apiRequest } from "./api.js";

const tabs = [...document.querySelectorAll("[data-auth-tab]")];
const loginForm = document.querySelector("#login-form");
const registerForm = document.querySelector("#register-form");
const notice = document.querySelector("#auth-notice");

export function showAuthTab(tabName, message = "", tone = "") {
  const isLogin = tabName === "login";
  loginForm.hidden = !isLogin;
  registerForm.hidden = isLogin;
  for (const tab of document.querySelectorAll(".auth-tabs__tab")) {
    const active = tab.dataset.authTab === tabName;
    tab.classList.toggle("is-active", active);
    tab.setAttribute("aria-selected", String(active));
  }
  clearFieldErrors(loginForm);
  clearFieldErrors(registerForm);
  setNotice(message, tone);
}

export function setAuthNotice(message, tone = "") {
  setNotice(message, tone);
}

export function initializeAuth(onLogin) {
  for (const tab of tabs) {
    tab.addEventListener("click", () => showAuthTab(tab.dataset.authTab));
  }

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearFieldErrors(loginForm);
    setNotice("");
    if (!validateForm(loginForm)) return;
    const fields = new FormData(loginForm);
    const submit = loginForm.querySelector('[type="submit"]');
    await withLoading(submit, "正在登录…", async () => {
      try {
        const data = await apiRequest("/api/auth/login", {
          method: "POST",
          body: { username: fields.get("username"), password: fields.get("password") },
        });
        loginForm.reset();
        onLogin(data.user);
      } catch (error) {
        showFormError(loginForm, error);
      }
    });
  });

  registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearFieldErrors(registerForm);
    setNotice("");
    const fields = new FormData(registerForm);
    if (!validateForm(registerForm)) return;
    const password = String(fields.get("password"));
    const confirmPassword = String(fields.get("confirmPassword"));
    if (password !== confirmPassword) {
      showFieldError(registerForm, "confirmPassword", "两次输入的密码不一致");
      setNotice("两次输入的密码不一致", "error");
      return;
    }
    const submit = registerForm.querySelector('[type="submit"]');
    await withLoading(submit, "正在创建…", async () => {
      try {
        await apiRequest("/api/auth/register", {
          method: "POST",
          body: {
            username: fields.get("username"),
            password: fields.get("password"),
            confirmPassword: fields.get("confirmPassword"),
            email: fields.get("email"),
          },
        });
        const username = fields.get("username");
        registerForm.reset();
        loginForm.elements.username.value = username;
        showAuthTab("login", "注册成功，请登录", "success");
      } catch (error) {
        showFormError(registerForm, error);
      }
    });
  });
}

async function withLoading(button, label, action) {
  const originalLabel = button.textContent;
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  button.textContent = label;
  try {
    await action();
  } finally {
    button.disabled = false;
    button.removeAttribute("aria-busy");
    button.textContent = originalLabel;
  }
}

function showFormError(form, error) {
  if (error instanceof ApiError && error.data?.fields) {
    for (const [fieldName, message] of Object.entries(error.data.fields)) {
      const target = form.querySelector(`[data-error="${CSS.escape(fieldName)}"]`);
      if (target) {
        target.textContent = message;
        const input = form.elements.namedItem(fieldName);
        input?.setAttribute("aria-invalid", "true");
      }
    }
  }
  const safeMessage = error instanceof ApiError ? error.message : "请求未能完成，请稍后重试";
  setNotice(safeMessage, "error");
}

function clearFieldErrors(form) {
  for (const field of form.querySelectorAll("[data-error]")) field.textContent = "";
  for (const input of form.querySelectorAll("[aria-invalid]")) input.removeAttribute("aria-invalid");
}

function validateForm(form) {
  let valid = true;
  for (const input of form.querySelectorAll("input")) {
    if (["password", "confirmPassword"].includes(input.name) && form === registerForm) {
      const length = Array.from(input.value).length;
      if (length < 6 || length > 20) {
        showFieldError(form, input.name, "密码须为 6–20 个字符");
        valid = false;
        continue;
      }
    }
    if (!input.checkValidity()) {
      const message = input.validity.valueMissing ? "此字段为必填项" : "格式或长度不符合要求";
      showFieldError(form, input.name, message);
      valid = false;
    }
  }
  return valid;
}

function showFieldError(form, fieldName, message) {
  const target = form.querySelector(`[data-error="${CSS.escape(fieldName)}"]`);
  const input = form.elements.namedItem(fieldName);
  if (target) target.textContent = message;
  input?.setAttribute("aria-invalid", "true");
}

function setNotice(message, tone = "") {
  notice.textContent = message;
  if (tone) notice.dataset.tone = tone;
  else delete notice.dataset.tone;
}
