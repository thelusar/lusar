(() => {
  const find = selector => document.querySelector(selector);
  const picker = find('#guide-picker');
  if (picker) {
    const results = picker.querySelector('.guide-results');
    const models = [...picker.querySelector('template').content.children];
    picker.oninput = () => results.replaceChildren();
    picker.onsubmit = e => {
      e.preventDefault();
      const {room,area,height,style,tone} = Object.fromEntries(new FormData(picker));
      const kinds = {
        'living-room':['chandeliers','pendants','sconces','track'],
        kitchen:['pendants','track','chandeliers'], bedroom:['sconces','pendants','chandeliers'],
        workspace:['track','sconces','pendants'], outdoors:['outdoor','floodlights']
      }[room];
      const score = a => {
        const k = a.dataset.kind;
        const big = +area >= 22;
        let points = 5 - kinds.indexOf(k);
        if (+height < 2.5 && ['pendants','chandeliers'].includes(k)) points -= 6;
        if (big && ['track','chandeliers','floodlights'].includes(k)) points += 3;
        if (!big && ['sconces','outdoor'].includes(k)) points += 2;
        if (style === '1' && /трек|линейн|цилиндр|минимал/i.test(a.textContent)) points += 4;
        if (style === '2' && /хрустал|золот|классич/i.test(a.textContent)) points += 4;
        if (tone !== '0' && a.dataset.tone) points += (tone === '1' ? /2700|3000/ : /4000/).test(a.dataset.tone) ? 8 : -8;
        return points;
      };
      const matches = models.filter(a=>kinds.includes(a.dataset.kind)).sort((a,b)=>score(b)-score(a));
      results.replaceChildren(...matches.slice(0,4).map(a=>a.cloneNode(true)));
      results.firstChild?.focus({preventScroll:true});
      results.scrollIntoView({block:'nearest'});
    };
  }
  const search = find('#guide-search');
  if (search) {
    const questions = [...search.parentElement.querySelectorAll('details')];
    const input = search.querySelector('input');
    const buttons = [...search.querySelectorAll('button')];
    let active = 0;
    function filter() {
      questions.forEach((q,i) => {
        q.hidden = !!(active && active !== [1,1,2,3,4,4][i]) ||
          !q.textContent.toLowerCase().includes(input.value.trim().toLowerCase());
      });
      search.querySelector('p').hidden = questions.some(q=>!q.hidden);
    }
    input.oninput = filter;
    buttons.forEach((btn,i)=>btn.onclick=()=>{
      active=i;
      if (!i) input.value='';
      buttons.forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));
      filter();
    });
  }
  if (location.pathname.replace(/\/$/,'')==='/returns') {
    const cards = find('.info-cards');
    cards.className='faq-list guide-policy';
    cards.querySelectorAll('section').forEach((card,i)=>{
      const details=document.createElement('details');
      const summary=document.createElement('summary');
      summary.textContent=card.querySelector('h2').textContent;
      card.querySelector('h2').remove();
      card.querySelector('.info-icon')?.remove();
      details.append(summary,...card.childNodes);
      details.open=i===0;
      card.replaceWith(details);
    });
  }
  const demo = find('.guide-demo');
  if (demo) {
    demo.oninput = e=>demo.style.setProperty('--cut',e.target.value+'%');
    const samples = find('#guide-samples');
    const input = find('#ai-photo');
    samples.querySelectorAll('button').forEach(button=>button.onclick=async()=>{
      const previous = input.files[0];
      samples.inert=true;
      try {
        const response=await fetch('/editorial/studio-'+button.dataset.example+'.jpg');
        if (!response.ok) throw Error();
        const files=new DataTransfer();
        files.items.add(new File([await response.blob()],'room.jpg',{type:'image/jpeg'}));
        if (previous!==input.files[0]) return;
        input.files=files.files;
        input.dispatchEvent(new Event('change',{bubbles:true}));
      } catch {
        find('#ai-photo-status').textContent='Не удалось открыть пример. Загрузите своё фото.';
      } finally { samples.inert=false; }
    });
  }
})();
