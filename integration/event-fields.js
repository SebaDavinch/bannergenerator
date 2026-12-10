// Called by the staged editor, using its React instance and project registry.
function StudioEventField({data, update, field, copy}) {
  const h = _.createElement;
  const ru = copy === Ti.ru || copy.partners === Ti.ru.partners;
  const tr = (r, e) => ru ? r : e;
  const [custom, setCustom] = _.useState('');
  const value = data[field] || '';
  const label = copy[field];
  const control = (tag, props, ...children) => h(tag, {className:'input', ...props}, ...children);
  let body;
  if (field === 'partners' || field === 'hosts') {
    const names = value.split(/,|;| · /).map(x => x.trim()).filter(Boolean);
    const add = name => {
      name = name.trim();
      if (name && !names.some(x => x.toLowerCase() === name.toLowerCase())) update({[field]: [...names, name].join(' · ')});
      setCustom('');
    };
    body = h(_.Fragment, null,
      names.map((name,i) => h('button',{key:i,type:'button',className:'studio-chip',onClick:()=>update({[field]:names.filter((_,index)=>index!==i).join(' · ')}),'aria-label':tr('Удалить ','Remove ')+name},name+' ×')),
      control('select',{'aria-label':label,value:'',onChange:e=>add(e.target.value)},
        h('option',{value:''},tr('Выбрать проект…','Select a project…')),
        Jn.filter(p=>!names.includes(p.name)).map(p=>h('option',{key:p.id,value:p.name},p.name))),
      h('div',{className:'studio-custom'},control('input',{value:custom,placeholder:tr('Другое название','Custom name'),onChange:e=>setCustom(e.target.value),onKeyDown:e=>{if(e.key==='Enter'){e.preventDefault();add(custom);}}}),
        h('button',{type:'button',className:'studio-chip',disabled:!custom.trim(),onClick:()=>add(custom),'aria-label':tr('Добавить','Add')},'+')));
  } else {
    const range = data[field+'Range'] || {};
    const change = (side, date) => {
      const next = {...range,[side]:date};
      const format = iso => iso.split('-').reverse().join('.');
      const dates = [next.start,next.end].filter(Boolean).map(format);
      update({[field+'Range']:next,[field]:[...new Set(dates)].join(' – ')});
    };
    body = h(_.Fragment,null,
      control('input',{value,'aria-label':label,placeholder:copy[field+'Ph'],onChange:e=>update({[field]:e.target.value.toUpperCase(),[field+'Range']:null})}),
      h('details',null,h('summary',null,tr('Выбрать в календаре','Choose dates')),
        h('div',{className:'studio-dates'},['start','end'].map(side=>h('label',{key:side},
          side==='start'?tr('Начало','From'):tr('Конец','To'),
          control('input',{type:'date',value:range[side]||'',min:side==='end'?range.start:undefined,max:side==='start'?range.end:undefined,
            onChange:e=>{if(e.target.validity.valid)change(side,e.target.value);}}))))));
  }
  return h('fieldset',{className:'studio-event-field'},h('legend',{className:'field__label'},label),body);
}
