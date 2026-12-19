// "Decode" effect: scrambled characters settle into the real headline.
(function () {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  var glyphs = "{}[]()<>=+*/#:;_01abcdefxyz";
  document.querySelectorAll(".decode").forEach(function (el) {
    var target = el.getAttribute("data-text") || el.textContent;
    var frame = 0;
    var total = 28;
    function tick() {
      var settled = Math.floor((frame / total) * target.length);
      var out = "";
      for (var i = 0; i < target.length; i++) {
        var ch = target[i];
        if (i < settled || ch === " ") {
          out += ch;
        } else {
          out += '<span class="g">' + glyphs[Math.floor(Math.random() * glyphs.length)] + "</span>";
        }
      }
      el.innerHTML = out;
      frame++;
      if (frame <= total) {
        setTimeout(tick, 38);
      } else {
        el.textContent = target;
      }
    }
    tick();
  });
})();

// Phone menu: the button opens and closes the nav links.
(function () {
  var btn = document.querySelector(".menu-btn");
  var links = document.getElementById("nav-links");
  if (!btn || !links) return;
  function set(open) {
    links.classList.toggle("open", open);
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  }
  btn.addEventListener("click", function () { set(btn.getAttribute("aria-expanded") !== "true"); });
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") set(false); });
  links.addEventListener("click", function (ev) { if (ev.target.tagName === "A") set(false); });
})();
