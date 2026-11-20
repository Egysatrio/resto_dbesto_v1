document.addEventListener("DOMContentLoaded", function () {
  /* =====================================================
       ELEMENT
    ===================================================== */

  const form = document.getElementById("dinein-form");

  const customerName = document.getElementById("customer-name");
  const tableNumber = document.getElementById("table-number");

  const orderCustomer = document.getElementById("order-customer");
  const orderTable = document.getElementById("order-table");
  const orderItems = document.getElementById("order-items");

  const subtotalElement = document.getElementById("subtotal");
  const grandTotalElement = document.getElementById("grand-total");

  const menuItems = document.querySelectorAll(".menu-item");
  const filterButtons = document.querySelectorAll(".filter-btn");

  const confirmButton = document.querySelector(".btn-confirm");
  const cancelButton = document.querySelector(".btn-cancel");

  /* =====================================================
       VALIDASI ELEMENT UTAMA
    ===================================================== */

  if (!form || !customerName || !tableNumber || !orderItems) {
    console.error(
      "Elemen utama Dine In tidak ditemukan. Periksa ID pada dinein.html.",
    );
    return;
  }

  if (!subtotalElement || !grandTotalElement) {
    console.error(
      "Elemen subtotal atau grand-total tidak ditemukan. Periksa ID pada dinein.html.",
    );
    return;
  }

  if (!orderCustomer || !orderTable) {
    console.error("Elemen ringkasan pelanggan atau meja tidak ditemukan.");
    return;
  }

  if (!confirmButton || !cancelButton) {
    console.error("Tombol konfirmasi atau batal tidak ditemukan.");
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
       UPDATE MEJA
    ===================================================== */

  tableNumber.addEventListener("change", function () {
    const selectedOption = tableNumber.options[tableNumber.selectedIndex];

    if (!tableNumber.value || !selectedOption) {
      orderTable.textContent = "-";
      return;
    }

    orderTable.textContent = selectedOption.textContent;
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

      if (!id || !name || !Number.isFinite(price)) {
        console.error("Data menu tidak valid:", menuItem);
        return;
      }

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

    if (orderArray.length === 0) {
      orderItems.innerHTML = `
                <p class="text-muted">
                    Belum ada pesanan.
                </p>
            `;
    }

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

    subtotalElement.textContent = formatRupiah(subtotal);
    grandTotalElement.textContent = formatRupiah(grandTotal);
  }

  /* =====================================================
       FILTER KATEGORI
    ===================================================== */

  filterButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      filterButtons.forEach(function (btn) {
        btn.classList.remove("active");
      });

      button.classList.add("active");

      const filter = button.dataset.filter;

      menuItems.forEach(function (menuItem) {
        const category = menuItem.dataset.category;

        menuItem.style.display =
          filter === "all" || category === filter ? "" : "none";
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

    orders = {};

    menuItems.forEach(function (menuItem) {
      updateMenuQuantity(menuItem, 0);
    });

    customerName.value = "";
    tableNumber.value = "";

    orderCustomer.textContent = "-";
    orderTable.textContent = "-";

    updateOrderSummary();
  });

  /* =====================================================
       TOMBOL KONFIRMASI
    ===================================================== */

  confirmButton.addEventListener("click", function (event) {
    event.preventDefault();

    const name = customerName.value.trim();
    const table = tableNumber.value;

    /* VALIDASI NAMA */

    if (name === "") {
      alert("Silakan masukkan nama pemesan.");
      customerName.focus();
      return;
    }

    /* VALIDASI MEJA */

    if (table === "") {
      alert("Silakan pilih meja.");
      tableNumber.focus();
      return;
    }

    /* VALIDASI MENU */

    if (Object.keys(orders).length === 0) {
      alert("Silakan pilih minimal satu menu.");
      return;
    }

    /* DATA MENU */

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
