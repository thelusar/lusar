/* Read-only session facade: do not log out customers or rewrite saved shopping data. */
(() => {
  const value = {authenticated:false, available:false, loading:false};
  window.lusarAccount = {value, refresh:async()=>value, flush:async()=>{}, request:async()=>{throw Error('Online service temporarily unavailable');}};
  const copy = {
    ru:{notice:'Заказы принимаем по телефону и в WhatsApp.',title:'Свяжитесь с магазином',description:'Онлайн-заявки, личный кабинет и AI временно недоступны. Для заказа или уточнения статуса заявки свяжитесь с нами.',catalog:'Открыть каталог',order:'Связаться для заказа'},
    hy:{notice:'Պատվերներն ընդունում ենք հեռախոսով և WhatsApp-ով։',title:'Կապվեք խանութի հետ',description:'Առցանց հայտերը, անձնական հաշիվը և AI-ը ժամանակավորապես հասանելի չեն։ Պատվիրելու կամ հայտի կարգավիճակը ճշտելու համար կապվեք մեզ հետ։',catalog:'Բացել կատալոգը',order:'Կապվել պատվիրելու համար'},
    en:{notice:'Order by phone or WhatsApp.',title:'Contact the store',description:'Online requests, accounts and AI are temporarily unavailable. Contact us to order or check an existing request.',catalog:'Open catalog',order:'Contact us to order'}
  };
  function render() {
    const text=copy[document.documentElement.lang] || copy.ru;
    document.querySelectorAll('[data-showroom]').forEach(node=>{node.textContent=text[node.dataset.showroom];});
    document.querySelectorAll('a[href]').forEach(link=>{
      const url=new URL(link.href,location.href);
      if(url.origin===location.origin && /^\/checkout(?:\/|$)/.test(url.pathname)) {
        link.href='/showroom';link.dataset.showroom='order';link.textContent=text.order;
      }
    });
  }
  document.addEventListener('DOMContentLoaded',render);
  document.addEventListener('lusar-language-change',render);
})();
