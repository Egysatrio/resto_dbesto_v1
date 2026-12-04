// Chart.js for Laporan Penjualan (status)
document.addEventListener("DOMContentLoaded", function () {

    const canvas = document.getElementById("pesananChart");

    if (!canvas) {
        return;
    }

    const labels = JSON.parse(document.getElementById("chart-labels").textContent);
    const data = JSON.parse(document.getElementById("chart-data").textContent);
    const colors = JSON.parse(document.getElementById("chart-colors").textContent);

    const ctx = canvas.getContext("2d");

    const config = {
        type: "bar",
        data: {
            labels: labels,
            datasets: [
                {
                    label: "Jumlah Pesanan",
                    data: data,
                    backgroundColor: colors,
                    borderColor: colors,
                    borderWidth: 1,
                    borderRadius: 6,
                    barPercentage: 0.65,
                    categoryPercentage: 0.85,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: false,
                },
                tooltip: {
                    backgroundColor: "#202020",
                    titleColor: "#FFFFFF",
                    bodyColor: "#FFFFFF",
                    padding: 12,
                    cornerRadius: 8,
                    displayColors: false,
                },
            },
            scales: {
                y: {
                    beginAtZero: true,
                    border: {
                        display: false,
                    },
                    grid: {
                        color: "#EEEEEE",
                    },
                    ticks: {
                        color: "#777777",
                    },
                },
                x: {
                    grid: {
                        display: false,
                    },
                    ticks: {
                        color: "#777777",
                    },
                },
            },
        },
    };

    new Chart(canvas, config);
});
