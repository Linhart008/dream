import { apiRequest, refreshCsrfToken, ApiError } from "./api.js";
import { initializeAuth, setAuthNotice, showAuthTab } from "./auth.js";
import { initializeConstellation } from "./constellation.js";
import { initializeDream } from "./dream.js";
import { initializeHistory, openHistory } from "./history.js";

const authView = document.querySelector("#auth-view");
const homeView = document.querySelector("#home-view");
const header = document.querySelector("#app-header");
const usernameLabel = document.querySelector("#current-username");
const pageViews = {
  home: homeView,
  constellation: document.querySelector("#constellation-view"),
  dream: document.querySelector("#dream-view"),
  history: document.querySelector("#history-view"),
};
const logoutButtons = [document.querySelector("#logout-button"), document.querySelector("#home-logout")];
let currentUser = null;

initializeAuth((user) => {
  currentUser = user;
  showPage("home");
});
initializeConstellation();
initializeDream();
initializeHistory();

for (const button of logoutButtons) button.addEventListener("click", logout);

for (const control of document.querySelectorAll("[data-route]")) {
  control.addEventListener("click", (event) => {
    event.preventDefault();
    const destination = control.dataset.route;
    if (currentUser) showPage(destination);
  });
}

document.addEventListener("star-dream:unauthorized", () => {
  currentUser = null;
  showPage("auth");
});

async function boot() {
  try {
    await refreshCsrfToken();
    const data = await apiRequest("/api/auth/me");
    currentUser = data.user;
    showPage("home");
  } catch (error) {
    currentUser = null;
    showPage("auth");
    if (error instanceof ApiError && error.code !== "AUTH_REQUIRED") {
      setAuthNotice(error.message, "error");
    }
  }
}

function showPage(pageName) {
  if (!currentUser || !pageViews[pageName]) pageName = "auth";
  const isAuthenticated = pageName !== "auth";
  authView.hidden = isAuthenticated;
  header.hidden = !isAuthenticated;
  for (const [name, view] of Object.entries(pageViews)) view.hidden = name !== pageName;
  if (isAuthenticated) {
    usernameLabel.textContent = currentUser.username;
    history.replaceState(null, "", `#${pageName}`);
    for (const link of document.querySelectorAll(".topbar__link")) {
      if (link.dataset.route === pageName) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
    if (pageName === "history") openHistory();
  } else {
    history.replaceState(null, "", "#auth");
  }
}

async function logout() {
  let completed = false;
  for (const button of logoutButtons) button.disabled = true;
  try {
    await apiRequest("/api/auth/logout", { method: "POST" });
    completed = true;
  } catch (error) {
    if (error instanceof ApiError && error.code === "AUTH_REQUIRED") {
      completed = true;
    } else {
      setAuthNotice(error instanceof ApiError ? error.message : "退出请求未完成，请重试", "error");
      return;
    }
  } finally {
    for (const button of logoutButtons) button.disabled = false;
  }
  if (completed) {
    currentUser = null;
    await refreshCsrfToken().catch(() => null);
    showPage("auth");
    showAuthTab("login", "已退出");
  }
}

boot();
