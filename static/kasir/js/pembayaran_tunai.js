document.addEventListener("DOMContentLoaded", function () {
  const totalElement = document.getElementById("total-tagihan");
  const inputUang = document.getElementById("jumlah_diterima");
  const kembalianElement = document.getElementById("jumlah-kembalian");
  const pesanValidasi = document.getElementById("pesan-validasi");
  const tombolKonfirmasi = document.getElementById("btn-konfirmasi");
  const form = document.getElementById("form-pembayaran");

  if (!totalElement || !inputUang) return;

  const totalTagihan = Number(totalElement.dataset.total);

  const formatRupiah = (angka) => {
    return "Rp " + angka.toLocaleString("id-ID");
  };

  function hitungKembalian() {
    const uangDiterima = Number(inputUang.value);

    kembalianElement.textContent = formatRupiah(0);

    pesanValidasi.textContent = "";
    pesanValidasi.className = "validation-message";

    tombolKonfirmasi.disabled = true;

    if (!inputUang.value || uangDiterima <= 0) {
      return;
    }

    if (!Number.isSafeInteger(uangDiterima)) {
      pesanValidasi.textContent =
        "Nominal harus berupa bilangan bulat yang valid.";
      pesanValidasi.classList.add("error");
      return;
    }

    if (uangDiterima < totalTagihan) {
      const kekurangan = totalTagihan - uangDiterima;

      pesanValidasi.textContent = "Uang kurang " + formatRupiah(kekurangan);

      pesanValidasi.classList.add("error");

      return;
    }

    const kembalian = uangDiterima - totalTagihan;

    kembalianElement.textContent = formatRupiah(kembalian);

    pesanValidasi.textContent = "Nominal pembayaran mencukupi.";

    pesanValidasi.classList.add("success");

    tombolKonfirmasi.disabled = false;
  }

  inputUang.addEventListener("input", hitungKembalian);

  // NOMINAL CEPAT
  document.querySelectorAll(".quick-btn").forEach((button) => {
    button.addEventListener("click", function () {
      inputUang.value = this.dataset.amount;

      hitungKembalian();
    });
  });

  // KONFIRMASI PEMBAYARAN
  form.addEventListener("submit", function (event) {
    const uangDiterima = Number(inputUang.value);

    if (!Number.isSafeInteger(uangDiterima) || uangDiterima < totalTagihan) {
      event.preventDefault();

      hitungKembalian();

      return;
    }

    const konfirmasi = confirm(
      "Apakah Anda yakin ingin mengonfirmasi pembayaran tunai ini?",
    );

    if (!konfirmasi) {
      event.preventDefault();
    }
  });
});
