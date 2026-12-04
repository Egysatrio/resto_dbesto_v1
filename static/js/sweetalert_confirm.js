/**
 * SweetAlert2 confirm helper (global).
 * - Form: <form data-confirm="Pesan..." data-confirm-title="..." data-confirm-ok="Ya" data-confirm-cancel="Batal">
 * - Link/Button: <a data-confirm="..." href="...">
 * Tidak mengubah payload form (CSRF/method/name/value tetap).
 */
(function () {
  "use strict";

  function hasSwal() {
    return typeof window.Swal !== "undefined" && window.Swal && typeof window.Swal.fire === "function";
  }

  function confirmOptions(el, form) {
    var src = el || form;
    var message = (src && src.getAttribute("data-confirm")) || (form && form.getAttribute("data-confirm")) || "Lanjutkan aksi ini?";
    var title = (src && src.getAttribute("data-confirm-title")) || (form && form.getAttribute("data-confirm-title")) || "Konfirmasi";
    var icon = (src && src.getAttribute("data-confirm-icon")) || (form && form.getAttribute("data-confirm-icon")) || "warning";
    var okText = (src && src.getAttribute("data-confirm-ok")) || (form && form.getAttribute("data-confirm-ok")) || "Ya, lanjutkan";
    var cancelText = (src && src.getAttribute("data-confirm-cancel")) || (form && form.getAttribute("data-confirm-cancel")) || "Batal";
    var okColor = (src && src.getAttribute("data-confirm-ok-color")) || (form && form.getAttribute("data-confirm-ok-color")) || "#d33";
    return {
      title: title,
      text: message,
      icon: icon,
      showCancelButton: true,
      confirmButtonText: okText,
      cancelButtonText: cancelText,
      confirmButtonColor: okColor,
      cancelButtonColor: "#6c757d",
      reverseButtons: true,
      focusCancel: true,
    };
  }

  function askConfirm(el, form) {
    if (!hasSwal()) {
      return Promise.resolve(window.confirm((el && el.getAttribute("data-confirm")) || (form && form.getAttribute("data-confirm")) || "Lanjutkan aksi ini?"));
    }
    return window.Swal.fire(confirmOptions(el, form)).then(function (result) {
      return !!(result && result.isConfirmed);
    });
  }

  // Form submit confirmation
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (!form || form.nodeName !== "FORM") return;
    if (!form.hasAttribute("data-confirm")) return;
    if (form.dataset.confirmed === "true") {
      form.dataset.confirmed = "false";
      return;
    }
    e.preventDefault();
    var submitter = e.submitter || null;
    askConfirm(submitter && submitter.hasAttribute("data-confirm") ? submitter : null, form).then(function (ok) {
      if (!ok) return;
      form.dataset.confirmed = "true";
      if (submitter && typeof form.requestSubmit === "function") {
        form.requestSubmit(submitter);
      } else {
        form.submit();
      }
    });
  }, true);

  // Link / non-form button confirmation
  document.addEventListener("click", function (e) {
    var el = e.target.closest("[data-confirm]");
    if (!el) return;
    if (el.nodeName === "FORM") return;
    // If it's a submit button inside a data-confirm form, let submit handler manage it.
    if (el.nodeName === "BUTTON" || el.nodeName === "INPUT") {
      var form = el.form;
      if (form && form.hasAttribute("data-confirm")) return;
      if (el.type && el.type.toLowerCase() === "submit" && form) {
        // button-level confirm on form without form-level confirm
        e.preventDefault();
        askConfirm(el, form).then(function (ok) {
          if (!ok) return;
          if (typeof form.requestSubmit === "function") {
            form.requestSubmit(el);
          } else {
            // preserve name/value
            if (el.name) {
              var hidden = form.querySelector('input[type="hidden"][data-confirm-hidden="true"]');
              if (!hidden) {
                hidden = document.createElement("input");
                hidden.type = "hidden";
                hidden.setAttribute("data-confirm-hidden", "true");
                form.appendChild(hidden);
              }
              hidden.name = el.name;
              hidden.value = el.value || "1";
            }
            form.submit();
          }
        });
        return;
      }
    }
    if (el.tagName === "A" && el.href) {
      e.preventDefault();
      var href = el.href;
      askConfirm(el, null).then(function (ok) {
        if (ok) window.location.href = href;
      });
    }
  }, true);
})();
