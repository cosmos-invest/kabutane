// Both editions keep their original observation periods and weighting.
window.editionUI = {
  normalize: value => String(value ?? "").normalize("NFKC").trim().toLowerCase(),
  chart(target, rows, compare = false) {
    const keys = compare ? ["return_pct", "benchmark_pct"] : ["return_pct"];
    if (!rows?.length || !rows.every(row => Number.isFinite(row.return_pct))) {
      target.textContent = "全社のデータが揃うまで計測待ちです。";
      return;
    }
    const values = rows.flatMap(row => keys.map(k => row[k]).filter(Number.isFinite));
    const low = Math.min(0, ...values), high = Math.max(0, ...values);
    const x = i => 61 + i * 348 / Math.max(1, rows.length - 1);
    const y = v => 137 - (v - low) * 114 / (high - low || 1);
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 420 170");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", compare ? "選定銘柄とTOPIX連動ETFの騰落率" : "選定銘柄の騰落率");
    function add(tag, attrs, label = "") {
      const el = document.createElementNS(svg.namespaceURI, tag);
      for (const [key,value] of Object.entries(attrs)) el.setAttribute(key,value);
      el.textContent = label;
      svg.append(el);
    }
    for (const v of new Set([low,high,0])) {
      add("line",{x1:60,x2:410,y1:y(v),y2:y(v),stroke:v ? "#dee9e1" : "#809489"});
      if (!v && [low,high].some(n => n && Math.abs(y(n)-y(0))<16)) continue;
      add("text",{x:56,y:y(v)+4,"text-anchor":"end"},v.toFixed(1)+"%");
    }
    keys.forEach((key,i) => {
      const stroke = i ? "#8056ab" : "#227650";
      let points = [];
      function draw() {
        if (!points.length) return;
        add("polyline",{fill:"none",stroke,"stroke-width":2.5,points:points.join(" ")});
        const [cx,cy] = points.at(-1).split(",");
        add("circle",{cx,cy,r:3,fill:stroke});
        points = [];
      }
      rows.forEach((row,j) => {
        if (Number.isFinite(row[key])) points.push(x(j)+","+y(row[key]));
        else draw();
      });
      draw();
    });
    add("text",{x:60,y:162},rows[0].date);
    if(rows.length>1) add("text",{x:410,y:162,"text-anchor":"end"},rows.at(-1).date);
    target.replaceChildren(svg);
  }
};
