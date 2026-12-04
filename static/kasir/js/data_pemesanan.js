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

  /* =====================================================
     SWEETALERT2 KONFIRMASI PESANAN
     ===================================================== */

  document
    .querySelectorAll(".form-konfirmasi-pesanan")
    .forEach(function (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();

        Swal.fire({
          title: "Konfirmasi Pesanan",
          text: "Apakah Anda yakin ingin mengonfirmasi pesanan ini dan meneruskannya ke dapur?",
          icon: "question",
          showCancelButton: true,
          confirmButtonText: "Ya, Konfirmasi",
          cancelButtonText: "Batal",
        }).then(function (result) {
          if (result.isConfirmed) {
            form.submit();
          }
        });
      });
    });

  document.querySelectorAll(".form-batalkan-pesanan").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      event.preventDefault();

      Swal.fire({
        title: "Batalkan Pesanan",
        text: "Apakah Anda yakin ingin membatalkan pesanan ini?",
        icon: "warning",
        showCancelButton: true,
        confirmButtonText: "Ya, Batalkan",
        cancelButtonText: "Batal",
      }).then(function (result) {
        if (result.isConfirmed) {
          form.submit();
        }
      });
    });
  });
});
