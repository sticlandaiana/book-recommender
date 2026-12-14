(function () {
  var saved = localStorage.getItem("theme");
  var dark = saved ? saved === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
  var root = document.documentElement;
  root.setAttribute("data-bs-theme", dark ? "dark" : "light");

  document.addEventListener("DOMContentLoaded", function () {
    var btn = document.createElement("button");
    btn.className = "theme-toggle";
    btn.setAttribute("aria-label", "Schimbă tema");
    function draw() { btn.textContent = root.getAttribute("data-bs-theme") === "dark" ? "☀️" : "🌙"; }
    btn.addEventListener("click", function () {
      var next = root.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-bs-theme", next);
      localStorage.setItem("theme", next);
      draw();
      window.dispatchEvent(new Event("themechange"));
    });
    draw();
    document.body.appendChild(btn);
  });
})();