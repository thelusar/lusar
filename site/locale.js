(() => {
  const translations = /* dictionary */ {};
  const labels = {ru: "RU", hy: "Հայ", en: "EN"};
  const routes = new Set(/* routes */ []);
  const routeOf = path => path.replace(/^\/(?:hy|en)(?=\/|$)/, "").replace(/^\/|\/$/g, "");
  const route = routeOf(location.pathname);
  const isPublic = routes.has(route);
  let language = document.documentElement.lang;
  try {
    if (isPublic) localStorage.setItem("lusar-language", language);
    else {
      const saved = localStorage.getItem("lusar-language");
      if (Object.hasOwn(labels, saved)) language = saved;
    }
  } catch {}

  function address(key) {
    const prefix = language === "ru" ? "" : "/" + language;
    return key ? prefix + "/" + key : prefix || "/";
  }
  function localizeLink(element) {
    if (!element.matches("a[href]")) return;
    const href = element.getAttribute("href");
    if (!href.startsWith("/") || href.startsWith("//")) return;
    const key = routeOf(element.pathname);
    if (routes.has(key) && element.pathname !== address(key)) element.setAttribute("href", address(key) + element.search + element.hash);
  }

  // Seed the existing translator with source strings for server-rendered translations.
  const original = new Map();
  if (isPublic && language !== "ru") {
    const slot = language === "hy" ? 0 : 1;
    for (const [key, pair] of Object.entries(translations)) original.set(pair[slot], key);
  }
  function sourceOf(value) {
    if (!original.size) return value;
    const key = value.trim();
    if (original.has(key)) return value.replace(key, () => original.get(key));
    return value.replace(/^(SKU|Արտիկուլ) /, "Артикул ").replace(/^(Photo|Լուսանկար) (\d+)$/, "Фото $2")
      .replace(/^(Products:|Ապրանքներ՝) (\d+)$/, "Товаров: $2");
  }

  function text(source) {
    const trimmed = source.trim();
    const arrow = trimmed.match(/^(.*?)\s*([→↗])$/u);
    const base = arrow ? arrow[1] : trimmed;
    let translated = language === "ru" ? base : translations[base]?.[language === "hy" ? 0 : 1];
    if (translated === undefined) {
      const count = trimmed.match(/^Товаров: (\d+)$/u);
      if (count) translated = language === "hy" ? "Ապրանքներ՝ " + count[1] : language === "en" ? "Products: " + count[1] : trimmed;
    }
    if (translated === undefined && language !== "ru") {
      const matches = trimmed.match(/^Найдено: (\d+)$/u);
      const comparisons = trimmed.match(/^Товаров для сравнения: (\d+)\.$/u);
      const photo = trimmed.match(/^Фото (\d+)$/u);
      if (photo) translated = (language === "hy" ? "Լուսանկար " : "Photo ") + photo[1];
      const sku = trimmed.match(/^Артикул (.+)$/u);
      const receipt = trimmed.match(/^Заявка №(LS-(?:[0-9]{6}|[A-F0-9]{12})) получена\.$/u);
      const tracking = trimmed.match(/^Заявка №(LS-(?:[0-9]{6}|[A-F0-9]{12})): (.+)\.$/u);
      const cartTotal = trimmed.match(/^В корзине: (\d+) шт\.$/u);
      if (cartTotal) translated = language === "hy" ? "Զամբյուղում՝ " + cartTotal[1] + " հատ։" : "In your bag: " + cartTotal[1] + " items.";
      const quantity = trimmed.match(/^Товар в корзине\. Количество: (\d+)\.$/u);
      const hours = trimmed.match(/^Часы связи с менеджером: (.+)\.$/u);
      if (matches) translated = (language === "hy" ? "Գտնվել է՝ " : "Results: ") + matches[1];
      if (comparisons) translated = (language === "hy" ? "Համեմատվող ապրանքներ՝ " : "Products to compare: ") + comparisons[1];
      if (sku) translated = (language === "hy" ? "Արտիկուլ " : "SKU ") + sku[1];
      if (receipt) translated = language === "hy" ? "Հայտը №" + receipt[1] + " ստացվել է։" : "Request #" + receipt[1] + " received.";
      if (tracking) translated = (language === "hy" ? "Հայտ №" : "Request #") + tracking[1] + ": " + text(tracking[2]);
      if (quantity) translated = language === "hy" ? "Ավելացվել է զամբյուղում։ Քանակ՝ " + quantity[1] + "։" : "Added to bag. Quantity: " + quantity[1] + ".";
      if (hours) translated = (language === "hy" ? "Կապի ժամերը՝ " : "Contact hours: ") + hours[1] + ".";
    }
    if (translated === undefined && base.includes(" · ")) translated = base.split(" · ").map(part => text(part)).join(" · ");
    if (translated === undefined) return source;
    const result = translated + (arrow ? " " + arrow[2] : "");
    return source.replace(trimmed, result);
  }

  const nodes = new WeakMap();
  const attributes = new WeakMap();
  const excluded = "script, style, noscript, textarea, .language-control, [data-locale-source]";

  function translateNode(node) {
    if (!node.parentElement || node.parentElement.closest(excluded)) return;
    const previous = nodes.get(node);
    const source = previous?.rendered === node.data ? previous.source : sourceOf(node.data);
    const rendered = text(source);
    nodes.set(node, {source, rendered});
    if (node.data !== rendered) node.data = rendered;
  }

  function translateElement(element) {
    if (element.closest(excluded)) return;
    let original = attributes.get(element);
    if (!original) {
      original = {};
      for (const name of ["aria-label", "title", "placeholder", "alt"]) {
        if (element.hasAttribute(name)) original[name] = sourceOf(element.getAttribute(name));
      }
      attributes.set(element, original);
    }
    for (const [name, source] of Object.entries(original)) element.setAttribute(name, text(source));
  }

  function translateTree(root) {
    if (root.nodeType === Node.TEXT_NODE) {
      translateNode(root);
      return;
    }
    if (root.nodeType !== Node.ELEMENT_NODE) return;
    localizeLink(root);
    for (const link of root.querySelectorAll("a[href]")) localizeLink(link);
    translateElement(root);
    for (const element of root.querySelectorAll("[aria-label], [title], [placeholder], [alt]")) translateElement(element);
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) translateNode(walker.currentNode);
  }

  const originalTitle = document.title;
  const initialLanguage = language;
  const pageMetadata = [...document.querySelectorAll('meta[name="description"],meta[property="og:description"],meta[property="og:title"]')].map(el => [el, el.content]);
  const picker = document.querySelector("#language");
  function apply() {
    document.documentElement.lang = language;
    picker.value = language;
    document.querySelector("#language-display").textContent = labels[language];
    translateTree(document.body);
    for (const [element, source] of pageMetadata) element.content = text(source);
    const label = document.documentElement.dataset.pageLabel || originalTitle.replace(/ — LUSAR$/u, "");
    const localized = text(label);
    document.title = language === initialLanguage ? originalTitle : localized + (/LUSAR/i.test(localized) ? "" : " — LUSAR");
    document.dispatchEvent(new Event("lusar-language-change"));
  }

  window.lusarLocale = {text};
  picker.addEventListener("change", () => {
    language = picker.value;
    if (isPublic) {
      const path = address(route);
      history.replaceState(history.state, "", path + location.search + location.hash);
      // Refresh metadata without resetting filters, scroll position or an AI upload.
      fetch(path).then(response => response.ok ? response.text() : "").then(markup => {
        if (!markup || location.pathname !== path) return;
        const head = new DOMParser().parseFromString(markup.split("</head>", 1)[0] + "</head>", "text/html").head;
        const selector = 'link[rel="canonical"], meta[name="description"], meta[property^="og:"], meta[name^="twitter:"], script[type="application/ld+json"]';
        document.head.querySelectorAll(selector).forEach(node => node.remove());
        document.head.append(...head.querySelectorAll(selector));
        document.title = head.querySelector("title").textContent;
      }).catch(() => {});
    }
    try { localStorage.setItem("lusar-language", language); } catch {}
    apply();
  });
  apply();
  original.clear();
  picker.parentElement.hidden = false;
  new MutationObserver(changes => {
    for (const change of changes) {
      if (change.type === "attributes") localizeLink(change.target);
      else if (change.type === "characterData") translateNode(change.target);
      else for (const node of change.addedNodes) translateTree(node);
    }
  }).observe(document.body, {subtree: true, childList: true, characterData: true, attributeFilter: ["href"]});
})();
