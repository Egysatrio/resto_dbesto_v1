document.addEventListener("DOMContentLoaded", function () {
    var timerEl = document.getElementById("countdown-timer");
    var dataEl = document.getElementById("shift-timer-data");

    function pad(n) {
        return (n < 10 ? "0" : "") + n;
    }

    function formatDuration(ms) {
        var hours = Math.floor(ms / 3600000);
        var minutes = Math.floor((ms % 3600000) / 60000);
        var seconds = Math.floor((ms % 60000) / 1000);
        return pad(hours) + ":" + pad(minutes) + ":" + pad(seconds);
    }

    function showGantiShiftButton() {
        var btn = document.getElementById("btn-ganti-shift");
        if (btn) btn.classList.remove("d-none");
    }

    function getCookie(name) {
        var value = "; " + document.cookie;
        var parts = value.split("; " + name + "=");
        if (parts.length === 2) return parts.pop().split(";").shift();
        return "";
    }

    // Timer hitung mundur shift
    if (timerEl && dataEl) {
        var serverNow = dataEl.dataset.serverNow ? new Date(dataEl.dataset.serverNow) : new Date();
        var targetEnd = dataEl.dataset.targetEnd ? new Date(dataEl.dataset.targetEnd) : null;
        var offsetMs = serverNow.getTime() - Date.now();

        function tick() {
            var now = new Date(Date.now() + offsetMs);
            if (targetEnd) {
                var diff = targetEnd.getTime() - now.getTime();
                if (diff <= 0) {
                    timerEl.textContent = "00:00:00";
                    showGantiShiftButton();
                    return;
                }
                timerEl.textContent = formatDuration(diff);
            } else {
                var elapsed = now.getTime() - serverNow.getTime();
                timerEl.textContent = formatDuration(Math.abs(elapsed));
            }
            setTimeout(tick, 1000);
        }
        tick();
    }

    // Tombol ganti shift (POST ke ganti_shift)
    var btnGanti = document.getElementById("btn-ganti-shift");
    if (btnGanti) {
        btnGanti.addEventListener("click", function () {
            var url = btnGanti.dataset.url;
            if (!url) return;

            fetch(url, {
                method: "POST",
                headers: {
                    "X-Requested-With": "XMLHttpRequest",
                    "X-CSRFToken": getCookie("csrftoken"),
                },
                credentials: "same-origin",
            })
                .then(function (res) { return res.json(); })
                .then(function (data) {
                    if (data && data.redirect_url) {
                        window.location.href = data.redirect_url;
                    } else {
                        window.location.reload();
                    }
                })
                .catch(function () {
                    window.location.reload();
                });
        });
    }
});