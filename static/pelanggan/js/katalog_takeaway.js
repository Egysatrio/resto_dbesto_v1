document.addEventListener("DOMContentLoaded", function () {
  // =====================================
  // ELEMEN HTML
  // =====================================

  const body = document.body;

  const menuCards = document.querySelectorAll(".menu-card");
  const categoryButtons = document.querySelectorAll(".category-btn");

  const cartCount = document.getElementById("cart-count");
  const cartTotal = document.getElementById("cart-total");
  const modalCartTotal = document.getElementById("modal-cart-total");

  const cartOverlay = document.getElementById("cart-overlay");
  const cartItems = document.getElementById("cart-items");

  const btnViewCart = document.getElementById("btn-view-cart");
  const btnCloseCart = document.getElementById("btn-close-cart");
  const btnSubmitOrder = document.getElementById("btn-submit-order");

  const namaPelanggan = document.getElementById("nama-pelanggan");

  const orderUrl = body.dataset.orderUrl;

  const csrfToken = document.querySelector(
    "#csrf-form input[name='csrfmiddlewaretoken']",
  )?.value;

  // =====================================
  // DATA KERANJANG
  // =====================================

  const cart = {};

  let sedangMengirim = false;

  // =====================================
  // FORMAT RUPIAH
  // =====================================

  function formatRupiah(angka) {
    return "Rp " + Number(angka).toLocaleString("id-ID");
  }

  // =====================================
  // HITUNG KERANJANG
  // =====================================

  function hitungKeranjang() {
    let totalItem = 0;
    let totalHarga = 0;

    Object.values(cart).forEach((item) => {
      totalItem += item.jumlah;
      totalHarga += item.harga * item.jumlah;
    });

    cartCount.textContent = totalItem;
    cartTotal.textContent = formatRupiah(totalHarga);
    modalCartTotal.textContent = formatRupiah(totalHarga);

    btnSubmitOrder.disabled = totalItem === 0 || sedangMengirim;

    return {
      totalItem,
      totalHarga,
    };
  }

  // =====================================
  // UPDATE JUMLAH MENU
  // =====================================

  function updateJumlahMenu(menuId) {
    const card = document.querySelector(`.menu-card[data-menu-id="${menuId}"]`);

    if (!card) return;

    const quantityElement = card.querySelector(".quantity-value");

    quantityElement.textContent = cart[menuId] ? cart[menuId].jumlah : 0;
  }

  // =====================================
  // TAMBAH MENU
  // =====================================

  function tambahMenu(card) {
    const menuId = card.dataset.menuId;
    const nama = card.querySelector("h5").textContent.trim();

    const hargaText = card.querySelector(".menu-price").textContent;

    const harga = Number(hargaText.replace(/[^\d]/g, ""));

    if (!menuId || !nama || !Number.isFinite(harga)) {
      alert("Data menu tidak valid.");
      return;
    }

    if (!cart[menuId]) {
      cart[menuId] = {
        id: menuId,
        nama: nama,
        harga: harga,
        jumlah: 0,
      };
    }

    if (cart[menuId].jumlah >= 99) {
      alert("Jumlah maksimal setiap menu adalah 99.");
      return;
    }

    cart[menuId].jumlah += 1;

    updateJumlahMenu(menuId);
    hitungKeranjang();
  }

  // =====================================
  // KURANGI MENU
  // =====================================

  function kurangiMenu(card) {
    const menuId = card.dataset.menuId;

    if (!cart[menuId]) return;

    cart[menuId].jumlah -= 1;

    if (cart[menuId].jumlah <= 0) {
      delete cart[menuId];
    }

    updateJumlahMenu(menuId);
    hitungKeranjang();
  }

  // =====================================
  // EVENT TOMBOL MENU
  // =====================================

  menuCards.forEach((card) => {
    card.querySelector(".btn-plus").addEventListener("click", function () {
      tambahMenu(card);
    });

    card.querySelector(".btn-minus").addEventListener("click", function () {
      kurangiMenu(card);
    });
  });

  // =====================================
  // FILTER KATEGORI
  // =====================================

  categoryButtons.forEach((button) => {
    button.addEventListener("click", function () {
      const selectedCategory = this.dataset.category;

      categoryButtons.forEach((btn) => {
        btn.classList.remove("active");
      });

      this.classList.add("active");

      menuCards.forEach((card) => {
        const cocok =
          selectedCategory === "all" ||
          card.dataset.category === selectedCategory;

        card.style.display = cocok ? "" : "none";
      });

      document.querySelectorAll(".menu-category").forEach((group) => {
        const adaMenu = Array.from(group.querySelectorAll(".menu-card")).some(
          (card) => {
            return card.style.display !== "none";
          },
        );

        group.style.display = adaMenu ? "" : "none";
      });
    });
  });

  // =====================================
  // TAMPILKAN KERANJANG
  // =====================================

  function tampilkanKeranjang() {
    cartItems.innerHTML = "";

    const daftarItem = Object.values(cart);

    if (daftarItem.length === 0) {
      cartItems.innerHTML = `
                <div class="cart-empty">
                    <i class="bi bi-basket"></i>
                    <p>Keranjang masih kosong.</p>
                </div>
            `;

      return;
    }

    daftarItem.forEach((item) => {
      const row = document.createElement("div");
      row.className = "cart-item-row";

      const name = document.createElement("strong");
      name.textContent = item.nama;

      const quantity = document.createElement("span");

      quantity.textContent = `${item.jumlah} x ${formatRupiah(item.harga)}`;

      const subtotal = document.createElement("strong");

      subtotal.textContent = formatRupiah(item.harga * item.jumlah);

      row.append(name, quantity, subtotal);

      cartItems.appendChild(row);
    });
  }

  // =====================================
  // BUKA DAN TUTUP KERANJANG
  // =====================================

  btnViewCart.addEventListener("click", function () {
    tampilkanKeranjang();

    cartOverlay.classList.add("show");
  });

  btnCloseCart.addEventListener("click", function () {
    cartOverlay.classList.remove("show");
  });

  cartOverlay.addEventListener("click", function (event) {
    if (event.target === cartOverlay) {
      cartOverlay.classList.remove("show");
    }
  });

  // =====================================
  // KIRIM PESANAN TAKE AWAY KE DJANGO
  // =====================================

  function showSwal(options, fallbackMessage) {
    if (window.Swal && typeof window.Swal.fire === "function") {
      return window.Swal.fire(options);
    }
    if (fallbackMessage) alert(fallbackMessage);
    return Promise.resolve({ isConfirmed: true });
  }

  btnSubmitOrder.addEventListener("click", async function () {
    if (sedangMengirim) return;

    const nama = namaPelanggan.value.trim();

    if (!nama) {
      await showSwal({
        icon: "warning",
        title: "Nama pemesan belum diisi",
        text: "Silakan masukkan nama pemesan.",
        confirmButtonColor: "#d62828",
      }, "Silakan masukkan nama pemesan.");

      cartOverlay.classList.remove("show");
      namaPelanggan.focus();

      return;
    }

    if (!Object.keys(cart).length) {
      await showSwal({
        icon: "warning",
        title: "Keranjang kosong",
        text: "Pilih menu terlebih dahulu.",
        confirmButtonColor: "#d62828",
      }, "Keranjang masih kosong.");
      return;
    }

    if (!orderUrl || !csrfToken) {
      await showSwal({
        icon: "error",
        title: "Data tidak lengkap",
        text: "Informasi pesanan tidak lengkap. Silakan muat ulang halaman.",
        confirmButtonColor: "#d62828",
      }, "Informasi pesanan tidak lengkap. Silakan muat ulang halaman.");
      return;
    }

    const konfirmasi = await showSwal({
      icon: "question",
      title: "Kirim Pesanan?",
      text: "Pastikan pesanan Anda sudah benar sebelum dikirim.",
      showCancelButton: true,
      confirmButtonText: "Ya, Kirim",
      cancelButtonText: "Periksa Lagi",
      confirmButtonColor: "#d62828",
      cancelButtonColor: "#6c757d",
      reverseButtons: true,
    }, null);

    if (!konfirmasi || !konfirmasi.isConfirmed) {
      return;
    }

    // Payload Take Away tidak membutuhkan qr_token.
    const payload = {
      nama: nama,

      items: Object.values(cart).map((item) => ({
        id: item.id,
        jumlah: item.jumlah,
      })),
    };

    sedangMengirim = true;

    btnSubmitOrder.disabled = true;

    btnSubmitOrder.innerHTML = `
            <span class="spinner-border spinner-border-sm"></span>
            Mengirim Pesanan...
        `;

    try {
      const response = await fetch(orderUrl, {
        method: "POST",

        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
          "X-Requested-With": "XMLHttpRequest",
        },

        body: JSON.stringify(payload),
      });

      const result = await response.json();

      if (!response.ok || !result.success) {
        throw new Error(result.message || "Pesanan gagal dikirim.");
      }

      // =====================================
      // PENGALIHAN KE STATUS PESANAN
      // =====================================

      if (!result.status_url) {
        throw new Error(
          "Pesanan berhasil dibuat, tetapi tautan pemantauan tidak ditemukan.",
        );
      }

      await showSwal({
        icon: "success",
        title: "Pesanan Berhasil",
        text: "Pesanan Anda berhasil dikirim. Mengarahkan ke halaman status...",
        timer: 1200,
        showConfirmButton: false,
      }, null);

      window.location.href = result.status_url;
    } catch (error) {
      await showSwal({
        icon: "error",
        title: "Gagal Mengirim",
        text: error.message || "Terjadi kesalahan saat mengirim pesanan.",
        confirmButtonColor: "#d62828",
      }, error.message || "Terjadi kesalahan saat mengirim pesanan.");

      sedangMengirim = false;

      btnSubmitOrder.disabled = Object.keys(cart).length === 0;

      btnSubmitOrder.innerHTML = `
                Kirim Pesanan
                <i class="bi bi-send"></i>
            `;
    }
  });

  // =====================================
  // INISIALISASI
  // =====================================

  hitungKeranjang();
});
