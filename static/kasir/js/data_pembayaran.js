document.addEventListener("DOMContentLoaded", function () {
  const triggers = document.querySelectorAll(".btn-panel-pembayaran");
  const rows = document.querySelectorAll(
    "#tabel-menunggu-pembayaran tbody tr.data-pembayaran-row",
  );
  const panelTitle = document.getElementById("pembayaran-panel-title");
  const panelBadge = document.getElementById("pembayaran-panel-badge");
  const fullpageLink = document.getElementById("pembayaran-fullpage-link");
  const closeBtn = document.getElementById("close-pembayaran-panel");
  const placeholder = document.getElementById("pembayaran-panel-placeholder");
  const dynamicBox = document.getElementById("pembayaran-panel-dynamic");

  if (!triggers.length || !placeholder || !dynamicBox) {
    return;
  }

  let qrisPollTimer = null;
  let currentMode = "detail";
  let currentUrl = "";
  let currentPesananId = null;

  function clearQrisPolling() {
    if (qrisPollTimer) {
      clearInterval(qrisPollTimer);
      qrisPollTimer = null;
    }
  }

  function setActiveRow(pesananId) {
    rows.forEach((tr) => {
      tr.classList.toggle(
        "table-active",
        String(tr.dataset.pesananId) === String(pesananId),
      );
    });
  }

  function formatRupiah(num) {
    return "Rp " + Number(num || 0).toLocaleString("id-ID");
  }

  function bindCashCalculator(container) {
    const inputUang = container.querySelector("#jumlah_diterima");
    const totalEl = container.querySelector("#total-tagihan");
    const kembalianEl = container.querySelector("#jumlah-kembalian");
    const btnKonfirmasi = container.querySelector("#btn-konfirmasi");
    const pesanValidasi = container.querySelector("#pesan-validasi");
    const quickBtns = container.querySelectorAll(".quick-btn");

    if (!inputUang || !totalEl || !kembalianEl) {
      return;
    }

    const total =
      parseInt(
        totalEl.dataset.total || totalEl.textContent.replace(/\D/g, ""),
        10,
      ) || 0;

    function updateKembalian() {
      const diterima = parseInt(inputUang.value || "0", 10) || 0;
      const selisih = diterima - total;
      kembalianEl.textContent = formatRupiah(Math.max(0, selisih));

      if (btnKonfirmasi) {
        btnKonfirmasi.disabled = diterima < total || total <= 0;
      }
      if (pesanValidasi) {
        if (diterima > 0 && diterima < total) {
          pesanValidasi.textContent = "Nominal uang kurang dari total tagihan.";
          pesanValidasi.className = "validation-message text-danger small mt-2";
        } else {
          pesanValidasi.textContent = "";
          pesanValidasi.className = "validation-message";
        }
      }
    }

    inputUang.addEventListener("input", updateKembalian);
    quickBtns.forEach((btn) => {
      btn.addEventListener("click", function () {
        const amt = parseInt(this.dataset.amount || "0", 10) || 0;
        inputUang.value = amt;
        updateKembalian();
      });
    });

    updateKembalian();
  }

  function bindQrisStatusPolling(container) {
    clearQrisPolling();
    const statusBox = container.querySelector("#qris-status-container");
    if (!statusBox) return;

    const statusUrl = statusBox.dataset.statusUrl;
    const redirectUrl = statusBox.dataset.daftarPembayaranUrl;
    if (!statusUrl) return;

    const menungguEl = container.querySelector("#qris-menunggu");
    const berhasilEl = container.querySelector("#qris-berhasil");
    const gagalEl = container.querySelector("#qris-gagal");
    const statusText = container.querySelector("#status-text");
    const statusKet = container.querySelector("#status-keterangan");

    async function poll() {
      try {
        const res = await fetch(statusUrl, {
          headers: { "X-Requested-With": "XMLHttpRequest" },
        });
        if (!res.ok) return;
        const data = await res.json();
        const st = (data.status || data.transaction_status || "").toLowerCase();

        if (
          st === "settlement" ||
          st === "capture" ||
          st === "berhasil" ||
          st === "paid"
        ) {
          clearQrisPolling();
          if (menungguEl) menungguEl.classList.add("d-none");
          if (gagalEl) gagalEl.classList.add("d-none");
          if (berhasilEl) berhasilEl.classList.remove("d-none");
          if (redirectUrl) {
            setTimeout(() => {
              window.location.href = redirectUrl;
            }, 1600);
          }
        } else if (
          st === "expire" ||
          st === "cancel" ||
          st === "deny" ||
          st === "gagal" ||
          st === "failed"
        ) {
          clearQrisPolling();
          if (menungguEl) menungguEl.classList.add("d-none");
          if (berhasilEl) berhasilEl.classList.add("d-none");
          if (gagalEl) gagalEl.classList.remove("d-none");
        } else if (statusText && data.status_label) {
          statusText.textContent = data.status_label;
          if (statusKet && data.keterangan) {
            statusKet.textContent = data.keterangan;
          }
        }
      } catch (err) {
        // Coba lagi pada interval berikutnya
      }
    }

    poll();
    qrisPollTimer = setInterval(poll, 3000);
  }

  function bindPanelForms(container, url, mode) {
    const forms = container.querySelectorAll("form");
    forms.forEach((form) => {
      form.addEventListener("submit", async function (event) {
        event.preventDefault();
        const actionUrl = form.getAttribute("action") || url;
        const formData = new FormData(form);
        const submitBtn = form.querySelector('button[type="submit"]');
        if (submitBtn) submitBtn.disabled = true;

        try {
          const res = await fetch(actionUrl, {
            method: form.method || "POST",
            body: formData,
            headers: { "X-Requested-With": "XMLHttpRequest" },
          });

          // Jika redirect ke daftar pembayaran (misal pembayaran tunai sukses), muat ulang halaman
          if (res.redirected && res.url.includes("pembayaran")) {
            window.location.href = res.url;
            return;
          }

          const htmlText = await res.text();
          // Jika server mengembalikan halaman daftar_pembayaran penuh, reload agar riwayat terupdate
          if (htmlText.includes("tabel-menunggu-pembayaran")) {
            window.location.reload();
            return;
          }

          renderHtmlIntoPanel(htmlText, actionUrl, mode);
        } catch (err) {
          if (submitBtn) submitBtn.disabled = false;
          window.location.href = actionUrl;
        }
      });
    });
  }

  function renderHtmlIntoPanel(htmlText, url, mode) {
    const parser = new DOMParser();
    const doc = parser.parseFromString(htmlText, "text/html");

    let selector = ".detail-pemesanan-page";
    if (mode === "tunai") selector = ".pembayaran-tunai-page";
    if (mode === "qris") selector = ".pembayaran-qris-page";

    const targetContent = doc.querySelector(selector);
    if (!targetContent) {
      window.location.href = url;
      return;
    }

    const innerHeader = targetContent.querySelector(".page-header");
    if (innerHeader) {
      innerHeader.classList.add("d-none");
    }

    targetContent
      .querySelectorAll('[class*="col-lg-"], [class*="col-xl-"]')
      .forEach((col) => {
        col.className = "col-12";
      });

    const qrisImg = targetContent.querySelector(".qris-image");
    if (qrisImg) {
      qrisImg.style.maxWidth = "220px";
      qrisImg.style.width = "100%";
      qrisImg.style.height = "auto";
    }

    dynamicBox.innerHTML = targetContent.outerHTML;
    bindPanelForms(dynamicBox, url, mode);

    if (mode === "tunai") {
      bindCashCalculator(dynamicBox);
    } else if (mode === "qris") {
      bindQrisStatusPolling(dynamicBox);
    }
  }

  async function openPanel(url, mode, pesananId) {
    if (!url) return;
    currentUrl = url;
    currentMode = mode || "detail";
    currentPesananId = pesananId;

    clearQrisPolling();
    setActiveRow(pesananId);
    placeholder.classList.add("d-none");
    dynamicBox.classList.remove("d-none");
    dynamicBox.innerHTML = `<div class="text-center text-muted small py-4">Memuat data...</div>`;

    if (panelTitle) {
      if (currentMode === "tunai") panelTitle.textContent = "Pembayaran Tunai";
      else if (currentMode === "qris")
        panelTitle.textContent = "Pembayaran QRIS";
      else panelTitle.textContent = "Detail Pemesanan";
    }
    if (panelBadge) {
      if (currentMode === "tunai") panelBadge.textContent = "TUNAI";
      else if (currentMode === "qris") panelBadge.textContent = "QRIS";
      else panelBadge.textContent = "DETAIL";
    }
    if (fullpageLink) {
      fullpageLink.href = url;
      fullpageLink.classList.remove("d-none");
    }
    if (closeBtn) {
      closeBtn.classList.remove("d-none");
    }

    try {
      const res = await fetch(url, {
        headers: { "X-Requested-With": "XMLHttpRequest" },
      });
      if (!res.ok) {
        window.location.href = url;
        return;
      }
      const htmlText = await res.text();
      renderHtmlIntoPanel(htmlText, url, currentMode);
    } catch (err) {
      window.location.href = url;
    }
  }

  triggers.forEach((btn) => {
    btn.addEventListener("click", function (event) {
      const url = this.dataset.panelUrl || this.getAttribute("href");
      const mode = this.dataset.mode || "detail";
      const pesananId = this.dataset.pesananId;
      if (!url) return;

      event.preventDefault();
      openPanel(url, mode, pesananId);
    });
  });

  if (closeBtn) {
    closeBtn.addEventListener("click", function () {
      clearQrisPolling();
      setActiveRow(null);
      dynamicBox.innerHTML = "";
      dynamicBox.classList.add("d-none");
      placeholder.classList.remove("d-none");
      if (fullpageLink) fullpageLink.classList.add("d-none");
      closeBtn.classList.add("d-none");
      if (panelTitle) panelTitle.textContent = "Pembayaran & Detail";
      if (panelBadge) panelBadge.textContent = "PANEL KASIR";
    });
  }
});
