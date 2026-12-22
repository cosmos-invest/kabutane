(function () {
  "use strict";

  const spring = document.body.dataset.edition === "spring";
  const MANIFEST_URL = spring ? "data/curated/shikiho-2027-spring.json" : "data/curated/shikiho-2026-summer.json";
  const PERFORMANCE_URL = spring ? "data/curated/shikiho-2027-spring-performance.json" : "data/curated/shikiho-2026-summer-performance.json";
  const state = { manifest: null, payload: null, tier: "ALL", sort: "rank", query: "" };

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const finite = (value) => {
    if (value === null || value === undefined || value === "") return null;
    const number = Number(value);
    return Number.isFinite(number) ? number : null;
  };
  const escapeHtml = (value) => String(value ?? "").replace(/[&<>'"]/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;",
  })[char]);
  const pct = (value, digits = 2) => {
    const number = finite(value);
    if (number === null) return "—";
    return `${number > 0 ? "+" : ""}${number.toLocaleString("ja-JP", { maximumFractionDigits: digits })}%`;
  };
  const yen = (value) => {
    const number = finite(value);
    return number === null ? "—" : `${number.toLocaleString("ja-JP",{maximumFractionDigits:2})}円`;
  };
  const dateLabel = (value) => value ? String(value).replaceAll("-", "/") : "—";
  const performanceClass = (value) => {
    const number = finite(value);
    return number === null || number === 0 ? "" : number > 0 ? "positive" : "negative";
  };

  async function fetchJson(url) {
    const response = await fetch(`${url}?v=${Date.now()}`, { cache: "no-store" });
    if (!response.ok) throw new Error(`${url} の取得に失敗しました。`);
    return response.json();
  }

  function sparkline(points, width = 250, height = 66) {
    const rows = (points || []).map((point) => finite(point.return_pct)).filter((value) => value !== null);
    if (rows.length < 2) return '<div class="shikiho-spark-empty">チャート集計待ち</div>';
    const min = Math.min(...rows, 0);
    const max = Math.max(...rows, 0);
    const range = Math.max(max - min, 1);
    const coords = rows.map((value, index) => {
      const x = (index / (rows.length - 1)) * width;
      const y = height - ((value - min) / range) * height;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(" ");
    const zeroY = height - ((0 - min) / range) * height;
    const end = rows.at(-1);
    return `<svg class="shikiho-spark" viewBox="0 0 ${width} ${height}" role="img" aria-label="基準日からの騰落率推移"><line x1="0" y1="${zeroY.toFixed(1)}" x2="${width}" y2="${zeroY.toFixed(1)}" class="zero"></line><polyline points="${coords}" class="${end >= 0 ? "up" : "down"}"></polyline></svg>`;
  }

  function summaryCard(title, summary, description) {
    const average = finite(summary?.average_return_pct);
    return `<article class="shikiho-summary-card"><span>${escapeHtml(title)}</span><strong class="${performanceClass(average)}">${pct(average)}</strong><small>${escapeHtml(description)}</small><div><b>${summary?.up_count ?? 0}</b>上昇 / <b>${summary?.down_count ?? 0}</b>下落</div></article>`;
  }

  function renderSummary() {
    const payload = state.payload;
    const summaries = payload.summaries || {};
    const all = summaries.ALL || {};
    const benchmark = payload.benchmark || {};
    $("#shikihoDataDate").textContent = `評価日 ${dateLabel(payload.answer_target_date && payload.phase === "answered" ? payload.answer_target_date : payload.latest_price_date)}`;
    if (spring) return renderSpringSummary(payload);
    $("#shikihoPhaseBadge").textContent = payload.phase === "answered" ? "8月末の答え合わせ確定" : "8月末まで観察中";
    $("#shikihoSummaryGrid").innerHTML = [
      summaryCard("全20社", all, `中央値 ${pct(all.median_return_pct)}｜TOPIX代替差 ${pct(all.benchmark_difference_pct)}`),
      summaryCard("Sランク 5社", summaries.S || {}, "特に注目した5社"),
      summaryCard("Aランク 5社", summaries.A || {}, "注目した5社"),
      summaryCard("Bランク 10社", summaries.B || {}, "定点観測する10社"),
    ].join("");
    editionUI.chart($("#shikihoBasketChart"), payload.basket_paths?.ALL?.filter(p => !payload.answer_target_date || p.date <= payload.answer_target_date));
    $("#shikihoBasketCaption").innerHTML = `6月18日を0％として、20社を同じ比率で持った仮想バスケットです。TOPIX代替は <strong class="${performanceClass(benchmark.return_pct)}">${pct(benchmark.return_pct)}</strong>。`;
    renderGuides();
  }

  function renderGuides() {
    const all = state.payload.summaries?.ALL || {};
    const records = state.payload.records || [];
    const priced = records.filter((row) => finite(row.return_pct) !== null);
    const best = [...priced].sort((a, b) => Number(b.return_pct) - Number(a.return_pct))[0];
    const deepest = [...priced].sort((a, b) => Number(a.max_drawdown_pct) - Number(b.max_drawdown_pct))[0];
    $("#shikihoCosmosComment").textContent = `全${records.length}社の平均は${pct(all.average_return_pct)}、中央値は${pct(all.median_return_pct)}だよ。平均だけじゃなく、ランクの違いも見てみよう🌸`;
    $("#shikihoLumoComment").textContent = best ? `期間中に一番伸びているのは${best.display_name || best.name}で${pct(best.return_pct)}！途中の値動きもチャートで確かめよう✨` : "一番伸びた会社を探しているよ✨";
    $("#shikihoAileComment").textContent = deepest ? `${deepest.display_name || deepest.name}は途中の最大下落が${pct(deepest.max_drawdown_pct)}だったよ。最終結果だけでなく、途中で耐えられる値動きだったかも見よう。` : "途中の最大下落も確認しよう。";
  }

  function stockSort(rows) {
    const direction = -1; // Drawdowns are negative. Closest to zero first.
    return [...rows].sort((a, b) => {
      if (state.sort === "rank") {
        const tierOrder = spring ? { S: 0, "A+": 1, A: 2, "B+": 3 } : { S: 0, A: 1, B: 2 };
        return (tierOrder[a.tier] - tierOrder[b.tier]) || ((a.rank ?? 999) - (b.rank ?? 999)) || String(a.code).localeCompare(String(b.code));
      }
      const key = state.sort === "high" ? "high_return_pct" : state.sort === "drawdown" ? "max_drawdown_pct" : "return_pct";
      return ((finite(a[key]) ?? -Infinity) - (finite(b[key]) ?? -Infinity)) * direction;
    });
  }

  function tierLabel(row) {
    if (spring) return row.tier + "・" + row.rank + "位";
    if (row.tier === "B") return "B";
    return `${row.tier}${row.rank}`;
  }

  function eventText(row) {
    const chunks = [];
    const dividends = finite(row.dividend_per_current_share);
    if (dividends !== null && dividends > 0) chunks.push(`期間配当 ${yen(dividends)}/株`);
    if (row.split_events?.length) chunks.push(`株式分割 ${row.split_events.length}件`);
    return chunks.length ? chunks.join("｜") : "期間中の配当・分割イベントなし";
  }

  function stockCard(row) {
    const series = (row.path || []).filter(p => p.date >= row.baseline_date && p.date <= row.performance_date);
    const name = row.display_name || row.name;
    const official = row.display_name && row.name !== row.display_name ? `<small>正式名：${escapeHtml(row.name)}</small>` : "";
    return `<article class="shikiho-stock-card" data-tier="${escapeHtml(row.tier)}">
      <header>
        <span class="shikiho-tier tier-${escapeHtml(row.tier)}">${escapeHtml(tierLabel(row))}</span>
        <div><h3>${escapeHtml(name)} <small>(${escapeHtml(row.code)})</small></h3>${official}<p>${escapeHtml(row.market || "市場区分—")}・${escapeHtml(row.sector || "セクター—")}</p></div>
        <strong class="shikiho-return ${performanceClass(row.return_pct)}">${pct(row.return_pct)}</strong>
      </header>
      ${spring && row.initial_rank ? `<p class="shikiho-initial-rank">初回：${escapeHtml(row.initial_tier)}・${escapeHtml(String(row.initial_rank))}位</p>` : ""}
      ${row.thesis ? `<p class="shikiho-thesis">${escapeHtml(row.thesis)}</p>` : ""}
      <div class="shikiho-stock-body">
        <div class="shikiho-metrics">
          <div><span>基準価格</span><b>${yen(row.baseline_price)}</b><small>${dateLabel(row.baseline_date)}</small></div>
          <div><span>${state.payload.phase === "answered" ? "8月末価格" : "観測価格"}</span><b>${yen(row.performance_price)}</b><small>${dateLabel(row.performance_date)}</small></div>
          <div><span>期間中最高</span><b class="positive">${pct(row.high_return_pct)}</b></div>
          <div><span>最大下落</span><b class="negative">${pct(row.max_drawdown_pct)}</b></div>
        </div>
        <div class="shikiho-stock-chart">${series.length === 1 ? "基準日のみ・次の終値を待っています" : sparkline(series)}
          ${series.length > 1 ? `<small>${dateLabel(series[0].date)} ～ ${dateLabel(series.at(-1).date)}</small>` : ""}</div>
      </div>
      ${spring ? springExtras(row) : ""}
      <footer><span>${spring ? "配当を除く" : escapeHtml(eventText(row))}</span><div><a href="detail.html?code=${encodeURIComponent(row.code)}">かぶたね詳細</a>${spring ? `<a href="https://kabutan.jp/stock/news?code=${encodeURIComponent(row.code)}" target="_blank" rel="noopener noreferrer">決算・ニュース ↗</a>` : state.manifest.magazine_url ? `<a href="${escapeHtml(state.manifest.magazine_url)}" target="_blank" rel="noopener noreferrer">四季報マガジン ↗</a>` : ""}</div></footer>
      ${row.data_error ? `<p class="shikiho-data-warning">一部データを前回値で表示：${escapeHtml(row.data_error)}</p>` : ""}
    </article>`;
  }

  function renderStocks() {
    const query = state.query.trim().toLowerCase();
    let rows = state.payload.records || [];
    if (state.tier !== "ALL") rows = rows.filter((row) => row.tier === state.tier);
    if (query) rows = rows.filter((row) => [row.code, row.name, row.display_name, row.market, row.sector, row.thesis].some((value) => editionUI.normalize(value).includes(query)));
    rows = stockSort(rows);
    $("#shikihoStockCount").textContent = `${rows.length}社`;
    $("#shikihoStockGrid").innerHTML = rows.length ? rows.map(stockCard).join("") : '<p class="shikiho-empty">条件に合う会社がありません。</p>';
  }

  function bindRoomControls() {
    $$("[data-shikiho-tier]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.shikihoTier === state.tier)));
    $$("[data-shikiho-tier]").forEach((button) => button.addEventListener("click", () => {
      state.tier = button.dataset.shikihoTier;
      $$("[data-shikiho-tier]").forEach((item) => { item.classList.toggle("active", item === button); item.setAttribute("aria-pressed", String(item === button)); });
      renderStocks();
    }));
    $("#shikihoSort").addEventListener("change", (event) => {
      state.sort = event.target.value;
      renderStocks();
    });
    $("#shikihoSearch").addEventListener("input", (event) => {
      state.query = editionUI.normalize(event.target.value);
      renderStocks();
    });
  }

  const n=x=>x===null||x===undefined||x===""?null:Number.isFinite(Number(x))?Number(x):null;
  const fmt=x=>n(x)===null?"—":Number(x).toLocaleString("ja-JP",{maximumFractionDigits:2});
  const get=async p=>{try{const r=await fetch(p,{cache:"no-cache"});return r.ok?await r.json():null}catch{return null}};
  function rsi(values){if(values.length<15)return null;let u=0,d=0;for(let i=1;i<=14;i++){let diff=values[i]-values[i-1];u+=Math.max(diff,0);d+=Math.max(-diff,0)}u/=14;d/=14;for(let i=15;i<values.length;i++){let diff=values[i]-values[i-1];u=(u*13+Math.max(diff,0))/14;d=(d*13+Math.max(-diff,0))/14}return d===0?u===0?null:100:100-100/(1+u/d)}
  async function loadTechnical(rows) {
    const prefixes=[...new Set(rows.map(r=>r.code.slice(0,2)))];for(let i=0;i<prefixes.length;i+=4){await Promise.all(prefixes.slice(i,i+4).map(async prefix=>{let [base,daily]=await Promise.all([get("data/core/charts/"+prefix+".json"),get("data/core/daily/"+prefix+".json")]);for(const r of rows.filter(r=>r.code.startsWith(prefix))){let b=base?.records?.[r.code],d=daily?.records?.[r.code];let t=d?.technical||{};r.technical={current_price:t.current_price,price_date:t.price_date||d?.price_date};let prov=d?.provisional_signal||{};r.month={rsi:prov.confirmed_rsi14??b?.record?.monthly_rsi14,ma:prov.confirmed_rsi_ma5??b?.record?.monthly_rsi_ma5,date:prov.confirmed_month??b?.record?.signal_month,status:({NEW:"NEW",CONTINUE:"継続",OUT:"OUT",DC:"OUT"})[prov.confirmed_status??b?.record?.status]||""};let map=new Map();for(let a of [...(b?.daily||[]),...(d?.daily||[])])if(a[0]&&n(a[4])>0)map.set(a[0],Number(a[4]));let keys=[...map.keys()].sort();r.dailyRsi=rsi(keys.map(k=>map.get(k)));r.dailyRsiDate=keys.at(-1)}}));
      for (const el of $$(".shikiho-stock-card [data-technical]")) {
        const row = rows.find(r => r.code === el.dataset.technical);
        if (!row?.technical) continue;
        const updated = document.createElement("template");
        updated.innerHTML = springExtras(row);
        el.querySelectorAll("p").forEach((p,j) => {
          p.textContent = updated.content.querySelectorAll("p")[j].textContent;
        });
      }
    }
  }
  // The global Pages quality gate can hold back unrelated market data.
  // Only accept a complete newer observation from this repository.
  async function springPerformance() {
    const local = await fetchJson(PERFORMANCE_URL).catch(() => null);
    const day = local?.basket?.at(-1)?.date || "";
    const session = new Date(Date.now() + 9 * 3600000);
    if (session.getUTCHours() < 16) session.setUTCDate(session.getUTCDate() - 1);
    while ([0,6].includes(session.getUTCDay())) session.setUTCDate(session.getUTCDate() - 1);
    const cutoff = session.toISOString().slice(0,10);
    if (day >= cutoff || location.hostname !== "cosmos-invest.github.io") return local;
    try {
      const response = await fetch("https://raw.githubusercontent.com/cosmos-invest/kabutane/main/" + PERFORMANCE_URL,
        {cache:"no-store", referrerPolicy:"no-referrer", signal:AbortSignal.timeout(3500)});
      if (!response.ok) return local;
      const data = await response.json();
      const date = data?.basket?.at(-1)?.date;
      const validDate = d => /^\d{4}-\d{2}-\d{2}$/.test(d) && d <= cutoff;
      if (data.status === "ok" && data.baseline_date === state.manifest.baseline_date &&
          validDate(date) && date > day && data.basket.every(p => validDate(p.date) &&
            Number.isFinite(p.return_pct) && (p.benchmark_pct === null || Number.isFinite(p.benchmark_pct))) &&
          state.manifest.stocks.every(({code}) => {
            const r = data.records?.[code];
            return r?.latest_date === date && Number.isFinite(r.path?.[date]) &&
              r.path[data.baseline_date] === 0 && Object.keys(r.path).every(validDate);
          })) return data;
    } catch { /* Offline or no newer complete result. Keep the Pages copy. */ }
    return local;
  }

  function springPayload(data) {
    const manifest = state.manifest;
    if (data?.baseline_date !== manifest.baseline_date) data = null;
    const records = manifest.stocks.map(stock => {
      const r = data?.records?.[stock.code];
      const path = Object.entries(r?.path || {}).sort().map(([date, return_pct]) => ({ date, return_pct }));
      return {...stock, baseline_date: manifest.baseline_date, baseline_price:r?.baseline_price,
        performance_price:r?.latest_price, performance_date:r?.latest_date, path,
        high_return_pct:path.length ? Math.max(...path.map(p => p.return_pct)) : null,
        return_pct:r?.return_pct, max_drawdown_pct:r?.max_drawdown_pct};
    });
    const basket = data?.basket || [];
    const last = basket.at(-1);
    const summaries = {};
    for (const tier of ["ALL","S","A+","A"]) {
      const group = records.filter(r => tier === "ALL" || (r.initial_tier ?? r.tier) === tier);
      const values = group.map(r => r.path.find(p => p.date === last?.date)?.return_pct).filter(Number.isFinite).sort((a,b)=>a-b);
      if (!group.length || values.length !== group.length) continue;
      summaries[tier] = {average_return_pct:values.reduce((a,b)=>a+b,0)/values.length,
        median_return_pct:(values[Math.floor(values.length/2)]+values[Math.floor((values.length-1)/2)])/2,
        up_count:values.filter(v=>v>0).length, down_count:values.filter(v=>v<0).length};
    }
    return {records, basket, summaries, latest_price_date:last?.date, status:data?.status};
  }

  function renderSpringSummary({records, basket, summaries, status}) {
    const last = basket.at(-1);
    const count = records.filter(r => finite(r.return_pct) !== null).length;
    $("#shikihoPhaseBadge").textContent = (status === "error" || !status ? "取得エラー" : last ? "観察中" : "共通日の計測待ち") + " " + count + "/29社";
    $("#shikihoSummaryGrid").innerHTML = ["ALL","S","A+","A"].map(tier => {
      const size = records.filter(r=>tier==="ALL" || (r.initial_tier ?? r.tier)===tier).length;
      const title = tier==="ALL" ? "全29社" : "初回"+tier+"ランク "+size+"社";
      const stats = summaries[tier];
      return stats ? summaryCard(title, stats, "中央値 "+pct(stats.median_return_pct)) :
        `<article class="shikiho-summary-card"><span>${title}</span><strong>—</strong><small>計測待ち</small></article>`;
    }).join("");
    editionUI.chart($("#shikihoBasketChart"), basket, true);
    $("#shikihoBasketCaption").textContent = last ?
      (Number.isFinite(last.benchmark_pct)
        ? "緑は29社の平均、紫はTOPIX連動ETF "+pct(last.benchmark_pct)+"。差は "+pct(last.return_pct-last.benchmark_pct)+"ポイント。"
        : "緑は29社の平均です。比較用ETFの終値は確認中です。")+
      (basket.length===1 ? "基準日のみのため、次の終値から線が伸びます。" : "") :
      "29社の終値がそろった日だけ集計します。";
    $("#revisions").replaceChildren(...state.manifest.revisions.map(r=>{const p=document.createElement("p");p.textContent=r.date+"｜"+r.note;return p;}));
    const counts = $("#shikihoCurrentTiers");
    if (counts) counts.textContent = ["S","A+","A","B+"].map(t=>t+" "+records.filter(r=>r.tier===t).length+"社").join(" ／ ");
    $("#copy").onclick = async () => {
      try {
        await navigator.clipboard.writeText(records.map(r=>r.code).join("\n"));
        $("#copyStatus").textContent = "コピーしました";
      } catch { $("#copyStatus").textContent = "コピーできませんでした"; }
    };
    if (last && basket.length>1 && records.every(r=>r.performance_date===last.date)) renderGuides();
    else {
      $("#shikihoCosmosComment").textContent = "12月16日の終値を出発点に、29社を見守ろう。";
      $("#shikihoLumoComment").textContent = "個別のカードでは、会社ごとの観測日も確認してね。";
      $("#shikihoAileComment").textContent = "上がった幅と途中の下落を一緒に見てみよう。";
    }
  }

  function springExtras(row) {
    const m = row.month || {};
    return `<details data-technical="${escapeHtml(row.code)}"><summary>直近の株価とRSI</summary>
      <p>株価 ${yen(row.technical?.current_price)}（${escapeHtml(row.technical?.price_date || "—")}）</p>
      <p>日足RSI ${fmt(row.dailyRsi)}（${escapeHtml(row.dailyRsiDate || "—")}）</p>
      <p>確定月足RSI / MA ${fmt(m.rsi)} / ${fmt(m.ma)}（${escapeHtml(m.date || "—")}） ${escapeHtml(m.status)}</p></details>`;
  }

  async function openRoom() {
    $("#shikihoRoom").hidden = false;
    $("#shikihoRoomStatus").textContent = "成績を集計しています…";
    try {
      state.payload = spring ? springPayload(await springPerformance()) : await fetchJson(PERFORMANCE_URL);
      if (!state.payload.records?.length) {
        $("#shikihoRoomStatus").innerHTML = "初回の価格集計待ちです。日次更新後に20社の成績が表示されます。";
        $("#shikihoRoomContent").hidden = true;
        return;
      }
      $("#shikihoRoomStatus").textContent = "";
      $("#shikihoRoomContent").hidden = false;
      renderSummary();
      renderStocks();
      if (spring) loadTechnical(state.payload.records).catch(() => {});
    } catch (error) {
      $("#shikihoRoomStatus").textContent = `データを読み込めませんでした。時間を置いて再読み込みしてください。${error.message}`;
    }
  }

  async function init() {
    try {
      state.manifest = await fetchJson(MANIFEST_URL);
      bindRoomControls();
      await openRoom();
    } catch (error) {
      $("#shikihoRoomStatus").textContent = `観察室の準備情報を読み込めませんでした。${error.message}`;
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
