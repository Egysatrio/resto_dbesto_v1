/* =========================================================
   GRAFIK STATISTIK MODERN LAPORAN BARANG MASUK ADMIN
   File: static/reports/js/laporan_barang_masuk.js
   ========================================================= */

(function () {
  "use strict";

  const FALLBACK_PALETTE = [
    "#D9232E",
    "#16A34A",
    "#F5B700",
    "#2563EB",
    "#E86F1C",
    "#6D28D9",
    "#0284C7",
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

  function formatCompactValue(value, isCurrency) {
    const num = Number(value) || 0;
    if (isCurrency) {
      if (num >= 1000000) {
        return (
          "Rp " +
          (num / 1000000).toLocaleString("id-ID", {
            maximumFractionDigits: 1,
          }) +
          "jt"
        );
      }
      if (num >= 1000) {
        return "Rp " + Math.round(num / 1000).toLocaleString("id-ID") + "rb";
      }
      return "Rp " + num.toLocaleString("id-ID");
    }
    return num.toLocaleString("id-ID", { maximumFractionDigits: 2 });
  }

  function createValueLabelPlugin(isCurrency) {
    return {
      id: "barValueLabelPlugin_" + (isCurrency ? "rp" : "unit"),
      afterDatasetsDraw: function (chart) {
        const ctx = chart.ctx;
        const dataset = chart.data.datasets[0];
        const meta = chart.getDatasetMeta(0);
        if (!dataset || !meta || !meta.data) {
          return;
        }

        ctx.save();
        ctx.font =
          "700 11px system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif";
        ctx.fillStyle = "#181A1F";
        ctx.textAlign = "center";
        ctx.textBaseline = "bottom";

        meta.data.forEach(function (bar, index) {
          const val = Number(dataset.data[index]) || 0;
          ctx.fillText(formatCompactValue(val, isCurrency), bar.x, bar.y - 6);
        });
        ctx.restore();
      },
    };
  }

  function bindAutoSubmitOnDate() {
    const dateInput = document.getElementById("tanggal");
    const form = document.getElementById("filterBarangMasukForm");
    if (dateInput && form) {
      dateInput.addEventListener("change", function () {
        form.submit();
      });
    }
  }

  function renderBarChart(config) {
    const canvas = document.getElementById(config.canvasId);
    if (!canvas || typeof Chart === "undefined") {
      return;
    }

    const rawLabels = parseJsonScript(config.labelsId, []);
    const rawData = parseJsonScript(config.dataId, []);
    const rawColors = parseJsonScript(config.colorsId, []);

    const hasData = rawLabels.length > 0 && rawData.length > 0;
    const labelsData = hasData ? rawLabels.map(String) : ["Belum Ada Data"];
    const valuesData = hasData
      ? rawData.map(function (v) {
          const n = Number(v);
          return Number.isFinite(n) && n >= 0 ? n : 0;
        })
      : [0];

    while (valuesData.length < labelsData.length) {
      valuesData.push(0);
    }
    while (valuesData.length > labelsData.length) {
      valuesData.pop();
    }

    const baseColors = valuesData.map(function (_, idx) {
      if (
        Array.isArray(rawColors) &&
        typeof rawColors[idx] === "string" &&
        rawColors[idx].trim() !== ""
      ) {
        return rawColors[idx].trim();
      }
      return FALLBACK_PALETTE[idx % FALLBACK_PALETTE.length];
    });

    const totalKeseluruhan = valuesData.reduce(function (acc, cur) {
      return acc + cur;
    }, 0);
    const maxVal = Math.max.apply(null, valuesData.concat([1]));
    const isCurrency = Boolean(config.isCurrency);

    const existingChart = Chart.getChart(canvas);
    if (existingChart) {
      existingChart.destroy();
    }

    const ctx = canvas.getContext("2d");
    new Chart(ctx, {
      type: "bar",
      data: {
        labels: labelsData,
        datasets: [
          {
            label: config.datasetLabel || "Nilai",
            data: valuesData,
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
            maxBarThickness: 54,
            barPercentage: 0.64,
            categoryPercentage: 0.75,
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
                if (isCurrency) {
                  return (
                    " Rp " +
                    nilai.toLocaleString("id-ID") +
                    " (" +
                    persen +
                    "%)"
                  );
                }
                return (
                  " " +
                  nilai.toLocaleString("id-ID", { maximumFractionDigits: 2 }) +
                  " unit (" +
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
                size: 11,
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
              precision: isCurrency ? 0 : undefined,
              color: "#4B5563",
              padding: 10,
              font: {
                size: 11.5,
                weight: "500",
              },
              callback: function (val) {
                return formatCompactValue(val, isCurrency);
              },
            },
          },
        },
      },
      plugins: [createValueLabelPlugin(isCurrency)],
    });
  }

  function initBarangMasukCharts() {
    renderBarChart({
      canvasId: "barangMasukUnitChart",
      labelsId: "barang-masuk-labels",
      dataId: "barang-masuk-unit-data",
      colorsId: "barang-masuk-unit-colors",
      datasetLabel: "Jumlah Unit Masuk",
      isCurrency: false,
    });

    renderBarChart({
      canvasId: "barangMasukBiayaChart",
      labelsId: "barang-masuk-labels",
      dataId: "barang-masuk-biaya-data",
      colorsId: "barang-masuk-biaya-colors",
      datasetLabel: "Total Biaya (Rp)",
      isCurrency: true,
    });
  }

  function initAll() {
    bindAutoSubmitOnDate();
    initBarangMasukCharts();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAll);
  } else {
    initAll();
  }
})();
