document.addEventListener("DOMContentLoaded", function () {
  // Ambil elemen halaman QRIS.
  const container = document.getElementById("qris-status-container");

  // Jika halaman belum memiliki QRIS, hentikan script.
  if (!container) {
    return;
  }

  // URL endpoint pengecekan status dari Django.
  const urlCekStatus = container.dataset.statusUrl;

  const areaMenunggu = document.getElementById("qris-menunggu");
  const areaBerhasil = document.getElementById("qris-berhasil");
  const areaGagal = document.getElementById("qris-gagal");

  const statusText = document.getElementById("status-text");
  const statusKeterangan = document.getElementById("status-keterangan");

  let sedangMemeriksa = false;
  let intervalPemeriksaan = null;

  // =====================================================
  // CEK STATUS PEMBAYARAN
  // =====================================================

  async function cekStatusPembayaran() {
    if (sedangMemeriksa) {
      return;
    }

    sedangMemeriksa = true;

    try {
      const response = await fetch(urlCekStatus, {
        method: "GET",
        headers: {
          "X-Requested-With": "XMLHttpRequest",
        },
        cache: "no-store",
        credentials: "same-origin",
      });

      if (!response.ok) {
        throw new Error("Gagal memeriksa status pembayaran.");
      }

      const data = await response.json();

      // PEMBAYARAN BERHASIL
      if (data.status === "BERHASIL") {
        clearInterval(intervalPemeriksaan);

        areaMenunggu.classList.add("d-none");
        areaGagal.classList.add("d-none");
        areaBerhasil.classList.remove("d-none");

        statusText.textContent = "Pembayaran Berhasil!";
        statusKeterangan.textContent = "Pembayaran QRIS telah diverifikasi. Memuat ulang daftar pembayaran...";

        setTimeout(function() {
            window.location.href = data.redirect_url || "/pembayaran/";
        }, 1500);

        console.log("Pembayaran QRIS berhasil.");
      }

      // PEMBAYARAN GAGAL
      else if (data.status === "GAGAL" || data.status === "DIBATALKAN") {
        clearInterval(intervalPemeriksaan);

        areaMenunggu.classList.add("d-none");
        areaBerhasil.classList.add("d-none");
        areaGagal.classList.remove("d-none");

        console.log("Pembayaran QRIS gagal.");
      }

      // PEMBAYARAN MASIH MENUNGGU
      else if (data.status === "MENUNGGU") {
        statusText.textContent = "Menunggu Pembayaran";

        statusKeterangan.textContent =
          "Sistem sedang menunggu konfirmasi pembayaran dari Midtrans.";
      }
    } catch (error) {
      console.error("Pengecekan status pembayaran:", error);
    } finally {
      sedangMemeriksa = false;
    }
  }

  // =====================================================
  // PEMERIKSAAN OTOMATIS
  // =====================================================

  // Periksa langsung ketika halaman dibuka.
  cekStatusPembayaran();

  // Periksa kembali setiap 3 detik.
  intervalPemeriksaan = setInterval(cekStatusPembayaran, 3000);
});
