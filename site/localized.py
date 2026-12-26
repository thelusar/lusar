"""Build standalone language routes from the same dictionary as the interactive UI."""
import html
import json
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

LANGS = ("ru", "hy", "en")
VOID = set("area base br col embed hr img input link meta param source track wbr".split())
COPY = {
    "": ("Լուսատուներ Երևանում։ Ընտրեք լուսավորություն ըստ սենյակի և փորձեք այն ձեր լուսանկարում։", "Explore lighting in Yerevan. Browse fixtures by room and preview them in your own photo with LUSAR AI."),
    "ai": ("Փորձեք LUSAR լուսատուները ձեր սենյակի լուսանկարում։", "Preview LUSAR fixtures in a photo of your room and compare the lighting before and after."),
    "catalog": ("Ջահեր, կախովի և պատի լուսատուներ Երևանում։ Գները՝ դրամով։", "Browse chandeliers, pendants, wall lights and outdoor lighting in Yerevan. Prices in AMD."),
    "journal": ("Գործնական խորհուրդներ տան լուսավորության մասին։", "Practical lighting guides for choosing fixtures, planning rooms and combining light sources."),
    "rooms": ("Ընտրեք լուսավորություն ըստ սենյակի։", "Plan lighting for a living room, kitchen, bedroom, workspace or terrace."),
    "faq": ("Պատվերների, վճարման և զեղչերի մասին հարցեր։", "Answers about orders, payments, availability and discounts at LUSAR."),
    "sitemap": ("LUSAR կայքի բաժինները և օգտակար հղումները։", "Find the catalogue, lighting guides, store details and customer support in one place."),
    "legal": ("LUSAR-ի պայմանները և գաղտնիության քաղաքականությունը։", "LUSAR terms, privacy policy, cookies and conditions for using LUSAR AI."),
    "brands": ("Ծանոթացեք լուսատուների ապրանքանիշերին։", "Explore lighting brands and their collections in the LUSAR catalogue."),
    "support": ("Կապվեք LUSAR-ի հետ ապրանքի կամ պատվերի հարցով։", "Contact LUSAR about a fixture, availability or an existing order."),
    "partners": ("Համագործակցություն խանութների և մեծածախ գնորդների հետ։", "Partnerships for retailers and wholesale lighting buyers."),
    "projects": ("Լուսավորության նախագծերի օրինակներ Հայաստանում։", "Explore examples of lighting projects in Armenia."),
    "offers": ("LUSAR-ի գործող առաջարկները և զեղչերի պայմանները։", "Current LUSAR offers, discounts and eligibility conditions."),
    "services": ("LUSAR-ի ծառայությունները լուսավորության ընտրության համար։", "Discover LUSAR tools and services for planning your lighting."),
    "selection": ("Օգնություն լուսատուների ընտրության հարցում։", "Get help selecting fixtures for your space."),
    "journal/guides": ("Ինչպես պլանավորել սենյակի լուսավորությունը։", "Learn how to plan lighting and choose suitable fixtures for a room."),
    "professionals/request": ("Ինչ պատրաստել լուսավորության նախագծի հարցման համար։", "What to prepare when requesting a lighting plan for a project."),
}


def address(origin, route, lang):
    prefix = "" if lang == "ru" else "/" + lang
    return origin + (prefix + "/" + route).rstrip("/") if route or prefix else origin + "/"


def alternates(origin, route):
    return "".join(f'<link rel="alternate" hreflang="{lang}" href="{address(origin, route, lang if lang != "x-default" else "ru")}">'
                   for lang in (*LANGS, "x-default"))


class LocalPage(HTMLParser):
    def __init__(self, source, lang, routes, dictionary, origin, route):
        super().__init__()
        self.lang, self.origin, self.routes = lang, origin, routes
        self.words = dictionary
        self.index = LANGS.index(lang)-1
        self.source = source
        self.stack = []
        self.edits = []
        self.lines = [0] + [m.end() for m in re.finditer("\n", source)]
        self.url = address(origin, route, lang)
        label = html.unescape(re.search(r'data-page-label="([^"]*)"', source)[1])
        title = self.text(label)
        desc = html.unescape(re.search(r'name="description" content="([^"]*)"', source)[1])
        if route.startswith("catalog/product/"):
            sku = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', source, re.S)[1])[0].get("sku")
            if sku:
                title += " · " + str(sku)
            self.desc = title + (" · Լուսատու Երևանում։ Գինը և բնութագրերը՝ LUSAR-ում։", " · Lighting in Yerevan. View price and specifications at LUSAR.")[self.index]
        else:
            self.desc = COPY[route][self.index] if route in COPY else self.text(desc)
            if self.desc == desc and re.search("[А-Яа-я]", desc):
                self.desc = title + (" · LUSAR լուսատուներ Երևանում։", " · Explore lighting at LUSAR in Yerevan.")[self.index]
        self.title = title if "LUSAR" in title.upper() else title + " — LUSAR"
        self.feed(source)
        self.close()

    def text(self, value):
        key = value.strip()
        if key.endswith((" →", " ↗")):
            return value.replace(key, self.text(key[:-2]) + key[-2:])
        if key in self.words:
            return value.replace(key, self.words[key][self.index])
        for prefix, pair in [("Артикул ", ("Արտիկուլ ", "SKU ")), ("Фото ", ("Լուսանկար ", "Photo ")), ("Товаров: ", ("Ապրանքներ՝ ", "Products: "))]:
            if key.startswith(prefix):
                return value.replace(prefix, pair[self.index], 1)
        if " · " in key:
            return " · ".join(self.text(bit) for bit in value.split(" · "))
        return value

    def link(self, value):
        if not value.startswith("/") or value.startswith("//"):
            return value
        parsed = urlsplit(value)
        route = parsed.path.strip("/")
        if value.startswith("/") and not parsed.netloc and route in self.routes:
            return parsed._replace(path=address("", route, self.lang)).geturl()
        return value

    def schema(self, obj):
        if isinstance(obj, list):
            return [self.schema(x) for x in obj]
        if not isinstance(obj, dict):
            return obj
        result = {}
        for key, value in obj.items():
            if key == "inLanguage" and isinstance(value, str):
                value = self.lang
            elif key in ("name", "headline", "text", "category", "description") and isinstance(value, str):
                value = self.text(value)
            elif key in ("@id", "url", "item", "mainEntityOfPage") and isinstance(value, str) and value.startswith(self.origin+"/"):
                if value not in (self.origin+"/#store", self.origin+"/#website") and obj.get("@type") != "WebSite":
                    value = self.origin + self.link(value[len(self.origin):])
            else:
                value = self.schema(value)
            result[key] = value
        if result.get("@id") == self.url+"#page":
            result["description"] = self.desc
        return result

    def position_in_source(self):
        line, col = self.getpos()
        return self.lines[line-1] + col

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        raw = self.get_starttag_text()
        skip = bool(self.stack and self.stack[-1][1]) or "data-locale-source" in fields or "language-control" in fields.get("class","").split() or tag in ("style","script","textarea","noscript")
        if tag not in VOID and not raw.endswith("/>"):
            self.stack.append((tag, skip, fields.get("type")))
        if tag not in ("html", "link", "form", "a", "meta") and not fields.keys() & {"aria-label", "placeholder", "title", "alt"}:
            return

        def replace(m):
            key, quote, encoded = m.groups()
            val = html.unescape(encoded)
            new = val
            if tag == "html" and key == "lang":
                new = self.lang
            elif tag == "link" and fields.get("rel") == "canonical" and key == "href":
                new = self.url
            elif tag in ("a","form") and key in ("href","action"):
                new = self.link(val)
            elif tag == "meta" and key == "content":
                prop = fields.get("property",fields.get("name",""))
                if prop.endswith("description"):
                    new = self.desc
                elif prop in ("og:title","twitter:title"):
                    new = self.title
                elif prop == "og:url":
                    new = self.url
                elif prop == "og:locale":
                    new = "hy_AM" if self.lang=="hy" else "en_US"
                elif prop.endswith(":alt"):
                    new = self.title if val != "LUSAR · Освещение интерьера" else ("LUSAR · Ինտերիերի լուսավորություն", "LUSAR · Interior lighting")[self.index]
            elif not skip and key in ("aria-label","placeholder","title","alt"):
                new = self.text(val)
            return m[0] if val==new else key+"="+quote+html.escape(new,quote=True)+quote
        updated = re.sub(r"""(?<![\w-])([\w-]+)=(["'])(.*?)\2""", replace, raw, flags=re.S)
        if updated != raw:
            self.edits.append((self.position_in_source(),len(raw),updated))

    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if not self.stack or not data.strip():
            return
        tag, skip, typ = self.stack[-1]
        if tag=="script" and typ=="application/ld+json":
            new = json.dumps(self.schema(json.loads(data)),ensure_ascii=False).replace("<","\\u003c")
        elif skip:
            return
        else:
            new = self.title if tag=="title" else self.text(data)
            if new == data:
                return
            new = html.escape(new, quote=False)
        start = self.position_in_source()
        self.edits.append((start,self.source.index("<",start)-start,new))

    def render(self):
        parts, cursor = [], 0
        for start, size, value in self.edits:
            parts.extend((self.source[cursor:start],value))
            cursor = start+size
        return "".join(parts)+self.source[cursor:]
