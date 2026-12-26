"""Editorial storefront sections; public copy is available in RU, HY and EN."""
import html
import json
import business
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARTICLES = json.loads((ROOT / "editorial.json").read_text(encoding="utf-8"))
TRANSLATIONS = json.loads((ROOT / "storefront-translations.json").read_text(encoding="utf-8"))
ROOM_IMAGES = {"living-room":"yerevan-layers","bedroom":"gyumri-bedroom","kitchen":"kitchen-zones","workspace":"home-office","outdoors":"dilijan-terrace"}

def t(ru, hy=None, en=None):
    if hy is not None:
        TRANSLATIONS[ru] = [hy,en]
    return html.escape(ru)

def text(value):
    return t(*value)

def footer_intro():
    intro = '<p>'+t("LUSAR — свет для дома, встреч и открытий. От подвеса до тихого света у кровати: выбирайте свой характер освещения.",
      "LUSAR՝ լույս տան, հանդիպումների և առօրյա բացահայտումների համար։ Արտահայտիչ կախովի լուսատուից մինչև մահճակալի մեղմ լույս․ ընտրեք ձեր լուսավորությունը։",
      "LUSAR is light for home, gathering and everyday discovery. From a statement pendant to a quiet bedside glow: find your own way to light a room.")+'</p>'
    return intro


def footer_stores():
    email = business.CONFIG['email']
    def mark(shape):
        return f'<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{shape}</svg>'

    return f"""
    <section class="footer-visit">
      <h2><a href="/{business.CONFIG['storePath']}" title="{t('Как добраться','Ինչպես հասնել','Directions')}">{t("Магазин в Ереване","Խանութ Երևանում","Yerevan store")} <span aria-hidden="true"><svg aria-hidden="true" width="1em" height="1em" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M5 19 19 5M6 5h13v13"/></svg></span></a></h2>
      {mark('<path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.6"/>')}
      {business.store_address(t, street_only=True)}
      {mark('<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>')}
      <p>{t("Ежедневно 09:30–19:00","Ամեն օր 09:30–19:00","Daily 09:30–19:00")}</p>
      {mark('<path d="M4 3h4l2 5-3 2a16 16 0 0 0 7 7l2-3 5 2v4q0 2-3 1A20 20 0 0 1 3 6q-1-3 1-3Z"/>')}
      {business.phone()}
      {mark('<rect x="2" y="5" width="20" height="14" rx="2"/><path d="m3 6 9 7 9-7"/>')}
      <a href="mailto:{email}">{email}</a>
    </section>"""



def home_service(icon):
    rows=[
      ("lamp",["Под вашу задачу","Ձեր խնդրի համար","For the way you live"],["Общий свет, акцент или уютный уголок — начните с того, что важно вам.","Ընդհանուր լույս, շեշտադրում կամ հարմարավետ անկյուն․ սկսեք ձեզ համար կարևորից։","General light, an accent or a quiet corner: start with what matters to you."]),
      ("spark",["Примерка до решения","Փորձեք նախքան ընտրելը","See it before deciding"],["Посмотрите на выбранный светильник в своей комнате с Lusar AI.","Տեսեք ընտրված լուսատուն ձեր սենյակում՝ Lusar AI-ով։","Preview your chosen fixture in your room with Lusar AI."]),
      ("account",["Менеджер на связи","Մենեջերը կապի մեջ է","A person to help"],["Оформите заявку без онлайн-оплаты. Детали и наличие подтвердит менеджер.","Ուղարկեք հայտ՝ առանց առցանց վճարման։ Մանրամասները և առկայությունը կհաստատի մենեջերը։","Send a request without paying online. A manager confirms availability and details."])]
    return '<section class="home-service" aria-label="Выбор освещения">'+''.join('<article>'+icon(i)+'<h2>'+text(h)+'</h2><p>'+text(p)+'</p></article>' for i,h,p in rows)+'</section>'

def article_card(item):
    loading = "eager" if item in ARTICLES[:3] else "lazy"
    return ('<a class="journal-card" href="/journal/'+item["slug"]+'"><span class="journal-card-media"><img src="/editorial/'+item["slug"]+'.webp" width="960" height="540" loading="'+loading+'" decoding="async" alt="'+text(item["title"])+
      '"></span><div class="journal-card-copy"><div class="journal-meta"><span>'+text(item["place"])+'</span><span>'+
      t("3 минуты","3 րոպե","3 min")+'</span></div><h2>'+text(item["title"])+'</h2><p>'+text(item["intro"])+'</p></div></a>')

def home_editorial():
    return '<section class="home-editorial"><div class="section-heading"><h2>'+t("О свете и пространстве","Լույսի և տարածքի մասին","Light and space")+'</h2><a class="direction-link" href="/journal">'+t("Все статьи","Բոլոր հոդվածները","All articles")+'</a></div><ul class="journal-grid">'+''.join('<li>'+article_card(item)+'</li>' for item in ARTICLES[:2])+'</ul></section>'

ROOM_PLANS = {
 "living-room":[
   ["Начните с вечернего маршрута: диван, кресло для чтения, стол. Для каждой задачи нужен удобный источник, а не одна яркая люстра.",
    "Սկսեք երեկոյան զբաղմունքներից՝ բազմոց, ընթերցանության բազկաթոռ, սեղան։ Յուրաքանչյուրի համար նախատեսեք հարմար աղբյուր, ոչ միայն մեկ պայծառ ջահ։",
    "Map your evening: sofa, reading chair and table. Give each activity a useful light rather than relying on one bright chandelier."],
   ["Добавьте бра сбоку от дивана и отдельный свет над столом. Раздельное включение помогает сохранить уют, когда часть комнаты не используется.",
    "Բազմոցի կողքին ավելացրեք պատի լուսատու, իսկ սեղանի վերևում՝ առանձին լույս։ Առանձին միացումը պահպանում է հարմարավետությունը։",
    "Add a wall light beside the sofa and separate lighting over the table. Independent switches keep unused areas calm."],
   ["Сверьте высоту потолка и габариты мебели. На фото для примерки должны быть видны потолок, стены и место установки.",
    "Ստուգեք առաստաղի բարձրությունն ու կահույքի չափերը։ Փորձարկման լուսանկարում թող երևան առաստաղը, պատերը և տեղադրման վայրը։",
    "Check ceiling height and furniture dimensions. Your preview photo should show the ceiling, walls and mounting position."]],
 "bedroom":[
   ["Продумайте два сценария: собраться утром и спокойно завершить день. Яркий общий свет и мягкий прикроватный должны включаться отдельно.",
    "Մտածեք երկու սցենար՝ պատրաստվել առավոտյան և հանգստանալ երեկոյան։ Ընդհանուր և մահճակալի լույսերը պետք է միանան առանձին։",
    "Plan for getting ready and winding down. General lighting and gentle bedside light should have separate controls."],
   ["Для чтения важнее направление света, чем размер плафона. Проверьте положение бра относительно подушки и возможность выключить его из кровати.",
    "Ընթերցանության համար լույսի ուղղությունն ավելի կարևոր է, քան լուսամփոփի չափը։ Ստուգեք դիրքը բարձի նկատմամբ և անկողնուց անջատելու հնարավորությունը։",
    "Reading depends on light direction more than shade size. Check the position beside your pillow and whether you can switch it off from bed."],
   ["Если рассматриваете диммирование, уточните совместимость светильника, лампы и регулятора. Надпись LED сама по себе этого не гарантирует.",
    "Պայծառության կարգավորման համար ստուգեք լուսատուի, լամպի և կարգավորիչի համատեղելիությունը։ Միայն LED նշումը բավարար չէ։",
    "For dimming, check compatibility between fixture, lamp and dimmer. The LED label alone does not guarantee it."]],
 "kitchen":[
   ["Разделите рабочую поверхность и обеденный стол. Красивый подвес над столом не заменяет свет там, где вы режете и готовите.",
    "Առանձնացրեք աշխատանքային մակերեսն ու ճաշասեղանը։ Սեղանի գեղեցիկ կախովի լուսատուն չի փոխարինում պատրաստելու տեղի լույսին։",
    "Separate worktops from dining. A beautiful dining pendant does not replace light where you chop and prepare food."],
   ["Расположите свет так, чтобы вы не закрывали его собой. Для длинного стола сравните линейный подвес и несколько компактных моделей.",
    "Լույսը տեղադրեք այնպես, որ մարմնով չփակեք այն։ Երկար սեղանի համար համեմատեք գծային և մի քանի փոքր կախովի լուսատուներ։",
    "Position light so your body does not block it. Compare a linear pendant with several smaller fixtures for a long table."],
   ["Измерьте стол, остров и проходы. Длину подвеса выбирайте с учётом обзора, открывания шкафов и рекомендаций производителя.",
    "Չափեք սեղանը, կղզին և անցումները։ Կախոցի երկարությունն ընտրեք՝ հաշվի առնելով տեսադաշտը, պահարաններն ու արտադրողի ցուցումները։",
    "Measure the table, island and circulation routes. Set suspension length around sightlines, cupboards and manufacturer instructions."]],
 "workspace":[
   ["Сначала определите место экрана и направление дневного света. Блики в мониторе нельзя надёжно исправить просто более яркой лампой.",
    "Նախ որոշեք էկրանի տեղն ու ցերեկային լույսի ուղղությունը։ Մոնիտորի փայլերը միայն ավելի պայծառ լամպով չեն լուծվում։",
    "Start with screen position and daylight direction. A brighter lamp alone will not solve monitor glare."],
   ["Нужен свет на столе и спокойный фон вокруг. Направляемая лампа позволяет осветить документы, не направляя источник в глаза.",
    "Պետք են լուսավորված սեղան և հանգիստ ֆոն։ Ուղղվող լամպով լուսավորեք թղթերը՝ առանց աղբյուրը աչքերին ուղղելու։",
    "Light the desk and keep the surrounding room comfortable. An adjustable lamp can illuminate papers without shining into your eyes."],
   ["Проверьте свет сидя за столом, включая видеозвонок. Уточните мерцание и возможность регулировки по документации конкретной модели.",
    "Լույսը ստուգեք նստած՝ նաև տեսազանգի ընթացքում։ Թարթման և կարգավորման տվյալները ճշտեք կոնկրետ մոդելի փաստաթղթերով։",
    "Test lighting while seated, including a video call. Check flicker and adjustment specifications for the actual model."]],
 "outdoors":[
   ["Выделите вход, ступени и место отдыха. Для террасы в Дилижане и открытого балкона в Ереване условия установки будут разными.",
    "Առանձնացրեք մուտքը, աստիճանները և հանգստի տեղը։ Դիլիջանի տեռասի և Երևանի բաց պատշգամբի պայմանները տարբեր են։",
    "Identify entrances, steps and seating. A Dilijan terrace and an exposed Yerevan balcony present different installation conditions."],
   ["Выбирайте модель по защите от воды и пыли, температурному диапазону и материалам. Уличный вид корпуса не подтверждает пригодность для улицы.",
    "Ընտրեք ըստ ջրի ու փոշու պաշտպանության, ջերմաստիճանի միջակայքի և նյութերի։ Արտաքին տեսքը չի հաստատում բացօթյա կիրառելիությունը։",
    "Check ingress protection, temperature range and materials. An outdoor-looking housing does not prove outdoor suitability."],
   ["Покажите электрику место монтажа и условия воздействия дождя. Направляйте свет вниз и не в окна соседей; подключение поручите специалисту.",
    "Էլեկտրիկին ցույց տվեք տեղադրումն ու անձրևի ազդեցությունը։ Լույսն ուղղեք ներքև, ոչ հարևանների պատուհաններին։ Միացումը վստահեք մասնագետին։",
    "Show the mounting position and rain exposure to an electrician. Aim light down, away from neighbours' windows, and use qualified installation."]]}

# Each room links to its lead guide. Guides in the same group form a reading loop.
ROOM_GUIDES = {
    "living-room": ("yerevan-layers", "low-ceiling", "dimming", "tuff-colour", "gyumri-home"),
    "bedroom": ("gyumri-bedroom", "child-room"),
    "kitchen": ("kitchen-zones", "family-dining", "led-shelves", "yerevan-cafe"),
    "workspace": ("home-office", "colour-rendering", "track-light"),
    "outdoors": ("dilijan-terrace", "yerevan-balcony", "sevan-house"),
    "": ("ai-planning", "bathroom", "hallway"),
}


def guide_links(slug):
    for room, group in ROOM_GUIDES.items():
        if slug in group:
            other = group[(group.index(slug) + 1) % len(group)]
            target = next((a for a in ARTICLES if a["slug"] == other), None)
            path = "/rooms/" + room if room else "/rooms"
            links = '<p><a href="'+path+'">'+t("Подбор по комнате","Ընտրություն ըստ սենյակի","Browse by room")+'</a></p>'
            if target:
                links += '<p><a href="/journal/'+other+'">'+text(target["title"])+'</a></p>'
            return links
    return ""


def render_rooms(write, rooms, category_cards, product_grid, products, icon):
    title=t("Свет для каждой комнаты","Լույս՝ յուրաքանչյուր սենյակի համար","Light for every room")
    intro=t("Начните с того, как вы живёте в пространстве. Подскажем, какие задачи разделить, что измерить и какие светильники посмотреть.",
      "Սկսեք նրանից, թե ինչպես եք օգտագործում տարածքը։ Կօգնենք առանձնացնել խնդիրները, չափել կարևոր մասերն ու ընտրել լուսատուները։",
      "Start with how you use a space. Find the lighting tasks to separate, the dimensions to measure and fixtures to explore.")
    cards=[]
    for key,(name,tip,related) in rooms.items():
        cards.append('<a class="room-card" href="/rooms/'+key+'"><img src="/editorial/'+ROOM_IMAGES[key]+'.webp" width="960" height="540" loading="lazy" alt=""><div><h2>'+html.escape(name)+'</h2><p>'+html.escape(tip)+'</p><span class="room-card-meta">'+icon(ROOM_ICON[key])+t("Сценарий и подборка","Սցենար և ընտրանի","Plan and collection")+'</span></div></a>')
        plan='<div class="room-plan">'+''.join('<article><span class="step-number">0'+str(i)+'</span><h2>'+text(h)+'</h2><p>'+text(p)+'</p></article>' for i,(h,p) in enumerate(zip([
          ["Задача","Խնդիրը","The task"],["Сценарий","Սցենարը","The plan"],["Перед покупкой","Գնելուց առաջ","Before ordering"]],ROOM_PLANS[key]),1))+'</div>'
        guide = next((a for a in ARTICLES if a["slug"] in ROOM_GUIDES.get(key, ())), None)
        reading = '<p><a class="direction-link" href="/journal/'+guide["slug"]+'">'+text(guide["title"])+'</a></p>' if guide else ""
        write("rooms/"+key,name,'<section class="room-detail-hero"><img src="/editorial/'+ROOM_IMAGES[key]+'.webp" width="960" height="540" alt=""><div><a href="/rooms">'+t("Все комнаты","Բոլոր սենյակները","All rooms")+'</a><h1>'+html.escape(name)+'</h1><p>'+html.escape(tip)+'</p><a class="ai-action" href="/ai">'+icon("spark")+'Lusar AI · '+t("Примерить свет","Փորձել լուսավորությունը","Preview the lighting")+'</a></div></section>'+plan+
          '<div class="section-heading"><h2>'+t("Подходящие категории","Համապատասխան կատեգորիաներ","Explore these categories")+'</h2></div>'+category_cards([key for key in related])+
          '<div class="section-heading"><h2>'+t("Светильники для вашего сценария","Լուսատուներ ձեր սցենարի համար","Fixtures for your plan")+'</h2></div>'+product_grid([item for item in products if item["categoryId"] in related][:6])+reading,description=tip)
    write("rooms","Подобрать свет по комнате",'<header class="editorial-heading"><div><span class="eyebrow">LUSAR · '+t("По комнатам","Ըստ սենյակի","By room")+'</span><h1>'+title+'</h1><p>'+intro+'</p></div><a class="ai-action" href="/ai">'+icon("spark")+'Lusar AI</a></header><div class="room-gallery">'+''.join(cards)+'</div>',description="Практические сценарии освещения гостиной, спальни, кухни, рабочего места и террасы в Армении.")

ROOM_ICON={"living-room":"sofa","bedroom":"bed","kitchen":"dining","workspace":"desk","outdoors":"outdoor"}

def render_journal(write):
    body='<header class="editorial-heading"><div><span class="eyebrow">LUSAR · '+t("Журнал о свете","Լուսավորության ամսագիր","Lighting journal")+'</span><h1>'+t("Свет, с которым удобно жить","Լույս, որի հետ հարմար է ապրել","Light that works for your life")+'</h1><p>'+t("Как выбрать светильник, продумать свет в комнате и сделать повседневные дела комфортнее.","Ինչպես ընտրել լուսատուն, պլանավորել սենյակի լույսը և առօրյան դարձնել հարմարավետ։","Ideas for choosing fixtures, planning a room’s lighting and making everyday life more comfortable.")+'</p></div></header>'
    body+='<nav class="journal-filters" aria-label="Темы статей">'+''.join('<button type="button" data-journal-filter="'+key+'" aria-pressed="'+str(key=="all").lower()+'">'+text(label)+'</button>' for key,label in [("all",["Все статьи","Բոլոր հոդվածները","All articles"]),("apartment",["Квартира","Բնակարան","Apartment"]),("outside",["Дом и улица","Տուն և բացօթյա","House and outdoors"]),("details",["Детали света","Լույսի մանրամասները","Lighting details"])])+'</nav><ul class="journal-grid">'+''.join('<li data-journal-category="'+item["category"]+'">'+article_card(item)+'</li>' for item in ARTICLES)+'</ul>'
    write("journal","Статьи",body,description="Практические статьи об освещении: выбор светильников, уютный дом, рабочий свет и детали интерьера.")
    for item in ARTICLES:
        title=text(item["title"])
        content='<a class="direction-link" href="/journal">'+t("Все статьи","Բոլոր հոդվածները","All articles")+'</a><header class="editorial-heading"><div><span class="eyebrow">'+text(item["place"])+' · '+t("Практика света","Լուսավորության ուղեցույց","Practical lighting")+'</span><h1>'+title+'</h1><p>'+text(item["intro"])+'</p></div></header><figure class="article-cover"><img src="/editorial/'+item["slug"]+'.webp" width="1672" height="941" fetchpriority="high" alt="'+title+'"></figure><div class="article-layout"><article class="article-body">'
        for heading,paragraph in zip(item["headings"],item["body"]):
            content+='<h2>'+text(heading)+'</h2><p>'+text(paragraph)+'</p>'
        content+='<p class="reading-tip">'+text(item["check"])+'</p>'
        if item.get("sources"):
            content+='<div class="article-sources"><span>'+t("Источники по теме","Թեմայի աղբյուրներ","Further reading")+'</span><br>'+''.join('<a href="'+url+'" rel="noopener">'+html.escape(label)+'</a>' for label,url in item["sources"])+'</div>'
        content+='</article><aside class="article-aside"><h2>'+t("От идеи к своему свету","Գաղափարից՝ ձեր լուսավորությանը","From idea to your own lighting")+'</h2><p>'+t("Сохраните размеры комнаты, выберите модели и оцените их на своём фото. Наличие и детали установки уточните у менеджера.","Գրեք սենյակի չափերը, ընտրեք մոդելները և գնահատեք ձեր լուսանկարում։ Առկայությունն ու տեղադրման մանրամասները ճշտեք մենեջերի հետ։","Note your room dimensions, choose fixtures and preview them on your photo. Ask a manager about availability and installation details.")+'</p><a class="button-link" href="/catalog">'+t("Открыть каталог","Բացել կատալոգը","Explore catalogue")+'</a><p><a class="ai-action" href="/ai"><svg aria-hidden="true" width="1em" height="1em" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2 15 9 22 12 15 15 12 22 9 15 2 12 9 9Z"/></svg> Lusar AI</a></p><a href="tel:+37498300990">+374 (98) 30-09-90</a></aside></div>'
        content = content.replace("</aside>", guide_links(item["slug"]) + "</aside>")
        write("journal/"+item["slug"],item["title"][0],content,description=item["intro"][0],image="https://lusar.am/editorial/"+item["slug"]+".webp",
          structured_data={"@context":"https://schema.org","@type":"Article","headline":item["title"][0],"description":item["intro"][0],"image":"https://lusar.am/editorial/"+item["slug"]+".webp","author":{"@type":"Organization","name":"LUSAR"},"publisher":{"@type":"Organization","name":"LUSAR"},"inLanguage":"ru","mainEntityOfPage":"https://lusar.am/journal/"+item["slug"]})

def search_entries():
    return [{"name":item["title"][0],"path":"/journal/"+item["slug"],"sku":"","keywords":" ".join(item["title"]+item["place"]+item["intro"])} for item in ARTICLES]

def offers(icon):
    return f"""
    <div class="deals">
      <header><h1>{t("Акции","Ակցիաներ","Offers")}</h1>
      <a href="/catalog">{t("В каталог","Դեպի կատալոգ","Shop catalog")} →</a></header>
      <div class="offer-grid">
        <article class="offer-card">
          <div class="deal-rate">10%<svg viewBox="0 0 64 64" aria-hidden="true"><path d="M28 3h8v5h-8zM32 8v16M25 25h14l16 19H9zM25 47a7 7 0 0 0 14 0M16 49l-5 6m37-6 5 6M32 56v6"/></svg></div>
          <h2>{t("На первый заказ","Առաջին պատվերի համար","On your first order")}</h2>
          <p>{t("Войдите в аккаунт или зарегистрируйтесь. При оформлении выберите скидку на первый заказ.","Մուտք գործեք կամ գրանցվեք։ Պատվերը ձևակերպելիս ընտրեք առաջին պատվերի զեղչը։","Sign in or register, then select the first-order discount at checkout.")}</p>
          <p>{t("Скидка доступна, пока у вас нет выполненных заказов. Отменённые заказы не учитываются.","Զեղչը հասանելի է, քանի դեռ չունեք ավարտված պատվեր։ Չեղարկված պատվերները չեն հաշվվում։","You qualify if you have no completed orders. Cancelled orders do not count.")}</p>
          <a class="deal-action" href="/account/register">{t("Зарегистрироваться","Գրանցվել","Register")}</a>
        </article>
        <article class="offer-card">
          <div class="deal-rate">10%<svg viewBox="0 0 64 64" aria-hidden="true"><path d="M7 23h50v10H7zM11 33v23h42V33M28 23v33m8 0V23M32 23C5 23 11 2 22 10c5 3 8 9 10 13C59 23 53 2 42 10c-5 3-8 9-10 13Z"/></svg></div>
          <h2>{t("В день рождения","Ծննդյան օրը","On your birthday")}</h2>
          <p>{t("В день рождения введите промокод Happy в корзине. Регистр букв не важен.","Ծննդյան օրը զամբյուղում մուտքագրեք Happy պրոմոկոդը։ Տառերի մեծությունը կարևոր չէ։","Enter Happy in your bag on your birthday. The code is case-insensitive.")}</p>
          <p>{t("До оплаты покажите менеджеру документ с датой рождения. Загружать его на сайт не нужно.","Վճարումից առաջ մենեջերին ցույց տվեք ծննդյան ամսաթվով փաստաթուղթը։ Այն կայք վերբեռնելու կարիք չկա։","Show the manager proof of your date of birth before payment. No upload is needed.")}</p>
          <button class="deal-action" type="button" data-copy-promo="Happy"><code>Happy</code><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V3H3v12h2"/></svg>{t("Копировать","Պատճենել","Copy")}</button>
        </article>
      </div>
      <span id="copy-promo-status" role="status"></span>
      <section class="deal-terms">
        <div class="deal-ray" aria-hidden="true">
          <svg viewBox="0 0 32 32"><path d="M16 1v30M1 16h30M5.4 5.4l21.2 21.2M5.4 26.6L26.6 5.4"/><circle cx="16" cy="16" r="4"/></svg>
        </div>
        <h2>{t("Условия скидок","Զեղչերի պայմանները","Discount terms")}</h2>
        <ul>
          <li>{t("Обе скидки действуют без минимальной суммы заказа.","Երկու զեղչերն էլ գործում են առանց պատվերի նվազագույն գումարի։","Neither discount requires a minimum spend.")}</li>
          <li>{t("Скидку на первый заказ нельзя совмещать с промокодом или личной скидкой.","Առաջին պատվերի զեղչը չի համակցվում պրոմոկոդի կամ անձնական զեղչի հետ։","The first-order discount cannot be combined with a code or an account discount.")}</li>
          <li>{t("К личной скидке можно добавить один промокод, в том числе Happy.","Անձնական զեղչին կարելի է ավելացնել մեկ պրոմոկոդ, այդ թվում՝ Happy։","You can combine your account discount with one code, including Happy.")}</li>
          <li>{t("Менеджер подтвердит наличие и итоговую сумму до оплаты.","Մենեջերը կհաստատի առկայությունն ու վերջնական գումարը վճարումից առաջ։","A manager will confirm availability and the final total before payment.")}</li>
        </ul>
      </section>
    </div>"""

def render_privacy(write):
    body='<div class="info-cards"><section><h2>'+t("Фотография для примерки","Փորձարկման լուսանկարը","Your preview photo")+'</h2><p>'+t("Фото и пожелания отправляются с сайта в OpenAI только после нажатия кнопки запуска примерки. Загрузка файла для предпросмотра сама по себе не отправляет его на сервер. Использование остальных страниц сайта не означает согласия на передачу фото.","Լուսանկարն ու ցանկությունները կայքից OpenAI են ուղարկվում միայն փորձարկումը սկսելու կոճակը սեղմելուց հետո։ Ֆայլի նախադիտումը այն սերվեր չի ուղարկում։ Այլ էջերից օգտվելը չի նշանակում լուսանկարի փոխանցման համաձայնություն։","Your photo and wishes are sent from the website to OpenAI only when you start a preview. Selecting a file for local preview does not upload it. Browsing other pages does not imply consent to photo processing.")+'</p><p>'+t("Используйте фото без людей, документов и личных данных. Загружайте только изображения, которыми вправе распоряжаться. ИИ создаёт приблизительную визуализацию: она не заменяет проверку размеров, креплений, электрики и расчёт освещённости.","Օգտագործեք լուսանկարներ առանց մարդկանց, փաստաթղթերի և անձնական տվյալների։ Վերբեռնեք միայն ձեր օգտագործման իրավունքով պատկերներ։ ԱԲ-ի մոտավոր պատկերը չի փոխարինում չափերի, ամրակների, էլեկտրականության և լուսավորվածության ստուգմանը։","Use photos without people, documents or personal information, and only images you have the right to use. AI previews are approximate and do not replace checks of dimensions, mounting, electrical installation or illumination.")+'</p><p>'+t("Перед передачей учитывайте правила обработки данных OpenAI. Запрос по данным LUSAR можно направить через контакты магазина. Условия хранения и обработки у поставщика проверяйте по его действующей политике.","Փոխանցելուց առաջ ծանոթացեք OpenAI-ի տվյալների մշակման կանոններին։ LUSAR-ի տվյալների հարցերով դիմեք խանութի կոնտակտներով։ Մատակարարի պահպանման և մշակման պայմանները ստուգեք գործող քաղաքականությամբ։","Review OpenAI data handling terms before submitting. Contact the store for requests concerning LUSAR-held data. Check the provider's current policy for its retention and processing terms.")+'</p><a href="https://openai.com/policies/privacy-policy/">OpenAI · Privacy Policy</a><p><a href="/contacts">'+t("Контакты","Կոնտակտներ","Contacts")+'</a></p></section></div>'
    write("legal/ai","Условия использования Lusar AI и аккаунта",body,description=t("Правила AI-примерки LUSAR: фотографии, ограничения визуализации и обработка данных.", "LUSAR-ի ԱԲ փորձարկման կանոնները՝ լուսանկարներ, պատկերման սահմանափակումներ և տվյալների մշակում։", "LUSAR AI preview terms: photos, visualisation limits and data processing."))
