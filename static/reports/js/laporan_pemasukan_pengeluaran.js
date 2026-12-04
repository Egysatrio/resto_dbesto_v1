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

  const compLabels = readJsonScript("arus-kas-perbandingan-labels", []);
  const compData = readJsonScript("arus-kas-perbandingan-data", []);
  const compColors = readJsonScript("arus-kas-perbandingan-colors", []);

  const trenLabels = readJsonScript("arus-kas-tren-labels", []);
  const trenInData = readJsonScript("arus-kas-tren-pemasukan", []);
  const trenOutData = readJsonScript("arus-kas-tren-pengeluaran", []);

  const compCanvas = document.getElementById("arusKasPerbandinganChart");
  if (compCanvas) {
    new Chart(compCanvas, {
      type: "bar",
      data: {
        labels: compLabels.length ? compLabels : ["Pemasukan", "Pengeluaran"],
        datasets: [
          {
            label: "Nominal (Rp)",
            data: compData.length ? compData : [0, 0],
            backgroundColor: compColors.length
              ? compColors
              : ["#16A34A", "#D9232E"],
            borderRadius: 8,
            maxBarThickness: 64,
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

  const trenCanvas = document.getElementById("arusKasTrenChart");
  if (trenCanvas) {
    new Chart(trenCanvas, {
      type: "line",
      data: {
        labels: trenLabels.length ? trenLabels : ["Hari 1"],
        datasets: [
          {
            label: "Pemasukan",
            data: trenInData.length ? trenInData : [0],
            borderColor: "#16A34A",
            backgroundColor: "rgba(22, 163, 74, 0.14)",
            tension: 0.35,
            fill: true,
          },
          {
            label: "Pengeluaran",
            data: trenOutData.length ? trenOutData : [0],
            borderColor: "#D9232E",
            backgroundColor: "rgba(217, 35, 46, 0.12)",
            tension: 0.35,
            fill: true,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: "top",
          },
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
