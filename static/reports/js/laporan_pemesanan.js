/* =========================================================
   GRAFIK STATISTIK MODERN LAPORAN PESANAN ADMIN
   File: static/reports/js/laporan_pemesanan.js
   ========================================================= */

(function () {
  "use strict";

  const FALLBACK_PALETTE = [
    "#D9232E",
    "#F5B700",
    "#E86F1C",
    "#16A34A",
    "#C81E1E",
    "#4B5563",
  ];

  function parseJsonScript(elementId, fallbackValue) {
    const el = document.getElementById(elementId);
    if (!el || !el.textContent) {
      return fallbackValue;
    }
    try {
      let parsed = JSON.parse(el.textContent);
      if (typeof parsed === "string") {
        parsed = JSON.parse(parsed);
      }
      return Array.isArray(parsed) ? parsed : fallbackValue;
    } catch (err) {
      return fallbackValue;
    }
  }

  function hexToRgba(hex, alpha) {
    const cleanHex = String(hex || "")
      .replace("#", "")
      .trim();
    if (cleanHex.length !== 6) {
      return "rgba(217, 35, 46, " + alpha + ")";
    }
    const r = parseInt(cleanHex.substring(0, 2), 16);
    const g = parseInt(cleanHex.substring(2, 4), 16);
    const b = parseInt(cleanHex.substring(4, 6), 16);
    if (Number.isNaN(r) || Number.isNaN(g) || Number.isNaN(b)) {
      return "rgba(217, 35, 46, " + alpha + ")";
    }
    return "rgba(" + r + ", " + g + ", " + b + ", " + alpha + ")";
  }

  function createBarGradient(ctx, chartArea, baseHex) {
    if (!chartArea) {
      return baseHex;
    }
    const gradient = ctx.createLinearGradient(
      0,
      chartArea.top,
      0,
      chartArea.bottom,
    );
    gradient.addColorStop(0, hexToRgba(baseHex, 0.96));
    gradient.addColorStop(1, hexToRgba(baseHex, 0.58));
    return gradient;
  }

  const barValueLabelPlugin = {
    id: "barValueLabelPlugin",
    afterDatasetsDraw: function (chart) {
      const ctx = chart.ctx;
      const dataset = chart.data.datasets[0];
      const meta = chart.getDatasetMeta(0);
      if (!dataset || !meta || !meta.data) {
        return;
      }

      ctx.save();
      ctx.font =
        "700 12px system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif";
      ctx.fillStyle = "#181A1F";
      ctx.textAlign = "center";
      ctx.textBaseline = "bottom";

      meta.data.forEach(function (bar, index) {
        const val = Number(dataset.data[index]) || 0;
        ctx.fillText(val.toLocaleString("id-ID"), bar.x, bar.y - 6);
      });
      ctx.restore();
    },
  };

  function initPesananChart() {
    const canvas = document.getElementById("pesananChart");
    if (!canvas || typeof Chart === "undefined") {
      return;
    }

    const rawLabels = parseJsonScript("pesanan-chart-labels", []);
    const rawData = parseJsonScript("pesanan-chart-data", []);
    const rawColors = parseJsonScript("pesanan-chart-colors", []);

    const hasData = rawLabels.length > 0 && rawData.length > 0;
    const labelsPesanan = hasData ? rawLabels.map(String) : ["Belum Ada Data"];
    const dataPesanan = hasData
      ? rawData.map(function (v) {
          const n = Number(v);
          return Number.isFinite(n) && n >= 0 ? n : 0;
        })
      : [0];

    const baseColors = dataPesanan.map(function (_, idx) {
      if (typeof rawColors[idx] === "string" && rawColors[idx].trim() !== "") {
        return rawColors[idx].trim();
      }
      return FALLBACK_PALETTE[idx % FALLBACK_PALETTE.length];
    });

    const totalKeseluruhan = dataPesanan.reduce(function (acc, cur) {
      return acc + cur;
    }, 0);
    const maxVal = Math.max.apply(null, dataPesanan.concat([1]));

    const existingChart = Chart.getChart(canvas);
    if (existingChart) {
      existingChart.destroy();
    }

    const ctx = canvas.getContext("2d");
    new Chart(ctx, {
      type: "bar",
      data: {
        labels: labelsPesanan,
        datasets: [
          {
            label: "Jumlah Pesanan",
            data: dataPesanan,
            backgroundColor: function (context) {
              const chart = context.chart;
              const hex = baseColors[context.dataIndex] || FALLBACK_PALETTE[0];
              return createBarGradient(chart.ctx, chart.chartArea, hex);
            },
            hoverBackgroundColor: baseColors,
            borderColor: baseColors,
            borderWidth: 1.5,
            borderRadius: {
              topLeft: 10,
              topRight: 10,
              bottomLeft: 0,
              bottomRight: 0,
            },
            borderSkipped: "bottom",
            maxBarThickness: 58,
            barPercentage: 0.62,
            categoryPercentage: 0.72,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        layout: {
          padding: {
            top: 24,
            right: 8,
            left: 4,
            bottom: 0,
          },
        },
        animation: {
          duration: 450,
          easing: "easeOutQuart",
        },
        plugins: {
          legend: {
            display: false,
          },
          tooltip: {
            enabled: true,
            backgroundColor: "#181A1F",
            titleColor: "#FFFFFF",
            bodyColor: "#F8F9FB",
            borderColor: "rgba(245, 183, 0, 0.45)",
            borderWidth: 1,
            padding: 12,
            cornerRadius: 10,
            displayColors: true,
            boxPadding: 5,
            callbacks: {
              label: function (context) {
                const nilai = Number(context.parsed.y) || 0;
                const persen =
                  totalKeseluruhan > 0
                    ? ((nilai / totalKeseluruhan) * 100).toFixed(1)
                    : "0.0";
                return (
                  " " +
                  nilai.toLocaleString("id-ID") +
                  " pesanan (" +
                  persen +
                  "%)"
                );
              },
            },
          },
        },
        scales: {
          x: {
            border: {
              display: false,
            },
            grid: {
              display: false,
            },
            ticks: {
              color: "#181A1F",
              padding: 8,
              font: {
                weight: "700",
                size: 12,
              },
            },
          },
          y: {
            beginAtZero: true,
            suggestedMax: maxVal + Math.max(1, Math.ceil(maxVal * 0.15)),
            border: {
              display: false,
              dash: [4, 4],
            },
            grid: {
              color: "rgba(24, 26, 31, 0.08)",
              tickLength: 0,
            },
            ticks: {
              precision: 0,
              color: "#4B5563",
              padding: 10,
              font: {
                size: 12,
                weight: "500",
              },
            },
          },
        },
      },
      plugins: [barValueLabelPlugin],
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initPesananChart);
  } else {
    initPesananChart();
  }
})();
