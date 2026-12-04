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

  const labels = readJsonScript("barang-keluar-labels", []);
  const unitData = readJsonScript("barang-keluar-unit-data", []);
  const unitColors = readJsonScript("barang-keluar-unit-colors", []);
  const freqData = readJsonScript("barang-keluar-frekuensi-data", []);
  const freqColors = readJsonScript("barang-keluar-frekuensi-colors", []);

  const unitCanvas = document.getElementById("barangKeluarUnitChart");
  if (unitCanvas) {
    new Chart(unitCanvas, {
      type: "bar",
      data: {
        labels: labels.length ? labels : ["Belum Ada Data"],
        datasets: [
          {
            label: "Jumlah Unit Keluar",
            data: labels.length ? unitData : [0],
            backgroundColor: labels.length ? unitColors : ["#E5E7EB"],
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

  const freqCanvas = document.getElementById("barangKeluarFrekuensiChart");
  if (freqCanvas) {
    new Chart(freqCanvas, {
      type: "doughnut",
      data: {
        labels: labels.length ? labels : ["Belum Ada Data"],
        datasets: [
          {
            label: "Frekuensi Transaksi",
            data: labels.length ? freqData : [0],
            backgroundColor: labels.length ? freqColors : ["#E5E7EB"],
            borderWidth: 2,
            borderColor: "#ffffff",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "62%",
        plugins: {
          legend: {
            position: "right",
            labels: { boxWidth: 12, font: { size: 12 } },
          },
        },
      },
    });
  }
});
