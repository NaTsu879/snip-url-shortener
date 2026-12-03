// Home page: live validation + create a short link with fetch() (the form also works without JS).
"use strict";

(() => {
  const form = document.getElementById("shorten-form");
  if (!form) return;

  const urlInput = form.querySelector("#id_url");
  const aliasInput = form.querySelector("#id_alias");
  const titleInput = form.querySelector("#id_title");
  const expiresInput = form.querySelector("#id_expires_at");
  const button = document.getElementById("shorten-button");
  const ALIAS_RE = /^[A-Za-z0-9-]{3,30}$/;

  function setError(field, message) {
    const el = document.getElementById("error-" + field);
    if (el) el.textContent = message || "";
    const input = { url: urlInput, alias: aliasInput, expires_at: expiresInput }[field];
    if (input) input.setAttribute("aria-invalid", message ? "true" : "false");
  }

  function clearErrors() {
    ["url", "alias", "expires_at", "form"].forEach((f) => setError(f, ""));
  }

  function checkUrl(value) {
    value = value.trim();
    if (!value) return "Paste a link to shorten.";
    let parsed;
    try {
      parsed = new URL(value);
    } catch {
      return "That doesn't look like a valid link. Include https://";
    }
    if (!["http:", "https:"].includes(parsed.protocol)) return "Only http:// and https:// links can be shortened.";
    if (parsed.host === window.location.host) return "Links to Snip itself can't be shortened.";
    return "";
  }

  function checkAlias(value) {
    value = value.trim();
    if (!value) return "";
    return ALIAS_RE.test(value) ? "" : "Use 3–30 letters, numbers or dashes.";
  }

  // Live validation: show problems as the user types (only once they've typed something).
  urlInput.addEventListener("input", () => setError("url", urlInput.value ? checkUrl(urlInput.value) : ""));
  aliasInput?.addEventListener("input", () => setError("alias", checkAlias(aliasInput.value)));

  // Friendly fix-up: "example.com" -> "https://example.com"
  urlInput.addEventListener("blur", () => {
    const v = urlInput.value.trim();
    if (v && !/^[a-z][a-z0-9+.-]*:/i.test(v) && /\./.test(v)) {
      urlInput.value = "https://" + v;
      setError("url", checkUrl(urlInput.value));
    }
  });

  function showResult(link) {
    const result = document.getElementById("result");
    const anchor = document.getElementById("result-link");
    anchor.href = link.short_url;
    anchor.textContent = link.short_url;
    document.getElementById("result-target").textContent = "→ " + link.target_url;
    document.getElementById("result-qr").src = link.qr_url;
    document.getElementById("result-qr-download").href = link.qr_url + "?download=1";
    const stats = document.getElementById("result-stats");
    if (link.stats_url) {
      stats.href = link.stats_url;
      stats.hidden = false;
    } else {
      stats.hidden = true;
    }
    result.hidden = false;
    result.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearErrors();

    const urlProblem = checkUrl(urlInput.value);
    const aliasProblem = aliasInput ? checkAlias(aliasInput.value) : "";
    if (urlProblem || aliasProblem) {
      setError("url", urlProblem);
      setError("alias", aliasProblem);
      (urlProblem ? urlInput : aliasInput).focus();
      return;
    }

    const body = { url: urlInput.value.trim() };
    if (aliasInput?.value.trim()) body.alias = aliasInput.value.trim();
    if (titleInput?.value.trim()) body.title = titleInput.value.trim();
    // datetime-local is the user's local time: send it with the timezone so the server stores the right instant
    if (expiresInput?.value) body.expires_at = new Date(expiresInput.value).toISOString();

    button.disabled = true;
    button.textContent = "Shortening…";
    try {
      const link = await Snip.api("/api/links/", { method: "POST", body });
      showResult(link);
      form.reset();
      Snip.toast("Short link created");
    } catch (err) {
      const field = err.field && document.getElementById("error-" + err.field) ? err.field : "form";
      setError(field, err.message || "Something went wrong.");
    } finally {
      button.disabled = false;
      button.textContent = "Shorten";
    }
  });
})();
