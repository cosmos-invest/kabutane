(() => {
  "use strict";

  const rows = document.getElementById("premiumRows");
  const empty = document.getElementById("premiumEmpty");
  const date = document.getElementById("premiumDataDate");
  const search = document.getElementById("premiumSearch");
  const signal = document.getElementById("premiumSignal");
  const market = document.getElementById("premiumMarket");
  const supply = document.getElementById("premiumSupply");
  const sort = document.getElementById("premiumSort");
  const more = document.getElementById("premiumMore");
  const quickButtons = [...document.querySelectorAll("[data-premium-mode]")];

  let payload = null;
  let quickMode = "early";
  let visibleLimit = 20;
  function finite(value) {
    if (value === null || value === undefined || value === "") return null;
    const number = Number(value);
    return Number.isFinite(number) ? number : null;
  }

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
  }

  function number(value, digits = 2) {
    const n = finite(value);
    return n === null ? "—" : n.toLocaleString("ja-JP", { maximumFractionDigits: digits });
  }

  function signed(value, suffix = "%", digits = 1) {
    const n = finite(value);
    if (n === null) return "—";
    return `${n > 0 ? "+" : ""}${n.toFixed(digits)}${suffix}`;
  }

  function signalLabel(value) {
    return ({ GC: "暫定GC", NEAR_GC: "GC接近", CONTINUE: "暫定継続", DC: "暫定DC", OUT: "OUT側", UNKNOWN: "判定待ち" })[value] || value || "判定待ち";
  }

  function signalClass(value) {
    if (value === "GC") return "signal-gc";
    if (value === "NEAR_GC") return "signal-near";
    if (value === "DC") return "signal-dc";
    if (value === "CONTINUE") return "signal-continue";
    return "signal-out";
  }

  function marketLabel(value) {
    const text = String(value || "");
    if (text.includes("プライム")) return "P";
    if (text.includes("スタンダード")) return "S";
    if (text.includes("グロース")) return "G";
    return "株";
  }

  function marketClass(value) {
    const text = String(value || "");
    if (text.includes("プライム")) return "market-prime";
    if (text.includes("スタンダード")) return "market-standard";
    if (text.includes("グロース")) return "market-growth";
    return "";
  }

  function detailHref(item) {
    return `detail.html?code=${encodeURIComponent(item.code || "")}`;
  }

  function supplyPass(item, filter) {
    if (filter === "all") return true;
    const m = item.margin_mtf;
    if (filter === "down") return m?.buy_5d < 0;
    if (filter === "up") return m?.buy_5d > 0;
    if (filter === "both") return m?.buy_5d < 0 && m?.buy_4w < 0;
    if (filter === "turn") return m?.buy_5d < 0 && m?.buy_4w > 0;
    if (filter === "yes") return finite(item.supply_score) !== null;
    const rank = { S: 3, A: 2, B: 1 };
    return (rank[item.supply_grade] || 0) >= (rank[filter] || 0);
  }

  function quickPass(item) {
    if (quickMode === "all") return true;
    if (quickMode === "dc") return item.provisional_status === "DC";
    if (quickMode === "combo") return ["GC", "NEAR_GC"].includes(item.provisional_status) && finite(item.supply_score) !== null;
    return ["GC", "NEAR_GC"].includes(item.provisional_status);
  }

  function currentFilters() {
    return {
      query: String(search?.value || "").trim().toLowerCase(),
      signal: signal?.value || "all",
      market: market?.value || "all",
      supply: supply?.value || "all",
      sort: sort?.value || "priority",
    };
  }

  function filteredRows() {
    if (!payload) return [];
    const filters = currentFilters();
    const result = (Array.isArray(payload.records) ? payload.records : []).filter((item) => {
      if (!quickPass(item)) return false;
      if (filters.signal !== "all" && String(item.provisional_status || "") !== filters.signal) return false;
      if (filters.market !== "all" && !String(item.market || "").includes(filters.market)) return false;
      if (!supplyPass(item, filters.supply)) return false;
      if (filters.query) {
        const haystack = `${item.code || ""} ${item.name || ""} ${item.market || ""} ${item.sector || ""}`.toLowerCase();
        if (!haystack.includes(filters.query)) return false;
      }
      return true;
    });

    result.sort((a, b) => {
      if (filters.sort === "spread") return (finite(b.monthly_rsi_spread) ?? -9999) - (finite(a.monthly_rsi_spread) ?? -9999);
      if (filters.sort === "volume") return (finite(b.volume_ratio_5_30) ?? -9999) - (finite(a.volume_ratio_5_30) ?? -9999);
      if (filters.sort === "supply") return (finite(b.supply_score) ?? -9999) - (finite(a.supply_score) ?? -9999);
      if (filters.sort === "code") return String(a.code || "").localeCompare(String(b.code || ""), "ja");
      return (finite(b.priority_score) ?? 0) - (finite(a.priority_score) ?? 0) || String(a.code || "").localeCompare(String(b.code || ""));
    });
    return result;
  }

  function renderSummary() {
    const age = (Date.parse(payload.price_date) - Date.parse(payload.margin_date)) / 86400000;
    const stale = !Number.isFinite(age) || age < 0 || age > 14;
    const waiting = !(payload.margin_eligible_codes > 0);
    const active = payload.records.some(r => r.margin_mtf?.buy_5d != null);
    const weekly = payload.records.some(r => r.margin_mtf?.buy_4w != null);
    const note = stale ? "信用残高の更新を確認中・点数は参考値" :
      "信用残高 " + (payload.margin_date || "—") + (waiting ? "（週次の加点待ち）" : "");
    date.textContent = "株価 " + (payload.price_date || "—") + " ｜ " + note;
    supply.closest("label").hidden = stale || (waiting && !active);
    for (const option of supply.options) {
      const v = option.value;
      option.hidden = ["both","turn"].includes(v) ? !weekly :
        ["up","down"].includes(v) ? !active : v !== "all" && waiting;
    }
    sort.querySelector('[value="supply"]').disabled = stale || waiting;
    document.querySelector('[data-premium-mode="combo"]').hidden = stale || waiting;
  }

  function renderFinance(item) {
    if (!item.fundamentals_available) return '<span class="muted">取得待ち / 取得不可</span>';
    const stale = item.fundamentals_stale ? '<small class="stale">更新待ち</small>' : '';
    return `<div class="premium-finance"><span>PER ${number(item.per)}</span><span>PBR ${number(item.pbr)}</span><span>ROE ${number(item.roe_pct, 1)}%</span><span>自己資本 ${number(item.equity_ratio_pct, 1)}%</span>${stale}</div>`;
  }

  function renderSupply(item) {
    const m = item.margin_mtf;
    if (!m) return payload.margin_eligible_codes > 0 ? renderLegacySupply(item) : "日次データ待ち";
    const day = m.buy_5d, week = m.buy_4w;
    let trend = "比較待ち";
    if (day != null) {
      trend = day < 0 ? "買い残減少" : day > 0 ? "買い残増加" : "買い残横ばい";
      if (day * week > 0) trend += "（日・週とも）";
      if (day * week < 0) trend = day < 0 ? "週は増加、直近は減少" : "週は減少、直近は増加";
    }
    const detail = [
      ["前日比",m.buy_1d], ["3営業日前比",m.buy_3d], ["5営業日前比",day],
      ["週次・4週分",week], ["週次・13週分",m.buy_13w]
    ].map(([label,v]) => `<span>${label} ${v == null ? "比較待ち" : signed(v)}</span>`).join("");
    return `<div class="mtf-balance"><strong>${trend}</strong>
      <span>買い残 ${number(m.buy)}株</span>${detail}
      <details><summary>売り残・出来高との比較</summary>
        <p>売り残 ${number(m.sell)}株（5日比 ${signed(m.sell_5d)}）<br>
        信用倍率 ${m.ratio == null ? "算出不可" : number(m.ratio)+"倍"}（5日比 ${signed(m.ratio_5d)}）<br>
        株価の5日比 ${signed(m.price_5d)}<br>
        ${m.volume_days == null ? "平均出来高との比較待ち" : "買い残は平均出来高の"+number(m.volume_days)+"日分"}</p>
        <a href="learn.html#premium-research">数字の読み方</a>
      </details>${payload.margin_eligible_codes > 0 ? renderLegacySupply(item) : ""}</div>`;
  }

  function renderLegacySupply(item) {
    if (!(payload.margin_eligible_codes > 0)) return "評価待ち";
    if (finite(item.supply_score) === null) return '<span class="muted">改善条件外 / データなし</span>';
    return `<div class="premium-supply-cell"><strong class="supply-grade">${item.supply_grade || "B"} ${number(item.supply_score, 1)}</strong><span>買い残 ${item.buy_reduction_pct === null ? "—" : `${number(item.buy_reduction_pct, 1)}%減`}</span><span>倍率 ${item.ratio_reduction_pct === null ? "—" : `${number(item.ratio_reduction_pct, 1)}%改善`}</span></div>`;
  }

  function renderRows() {
    if (!payload || !rows) return;
    const all = filteredRows();
    document.getElementById("radarCount").textContent = all.length.toLocaleString("ja-JP") + "社が該当";
    const shown = all.slice(0, visibleLimit);
    rows.innerHTML = shown.map((item) => {
      const reasons = (Array.isArray(item.reasons) ? item.reasons : []).filter(reason => !reason.includes("保有割合報告")).map((reason) => `<span>${escapeHtml(reason)}</span>`).join("");
      const tags = (Array.isArray(item.tags) ? item.tags : []).filter(tag => !/大口|重要提案/.test(tag)).map((tag) => `<em>${escapeHtml(tag)}</em>`).join("");
      const volume = finite(item.volume_ratio_5_30);
      const dailySignals = [
        item.above_sma200 === true ? "SMA200上" : item.above_sma200 === false ? "SMA200下" : "SMA200 —",
        item.perfect_order === true ? "上昇配列" : "配列未成立",
        volume === null ? "出来高 —" : `出来高 ${volume.toFixed(2)}倍`,
      ];
      return `<tr>
        <td><span class="priority-score">${number(item.priority_score, 1)}</span><small class="priority-label">/100</small></td>
        <td><span class="signal-chip ${signalClass(item.provisional_status)}">${signalLabel(item.provisional_status)}</span><small>確定 ${item.confirmed_status || "—"} / ${item.confirmed_month || "—"}</small></td>
        <td><a class="premium-stock-link" href="${detailHref(item)}"><span class="market-mark ${marketClass(item.market)}">${marketLabel(item.market)}</span>${item.code || "—"} ${escapeHtml(item.name)}<small>${item.market || ""}</small></a></td>
        <td><strong>${number(item.current_price)}円</strong><small>${item.price_date || "—"}</small>
          ${item.margin_mtf?.buy_5d != null ? `<small class="mtf-preview">買い残5日比 ${signed(item.margin_mtf.buy_5d)}</small>` : ""}
          <button type="button" class="radar-toggle" aria-expanded="false">詳しく見る</button></td>
        <td><strong>${number(item.monthly_rsi14, 1)}</strong><span>MA5 ${number(item.monthly_rsi_ma5, 1)}</span><small class="${finite(item.monthly_rsi_spread) >= 0 ? "positive" : "negative"}">差 ${signed(item.monthly_rsi_spread, "pt", 1)}</small></td>
        <td><div class="premium-mini-list">${dailySignals.map((value) => `<span>${value}</span>`).join("")}</div></td>
        <td>${renderSupply(item)}</td>
        <td>${renderFinance(item)}</td>
        <td><div class="premium-reasons">${tags}${reasons || "—"}</div></td>
      </tr>`;
    }).join("");
    if (empty) empty.hidden = all.length > 0;
    if (more) {
      more.hidden = all.length <= visibleLimit;
      more.textContent = `さらに表示（残り ${Math.max(0, all.length - visibleLimit).toLocaleString("ja-JP")}）`;
    }
  }

  function resetVisible() {
    visibleLimit = 20;
    renderRows();
  }

  function setQuickMode(mode) {
    quickMode = mode;
    quickButtons.forEach((button) => {
      const active = button.dataset.premiumMode === mode;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    resetVisible();
  }

  async function init() {
    try {
      const response = await fetch("data/premium/opportunity-radar.json", { cache: "no-cache" });
      if (!response.ok) throw new Error(`${response.status}`);
      payload = await response.json();
      const valid = item => {const p=finite(item.current_price);return p!==null&&p>0&&p<=1000000&&item.quote_quality!=="review_required";};
      payload.records=(payload.records||[]).filter(valid);
      renderSummary();
      renderRows();
    } catch (error) {
      date.textContent = "レーダーを読み込めませんでした。時間をおいて再読み込みしてください。";
    }
  }

  rows.addEventListener("click", event => {
    const button = event.target.closest(".radar-toggle");
    if (!button) return;
    const expanded = button.closest("tr").classList.toggle("expanded");
    button.setAttribute("aria-expanded", String(expanded));
    button.textContent = expanded ? "閉じる" : "詳しく見る";
  });

  [search, signal, market, supply, sort].forEach(element => {
    element.addEventListener(element === search ? "input" : "change", () => {
      if (element === search && search.value.trim()) {
        signal.value = "all";
        setQuickMode("all");
      } else if (element === signal) setQuickMode("all");
      else resetVisible();
    });
  });
  quickButtons.forEach(button => button.addEventListener("click", () => {
    signal.value = "all";
    setQuickMode(button.dataset.premiumMode);
  }));
  more.addEventListener("click", () => { visibleLimit += 20; renderRows(); });
  init();
})();
