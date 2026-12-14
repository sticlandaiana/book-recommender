(function () {
  var ids = new Set();
  window.favs = { ids: ids };

  function paint(el) {
    var on = ids.has(Number(el.dataset.id));
    var t = on ? "♥" : "♡";
    if (el.textContent !== t) el.textContent = t;
    el.title = on ? "Scoate din favorite" : "Adaugă la favorite";
  }
  function paintAll() { document.querySelectorAll(".fav-btn").forEach(paint); }

  // inline = true: inimioara stă în text; altfel plutește în colțul cardului
  window.heart = function (id, inline) {
    var on = ids.has(Number(id));
    return '<span class="fav-btn' + (inline ? "" : " fav-abs") + '" role="button" data-id="' + id
      + '" title="' + (on ? "Scoate din favorite" : "Adaugă la favorite") + '">'
      + (on ? "♥" : "♡") + "</span>";
  };

  fetch("/api/favorites/ids")
    .then(function (r) { return r.json(); })
    .then(function (d) { (d.ids || []).forEach(function (i) { ids.add(Number(i)); }); paintAll(); })
    .catch(function () {});

  // inimioarele din cardurile desenate mai târziu primesc starea corectă
  document.addEventListener("DOMContentLoaded", function () {
    var pending = false;
    new MutationObserver(function () {
      if (pending) return;
      pending = true;
      requestAnimationFrame(function () { pending = false; paintAll(); });
    }).observe(document.body, { childList: true, subtree: true });
  });

  document.addEventListener("click", async function (e) {
    var el = e.target.closest(".fav-btn");
    if (!el) return;
    e.preventDefault();          // inimioara din interiorul unui card-link nu deschide cartea
    e.stopPropagation();
    var id = Number(el.dataset.id);
    var adding = !ids.has(id);
    try {
      var res = await fetch("/api/favorites/" + id, { method: adding ? "POST" : "DELETE" });
      if (!res.ok) throw new Error("fail");
      if (adding) ids.add(id); else ids.delete(id);
      paintAll();
      window.dispatchEvent(new CustomEvent("favchange", { detail: { id: id, on: adding } }));
    } catch (err) { /* sesiune expirată sau server oprit: nu schimbăm nimic */ }
  });
})();