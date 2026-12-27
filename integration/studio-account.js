function StudioAccount({locale}) {
 const h=_.createElement, en=locale==='en', t=(ru,eng)=>en?eng:ru;
 const [me,setMe]=_.useState(undefined), [rows,setRows]=_.useState([]), [query,setQuery]=_.useState('');
 const panel=_.useRef();
 _.useEffect(()=>{
   let active=true;
   window.__studioIdentity.then(profile=>{if(active)setMe(profile)});
   return ()=>{active=false};
 },[]);
 if(me===undefined)return null;
 if(me?.offline)return h('button',{className:'btn',onClick:()=>location.reload()},t('Повторить вход','Retry sign-in'));
 if(!me)return h('a',{className:'btn',href:'/api/auth/login'},t('Войти через AeroCore','Sign in with AeroCore'));
 const name=me.name||me.callsign||'AeroCore', initials=name.split(/ +/).map(n=>n[0]).join('').slice(0,2);
 async function refresh(){
   setRows(undefined);
   try{
     const r=await fetch('/api/creations',{cache:'no-store'});
     if(!r.ok)throw Error();
     const {items}=await r.json();
     setRows(Array.isArray(items)?items:null);
   }catch{setRows(null);}
 }
 const matches=rows?.filter(row=>[row.title,row.brand,row.event_type].join(' ').toLowerCase().includes(query.toLowerCase()));
 const avatar=h('span',{className:'ac-avatar'}, initials,me.avatarUrl&&h('img',{src:me.avatarUrl,alt:'',onError:e=>e.target.hidden=true}));
 const profile=h('span',{className:'ac-identity'},h('strong',null,name),h('small',null,[me.callsign,String(me.va||'').toUpperCase()].filter(Boolean).join(' · ')));
 const button=(title,onClick)=>h('button',{className:'btn',type:'button',onClick},title);
 return h(_.Fragment,null,
  h('button',{type:'button',className:'btn ac-account',onClick:()=>{panel.current.showModal();refresh()}},avatar,profile,'⌄'),
  h('dialog',{className:'ac-panel',ref:panel,'aria-label':name},
   h('header',null,avatar,profile,button(t('Закрыть','Close'),()=>panel.current.close())),
   h('h2',null,t('Мои экспорты','My exports'),rows?' · '+rows.length:''),
   h('input',{type:'search',placeholder:t('Название, проект или режим','Title, project or mode'),value:query,onChange:e=>setQuery(e.target.value)}),
   rows===undefined?'…':rows===null?button(t('Повторить загрузку','Retry'),refresh):!matches.length?h('p',null,rows.length?t('Ничего не найдено','No matches'):t('Здесь появятся сохранённые экспорты','Your exports will appear here')):
   matches.map(row=>h('article',{key:row.id},
     row.image_url&&h('img',{loading:'lazy',src:row.image_url,alt:''}),
     h('div',null,h('strong',null,row.title),h('small',null,[row.brand,row.event_type,new Date(row.created_at).toLocaleString(en?'en-GB':'ru-RU')].join(' · '))),
     row.image_url&&h('a',{className:'btn',href:row.image_url,download:true},t('Скачать','Download')))),
   h('footer',null,button(t('Выйти','Sign out'),async()=>{if((await fetch('/api/auth/logout',{method:'POST'})).ok)location.reload()}))
  ));
}
