(() => {
  "use strict";
  function init(){
    if(document.querySelector(".kt-nav"))return;
    const nested=/\/(ranking|monthly-report)\/(index\.html)?$/.test(location.pathname);
    const base=nested&&!document.querySelector("base[href]")?"../":"";
    const name=location.pathname.split("/").filter(Boolean).at(-1)||"";
    const groups={
      home:["index.html","today.html"],find:["find.html","all-stocks.html","extended-universe.html","detail.html"],watch:["watchlist.html","large-holdings.html"],
      practice:["practice.html","replay.html","replay-select.html","history.html","howto.html","learn.html","signal-method.html"],
      research:["research.html","data-health.html","ranking.html","ranking","monthly-strategy.html","monthly-report","monthly-report.html","backtest.html","shikiho.html","shikiho-spring-2027.html","shikiho-summer-2026.html","premium-supply-beta.html","premium-etf-pcf.html"]
    };
    const active=()=>nested?"research":(name==="index.html"||!name||name==="kabutane")?(location.hash==="#search-start"?"find":"home"):Object.keys(groups).find(k=>groups[k].includes(name))||null;
    const nav=document.createElement("nav");nav.className="kt-nav";nav.setAttribute("aria-label","かぶたね共通メニュー");
    nav.innerHTML='<div class="kt-nav-inner"><a class="kt-brand" href="'+base+'index.html">🌱 かぶたね</a><div class="kt-nav-links">'+[
      ["home","index.html","🏡","ホーム"],["find","find.html","🔎","探す"],["watch","watchlist.html","☆","気になる株"],["practice","practice.html","🌱","練習"],["research","research.html","📚","研究"]
    ].map(([k,path,icon,label])=>'<a data-kt-tab="'+k+'" href="'+base+path+'"><span aria-hidden="true">'+icon+'</span><span>'+label+'</span></a>').join("")+'</div><a class="kt-map-toggle" href="'+base+'sitemap.html" aria-label="サイトマップ">☷<small>一覧</small></a></div>';
    document.body.prepend(nav);document.body.classList.add("kt-has-nav");
    if(!document.querySelector('meta[name="robots"]')){const m=document.createElement("meta");m.name="robots";m.content="noindex";document.head.appendChild(m)}
    function mark(){nav.querySelectorAll("[data-kt-tab]").forEach(a=>{if(a.dataset.ktTab===active())a.setAttribute("aria-current","page");else a.removeAttribute("aria-current")})}
    mark();window.addEventListener("hashchange",mark);
  }
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();
