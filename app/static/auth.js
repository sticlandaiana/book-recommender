(function () {
  window.auth = { user: null };

  function esc(s) {
    var d = document.createElement("div");
    d.textContent = s == null ? "" : s;
    return d.innerHTML;
  }

  function render() {
    var slot = document.getElementById("authSlot");
    if (!slot) return;
    var u = window.auth.user;
    if (u) {
      slot.innerHTML = '👤 <strong>' + esc(u.username) + '</strong> · <a href="#" id="logoutLink">Ieșire</a>';
      document.getElementById("logoutLink").addEventListener("click", function (e) {
        e.preventDefault();
        fetch("/api/logout", { method: "POST" }).then(function () { location.reload(); });
      });
    } else {
      slot.innerHTML = '<a href="/login.html">Autentificare / Cont nou</a>';
    }
  }

  window.auth.ready = fetch("/api/me")
    .then(function (r) { return r.json(); })
    .then(function (d) { window.auth.user = d.user; render(); })
    .catch(function () { render(); });
})();