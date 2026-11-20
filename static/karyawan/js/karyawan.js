document.addEventListener("DOMContentLoaded", function () {
  const forms = document.querySelectorAll(".form-status-karyawan");

  forms.forEach(function (form) {
    form.addEventListener("submit", function (event) {
      const button = form.querySelector("button");
      const action = button.textContent.trim();

      const konfirmasi = confirm(
        "Apakah Anda yakin ingin " + action.toLowerCase() + " karyawan ini?",
      );

      if (!konfirmasi) {
        event.preventDefault();
      }
    });
  });
});
