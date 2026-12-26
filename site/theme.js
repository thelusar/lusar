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

// Use one unambiguous icon candidate while the visible tab is pulsing.
document.addEventListener("DOMContentLoaded", () => {
  const icons = document.querySelectorAll('link[rel="icon"]');
  if (!icons.length) return;
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 64;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const frames = [];
  const last = 16;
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

  if (!ctx.roundRect) return;
  const icon = document.createElement("link");
  icon.rel = "icon";
  icon.type = "image/png";
  icon.sizes = "64x64";
  icon.href = frame(last);
  document.head.append(icon);
  icons.forEach(node => node.remove());

  function ignite() {
    clearInterval(timer);
    if (document.hidden || motion.matches) {
      icon.href = frame(last);
      return;
    }
    let i = 0;
    icon.href = frame(0);
    timer = setInterval(() => {
      i = (i + 1) % (2 * last);
      icon.href = frame(Math.min(i, 2 * last - i));
    }, 125);
  }
  document.addEventListener("visibilitychange", ignite);
  window.addEventListener("pageshow", ignite);
  motion.addEventListener("change", ignite);
  document.querySelector("#theme-toggle")?.addEventListener("click", ignite);
  ignite();
}, {once: true});
