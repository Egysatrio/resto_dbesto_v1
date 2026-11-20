document.addEventListener("DOMContentLoaded", function () {
  /* =====================================================
       ELEMENT
    ===================================================== */

  const form = document.getElementById("takeaway-form");

  const customerName = document.getElementById("customer-name");

  const orderCustomer = document.getElementById("order-customer");

  const orderItems = document.getElementById("order-items");

  const subtotalElement = document.getElementById("subtotal");

  const grandTotalElement = document.getElementById("grand-total");

  const menuItems = document.querySelectorAll(".menu-item");

  const filterButtons = document.querySelectorAll(".filter-btn");

  const confirmButton = document.querySelector(".btn-confirm");

  const cancelButton = document.querySelector(".btn-cancel");

  /* =====================================================
       VALIDASI ELEMENT
    ===================================================== */

  if (
    !form ||
    !customerName ||
    !orderCustomer ||
    !orderItems ||
    !subtotalElement ||
    !grandTotalElement ||
    !confirmButton ||
    !cancelButton
  ) {
    console.error(
      "Elemen Take Away tidak lengkap. Periksa ID dan class pada takeaway.html.",
    );

    return;
  }

  /* =====================================================
       DATA PESANAN
    ===================================================== */

  let orders = {};

  /* =====================================================
       FORMAT RUPIAH
    ===================================================== */

  function formatRupiah(value) {
    return new Intl.NumberFormat("id-ID", {
      style: "currency",
      currency: "IDR",
      maximumFractionDigits: 0,
    }).format(value);
  }

  /* =====================================================
       UPDATE NAMA PELANGGAN
    ===================================================== */

  customerName.addEventListener("input", function () {
    const name = customerName.value.trim();

    orderCustomer.textContent = name || "-";
  });

  /* =====================================================
       TOMBOL PLUS
    ===================================================== */

  menuItems.forEach(function (menuItem) {
    const plusButton = menuItem.querySelector(".btn-plus");

    if (!plusButton) return;

    plusButton.addEventListener("click", function () {
      const id = menuItem.dataset.id;

      const name = menuItem.dataset.name;

      const price = Number(menuItem.dataset.price);

      /* VALIDASI DATA MENU */

      if (!id || !name || !Number.isFinite(price)) {
        console.error("Data menu tidak valid:", menuItem);

        return;
      }

      /* TAMBAHKAN MENU */

      if (!orders[id]) {
        orders[id] = {
          id: id,
          name: name,
          price: price,
          quantity: 0,
        };
      }

      orders[id].quantity++;

      updateMenuQuantity(menuItem, orders[id].quantity);

      updateOrderSummary();
    });
  });

  /* =====================================================
       TOMBOL MINUS
    ===================================================== */

  menuItems.forEach(function (menuItem) {
    const minusButton = menuItem.querySelector(".btn-minus");

    if (!minusButton) return;

    minusButton.addEventListener("click", function () {
      const id = menuItem.dataset.id;

      if (!orders[id]) return;

      orders[id].quantity--;

      if (orders[id].quantity <= 0) {
        delete orders[id];

        updateMenuQuantity(menuItem, 0);
      } else {
        updateMenuQuantity(menuItem, orders[id].quantity);
      }

      updateOrderSummary();
    });
  });

  /* =====================================================
       UPDATE JUMLAH MENU
    ===================================================== */

  function updateMenuQuantity(menuItem, quantity) {
    const quantityElement = menuItem.querySelector(".quantity");

    if (quantityElement) {
      quantityElement.textContent = quantity;
    }
  }

  /* =====================================================
       UPDATE RINGKASAN PESANAN
    ===================================================== */

  function updateOrderSummary() {
    orderItems.innerHTML = "";

    let subtotal = 0;

    const orderArray = Object.values(orders);

    /* JIKA BELUM ADA PESANAN */

    if (orderArray.length === 0) {
      orderItems.innerHTML = `
                <p class="text-muted">
                    Belum ada pesanan.
                </p>
            `;
    }

    /* TAMPILKAN DETAIL PESANAN */

    orderArray.forEach(function (order) {
      const itemSubtotal = order.price * order.quantity;

      subtotal += itemSubtotal;

      const orderElement = document.createElement("div");

      orderElement.className = "order-item";

      orderElement.innerHTML = `

                <div class="order-item-info">

                    <div class="order-item-name">
                        ${order.name}
                    </div>

                    <div class="order-item-detail">
                        ${order.quantity}
                        ×
                        ${formatRupiah(order.price)}
                    </div>

                </div>

                <div class="order-item-subtotal">
                    ${formatRupiah(itemSubtotal)}
                </div>

            `;

      orderItems.appendChild(orderElement);
    });

    /* TOTAL TANPA PAJAK */

    const grandTotal = subtotal;

    /* UPDATE TAMPILAN */

    subtotalElement.textContent = formatRupiah(subtotal);

    grandTotalElement.textContent = formatRupiah(grandTotal);
  }

  /* =====================================================
       FILTER KATEGORI
    ===================================================== */

  filterButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      /* RESET FILTER AKTIF */

      filterButtons.forEach(function (btn) {
        btn.classList.remove("active");
      });

      button.classList.add("active");

      const filter = button.dataset.filter;

      /* FILTER MENU */

      menuItems.forEach(function (menuItem) {
        const category = menuItem.dataset.category;

        if (filter === "all" || category === filter) {
          menuItem.style.display = "";
        } else {
          menuItem.style.display = "none";
        }
      });
    });
  });

  /* =====================================================
       TOMBOL BATAL
    ===================================================== */

  cancelButton.addEventListener("click", function (event) {
    event.preventDefault();

    const confirmation = confirm("Batalkan pesanan?");

    if (!confirmation) return;

    /* RESET DATA PESANAN */

    orders = {};

    /* RESET JUMLAH MENU */

    menuItems.forEach(function (menuItem) {
      updateMenuQuantity(menuItem, 0);
    });

    /* RESET NAMA */

    customerName.value = "";

    orderCustomer.textContent = "-";

    /* RESET RINGKASAN */

    updateOrderSummary();
  });

  /* =====================================================
       TOMBOL KONFIRMASI
    ===================================================== */

  confirmButton.addEventListener("click", function (event) {
    event.preventDefault();

    const name = customerName.value.trim();

    /* VALIDASI NAMA */

    if (name === "") {
      alert("Silakan masukkan nama pemesan.");

      customerName.focus();

      return;
    }

    /* VALIDASI MENU */

    if (Object.keys(orders).length === 0) {
      alert("Silakan pilih minimal satu menu.");

      return;
    }

    /* DATA DETAIL PESANAN */

    const detailPesanan = Object.values(orders).map(function (order) {
      return {
        menu_id: order.id,
        jumlah: order.quantity,
      };
    });

    /* INPUT TERSEMBUNYI */

    let orderData = form.querySelector('input[name="detail_pesanan"]');

    if (!orderData) {
      orderData = document.createElement("input");

      orderData.type = "hidden";

      orderData.name = "detail_pesanan";

      form.appendChild(orderData);
    }

    orderData.value = JSON.stringify(detailPesanan);

    /* SUBMIT FORM */

    form.submit();
  });

  /* =====================================================
       INITIAL
    ===================================================== */

  updateOrderSummary();
});
