// Shared helpers: CSRF-aware fetch for our JSON API, copy buttons, toasts.
"use strict";

window.Snip = (() => {
  function getCookie(name) {
    const match = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)"));
    return match ? decodeURIComponent(match[1]) : null;
  }

  /** fetch() wrapper: sends JSON + Django's CSRF token, throws {error, message, field} on failure. */
  async function api(url, { method = "GET", body } = {}) {
    const headers = { Accept: "application/json" };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (method !== "GET") headers["X-CSRFToken"] = getCookie("csrftoken") || "";

    let response;
    try {
      response = await fetch(url, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
        credentials: "same-origin",
      });
    } catch {
      throw { error: "network_error", message: "Can't reach the server. Check your connection." };
    }
    if (response.status === 204) return null;
    const data = await response.json().catch(() => null);
    if (!response.ok) {
      throw data && data.error ? data : { error: "http_" + response.status, message: `Request failed (${response.status}).` };
    }
    return data;
  }

  let toastTimer;
  function toast(message, { error = false } = {}) {
    let el = document.querySelector(".toast");
    if (!el) {
      el = document.createElement("div");
      el.className = "toast";
      el.setAttribute("role", "status");
      document.body.appendChild(el);
    }
    el.textContent = message;
    el.classList.toggle("error", error);
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2200);
  }

  async function copyText(text, button) {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      // Older browsers / non-HTTPS: fall back to a hidden textarea
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    if (button) {
      const original = button.textContent;
      button.textContent = "Copied!";
      setTimeout(() => (button.textContent = original), 1500);
    }
    toast("Copied to clipboard");
  }

  // Any <button class="copy-button" data-copy-target="#selector"> copies that element's text/href.
  document.addEventListener("click", (event) => {
    const button = event.target.closest(".copy-button[data-copy-target]");
    if (!button) return;
    const target = document.querySelector(button.dataset.copyTarget);
    if (target) copyText(target.href || target.textContent.trim(), button);
  });

  return { api, toast, copyText, getCookie };
})();
