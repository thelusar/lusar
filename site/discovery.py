"""Metadata and share assets generated from the same storefront as the visible pages."""
import html
import json
import os
import re
from urllib.parse import urljoin, urlsplit

from PIL import Image, ImageDraw, ImageOps

INDEXING = os.getenv("LUSAR_ENABLE_INDEXING") == "1"
ICONS = """<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">"""


def social(url, title, description, image, entity, root, out):
    kind = (entity or {}).get("@type")
    path = urlsplit(url).path
    origin = urljoin(url, "/")
    if not image:
        import storefront_design as design
        room = design.ROOM_IMAGES.get(path.removeprefix("/rooms/"))
        image = ("/editorial/" + room + ".webp" if room else
                 "/scenes/ai-interior.jpg" if path == "/ai" else
                 "/editorial/contact-pendants-day.jpg" if kind == "Store" else
                 "/scenes/lusar-room-ararat-on.webp")
    image = urljoin(url, image)
    og = {"site_name": "LUSAR", "locale": "ru_AM", "url": url, "title": title,
          "description": description, "type": "article" if kind == "Article" else "website"}
    twitter = {"card": "summary_large_image", "title": title, "description": description}
    alt = title if kind in ("Product", "Article") else "LUSAR · Освещение интерьера"
    if image.startswith(origin) and kind != "Product":
        source = root / image[len(origin):]
        for tags, height in [(og, 630), (twitter, 600)]:
            name = f"share-{source.stem}-{height}.jpg"
            if not (out / name).exists():
                with Image.open(source) as im:
                    card = ImageOps.fit(im.convert("RGB"), (1200, height), Image.Resampling.LANCZOS)
                    card.save(out / name, quality=87, optimize=True)
            tags["image"] = origin + name
        og.update({"image:type": "image/jpeg", "image:width": "1200", "image:height": "630"})
    else:
        og["image"] = twitter["image"] = image
    og["image:alt"] = twitter["image:alt"] = alt
    return "".join(f'<meta {attr}="{prefix}:{key}" content="{html.escape(value, quote=True)}">'
                   for attr, prefix, tags in [("property", "og", og), ("name", "twitter", twitter)]
                   for key, value in tags.items())


def questions(faq):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
        for q, a in faq]}


def entities(url, title, description, entity, body, config):
    base = urljoin(url, "/")
    path = urlsplit(url).path
    store = {"@id": base + "#store"}
    site = {"@id": base + "#website"}
    logo = base + "icon-512.png"
    ctx = {"@context": "https://schema.org"}
    kind = {"/contacts": "ContactPage", "/about": "AboutPage"}.get(path, "WebPage")
    nodes = []
    if path == "/":
        nodes.append({**ctx, **site, "@type": "WebSite", "name": "LUSAR", "url": base,
                      "publisher": store, "inLanguage": ["ru", "hy", "en"]})
    if path in ("/", "/contacts", "/about"):
        nodes.append({**ctx, **store, "@type": "Organization", "name": "LUSAR", "logo": logo,
                      "url": base + config["storePath"], "telephone": config["phone"],
                      "email": config["email"], "legalName": config["seller"]})
    page = {**ctx, "@type": kind, "@id": url + "#page", "url": url, "name": title,
            "description": description, "inLanguage": "ru", "isPartOf": site, "publisher": store}
    if entity:
        item = dict(entity)
        typ = item["@type"]
        if typ == "FAQPage":
            page.update(item)
        else:
            item.setdefault("@id", url + "#" + typ.lower())
            page["mainEntity"] = {"@id": item["@id"]}
            if typ == "Product" and "offers" in item:
                item["offers"]["seller"] = store
            if typ == "Article":
                item["publisher"].update(store, logo=logo)
                item["author"].update(store)
            if typ == "Store":
                item.update(logo=logo, currenciesAccepted="AMD", image=base+"lusar-lighting.png")
                profiles = [v for v in config["socialUrls"].values() if v.startswith("https://")]
                if profiles:
                    item["sameAs"] = profiles
            nodes.append(item)
    elif path in ("/journal", "/rooms", "/brands", "/catalog") or path.startswith(("/catalog/category/", "/brands/", "/rooms/")):
        prefix = path + "/" if path in ("/journal", "/rooms", "/brands") else "/catalog/product/"
        links = dict.fromkeys(re.findall(r'href="(' + re.escape(prefix) + r'[^"?#]+)"', body))
        page["@type"] = "CollectionPage"
        if links:
            page["mainEntity"] = {"@type": "ItemList", "itemListElement": [
                {"@type": "ListItem", "position": i, "url": urljoin(base, href.rstrip("/"))}
                for i, href in enumerate(links, 1)]}
    return nodes + [page]


def assets(out, urls, origin):
    # Raster equivalents of favicon.svg, supersampled for small screens.
    mark = Image.new("RGB", (1024, 1024), "#151515")
    draw = ImageDraw.Draw(mark)
    for x, y in [(0,384), (384,0), (272,272), (272,-272)]:
        draw.line((512-x,512-y,512+x,512+y), fill="#c8bb9e", width=40)
    draw.ellipse((402,402,622,622), outline="#c8bb9e", width=34)
    mark.save(out / "favicon.ico", sizes=[(16,16),(32,32),(48,48)])
    icons = []
    for size in (48, 180, 192, 512):
        name = "apple-touch-icon.png" if size == 180 else f"icon-{size}.png"
        mark.resize((size,size), Image.Resampling.LANCZOS).save(out / name)
        if size >= 192:
            icons.append({"src": "/"+name, "sizes": f"{size}x{size}", "type": "image/png"})
    manifest = {"name": "LUSAR Lighting", "short_name": "LUSAR", "start_url": "/",
                "display": "browser", "icons": icons}
    (out / "site.webmanifest").write_text(json.dumps(manifest), encoding="utf8")
    lines = ["# LUSAR", "", "> Магазин освещения в Ереване. Наличие уточняйте у магазина.", "", "## Разделы"]
    for path, label in [("catalog","Светильники"),("rooms","Подбор по комнате"),("journal","Статьи"),
                        ("ai","Примерка"),("faq","Вопросы и ответы"),("delivery","Доставка"),
                        ("returns","Гарантия и возврат"),("contacts","Контакты"),("sitemap","Карта сайта")]:
        if origin + "/" + path in urls:
            lines.append(f"- [{label}]({origin}/{path})")
    (out / "llms.txt").write_text("\n".join(lines)+"\n", encoding="utf8")
