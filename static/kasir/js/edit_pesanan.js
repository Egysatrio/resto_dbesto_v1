document.addEventListener("DOMContentLoaded", function () {
  /* =====================================================
       ELEMENT
    ===================================================== */

  const form = document.getElementById("edit-order-form");

  const customerName = document.getElementById("customer-name");
  const tableNumber = document.getElementById("table-number");

  const orderCustomer = document.getElementById("order-customer");
  const orderTable = document.getElementById("order-table");

  const orderItems = document.getElementById("order-items");

  const subtotalElement = document.getElementById("subtotal");
  const grandTotalElement = document.getElementById("grand-total");
  const itemCountElement = document.getElementById("item-count");

  const menuItems = document.querySelectorAll(".menu-item");
  const filterButtons = document.querySelectorAll(".filter-btn");

  const saveButton = document.getElementById("save-order-button");

  if (
    !form ||
    !customerName ||
    !orderCustomer ||
    !orderItems ||
    !subtotalElement ||
    !grandTotalElement ||
    !saveButton
  ) {
    console.error("Elemen halaman Edit Pesanan tidak lengkap.");
    return;
  }

  const isDineIn = tableNumber && tableNumber.tagName === "SELECT";

  /* =====================================================
       DATA PESANAN AWAL
    ===================================================== */

  let orders = {};

  menuItems.forEach(function (menuItem) {
    const id = menuItem.dataset.id;
    const name = menuItem.dataset.name;
    const price = Number(menuItem.dataset.price);
    const initialQuantity = Number(menuItem.dataset.initialQuantity || 0);

    const available = menuItem.dataset.available === "true";

    if (!id || !name || !Number.isFinite(price)) {
      return;
    }

    if (initialQuantity > 0) {
      orders[id] = {
        id: id,
        name: name,
        price: price,
        quantity: initialQuantity,
        available: available,
      };

      updateMenuQuantity(menuItem, initialQuantity);
    }

    const plusButton = menuItem.querySelector(".btn-plus");

    if (plusButton && !available && initialQuantity <= 0) {
      plusButton.disabled = true;
      menuItem.classList.add("menu-disabled");
    }
  });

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
       UPDATE JUMLAH MENU
    ===================================================== */

  function updateMenuQuantity(menuItem, quantity) {
    const quantityElement = menuItem.querySelector(".quantity");

    if (quantityElement) {
      quantityElement.textContent = quantity;
    }
  }

  /* =====================================================
       UPDATE NAMA PELANGGAN
    ===================================================== */

  customerName.addEventListener("input", function () {
    orderCustomer.textContent = customerName.value.trim() || "-";
  });

  /* =====================================================
       UPDATE MEJA
    ===================================================== */

  if (isDineIn) {
    tableNumber.addEventListener("change", function () {
      const selectedOption = tableNumber.options[tableNumber.selectedIndex];

      orderTable.textContent =
        tableNumber.value && selectedOption ? selectedOption.textContent : "-";
    });
  }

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
      const available = menuItem.dataset.available === "true";

      if (!available && !orders[id]) {
        alert("Menu ini sudah tidak tersedia.");
        return;
      }

      if (!orders[id]) {
        orders[id] = {
          id: id,
          name: name,
          price: price,
          quantity: 0,
          available: available,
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
       UPDATE RINGKASAN PESANAN
    ===================================================== */

  function updateOrderSummary() {
    orderItems.innerHTML = "";

    let subtotal = 0;
    let totalQuantity = 0;

    const orderArray = Object.values(orders);

    if (orderArray.length === 0) {
      orderItems.innerHTML = `
                <p class="text-muted">
                    Belum ada menu yang dipilih.
                </p>
            `;
    }

    orderArray.forEach(function (order) {
      const itemSubtotal = order.price * order.quantity;

      subtotal += itemSubtotal;
      totalQuantity += order.quantity;

      const orderElement = document.createElement("div");

      orderElement.className = "order-item";

      const info = document.createElement("div");
      info.className = "order-item-info";

      const name = document.createElement("div");
      name.className = "order-item-name";
      name.textContent = order.name;

      const detail = document.createElement("div");
      detail.className = "order-item-detail";
      detail.textContent = `${order.quantity} × ${formatRupiah(order.price)}`;

      const price = document.createElement("div");
      price.className = "order-item-subtotal";
      price.textContent = formatRupiah(itemSubtotal);

      info.appendChild(name);
      info.appendChild(detail);

      orderElement.appendChild(info);
      orderElement.appendChild(price);

      orderItems.appendChild(orderElement);
    });

    subtotalElement.textContent = formatRupiah(subtotal);
    grandTotalElement.textContent = formatRupiah(subtotal);

    itemCountElement.textContent = `${totalQuantity} item`;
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
       SIMPAN PERUBAHAN
    ===================================================== */

  saveButton.addEventListener("click", function () {
    const name = customerName.value.trim();

    if (!name) {
      alert("Nama pelanggan wajib diisi.");
      customerName.focus();

      return;
    }

    if (isDineIn && !tableNumber.value) {
      alert("Silakan pilih meja.");
      tableNumber.focus();

      return;
    }

    if (Object.keys(orders).length === 0) {
      alert("Pesanan harus memiliki minimal satu menu.");

      return;
    }

    const detailPesanan = Object.values(orders).map(function (order) {
      return {
        menu_id: order.id,
        jumlah: order.quantity,
      };
    });

    let orderData = form.querySelector('input[name="detail_pesanan"]');

    if (!orderData) {
      orderData = document.createElement("input");

      orderData.type = "hidden";
      orderData.name = "detail_pesanan";

      form.appendChild(orderData);
    }

    orderData.value = JSON.stringify(detailPesanan);

    const confirmation = confirm("Simpan perubahan pesanan ini?");

    if (!confirmation) return;

    saveButton.disabled = true;
    saveButton.innerHTML = `
            <span class="spinner-border spinner-border-sm me-2"></span>
            Menyimpan...
        `;

    form.submit();
  });

  /* =====================================================
       INITIAL
    ===================================================== */

  updateOrderSummary();
});
