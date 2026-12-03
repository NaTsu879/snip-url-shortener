// Dashboard: instant search, copy, enable/disable and delete without reloading the page.
"use strict";

(() => {
  const table = document.querySelector(".links-table");
  if (!table) return;

  const search = document.getElementById("search");
  const count = document.getElementById("search-count");
  const noResults = document.getElementById("no-results");
  const rows = () => Array.from(table.querySelectorAll("tbody tr"));

  function applySearch() {
    const terms = search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    let visible = 0;
    rows().forEach((row) => {
      const match = terms.every((t) => row.dataset.search.includes(t));
      row.hidden = !match;
      if (match) visible++;
    });
    count.textContent = terms.length ? `${visible} match${visible === 1 ? "" : "es"}` : "";
    noResults.hidden = visible > 0;
  }
  search?.addEventListener("input", applySearch);

  table.addEventListener("click", async (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    const row = button.closest("tr");
    const code = row.dataset.code;

    if (button.classList.contains("copy-short")) {
      const link = row.querySelector("[data-short-url]");
      Snip.copyText(link.dataset.shortUrl, button);
      return;
    }

    if (button.classList.contains("toggle-active")) {
      const makeActive = button.dataset.active !== "true";
      button.disabled = true;
      try {
        const link = await Snip.api(`/api/links/${code}/`, { method: "PATCH", body: { is_active: makeActive } });
        button.dataset.active = String(link.is_active);
        button.textContent = link.is_active ? "Disable" : "Enable";
        const badge = row.querySelector("[data-status]");
        if (badge) {
          badge.textContent = link.is_active ? "Active" : "Disabled";
          badge.className = "badge " + (link.is_active ? "badge-active" : "badge-disabled");
        }
        Snip.toast(link.is_active ? "Link enabled" : "Link disabled");
      } catch (err) {
        Snip.toast(err.message, { error: true });
      } finally {
        button.disabled = false;
      }
      return;
    }

    if (button.classList.contains("delete-link")) {
      if (!window.confirm(`Delete /${code}? Its click history is deleted too.`)) return;
      row.classList.add("row-removing");
      try {
        await Snip.api(`/api/links/${code}/`, { method: "DELETE" });
        row.remove();
        Snip.toast("Link deleted");
        if (!rows().length) window.location.reload(); // show the empty state
        else applySearch();
      } catch (err) {
        row.classList.remove("row-removing");
        Snip.toast(err.message, { error: true });
      }
    }
  });
})();
