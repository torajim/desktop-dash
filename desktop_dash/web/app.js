"use strict";

/* Desktop Dash page. Polls the local server and redraws each panel. */

const $ = (sel) => document.querySelector(sel);
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const state = {
  cfg: { refresh: { weather: 600, stocks: 30, crypto: 10, news: 180 }, ticker_speed: 90, pixel_shift: true },
  bodies: {},
  lastPrice: {},
  news: [],
};

/* ----------------------------------------------------------------- format */

const nf = new Intl.NumberFormat("ko-KR");
const int = (n) => nf.format(Math.round(n));
const DAYS = ["일", "월", "화", "수", "목", "금", "토"];

function esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function krwCompact(p) {
  // 143,210,000 -> "1억 4,321만"
  const abs = Math.abs(p);
  if (abs >= 1e8) {
    let eok = Math.floor(abs / 1e8);
    let man = Math.round((abs - eok * 1e8) / 1e4);
    if (man >= 10000) { eok += 1; man = 0; }
    return man ? `${eok}억 ${nf.format(man)}만` : `${eok}억`;
  }
  if (abs >= 1e4) {
    const man = abs / 1e4;
    return `${man >= 100 ? int(man) : man.toFixed(1).replace(/\.0$/, "")}만`;
  }
  return int(abs);
}

function direction(n) {
  if (n > 0) return { cls: "up", mark: "▲" };
  if (n < 0) return { cls: "down", mark: "▼" };
  return { cls: "flat", mark: "–" };
}

function ago(ts) {
  if (!ts) return "";
  const min = Math.max(0, Math.round((Date.now() / 1000 - ts) / 60));
  if (min < 1) return "방금";
  if (min < 60) return `${min}분 전`;
  const h = Math.floor(min / 60);
  return h < 24 ? `${h}시간 전` : `${Math.floor(h / 24)}일 전`;
}

function staleNote(body) {
  if (!body || !body.stale) return "";
  const when = body.updated_at ? `${ago(body.updated_at)} 데이터` : "연결 대기 중";
  return `<span class="stale-note">${esc(when)}</span>`;
}

/* ------------------------------------------------------------------ clock */

function tickClock() {
  const now = new Date();
  const hh = String(now.getHours()).padStart(2, "0");
  const mm = String(now.getMinutes()).padStart(2, "0");
  $("#hm").textContent = `${hh}:${mm}`;
  $("#ss").textContent = String(now.getSeconds()).padStart(2, "0");
  $("#date").textContent = `${now.getMonth() + 1}월 ${now.getDate()}일 ${DAYS[now.getDay()]}요일`;
  setTimeout(tickClock, 1000 - now.getMilliseconds() + 5);
}

/* ---------------------------------------------------------------- weather */

const CLOUD = '<path d="M18 40h28a9 9 0 0 0 .5-18 13 13 0 0 0-25-2.5A10 10 0 0 0 18 40z"/>';
const CLOUD_UP = '<path d="M18 34h28a9 9 0 0 0 .5-18 13 13 0 0 0-25-2.5A10 10 0 0 0 18 34z"/>';
const SUN_RAYS = [0, 45, 90, 135, 180, 225, 270, 315]
  .map((a) => {
    const r = (a * Math.PI) / 180;
    const x1 = 32 + Math.cos(r) * 17, y1 = 32 + Math.sin(r) * 17;
    const x2 = 32 + Math.cos(r) * 24, y2 = 32 + Math.sin(r) * 24;
    return `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}"/>`;
  })
  .join("");

const ICONS = {
  clear_day: `<circle cx="32" cy="32" r="11"/>${SUN_RAYS}`,
  clear_night: '<path d="M40 14a19 19 0 1 0 12 30A16 16 0 0 1 40 14z"/>',
  partly_day: `<g transform="translate(-9 -9) scale(.72)"><circle cx="32" cy="32" r="11"/>${SUN_RAYS}</g>${CLOUD.replace("M18 40", "M22 46").replace("A10 10 0 0 0 18 40", "A10 10 0 0 0 22 46")}`,
  partly_night: '<path d="M26 8a13 13 0 1 0 9 21 11 11 0 0 1-9-21z"/><path d="M22 50h26a9 9 0 0 0 .5-18 13 13 0 0 0-25-2.5A10 10 0 0 0 22 50z"/>',
  cloudy: `${CLOUD}<path d="M48 20a10 10 0 0 1 8 15" opacity=".55"/>`,
  fog: `${CLOUD_UP}<line x1="14" y1="44" x2="50" y2="44"/><line x1="18" y1="52" x2="46" y2="52"/>`,
  drizzle: `${CLOUD_UP}<line x1="24" y1="44" x2="22" y2="49"/><line x1="34" y1="44" x2="32" y2="49"/><line x1="44" y1="44" x2="42" y2="49"/>`,
  rain: `${CLOUD_UP}<line x1="24" y1="42" x2="20" y2="54"/><line x1="34" y1="42" x2="30" y2="54"/><line x1="44" y1="42" x2="40" y2="54"/>`,
  sleet: `${CLOUD_UP}<line x1="24" y1="42" x2="21" y2="50"/><circle cx="33" cy="51" r="1.6" fill="currentColor"/><line x1="44" y1="42" x2="41" y2="50"/>`,
  snow: `${CLOUD_UP}${[22, 32, 42].map((x, i) => `<g transform="translate(${x} ${46 + (i % 2) * 6})"><line x1="-3.5" y1="0" x2="3.5" y2="0"/><line x1="-1.8" y1="-3" x2="1.8" y2="3"/><line x1="-1.8" y1="3" x2="1.8" y2="-3"/></g>`).join("")}`,
  thunder: `${CLOUD_UP}<path d="M34 38l-7 11h7l-4 10 11-14h-7l4-7z" fill="currentColor" stroke="none"/>`,
};

function icon(key, isDay) {
  const k = ICONS[`${key}_${isDay ? "day" : "night"}`] ? `${key}_${isDay ? "day" : "night"}` : key;
  const body = ICONS[k] || ICONS.cloudy;
  return `<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
}

const tempText = (t) => (t == null ? "–" : `${Math.round(t)}`);

function renderWeather() {
  const body = state.bodies.weather;
  const root = $("#weather");
  const cities = body?.data?.cities;
  if (!cities) {
    root.innerHTML = (state.cfg.cities || ["수원", "분당", "서울"])
      .map((n) => `<div class="city"><div class="city-name">${esc(n)}</div><div class="city-main placeholder">날씨를 불러오는 중</div>${staleNote(body)}</div>`)
      .join("");
    return;
  }
  root.innerHTML = cities
    .map((c) => {
      const facts = [
        c.feels != null ? `<span><b>체감</b>${tempText(c.feels)}°</span>` : "",
        c.high != null ? `<span><b>최고</b>${tempText(c.high)}° <b>최저</b>${tempText(c.low)}°</span>` : "",
        c.rain_chance != null ? `<span><b>강수</b>${Math.round(c.rain_chance)}%</span>` : "",
      ].join("");
      return `
        <div class="city" data-sky="${esc(c.icon)}" data-time="${c.is_day ? "day" : "night"}">
          <div class="city-name">${esc(c.name)}</div>
          <div class="city-main">
            <div class="city-icon">${icon(c.icon, c.is_day)}</div>
            <div class="city-temp">${tempText(c.temp)}<span class="deg">°</span></div>
          </div>
          <div class="city-label">${esc(c.label)}</div>
          <div class="city-facts">${facts}</div>
          ${staleNote(body)}
        </div>`;
    })
    .join("");
}

/* ---------------------------------------------------------------- markets */

let chartSeq = 0;

function sparkline(series, prev, cls) {
  if (!series || series.length < 2) return "";
  const vals = prev ? [...series, prev] : series;
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (hi === lo) { hi += 1; lo -= 1; }
  const pad = (hi - lo) * 0.08;
  lo -= pad; hi += pad;
  const W = 300, H = 100;
  const x = (i) => (i / (series.length - 1)) * W;
  const y = (v) => H - ((v - lo) / (hi - lo)) * H;
  const pts = series.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`);
  const id = `g${++chartSeq}`;
  const color = cls === "up" ? "var(--up)" : cls === "down" ? "var(--down)" : "var(--flat)";
  const base = prev
    ? `<line x1="0" x2="${W}" y1="${y(prev).toFixed(1)}" y2="${y(prev).toFixed(1)}" stroke="var(--faint)" stroke-width="1.2" stroke-dasharray="3 5" vector-effect="non-scaling-stroke"/>`
    : "";
  return `
    <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
      <defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="${color}" stop-opacity=".28"/><stop offset="1" stop-color="${color}" stop-opacity="0"/>
      </linearGradient></defs>
      <path d="M0,${H} L${pts.join(" L")} L${W},${H} Z" fill="url(#${id})"/>
      ${base}
      <polyline points="${pts.join(" ")}" fill="none" stroke="${color}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>
    </svg>`;
}

function assetHTML(item, kind, body) {
  if (!item || item.error || item.price == null) {
    return `<div class="asset"><div class="asset-head">${esc(item?.name ?? "")}</div><div class="asset-price placeholder">시세를 불러오지 못함</div>${staleNote(body)}</div>`;
  }
  const d = direction(item.change);
  const isCoin = kind === "crypto";
  const price = isCoin ? krwCompact(item.price) : int(item.price);
  const change = isCoin ? krwCompact(item.change) : int(Math.abs(item.change));
  const pct = `${item.change_pct > 0 ? "+" : ""}${item.change_pct.toFixed(2)}%`;
  const note = !isCoin && item.market_open === false ? `<span class="asset-note">장 마감</span>` : "";
  const key = `${kind}:${item.code || item.market || item.name}`;
  const prevSeen = state.lastPrice[key];
  state.lastPrice[key] = item.price;
  const flash = prevSeen != null && prevSeen !== item.price ? (item.price > prevSeen ? "flash-up" : "flash-down") : "";
  return `
    <div class="asset" data-key="${esc(key)}">
      <div class="asset-head">${esc(item.name)}${note}</div>
      <div class="asset-price ${flash}">${price}<span class="unit">원</span></div>
      <div class="asset-change ${d.cls}"><span>${d.mark} ${change}</span><span class="pct">${pct}</span></div>
      <div class="asset-chart">${sparkline(item.series, item.prev_close, d.cls)}</div>
      ${staleNote(body)}
    </div>`;
}

function renderMarkets() {
  const s = state.bodies.stocks, c = state.bodies.crypto;
  const stockItems = s?.data?.items || [];
  const coinItems = c?.data?.items || [];
  const html = [
    ...stockItems.map((i) => assetHTML(i, "stocks", s)),
    ...coinItems.map((i) => assetHTML(i, "crypto", c)),
  ];
  const root = $("#markets");
  if (!html.length) {
    root.innerHTML = `<div class="asset"><div class="asset-price placeholder">시세를 불러오는 중</div></div>`;
    return;
  }
  root.style.setProperty("--cols", String(html.length));
  root.innerHTML = html.join("");
  // Let the colour fade back after a price change.
  requestAnimationFrame(() =>
    setTimeout(() => root.querySelectorAll(".flash-up, .flash-down").forEach((el) => el.classList.remove("flash-up", "flash-down")), 900)
  );
}

/* ----------------------------------------------------------------- ticker */

const ticker = { offset: 0, half: 0, last: 0, pending: null, still: 0 };

function newsHTML(item) {
  const flag = item.urgent ? `<span class="news-flag">속보</span>` : "";
  const when = ago(item.published);
  return `<span class="news${item.urgent ? " urgent" : ""}">${flag}<span class="news-title">${esc(item.title)}</span><span class="news-src">${esc(item.source)}${when ? ` ${when}` : ""}</span></span>`;
}

function buildTicker(items) {
  const track = $("#ticker");
  if (!items.length) {
    track.innerHTML = `<span class="ticker-empty">새 뉴스를 기다리는 중</span>`;
    ticker.half = 0;
    return;
  }
  if (reduceMotion) {
    $(".ticker").classList.add("still");
    state.news = items;
    return;
  }
  const once = items.map(newsHTML).join("");
  // Repeat the list until one copy is wider than the screen, then put two
  // copies side by side so the loop has no gap.
  track.innerHTML = once + once;
  const single = track.children[items.length]?.offsetLeft || 0;
  const repeat = single > 0 ? Math.max(1, Math.ceil(track.parentElement.clientWidth / single)) : 1;
  const unit = once.repeat(repeat);
  track.innerHTML = unit + unit;
  const second = track.children[items.length * repeat];
  ticker.half = second ? second.offsetLeft : track.scrollWidth / 2;
  ticker.offset = 0;
}

function stepTicker(ts) {
  if (!ticker.last) ticker.last = ts;
  const dt = Math.min(0.1, (ts - ticker.last) / 1000);
  ticker.last = ts;
  if (ticker.half > 0) {
    const speed = state.cfg.ticker_speed * (window.innerHeight / 1080);
    ticker.offset += speed * dt;
    if (ticker.offset >= ticker.half) {
      ticker.offset -= ticker.half;
      if (ticker.pending) {
        buildTicker(ticker.pending);
        ticker.pending = null;
      }
    }
    $("#ticker").style.transform = `translate3d(${-ticker.offset}px,0,0)`;
  }
  requestAnimationFrame(stepTicker);
}

function cycleStill() {
  if (!state.news.length) return;
  const track = $("#ticker");
  track.style.opacity = "0";
  setTimeout(() => {
    ticker.still = (ticker.still + 1) % state.news.length;
    track.innerHTML = newsHTML(state.news[ticker.still]);
    track.style.opacity = "1";
  }, 600);
}

// The ticker scrolls, so its "old data" note sits in a fixed badge.
function renderNewsNote() {
  const body = state.bodies.news;
  const note = $("#ticker-stale");
  if (!note) return;
  note.hidden = !body?.stale;
  note.textContent = body?.stale ? (body.updated_at ? `${ago(body.updated_at)} 뉴스` : "연결 대기 중") : "";
}

function renderNews() {
  renderNewsNote();
  const items = state.bodies.news?.data?.items || [];
  if (reduceMotion) {
    buildTicker(items);
    if (!$("#ticker .news") && items.length) $("#ticker").innerHTML = newsHTML(items[0]);
    return;
  }
  if (ticker.half > 0) ticker.pending = items; // swap in at the end of the loop, no jump
  else buildTicker(items);
}

/* ---------------------------------------------------------------- polling */

const RENDER = { weather: renderWeather, stocks: renderMarkets, crypto: renderMarkets, news: renderNews };

// A cache may hand back an answer that was fresh when it was made. Judge age
// from updated_at so old numbers never look current.
function markOld(name, body) {
  if (!body || body.stale || !body.updated_at) return body;
  const refresh = state.cfg.refresh[name] || 60;
  const age = Date.now() / 1000 - body.updated_at;
  return age > Math.max(refresh * 2, refresh + 60) ? { ...body, stale: true } : body;
}

async function poll(name) {
  try {
    const res = await fetch(`/api/${name}`, { cache: "no-store" });
    const body = await res.json();
    const prev = state.bodies[name];
    // A failed fetch has no data: keep the last good numbers, marked as old.
    state.bodies[name] = body && body.data == null && prev && prev.data != null
      ? { ...prev, stale: true } : markOld(name, body);
  } catch (err) {
    // Server unreachable: keep what is on screen and mark it as old.
    const prev = state.bodies[name];
    state.bodies[name] = prev ? { ...prev, stale: true } : { ok: false, stale: true, data: null };
  }
  try { RENDER[name](); } catch (err) { console.error(name, err); }
  setTimeout(() => poll(name), Math.max(5, state.cfg.refresh[name] || 60) * 1000);
}

function pixelShift() {
  if (!state.cfg.pixel_shift) return;
  const r = () => Math.round(Math.random() * 6 - 3);
  $("#stage").style.transform = `translate(${r()}px, ${r()}px)`;
}

async function start() {
  try {
    const res = await fetch("/api/config", { cache: "no-store" });
    state.cfg = { ...state.cfg, ...(await res.json()) };
  } catch (err) { /* defaults are fine */ }
  tickClock();
  renderWeather();
  renderMarkets();
  ["weather", "stocks", "crypto", "news"].forEach(poll);
  if (reduceMotion) setInterval(cycleStill, 8000);
  else requestAnimationFrame(stepTicker);
  setInterval(pixelShift, 5 * 60 * 1000);
  // Double-click anywhere toggles full screen (same as F11 in a browser tab).
  document.addEventListener("dblclick", () => {
    if (document.fullscreenElement) document.exitFullscreen?.();
    else document.documentElement.requestFullscreen?.().catch(() => {});
  });
  // Redraw relative times ("3분 전") and stale notes once a minute.
  setInterval(() => { renderWeather(); renderNewsNote(); }, 60 * 1000);
}

start();
