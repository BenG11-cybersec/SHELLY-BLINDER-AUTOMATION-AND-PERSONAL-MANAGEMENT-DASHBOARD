const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const api = async (p, o) => { const r = await fetch('/api' + p, o); if (!r.ok) throw new Error(r.status); return r.json(); };
const post = (p, b) => api(p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) });
const esc = s => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const hm = ts => new Date(ts * 1000).toLocaleTimeString('hu-HU', { hour: '2-digit', minute: '2-digit' });
const isoDay = d => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
let tt;
function toast(m) { const t = $('#toast'); t.textContent = m; t.classList.add('show'); clearTimeout(tt); tt = setTimeout(() => t.classList.remove('show'), 2600); }

/* ---------- Nézetek és admin belépés ---------- */
// A munkamenet HttpOnly sütiben él, a böngésző magától küldi. Az igazi védelem a backendben van,
// a felület csak elrejti a szerkesztő részeket.
let admin = false;
function show(view) {
  if (view === 'plan' && !admin) view = 'login';
  $$('.view').forEach(v => v.classList.toggle('on', v.id === view));
  $$('nav button').forEach(b => b.classList.toggle('on', b.dataset.view === view));
  $('#authLink').classList.toggle('on', view === 'login');
  if (view === 'blinds') Blinds.enter(); else Blinds.leave();
  history.replaceState(null, '', '#' + view);
  scrollTo(0, 0);
}
$$('nav button').forEach(b => b.onclick = () => show(b.dataset.view));

function setAdmin(v) {
  admin = v;
  $('#planTab').hidden = !v;
  $('#authLink').textContent = v ? 'Kijelentkezés' : 'Bejelentkezés';
  if (!v && $('#plan').classList.contains('on')) show('login');
}
async function checkAuth() { try { setAdmin((await api('/auth/me')).admin); } catch (e) { /* marad */ } }
$('#authLink').onclick = async () => {
  if (!admin) return show('login');
  try { await post('/auth/logout', {}); } catch (e) { /* a süti úgyis lejár */ }
  setAdmin(false); show('home'); toast('Kijelentkezve');
};
$('#loginForm').onsubmit = async e => {
  e.preventDefault();
  try {
    await post('/auth/login', { password: $('#pw').value });
    $('#pw').value = ''; $('#pwErr').textContent = ''; setAdmin(true); show('plan'); toast('Bejelentkezve');
  } catch (err) { $('#pwErr').textContent = err.message === '401' ? 'Hibás jelszó.' : 'A szerver nem válaszol.'; }
};

/* ---------- Óra ---------- */
function tick() {
  const n = new Date();
  $('#clock').textContent = n.toLocaleTimeString('hu-HU', { hour: '2-digit', minute: '2-digit' });
  $('#date').textContent = n.toLocaleDateString('hu-HU', { weekday: 'long', month: 'long', day: 'numeric' });
  $('#minute').style.transform = 'scaleX(' + n.getSeconds() / 60 + ')';
}
setInterval(tick, 1000); tick();

/* ---------- Időjárás: a backend lapos szótárat és 3 órás előrejelzés-listát ad ---------- */
const PLACE = 'Budapest'; // az Open-Meteo válasz nem tartalmaz településnevet
const RAINY = /rain|drizzle|shower|thunder|eső|zápor|zivatar|szitál/i;
const CLEAR = /clear|sunny|derült|napos/i;
const CLOUDY = /cloud|overcast|fog|mist|snow|felh|borul|köd|hó/i;
const n = v => Number.isFinite(v) ? Math.round(v) : '-';
// A pandas verziótól függően a dátum ns, us, ms vagy s lehet: mindent másodpercre hozunk.
const sec = t => t > 1e17 ? t / 1e9 : t > 1e14 ? t / 1e6 : t > 1e11 ? t / 1e3 : t;

// Az Open-Meteo-s (current + forecast.hourly + forecast.daily) választ egységes alakra hozza.
function adapt(raw) {
  const a = raw.weather || raw, c = a.current, hr = a.forecast.hourly, dl = a.forecast.daily;
  const hourly = hr.map(h => ({ dt: sec(h.date), temp: h.temperature_2m, cond: h.weather_code, rain: h.rain, snow: h.snowfall, extra: h.extra }));
  const daily = dl.map(d => ({ dt: sec(d.date), hi: d.temperature_2m_max, lo: d.temperature_2m_min, cond: d.weather_code, rain: d.rain_sum, snow: d.snowfall_sum, sun: d.sunshine_duration / 3600 }));
  const i = Math.max(0, hourly.findIndex(h => h.dt > Date.now() / 1000 - 3600)), cur = hr[i] || {};
  return { hourly, daily, w: {
    city: PLACE, temp: c.temp, feels_like: c.feels_like, humidity: c.humidity, rain: c.rain, snow: c.snow,
    description: c.weather_code, condition: c.weather_code, wind: cur.wind_speed_10m, uv: cur.uv_index,
    sunrise: dl[0] && sec(dl[0].sunrise), sunset: dl[0] && sec(dl[0].sunset) } };
}

// Minta, ha a backend nem válaszol (a hibát a konzolra is kiírjuk).
const DEMO_RAW = (() => {
  const b = Math.floor(Date.now() / 3600000) * 3600, d0 = new Date().setHours(0, 0, 0, 0) / 1000;
  return { current: { temp: 14.2, feels_like: 12.8, humidity: 68, rain: 0, snow: 0, weather_code: 'Enyhén felhős' },
    forecast: {
      hourly: Array.from({ length: 48 }, (_, i) => ({ date: b + i * 3600, temperature_2m: 12 + 6 * Math.sin(((i % 24) - 9) / 24 * 2 * Math.PI),
        rain: i % 17 < 2 ? .6 : 0, snowfall: 0, weather_code: i % 17 < 2 ? 'Eső' : i % 5 < 2 ? 'Felhős' : 'Derült', wind_speed_10m: 12, uv_index: 2 })),
      daily: [0, 1, 2].map(i => ({ date: d0 + i * 86400, temperature_2m_max: 18 - i, temperature_2m_min: 9 + i,
        weather_code: i === 1 ? 'Eső' : 'Felhős', rain_sum: i === 1 ? 3.2 : 0, snowfall_sum: 0, sunshine_duration: 18000, sunrise: 0, sunset: 0 }))
    } };
})();
const I = {
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9L7 7M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>',
  cloud: '<path d="M7 18a4 4 0 010-8 5.5 5.5 0 0110.6 1.5A3.3 3.3 0 0117 18z"/>',
  rain: '<path d="M7 15a4 4 0 010-8 5.5 5.5 0 0110.6 1.5A3.3 3.3 0 0117 15z"/><path d="M8 18l-1 3M12 18l-1 3M16 18l-1 3"/>'
};
const icon = (c, x = '') => `<svg class="i" viewBox="0 0 24 24">${I[RAINY.test(c) || /rain/.test(x) ? 'rain' : CLEAR.test(c) ? 'sun' : 'cloud']}</svg>`;

function clothing(w) {
  const f = w.feels_like;
  let s = f <= 0 ? 'vastag kabát, sál és kesztyű' : f <= 8 ? 'téli kabát' : f <= 14 ? 'dzseki vagy vastagabb pulóver'
    : f <= 20 ? 'pulóver vagy könnyű dzseki' : f <= 26 ? 'póló és könnyű felső' : 'rövid ujjú ruha és napvédelem';
  if (w.rain > 0 || RAINY.test(w.condition)) s += ', mellé esernyő';
  else if (w.snow > 0) s += ', hóra való cipő';
  return s;
}

// Az égbolt színe a valódi napszakot követi, a felhős vagy esős idő szürkít rajta.
const SKY = {
  night: ['#0e1238', '#2b1f63', '#5b3380'], dawn: ['#3b3f86', '#c8708f', '#f8b77c'],
  day: ['#1b64b8', '#3d95d6', '#8fd0ef'], dusk: ['#2b2a72', '#b4467b', '#f48b4a']
};
function sky(w) {
  const t = Date.now() / 1000, d = new Date(); d.setHours(0, 0, 0, 0);
  const rise = w.sunrise || d / 1000 + 23400, set = w.sunset || d / 1000 + 70200, m = 2700;
  const p = t < rise - m || t > set + m ? 'night' : t < rise + m ? 'dawn' : t > set - m ? 'dusk' : 'day';
  const s = document.documentElement.style;
  SKY[p].forEach((c, i) => s.setProperty('--c' + (i + 1), c));
  s.setProperty('--haze', w.rain > 0 || RAINY.test(w.condition) ? .28 : CLOUDY.test(w.condition) ? .16 : 0);
  return [rise, set];
}

let arcDone = false;
function arc(rise, set) {
  const now = Date.now() / 1000, f = Math.min(1, Math.max(0, (now - rise) / (set - rise))), up = now >= rise && now <= set;
  const x = 200 - 180 * Math.cos(Math.PI * f), y = 120 - 100 * Math.sin(Math.PI * f), p = 'M20 120A180 100 0 0 1 380 120';
  $('#arc').innerHTML = `<svg viewBox="0 0 400 150" role="img" aria-label="A nap állása: napkelte ${hm(rise)}, napnyugta ${hm(set)}">
    <path class="track" d="${p}"/><path class="done${arcDone ? '' : ' anim'}" d="${p}" pathLength="1" style="stroke-dasharray:${f} 1;--f:${f}"/>
    <line class="horizon" x1="0" y1="120" x2="400" y2="120"/><circle class="sun${up ? '' : ' down'}" cx="${x}" cy="${y}" r="7"/>
    <text x="20" y="142">${hm(rise)}</text><text x="380" y="142" text-anchor="end">${hm(set)}</text></svg>`;
  arcDone = true;
}

function renderNow(w, hourly) {
  const next = hourly.filter(h => h.dt > Date.now() / 1000 - 3600).slice(0, 12);
  $('#now').innerHTML = `<div><div class="big">${n(w.temp)}°</div><p class="muted">${w.description}, ${w.city}</p>
    <dl class="facts"><dt>Hőérzet</dt><dd>${n(w.feels_like)} °C</dd><dt>Páratartalom</dt><dd>${n(w.humidity)}%</dd>
    <dt>Szél</dt><dd>${n(w.wind)} km/h</dd><dt>UV-index</dt><dd>${n(w.uv)}</dd></dl></div>
    <div class="hours">${next.map(h => `<div class="hr"><small>${hm(h.dt)}</small>${icon(h.cond, h.extra)}<b>${n(h.temp)}°</b><small>${h.rain > 0 ? h.rain.toFixed(1) + ' mm' : ''}</small></div>`).join('')}</div>`;
}

/* ---------- Napok: naptár és előrejelzés egy kártyán, egymás mellett ---------- */
let events = [];
const getEvents = () => events;
async function loadEvents() {
  try { events = await api('/events'); } catch (e) { /* marad a régi lista */ }
  renderEvents();
}
const evRow = e => `<div class="ev"><span class="t">${e.time ? e.time + (e.end_time ? '–' + e.end_time : '') : 'egész nap'}</span><span>${esc(e.text)}${e.place ? `<small>${esc(e.place)}</small>` : ''}${e.note ? `<small>${esc(e.note)}</small>` : ''}</span></div>`;
let firstDays = true;
function renderDays(daily) {
  const ev = getEvents(), tags = ['Ma', 'Holnap', ''];
  $('#days').innerHTML = [0, 1, 2].map(i => {
    const d = new Date(); d.setDate(d.getDate() + i); const key = isoDay(d);
    const f = daily.find(x => isoDay(new Date(x.dt * 1000)) === key);
    const list = ev.filter(e => e.date === key).sort((a, b) => (a.time || '').localeCompare(b.time || ''));
    const more = f ? (f.rain > 0 ? f.rain.toFixed(1) + ' mm eső' : f.snow > 0 ? f.snow.toFixed(1) + ' cm hó' : n(f.sun) + ' óra napsütés') : '';
    return `<article class="card${firstDays ? ' rise' : ''}" style="--i:${3 + i}">
      <div class="d-top"><div><div class="d-name">${d.toLocaleDateString('hu-HU', { weekday: 'long' })}</div>
      <div class="muted">${d.toLocaleDateString('hu-HU', { month: 'long' })}</div></div>
      <div style="text-align:right"><div class="d-num">${d.getDate()}</div>${tags[i] ? `<span class="d-tag">${tags[i]}</span>` : ''}</div></div>
      <div class="d-wx">${f ? icon(f.cond, f.rain > 0 ? 'rain' : '') + `<div><b>${f.cond}</b><div class="muted small">${n(f.hi)}° / ${n(f.lo)}°, ${more}</div></div>` : '<span class="muted">Nincs előrejelzés</span>'}</div>
      ${list.length ? list.map(evRow).join('') : '<div class="noev">Nincs bejegyzés</div>'}</article>`;
  }).join('');
  firstDays = false;
}

let weather = null, hourly = [], daily = [];
function apply(raw) { const r = adapt(raw); weather = r.w; hourly = r.hourly; daily = r.daily; }
function renderEvents() {
  renderDays(daily);
  const today = isoDay(new Date());
  $('#evList').innerHTML = getEvents().filter(e => e.date >= today)
    .sort((a, b) => (a.date + (a.time || '')).localeCompare(b.date + (b.time || '')))
    .map(e => `<li><span class="t">${e.date.slice(5).replace('-', '.')}. ${e.time ? e.time + (e.end_time ? '–' + e.end_time : '') : ''}</span><span>${esc(e.text)}${e.place ? ' (' + esc(e.place) + ')' : ''}</span><button data-del="${e.id}">Törlés</button></li>`).join('');
}
function renderWeather() {
  if (!weather) return;
  const w = weather;
  $('#summary').textContent = `Jelenleg ${Math.round(w.feels_like)} °C van, ${w.description}. Ma ajánlott viselet: ${clothing(w)}.`;
  const [rise, set] = sky(w); arc(rise, set);
  renderNow(w, hourly); renderEvents();
}
async function loadWeather() {
  try { apply(await api('/dashboard')); }
  catch (e) { console.error('Időjárás hiba:', e); if (!weather) apply(DEMO_RAW); }
  renderWeather();
}

$('#eDate').value = isoDay(new Date());
$('#evForm').onsubmit = async ev => {
  ev.preventDefault();
  try {
    await post('/events', { date: $('#eDate').value, time: $('#eTime').value, end_time: $('#eEnd').value, text: $('#eText').value.trim(), place: $('#ePlace').value.trim(), note: $('#eNote').value.trim() });
    ['#eText', '#eTime', '#eEnd', '#ePlace', '#eNote'].forEach(i => $(i).value = ''); loadEvents(); toast('Bejegyzés hozzáadva');
  } catch (e) { toast(e.message === '401' ? 'Jelentkezz be újra' : e.message === '422' ? 'Ellenőrizd az időpontokat' : 'A mentés nem sikerült'); }
};
$('#evList').onclick = async ev => {
  const id = ev.target.dataset.del;
  if (!id) return;
  try { await api('/events/' + id, { method: 'DELETE' }); loadEvents(); } catch (e) { toast('A törlés nem sikerült'); }
};

/* ---------- Ébresztő ---------- */
async function loadAlarms() {
  try {
    const l = await api('/alarms');
    $('#alarmList').innerHTML = l.map(a => `<li><span class="t">${a.time}</span><span>${esc(a.message || 'Automatikus összefoglaló')}</span><button type="button" data-adel="${a.id}">Törlés</button></li>`).join('');
  } catch (e) { /* a szerver most nem elérhető */ }
}
$('#alarmList').onclick = async ev => {
  const id = ev.target.dataset.adel;
  if (!id) return;
  try { await api('/alarms/' + id, { method: 'DELETE' }); loadAlarms(); toast('Ébresztő törölve'); }
  catch (e) { toast(e.message === '401' ? 'Jelentkezz be újra' : 'A törlés nem sikerült'); }
};
$('#alarmForm').onsubmit = async ev => {
  ev.preventDefault();
  try { await post('/alarms', { time: $('#aTime').value, message: $('#aMsg').value.trim() }); toast('Ébresztő mentve'); loadAlarms(); }
  catch (e) {
    $('#aStatus').textContent = e.message === '401' ? 'A munkamenet lejárt, jelentkezz be újra.' : 'A mentés nem sikerült (' + e.message + ').';
    if (e.message === '401') checkAuth();
  }
};

loadWeather(); setInterval(loadWeather, 120000); setInterval(renderWeather, 60000);
loadEvents(); setInterval(loadEvents, 120000);
checkAuth(); setInterval(checkAuth, 60000); loadAlarms();

Blinds.init();
show(location.hash.slice(1) || 'home');
