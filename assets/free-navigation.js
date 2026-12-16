(() => {
  "use strict";
  const paths = {
    home:"M3 10 12 3l9 7v10H15v-6H9v6H3Z",
    find:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6",
    watch:"M12 2l3 6.5 7 1-5 5 1 7-6-3.5-6 3.5 1-7-5-5 7-1Z",
    practice:"M12 21v-7Q12 6 22 4q0 10-10 10ZM12 17Q2 17 2 8q10 0 10 9Z",
    research:"M3 5q5-2 9 1 4-3 9-1v14q-5-2-9 1-4-3-9-1ZM12 6v14",
    map:"M4 6h1m4 0h11M4 12h1m4 0h11M4 18h1m4 0h11",
    observe:"M3 12Q12-2 21 12 12 26 3 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z",
    chart:"M3 4v16h18M6 15l5-6 4 3 6-8",
    history:"M3 10a9 9 0 1 1 2 8M3 4v6h6M12 7v5l4 2",
    lab:"M8 3h8m-6 0v7L4 20q0 1 2 1h12q2 0 2-1l-6-10V3M8 14h8"
  };
  const symbol = key => '<svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[key]+'"/></svg>';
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
    nav.querySelectorAll("[data-kt-tab]").forEach(a => {
      a.firstElementChild.innerHTML = symbol(a.dataset.ktTab);
    });
    nav.querySelector(".kt-map-toggle").firstChild.replaceWith(
      document.createRange().createContextualFragment(symbol("map"))
    );
    const icons = {"find.html":"find","watchlist.html":"watch","practice.html":"practice",
      "learn.html":"research","premium-supply-beta.html":"observe","shikiho.html":"research",
      "research.html":"lab","replay-select.html":"practice","howto.html":"research",
      "premium-etf-pcf.html":"find","large-holdings.html":"observe","monthly-strategy.html":"history",
      "ranking.html":"chart","backtest.html":"lab","history.html":"history","signal-method.html":"find"};
    document.querySelectorAll(".kt-card .kt-icon").forEach(el => {
      const key = icons[el.closest("a")?.getAttribute("href")?.split("#")[0]];
      if(key) el.innerHTML = symbol(key);
    });
    document.body.prepend(nav);document.body.classList.add("kt-has-nav");
    if(!document.querySelector('meta[name="robots"]')){const m=document.createElement("meta");m.name="robots";m.content="noindex";document.head.appendChild(m)}
    function mark(){nav.querySelectorAll("[data-kt-tab]").forEach(a=>{if(a.dataset.ktTab===active())a.setAttribute("aria-current","page");else a.removeAttribute("aria-current")})}
    mark();window.addEventListener("hashchange",mark);
  }
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();
