document.addEventListener("DOMContentLoaded", function () {
  if (typeof Chart === "undefined") {
    return;
  }

  function readJsonScript(id, fallback) {
    const el = document.getElementById(id);
    if (!el) {
      return fallback;
    }
    try {
      return JSON.parse(el.textContent);
    } catch (err) {
      return fallback;
    }
  }

  const labels = readJsonScript("menu-terlaris-labels", []);
  const porsiData = readJsonScript("menu-terlaris-porsi-data", []);
  const porsiColors = readJsonScript("menu-terlaris-porsi-colors", []);
  const omzetData = readJsonScript("menu-terlaris-omzet-data", []);
  const omzetColors = readJsonScript("menu-terlaris-omzet-colors", []);

  const porsiCanvas = document.getElementById("menuTerlarisPorsiChart");
  if (porsiCanvas) {
    new Chart(porsiCanvas, {
      type: "bar",
      data: {
        labels: labels.length ? labels : ["Belum Ada Data"],
        datasets: [
          {
            label: "Total Terjual (Porsi)",
            data: labels.length ? porsiData : [0],
            backgroundColor: labels.length ? porsiColors : ["#E5E7EB"],
            borderRadius: 8,
            maxBarThickness: 42,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
        },
        scales: {
          y: {
            beginAtZero: true,
            ticks: { precision: 0 },
          },
        },
      },
    });
  }

  const omzetCanvas = document.getElementById("menuTerlarisOmzetChart");
  if (omzetCanvas) {
    new Chart(omzetCanvas, {
      type: "bar",
      data: {
        labels: labels.length ? labels : ["Belum Ada Data"],
        datasets: [
          {
            label: "Pendapatan (Rp)",
            data: labels.length ? omzetData : [0],
            backgroundColor: labels.length ? omzetColors : ["#E5E7EB"],
            borderRadius: 8,
            maxBarThickness: 42,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
        },
        scales: {
          y: {
            beginAtZero: true,
            ticks: {
              callback: function (value) {
                return "Rp " + Number(value).toLocaleString("id-ID");
              },
            },
          },
        },
      },
    });
  }
});
