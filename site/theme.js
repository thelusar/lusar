(() => {
  const key = "lusar-theme";
  const root = document.documentElement;
  try {
    if (localStorage.getItem(key) === "light") root.dataset.theme = "light";
  } catch {}

  document.addEventListener("DOMContentLoaded", () => {
    const button = document.querySelector("#theme-toggle");
    if (!button) return;
    function sync() {
      const light = root.dataset.theme === "light";
      const source = light ? "Тёмная тема" : "Светлая тема";
      const label = window.lusarLocale?.text(source) ?? source;
      button.setAttribute("aria-pressed", String(light));
      button.setAttribute("aria-label", label);
      button.title = label;
    }
    button.addEventListener("click", () => {
      const next = root.dataset.theme === "light" ? "dark" : "light";
      root.dataset.theme = next;
      try { localStorage.setItem(key, next); } catch {}
      sync();
    });
    sync();
    document.addEventListener("lusar-language-change", sync);
    button.hidden = false;
  });
})();

// Light the tab once on arrival or return, then leave the gold mark still.
window.addEventListener("load", () => {
  const icon = document.querySelector('link[rel="icon"][href="/favicon.svg"]');
  if (!icon) return;
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 64;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const frames = [];
  const last = 20;
  let timer;

  function frame(i) {
    if (frames[i]) return frames[i];
    const t = (1 - Math.cos(Math.PI * i / last)) / 2;
    ctx.clearRect(0, 0, 64, 64);
    ctx.fillStyle = "#151515";
    ctx.beginPath();
    ctx.roundRect(0, 0, 64, 64, 10);
    ctx.fill();
    const light = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
    light.addColorStop(0, "rgba(255,202,92," + t + ")");
    light.addColorStop(0.48, "rgba(255,154,31," + t * 0.48 + ")");
    light.addColorStop(1, "rgba(255,154,31,0)");
    ctx.fillStyle = light;
    ctx.fillRect(0, 0, 64, 64);
    ctx.strokeStyle = "rgb(" + (164+91*t) + "," + (143+82*t) + "," + (107+29*t) + ")";
    ctx.lineWidth = 2.6 + 1.5*t;
    ctx.lineCap = "round";
    ctx.beginPath();
    for (let ray = 0; ray < 8; ray++) {
      const angle = ray * Math.PI / 4;
      const x = Math.cos(angle), y = Math.sin(angle);
      ctx.moveTo(32 + 7*x, 32 + 7*y);
      ctx.lineTo(32 + 24*x, 32 + 24*y);
    }
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(32, 32, 7, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(255,250,212," + t + ")";
    ctx.fill();
    ctx.stroke();
    return frames[i] = canvas.toDataURL("image/png");
  }

  function ignite() {
    clearInterval(timer);
    if (document.hidden) return;
    let i = motion.matches ? last : 0;
    icon.type = "image/png";
    icon.href = frame(i);
    if (i < last) timer = setInterval(() => {
      icon.href = frame(++i);
      if (i === last) clearInterval(timer);
    }, 60);
  }
  if (!ctx.roundRect) return;
  document.addEventListener("visibilitychange", ignite);
  motion.addEventListener("change", ignite);
  document.querySelector("#theme-toggle")?.addEventListener("click", ignite);
  ignite();
}, {once: true});
