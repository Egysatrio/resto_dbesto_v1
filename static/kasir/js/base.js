/* =====================================================
   KASIR BASE JAVASCRIPT
   File: static/kasir/js/base.js
===================================================== */

document.addEventListener("DOMContentLoaded", function () {
  // ELEMENT
  const sidebar = document.getElementById("kasirSidebar");
  const toggleButton = document.getElementById("sidebarToggle");
  const overlay = document.getElementById("sidebarOverlay");

  // Pastikan semua elemen tersedia
  if (!sidebar || !toggleButton || !overlay) {
    console.error("Elemen sidebar tidak ditemukan.");
    return;
  }

  // BUKA SIDEBAR
  function bukaSidebar() {
    sidebar.classList.add("show");
    overlay.classList.add("show");

    toggleButton.setAttribute("aria-expanded", "true");
    document.body.style.overflow = "hidden";
  }

  // TUTUP SIDEBAR
  function tutupSidebar() {
    sidebar.classList.remove("show");
    overlay.classList.remove("show");

    toggleButton.setAttribute("aria-expanded", "false");
    document.body.style.overflow = "";
  }

  // KLIK HAMBURGER
  toggleButton.addEventListener("click", function () {
    if (sidebar.classList.contains("show")) {
      tutupSidebar();
    } else {
      bukaSidebar();
    }
  });

  // KLIK OVERLAY
  overlay.addEventListener("click", function () {
    tutupSidebar();
  });

  // TOMBOL ESCAPE
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      tutupSidebar();
    }
  });

  // KLIK LINK NAVIGASI DI HP
  const navigationLinks = sidebar.querySelectorAll(
    ".kasir-nav-link:not(.menu-disabled), .sidebar-action",
  );

  navigationLinks.forEach(function (link) {
    link.addEventListener("click", function () {
      if (window.innerWidth < 768) {
        tutupSidebar();
      }
    });
  });

  // RESET SIDEBAR KETIKA LAYAR DIPERBESAR
  window.addEventListener("resize", function () {
    if (window.innerWidth >= 768) {
      tutupSidebar();
    }
  });
});
