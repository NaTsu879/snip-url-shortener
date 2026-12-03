// Analytics page: loads /api/links/<code>/stats/ and draws Chart.js charts.
"use strict";

(() => {
  const root = document.getElementById("stats");
  if (!root) return;

  const daysSelect = document.getElementById("days");
  const COLORS = { mobile: "#4f46e5", desktop: "#06b6d4", tablet: "#f59e0b", bot: "#a1a1aa" };
  let dailyChart = null;
  let deviceChart = null;

  const number = (n) => n.toLocaleString();

  function renderBarList(el, items, labelKey) {
    el.innerHTML = "";
    if (!items.length) {
      el.innerHTML = '<li class="muted">No clicks yet.</li>';
      return;
    }
    const max = Math.max(...items.map((i) => i.clicks));
    for (const item of items) {
      const li = document.createElement("li");
      const label = document.createElement("span");
      label.textContent = item[labelKey];
      const value = document.createElement("span");
      value.className = "muted";
      value.textContent = number(item.clicks);
      const bar = document.createElement("div");
      bar.className = "bar";
      bar.innerHTML = `<span style="width:${Math.max(4, (item.clicks / max) * 100)}%"></span>`;
      li.append(label, value, bar);
      el.appendChild(li);
    }
  }

  function renderCharts(data) {
    const labels = data.daily.map((d) =>
      new Date(d.date + "T00:00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" }),
    );
    const values = data.daily.map((d) => d.clicks);

    if (dailyChart) dailyChart.destroy();
    dailyChart = new Chart(document.getElementById("daily-chart"), {
      type: "line",
      data: {
        labels,
        datasets: [{
          label: "Clicks",
          data: values,
          borderColor: "#4f46e5",
          backgroundColor: "rgba(79, 70, 229, 0.12)",
          fill: true,
          tension: 0.3,
          pointRadius: data.days > 31 ? 0 : 3,
        }],
      },
      options: {
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true, ticks: { precision: 0 } }, x: { ticks: { maxTicksLimit: 10 } } },
      },
    });

    const deviceNames = Object.keys(data.devices);
    if (deviceChart) deviceChart.destroy();
    deviceChart = new Chart(document.getElementById("device-chart"), {
      type: "doughnut",
      data: {
        labels: deviceNames.map((d) => d[0].toUpperCase() + d.slice(1)),
        datasets: [{
          data: deviceNames.map((d) => data.devices[d]),
          backgroundColor: deviceNames.map((d) => COLORS[d] || "#94a3b8"),
          borderWidth: 0,
        }],
      },
      options: { maintainAspectRatio: false, cutout: "62%", plugins: { legend: { position: "bottom" } } },
    });
  }

  async function load() {
    root.setAttribute("aria-busy", "true");
    document.getElementById("stats-error").textContent = "";
    try {
      const data = await Snip.api(`${root.dataset.url}?days=${daysSelect.value}`);
      const totalDevices = Object.values(data.devices).reduce((a, b) => a + b, 0);
      document.getElementById("total-clicks").textContent = number(data.total_clicks);
      document.getElementById("all-time-clicks").textContent = number(data.all_time_clicks);
      document.getElementById("top-referrer").textContent = data.top_referrers[0]?.referrer ?? "–";
      document.getElementById("mobile-share").textContent = totalDevices
        ? Math.round(((data.devices.mobile || 0) / totalDevices) * 100) + "%"
        : "–";
      renderBarList(document.getElementById("referrers"), data.top_referrers, "referrer");
      renderBarList(document.getElementById("browsers"), data.browsers, "browser");
      if (window.Chart) renderCharts(data);
      else document.getElementById("stats-error").textContent = "Charts couldn't load (Chart.js CDN blocked?).";
    } catch (err) {
      document.getElementById("stats-error").textContent = err.message || "Couldn't load stats.";
    } finally {
      root.setAttribute("aria-busy", "false");
    }
  }

  daysSelect.addEventListener("change", load);
  load();
})();
