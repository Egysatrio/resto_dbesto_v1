document.addEventListener("DOMContentLoaded", function () {
  const forms = document.querySelectorAll(".form-status-user");

  forms.forEach(function (form) {
    form.addEventListener("submit", function (event) {
      const button = form.querySelector("button");

      const konfirmasi = confirm(
        "Apakah Anda yakin ingin " +
          button.textContent.trim().toLowerCase() +
          " akun pengguna ini?",
      );

      if (!konfirmasi) {
        event.preventDefault();
      }
    });
  });
});
