document.addEventListener("DOMContentLoaded", function () {
  const forms = document.querySelectorAll(".kitchen-order-card form");

  forms.forEach(function (form) {
    form.addEventListener("submit", function () {
      const button = form.querySelector(".btn-start-process");

      if (!button) {
        return;
      }

      button.disabled = true;
      button.textContent = "Memproses...";
    });
  });
});
