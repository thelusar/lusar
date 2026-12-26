"""Public buying guides. Keep the approved checkout and policy copy in their source pages."""
from html import escape
import business
from storefront_design import t, ROOM_IMAGES


def tr(value):
    return t(*value.split('|'))


def link(path, label):
    return f'<a class="guide-link" href="/{path}">{tr(label)} <span aria-hidden="true">→</span></a>'


def feature(photo, title, text, actions):
    return f'<section class="guide-feature"><img src="/editorial/{photo}" alt=""><div><h2>{tr(title)}</h2><p>{tr(text)}</p><div class="guide-links">{actions}</div></div></section>'


def tile(photo, tag, title, text, actions):
    return f'<article><img src="/editorial/{photo}" alt=""><div><small>{tr(tag)}</small><h2>{tr(title)}</h2><p>{tr(text)}</p>{actions}</div></article>'


rooms = link('rooms', 'По комнатам|Ըստ սենյակների|By room')
catalog = link('catalog', 'Каталог|Կատալոգ|Catalog')
contact = link('contacts', 'Контакты|Կապ|Contacts')
projects = link('projects', 'Проекты освещения|Լուսավորության նախագծեր|Lighting concepts')
pick = link('selection', 'Подобрать свет|Ընտրել լուսավորություն|Find lighting')
store = link(business.CONFIG['storePath'], 'Как добраться|Ինչպես հասնել|Directions')


def portfolio():
    return '<p class="lead">' + tr('Три дизайн-концепции LUSAR. Интерьеры созданы с помощью ИИ и показывают идеи освещения. Это не фотографии выполненных работ.|LUSAR-ի երեք դիզայնի գաղափար։ ԱԲ-ով ստեղծված պատկերները լուսավորման օրինակներ են, ոչ թե ավարտված աշխատանքների լուսանկարներ։|Three LUSAR design concepts. These AI visualizations illustrate lighting ideas and are not photographs of completed projects.') + '</p><div class="guide-tiles">' + ''.join([
        tile('studio-0.jpg','01 · Гостиная|01 · Հյուրասենյակ|01 · Living room','Два кольца над столом|Երկու օղակ սեղանի վերևում|Two rings above the table','Открытый контур оставляет вид на город. Для вечера у дивана предусмотрен отдельный боковой свет.|Բաց ուրվագիծը պահպանում է քաղաքի տեսարանը։ Բազմոցի մոտ նախատեսված է առանձին լուսավորություն։|Open rings preserve the skyline. A separate side light serves the sofa in the evening.',link('rooms/living-room','Свет для гостиной|Լույս հյուրասենյակի համար|Living room lighting')),
        tile('studio-1.jpg','02 · Кухня|02 · Խոհանոց|02 · Kitchen','Остров в ореховых тонах|Ընկուզագույն կղզի|Walnut kitchen island','Три подвеса задают ритм над островом. Линия света под шкафами освещает рабочую поверхность без тени от человека.|Երեք կախովի լուսատու կղզու վերևում։ Պահարանների տակ լույսը լուսավորում է աշխատանքային մակերեսը։|Three pendants define the island. Under-cabinet lighting keeps your shadow off the worktop.',link('rooms/kitchen','Свет для кухни|Լույս խոհանոցի համար|Kitchen lighting')),
        tile('studio-2.jpg','03 · Спальня|03 · Ննջասենյակ|03 · Bedroom','Тихий вечер|Խաղաղ երեկո|Quiet evening','Парные бра освобождают тумбы. Мягкую подсветку за изголовьем можно оставить включённой, когда общий свет уже погашен.|Պատի լուսատուներն ազատում են պահարանները։ Գլխամասի լույսը կարող է մնալ միացված։|Wall lights free up both bedside tables. Concealed light behind the headboard stays on after the main light goes off.',link('rooms/bedroom','Свет для спальни|Լույս ննջասենյակի համար|Bedroom lighting'))
    ]) + '</div>'


def news():
    return '<div class="guide-tiles">' + ''.join([
        tile('studio-0.jpg','Декабрь 2026 · Магазин|Դեկտեմբեր 2026 · Խանութ|December 2026 · Store','Новогодние скидки в LUSAR|Ամանորյա զեղչեր LUSAR-ում|New Year savings at LUSAR','Перед Новым годом в павильоне D50 действуют скидки для посетителей. Какие модели участвуют и до какого дня, уточните у продавца перед покупкой.|Ամանորից առաջ D50 տաղավարի այցելուների համար գործում են զեղչեր։ Մոդելներն ու ժամկետները ճշտեք վաճառողից։|Visitors to pavilion D50 can enjoy holiday discounts before New Year. Ask in store about eligible models and end dates.',store),
        tile('contact-desk-day.jpg','Декабрь 2026 · Заказы|Դեկտեմբեր 2026 · Պատվերներ|December 2026 · Orders','Планируете покупку к праздникам?|Գնո՞ւմ եք տոներից առաջ։|Shopping for the holidays?','В декабре спрос растёт. Перед поездкой пришлите нам артикул и нужное количество. Проверим наличие и согласуем дату получения.|Դեկտեմբերին պահանջարկն աճում է։ Ուղարկեք ապրանքի կոդն ու քանակը՝ առկայությունն ու ստացման օրը ճշտելու համար։|Demand rises in December. Send the item code and quantity before visiting so we can check stock and arrange collection.',contact),
        tile('studio-1.jpg','Декабрь 2026 · Сайт|Դեկտեմբեր 2026 · Կայք|December 2026 · Website','Полный запуск сайта в 2027 году|Կայքի ամբողջական մեկնարկը 2027-ին|Full website launch in 2027','Готовим lusar.am к полноценному запуску в 2027 году. Уже сейчас можно выбрать светильники, сохранить понравившиеся модели и отправить заявку.|Պատրաստում ենք lusar.am կայքի ամբողջական մեկնարկը 2027-ին։ Արդեն կարող եք ընտրել լուսատուներ, պահպանել և հայտ ուղարկել։|We are preparing lusar.am for its full launch in 2027. You can already browse lights, save favourites and submit a request.',catalog)
    ]) + '</div>'


def steps(labels):
    return '<ol class="guide-steps">' + ''.join(f'<li>{tr(label)}</li>' for label in labels) + '</ol>'


def tools(path, body):
    if path == 'news':
        return news()
    if path == 'projects':
        return portfolio()
    if path == 'brands':
        return feature('studio-0.jpg','LUSAR|LUSAR|LUSAR','От тонких трековых систем до хрустальных люстр. Начните с коллекции или выберите свет под конкретную комнату.|Բարակ ռելսային համակարգերից մինչև բյուրեղյա ջահեր։ Բացահայտեք հավաքածուն կամ ընտրեք ըստ սենյակի։|From slim tracks to crystal chandeliers. Explore the collection or start with a room.',link('brands/lusar','Коллекция LUSAR|LUSAR հավաքածու|LUSAR collection') + rooms) + body.replace('<ul class="page-links">','<ul class="page-links guide-brands">') + '<div class="guide-links">'+pick+projects+'</div>'
    if path in ('partners','professionals'):
        pro = path == 'professionals'
        return feature('studio-2.jpg' if pro else 'studio-1.jpg',
          'Дизайнерам и архитекторам|Դիզայներներին և ճարտարապետներին|Designers and architects' if pro else 'Магазинам и оптовым партнёрам|Խանութներ և մեծածախ գործընկերներ|Retail and wholesale partners',
          'Пришлите план, высоту потолков и примеры интерьера. Обсудим свет по зонам и подходящие модели.|Ուղարկեք հատակագիծը, առաստաղի բարձրությունն ու օրինակները։ Կքննարկենք լուսավորությունը ըստ գոտիների։|Share a plan, ceiling heights and references. We’ll discuss lighting zones and fixtures.' if pro else 'Для расчёта закупки укажите артикулы, количество и желаемую дату получения.|Գնառաջարկի համար նշեք կոդերը, քանակը և ստացման ցանկալի օրը։|Send item codes, quantities and your preferred collection date for a quote.',
          link('professionals/request','Обсудить закупку|Քննարկել գնումը|Discuss a purchase') + (projects if pro else link('professionals','Дизайнерам|Դիզայներներին|For designers'))) + body
    if path in ('stores', business.CONFIG['storePath']):
        return feature('contact-pendants-day.jpg','Ереван Маркет · D50|Երևան Տոնավաճառ · D50|Yerevan Market · D50','Магазин LUSAR находится в отдельном здании во дворе «Ереван Маркет». Ориентир — павильон D50. Заходить в торговый центр не нужно. Перед поездкой можно уточнить наличие модели по телефону.|LUSAR խանութը գտնվում է «Երևան Տոնավաճառի» բակում՝ առանձին շենքում։ Փնտրեք D50 տաղավարը։ Առևտրի կենտրոն մտնելու կարիք չկա։ Մինչև այցելելը կարող եք զանգահարել և ճշտել մոդելի առկայությունը։|LUSAR is in a separate building in the courtyard of Yerevan Market. Look for pavilion D50. You don’t need to enter the shopping centre. Call ahead to check availability.',store if path=='stores' else business.maps(t)) + (body if path=='stores' else '<div class="guide-store">'+business.store_address(t)+'<div>'+business.contact(t,messaging=True)+business.socials(t)+'</div><p>'+tr('Ежедневно|Ամեն օր|Daily')+' · '+escape(business.CONFIG['hours'])+'</p></div>')
    if path in ('payment','delivery'):
        return steps(['Отправьте заявку|Ուղարկեք հայտը|Submit request','Согласуйте сумму|Հաստատեք գումարը|Confirm total','Выберите способ оплаты|Ընտրեք վճարման եղանակը|Choose payment'] if path=='payment' else ['Выберите самовывоз или доставку|Ընտրեք ստացման եղանակը|Choose collection or delivery','Подтвердите наличие|Ճշտեք առկայությունը|Check stock','Согласуйте время|Համաձայնեցրեք ժամը|Arrange a time'])+body
    if path=='services':
        return feature('studio-1.jpg','Как мы помогаем выбрать свет|Ինչպես ենք օգնում ընտրել լույսը|How we help you choose','Сравните модели, примерьте свет в интерьере и уточните детали заказа у менеджера.|Համեմատեք մոդելները, փորձեք լուսավորությունը և ճշտեք պատվերը։|Compare fixtures, preview your space and discuss your order.',pick+link('ai','Lusar AI|Lusar AI|Lusar AI'))+body
    if path=='support':
        return '<div class="guide-links">'+link('account/orders','Мои заказы|Իմ պատվերները|My orders')+pick+link('returns','Обмен и возврат|Փոխանակում և վերադարձ|Exchanges and returns')+link('faq','Частые вопросы|Հաճախակի հարցեր|FAQ')+'</div>'+body
    return body



PAGES = set('news projects stores brands professionals partners professionals/request payment delivery returns support faq order-status rooms services selection ai'.split()) | {business.CONFIG['storePath']}
names = ['Гостиная|Հյուրասենյակ|Living room','Спальня|Ննջասենյակ|Bedroom','Кухня|Խոհանոց|Kitchen','Кабинет|Աշխատասենյակ|Office','Улица|Բակ|Outdoors']


def selection(items, url):
    choices = ''.join(f'<label><input type="radio" name="room" value="{key}" {"checked" if i==0 else ""}><img alt="" src="/editorial/{image}.webp"><span>{tr(name)}</span></label>' for i, ((key,image),name) in enumerate(zip(ROOM_IMAGES.items(), names)))
    fields = [
        ('area','Площадь, м²|Մակերես, մ²|Area, m²','20'),
        ('height','Высота, м|Բարձրություն, մ|Height, m','2.7')]
    fields_html = ''.join(f'<label>{tr(name)}<input type="number" name="{key}" value="{v}" min="0.1" step="any" required></label>' for key,name,v in fields)
    for key,name,opts in [
        ('style','Стиль|Ոճ|Style',['Любой|Ցանկացած|Any','Минимализм|Մինիմալիզմ|Minimal','Классика|Դասական|Classic']),
        ('tone','Температура света|Լույսի ջերմաստիճան|Light temperature',['Любая|Ցանկացած|Any','2700–3000 K','4000 K'])]:
        fields_html += f'<label>{tr(name)}<select name="{key}">' + ''.join(f'<option value="{i}">{tr(opt) if "|" in opt else opt}</option>' for i,opt in enumerate(opts))+'</select></label>'
    cards = []
    for item in items:
        if not item.get('images'):
            continue
        desc = ' '.join(str(a.get('value','')) for a in item.get('attributes',[]) if 'температур' in a.get('label','').lower())
        cards.append(f'<a href="/{url(item)}" data-kind="{escape(item["categoryId"])}" data-tone="{escape(desc)}"><img loading="lazy" src="{escape(item["images"][0]["url"])}" alt=""><span>{escape(item["name"])}</span></a>')
    return f'<form id="guide-picker"><div class="guide-choices">{choices}</div><div class="guide-fields">{fields_html}<button>{tr("Подобрать модели|Ընտրել մոդելներ|Find models")}</button></div><p>{tr("Примерная подборка по типу и стилю. Температуру света учитываем, если она указана. Мощность и количество уточните у менеджера.|Մոտավոր ընտրություն ըստ տեսակի և ոճի։ Ջերմաստիճանը հաշվի ենք առնում, եթե նշված է։ Քանակն ու հզորությունը ճշտեք մենեջերից։|Suggestions by type and style. Temperature is considered where listed. Confirm quantity and wattage with us.")}</p><div class="guide-results" aria-live="polite"></div><template>{"".join(cards)}</template></form>'


def render(path, body, items, url):
    if path == 'brands':
        collections = [('chandeliers','Люстры|Ջահեր|Chandeliers'),('pendants','Подвесы|Կախովի լուսատուներ|Pendants'),('sconces','Бра|Պատի լուսատուներ|Wall lights'),('track','Трековые системы|Ռելսային համակարգեր|Track systems')]
        links = []
        for key, name in collections:
            item = next((p for p in items if p['categoryId']==key and p.get('images')),None)
            if item:
                links.append(f'<a href="/catalog/category/{key}/"><img alt="" src="{escape(item["images"][0]["url"])}"><span>{tr(name)} →</span></a>')
        return tools(path,body)+'<div class="guide-results">'+''.join(links)+'</div>'
    if path == 'selection':
        return selection(items,url)+body
    if path=='faq':
        filters = ''.join(f'<button type="button" aria-pressed="{str(i==0).lower()}">{tr(s)}</button>' for i,s in enumerate(['Все|Բոլորը|All','Заказ|Պատվեր|Order','Оплата|Վճարում|Payment','Наличие|Առկայություն|Stock','Скидки|Զեղչեր|Discounts']))
        return body.replace('<div class="faq-list">','<div class="faq-list"><div id="guide-search"><label>'+tr('Поиск по вопросам|Որոնել հարցերում|Search questions')+'<input type="search"></label><div class="guide-links">'+filters+'</div><p hidden>'+tr('Ничего не нашли. Попробуйте другое слово.|Փորձեք մեկ այլ բառ։|No results. Try another word.')+'</p></div>')
    if path=='ai':
        start = body.index('<div id="ai-empty"')
        end = body.index('<img id="ai-photo-preview"',start)
        examples = ''.join(f'<button type="button" data-example="{i}" aria-pressed="false"><img alt="" src="/editorial/studio-{i}.jpg">{tr(name)}</button>' for i,name in enumerate([names[0],names[2],names[1]]))
        controls = body[body.index('<span class="comparison-line"'):body.index('</div>', body.index('<span class="comparison-line"'))]
        demo = '<div id="ai-empty" class="ai-empty"><div class="guide-demo ai-comparison">' + controls.replace('id="ai-compare"', 'id="ai-demo-slider"') + '</div></div>'
        hint = tr('Двигайте разделитель на фото|Տեղաշարժեք բաժանարարը նկարի վրա|Drag the divider on the photo')
        body = (body[:start] + demo + body[end:]).replace('</h2></div>\n    <div class="ai-preview-shell">', f'</h2><span>{hint}</span></div>\n    <div class="ai-preview-shell">')
        return body.replace('<p id="ai-photo-status" role="status"></p>', '<div id="guide-samples">'+tr('Или выберите пример|Կամ ընտրեք օրինակ|Or try a sample')+'<div class="guide-links">'+examples+'</div></div><div class="ai-file-row"><p id="ai-photo-status" role="status"></p><button type="button" id="ai-clear" hidden>'+tr('Убрать фото|Հեռացնել նկարը|Remove photo')+'</button></div>')
    if path=='order-status':
        return body.replace('<div class="receipt-links">', steps(['Новая заявка|Նոր հայտ|New request','В процессе|Ընթացքում|In progress','Выполнено|Կատարված|Completed'])+'<div class="receipt-links">')
    return tools(path, body)

