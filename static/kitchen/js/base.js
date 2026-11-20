document.addEventListener("DOMContentLoaded", function () {
  const sidebar = document.getElementById("kitchen-sidebar");
  const menuToggle = document.getElementById("kitchen-menu-toggle");
  const overlay = document.getElementById("kitchen-sidebar-overlay");

  // Buka sidebar
  function openSidebar() {
    sidebar.classList.add("show");
    overlay.classList.add("show");

    menuToggle.setAttribute("aria-expanded", "true");
  }

  // Tutup sidebar
  function closeSidebar() {
    sidebar.classList.remove("show");
    overlay.classList.remove("show");

    menuToggle.setAttribute("aria-expanded", "false");
  }

  // Tombol menu
  if (menuToggle) {
    menuToggle.addEventListener("click", function () {
      if (sidebar.classList.contains("show")) {
        closeSidebar();
      } else {
        openSidebar();
      }
    });
  }

  // Klik overlay
  if (overlay) {
    overlay.addEventListener("click", closeSidebar);
  }

  // Tutup sidebar setelah memilih menu di layar kecil
  const navigationLinks = document.querySelectorAll(".kitchen-nav-link");

  navigationLinks.forEach(function (link) {
    link.addEventListener("click", function () {
      if (window.innerWidth <= 991) {
        closeSidebar();
      }
    });
  });

  // Jika layar kembali ke desktop, reset sidebar
  window.addEventListener("resize", function () {
    if (window.innerWidth > 991) {
      closeSidebar();
    }
  });
});
