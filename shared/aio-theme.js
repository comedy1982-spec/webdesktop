/* AllInOne 밝기 (version 1)
   웹 데스크톱에서 여는 모든 툴이 작업 표시줄의 [화면] 단추(밝게 · 어둡게 · 시스템 따라) 하나를 따르도록 한 곳에서 정함.
   원본은 webdesktop/shared/aio-theme.js 하나. 고칠 때는 원본을 고치고 version 을 올린 뒤 툴마다 있는 사본에 그대로 복사
   (사본의 자리는 webdesktop/tests/test_theme_titles.py). 화면이 그려지기 전에 정해야 하므로 <head> 에서 부름.
   <html data-theme> 은 늘 light 나 dark: "시스템 따라"도 여기서 컴퓨터 설정으로 풀어 적음.

   창 안     웹 데스크톱의 값만 따름. 처음 그릴 때는 쿠키 aio_theme(포트가 달라도 같은 localhost 면 읽힘),
             그 뒤에는 부모 창의 hello {theme} · wd.theme {theme}. 툴 안의 밝기 단추는 wd.theme.set 으로 데스크톱에 부탁해 모든 창이 함께 바뀜
   패널 안   이 파일을 쓰는 같은 주소의 화면 안에 든 화면(ECU ALM 의 패널, 안전 분석의 차량 3D)은 그 바깥 화면을 따름
   따로      새 탭 · 새 창으로 연 툴은 그 툴에서 고른 값 → 웹 데스크톱의 마지막 값(쿠키) → 컴퓨터 설정 */
(function(w){
  if(typeof document==='undefined'||w.AioTheme) return;
  var KEY='aio.theme.own', ORDER=['system','light','dark'], root=document.documentElement, inner=w.parent!==w;
  var dark=w.matchMedia?w.matchMedia('(prefers-color-scheme: dark)'):{matches:false}, heard=[], desk='', from='', up=null, last='';
  var LOCAL=/^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/;
  function known(t){ return ORDER.indexOf(t)>=0?t:''; }
  function own(){ try{ return known(w.localStorage.getItem(KEY)); }catch(e){ return ''; } }
  function shared(){ var m; try{ m=/(?:^|;\s*)aio_theme=(\w+)/.exec(document.cookie); }catch(e){} return known(m&&m[1]); }
  try{ if(inner&&w.parent.AioTheme&&w.parent.AioTheme.now) up=w.parent.AioTheme; }catch(e){}
  function setting(){ return up?up.setting():desk||(inner?'':own())||shared()||(inner?own():'')||'system'; }
  function now(){ var t=setting(); return t==='system'?(dark.matches?'dark':'light'):t; }
  function apply(){
    var t=now(), s=t+setting()+!!desk; root.setAttribute('data-theme',t);
    if(s!==last){ last=s; heard.slice().forEach(function(f){ try{ f(t); }catch(e){ if(w.console) console.error(e); } }); }
  }
  function ask(t){ try{ w.parent.postMessage({wd:1,type:'wd.theme.set',theme:t},from); }catch(e){} }
  var api={
    version:1, now:now, setting:setting,
    inDesk:function(){ return up?up.inDesk():!!desk; },
    choose:function(t){
      if(!known(t)) return;
      if(up) return up.choose(t);
      if(desk) return ask(t);
      try{ w.localStorage.setItem(KEY,t); }catch(e){}
      if(!own()) desk=t;                                  // 저장이 막힌 브라우저: 이번 창에서만
      apply();
    },
    next:function(){ api.choose(ORDER[(ORDER.indexOf(setting())+1)%3]); },
    flip:function(){ api.choose(now()==='dark'?'light':'dark'); },
    label:function(){ return {system:'시스템 따라',light:'밝게',dark:'어둡게'}[setting()]; },
    title:function(){ return '화면: '+api.label()+(api.inDesk()?' (웹 데스크톱과 모든 툴이 함께 바뀝니다)':''); },
    onChange:function(f){ heard.push(f); return function(){ heard=heard.filter(function(x){ return x!==f; }); }; },
    share:function(t){ if(known(t)) try{ document.cookie='aio_theme='+t+'; Path=/; Max-Age=31536000; SameSite=Lax'; }catch(e){} }   // 웹 데스크톱만 부름
  };
  w.AioTheme=api;
  apply();
  if(up){ var off=up.onChange(apply); w.addEventListener('pagehide',function(e){ if(!e.persisted) off(); }); return; }
  if(dark.addEventListener) dark.addEventListener('change',apply); else if(dark.addListener) dark.addListener(apply);
  if(inner) w.addEventListener('message',function(e){
    var d=e.data; if(e.source!==w.parent||!d||d.wd!==1||(d.type!=='hello'&&d.type!=='wd.theme')||!known(d.theme)) return;
    if(e.origin!==w.location.origin&&!LOCAL.test(e.origin)) return;
    desk=d.theme; from=e.origin; apply();
  });
  // 따로 연 창: 웹 데스크톱에서 바꾸면 쿠키로 앎
  w.addEventListener('storage',function(e){ if(e.key===KEY) apply(); });
  if(!inner){
    w.addEventListener('focus',apply); document.addEventListener('visibilitychange',apply);
    try{ if(w.cookieStore) w.cookieStore.addEventListener('change',apply); }catch(e){}
  }
})(typeof window!=='undefined'?window:globalThis);
