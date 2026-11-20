document.addEventListener("DOMContentLoaded", function () {
  /* =====================================================
       ELEMENT
    ===================================================== */

  const searchInput = document.getElementById("search-pesanan");

  const statusFilter = document.getElementById("filter-status");

  const layananFilter = document.getElementById("filter-layanan");

  const resetButton = document.getElementById("reset-filter");

  const tableRows = document.querySelectorAll(
    "#tabel-pesanan tbody tr.data-pesanan",
  );

  /* =====================================================
       FILTER DATA
    ===================================================== */

  function filterData() {
    const search = searchInput.value.toLowerCase().trim();

    const status = statusFilter.value;

    const layanan = layananFilter.value;

    tableRows.forEach(function (row) {
      const kode = row.dataset.kode.toLowerCase();

      const nama = row.dataset.nama.toLowerCase();

      const rowStatus = row.dataset.status;

      const rowLayanan = row.dataset.layanan;

      /* SEARCH */

      const cocokSearch = kode.includes(search) || nama.includes(search);

      /* STATUS */

      const cocokStatus = status === "" || rowStatus === status;

      /* LAYANAN */

      const cocokLayanan = layanan === "" || rowLayanan === layanan;

      /* HASIL FILTER */

      if (cocokSearch && cocokStatus && cocokLayanan) {
        row.style.display = "";
      } else {
        row.style.display = "none";
      }
    });
  }

  /* =====================================================
       SEARCH
    ===================================================== */

  searchInput.addEventListener("input", filterData);

  /* =====================================================
       FILTER STATUS
    ===================================================== */

  statusFilter.addEventListener("change", filterData);

  /* =====================================================
       FILTER LAYANAN
    ===================================================== */

  layananFilter.addEventListener("change", filterData);

  /* =====================================================
       RESET FILTER
    ===================================================== */

  resetButton.addEventListener("click", function () {
    searchInput.value = "";

    statusFilter.value = "";

    layananFilter.value = "";

    filterData();
  });
});
