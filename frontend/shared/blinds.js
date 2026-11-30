/* REDŐNYÖK: szobaválasztó, szobanézet képpel és kattintható zónákkal.

   A kép fölé, ugyanakkora (position: relative) tartóba, gombokat (.hot) teszünk, amelyek helyét és méretét
   SZÁZALÉKBAN adjuk meg (rooms.js, "box"). Mivel a tartó mérete mindig a képé, a zónák bármilyen képernyőn
   pontosan az ablakon maradnak. A kép maga változatlan png, a kattintás a fölötte lévő gombokon történik.

   BACKEND SZERZŐDÉS ( <id> mindig a Shelly azonosítója, pl. shellyplus2pm-1c6920481544 )

   1) GET /api/blinds/status
      Feladat: MINDEN ismert redőny utolsó ismert állapotát adja vissza azonosító szerint.
      Hívd:    a shelly service memóriában tartott állapot-szótárát (az MQTT üzenetek frissítik), eszközt kérdezni nem kell.
      Válasz:  { "shellyplus2pm-1c69...": { "position": 40, "state": "open", "online": "true" }, ... }
               position: 0 (lehúzva) .. 100 (felhúzva)
               state:    "open" | "closed" | "opening" | "closing" | "stopped"
               online:   "true" | "false"
   2) POST /api/blinds/<id>/cover
      Törzs:   { "action": "open" | "close" | "stop", "position": 0..100 }   (a position nem kötelező, felülírja az action-t)
      Feladat: a <id> eszköznek RPC parancsot küld MQTT-n a <id>/rpc topicra (Cover.Open, Cover.Close, Cover.Stop, Cover.GoToPosition).
      Válasz:  { "status": "sent" }   Ismeretlen <id> esetén 404.
   3) GET    /api/blinds/<id>/schedule        Válasz: [ { "id": 1, "time": "07:30", "action": "open", "days": "1,2,3,4,5", "enabled": 1 } ]
   4) POST   /api/blinds/<id>/schedule        Törzs: { "time": "07:30", "action": "open" | "close", "days": "1,2,3,4,5,6,7" }   Válasz: { "id": 7 }
   5) DELETE /api/blinds/<id>/schedule/<sid>  Válasz: { "status": "deleted" }
      Az időzítés táblába kell egy blind_id oszlop, az ütemező a sor blind_id-ja szerinti eszközre küldi a parancsot.
      Napok: 1 = hétfő ... 7 = vasárnap. Ezek a hívások nem kérnek admin belépést. */
const Blinds = (() => {
  const Q = new URLSearchParams(location.search), DEMO = Q.has('demo'), EDIT = Q.has('edit');
  const STATES = { open: 'Felhúzva', closed: 'Lehúzva', opening: 'Felhúzás folyamatban', closing: 'Lehúzás folyamatban', stopped: 'Megállítva' };
  const DAYS = { '1,2,3,4,5,6,7': 'minden nap', '1,2,3,4,5': 'hétköznap', '6,7': 'hétvége' };
  const X = '<svg class="i" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  const BACK = '<svg class="i" viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg>';
  let room = null, sel = null, states = {}, timer = null;

  /* ---------- Szimulált redőnyök (?demo), hogy backend nélkül is kipróbálható legyen ---------- */
  const demo = {}, dsched = {};
  const dget = id => demo[id] || (demo[id] = { position: 100, state: 'open', online: 'true', t: null });
  function demoCover(id, b) {
    const s = dget(id); clearInterval(s.t);
    if (b.action === 'stop') { s.state = 'stopped'; return Promise.resolve({ status: 'sent' }); }
    const goal = b.position != null ? b.position : b.action === 'open' ? 100 : 0;
    s.state = goal > s.position ? 'opening' : 'closing';
    s.t = setInterval(() => {
      s.position += Math.sign(goal - s.position) * 5;
      if (Math.abs(goal - s.position) < 5) { s.position = goal; s.state = goal === 100 ? 'open' : goal === 0 ? 'closed' : 'stopped'; clearInterval(s.t); }
    }, 250);
    return Promise.resolve({ status: 'sent' });
  }

  /* ---------- Az egyetlen hely, ahol a frontend a backendet hívja (a szerződés fent) ---------- */
  const net = {
    status: () => DEMO ? Promise.resolve(Object.fromEntries(ROOMS.flatMap(r => r.blinds).map(b => [b.id, dget(b.id)]))) : api('/blinds/status'),
    cover: (id, body) => DEMO ? demoCover(id, body) : post('/blinds/' + id + '/cover', body),
    schedList: id => DEMO ? Promise.resolve(dsched[id] || []) : api('/blinds/' + id + '/schedule'),
    schedAdd: (id, b) => { if (!DEMO) return post('/blinds/' + id + '/schedule', b); (dsched[id] = dsched[id] || []).push({ id: Date.now(), time: b.time, action: b.action, days: b.days, enabled: 1 }); return Promise.resolve({}); },
    schedDel: (id, sid) => { if (!DEMO) return api('/blinds/' + id + '/schedule/' + sid, { method: 'DELETE' }); dsched[id] = (dsched[id] || []).filter(x => String(x.id) !== String(sid)); return Promise.resolve({}); }
  };

  /* ---------- Képek: ha a png még nincs meg, egy ideiglenes szobarajz látszik, a zónákhoz igazítva ---------- */
  function placeholder(r) {
    const W = 1600, H = 900, boxes = r.blinds.length ? r.blinds.map(b => b.box) : [{ x: 35, y: 16, w: 30, h: 46 }];
    const win = boxes.map(b => {
      const x = b.x * W / 100, y = b.y * H / 100, w = b.w * W / 100, h = b.h * H / 100; let slats = '';
      for (let i = 1; i < 12; i++) slats += `<line x1="${x}" x2="${x + w}" y1="${y + i * h / 12}" y2="${y + i * h / 12}" stroke="#fff" stroke-opacity=".4" stroke-width="2"/>`;
      return `<rect x="${x - 10}" y="${y - 10}" width="${w + 20}" height="${h + 20}" rx="6" fill="#eef1f5"/><rect x="${x}" y="${y}" width="${w}" height="${h}" fill="url(#sky)"/>${slats}`;
    }).join('');
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}"><defs>` +
      `<linearGradient id="w" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d9dfe7"/><stop offset="1" stop-color="#b3bcc8"/></linearGradient>` +
      `<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#86c1e8"/><stop offset="1" stop-color="#d8edf9"/></linearGradient></defs>` +
      `<rect width="${W}" height="${H}" fill="url(#w)"/><rect y="${H * .78}" width="${W}" height="${H * .22}" fill="#9b8b79"/>` +
      `<rect y="${H * .76}" width="${W}" height="${H * .025}" fill="#eef1f4"/>${win}</svg>`;
    return 'data:image/svg+xml;utf8,' + encodeURIComponent(svg);
  }
  function setImg(img, r) { img.onerror = () => { img.onerror = null; img.src = placeholder(r); }; img.src = r.image || placeholder(r); }

  /* ---------- Szobák listája ---------- */
  function renderRooms() {
    $('#roomGrid').innerHTML = ROOMS.map((r, i) =>
      `<button type="button" class="rcard rise${r.enabled ? '' : ' off'}" style="--i:${i}" data-room="${r.id}">
        <img alt="" data-img="${r.id}"><span class="rshade"></span>
        <span class="rbody"><span class="rname">${esc(r.name)}</span>
        <span class="rmeta">${r.enabled ? r.blinds.length + ' redőny' : 'Hamarosan'}</span></span></button>`).join('');
    $$('#roomGrid img').forEach(img => setImg(img, ROOMS.find(r => r.id === img.dataset.img)));
  }
  function showRooms() {
    leave(); room = null; sel = null;
    $('#roomView').hidden = true; $('#roomsView').hidden = false; renderRooms();
  }

  /* ---------- Szobanézet ---------- */
  function openRoom(id) {
    room = ROOMS.find(r => r.id === id);
    $('#roomsView').hidden = true; $('#roomView').hidden = false; $('#roomName').textContent = room.name;
    const stage = $('#stage'); stage.className = 'stage' + (EDIT ? ' editing' : '');
    stage.innerHTML = '<img alt="">' + room.blinds.map(b =>
      `<button type="button" class="hot" data-id="${b.id}" aria-label="${esc(b.name)}" style="left:${b.box.x}%;top:${b.box.y}%;width:${b.box.w}%;height:${b.box.h}%">
        <span class="pin"></span><span class="tag">${esc(b.name)} <b data-val="${b.id}"></b></span></button>`).join('');
    setImg(stage.querySelector('img'), room);
    if (EDIT) enableEdit(stage);
    select(null); refresh().then(schedule);
  }

  // Szerkesztő mód (?edit): téglalap húzása a képen, a kész "box" sort kiírja
  function enableEdit(stage) {
    const out = document.createElement('div'), box = document.createElement('div'); let p0 = null;
    out.className = 'edit-out'; out.textContent = 'Szerkesztő mód: húzz egy téglalapot egy redőnyre.'; box.className = 'draw';
    stage.append(out, box);
    const pt = e => { const r = stage.getBoundingClientRect(); return { x: Math.min(100, Math.max(0, (e.clientX - r.left) / r.width * 100)), y: Math.min(100, Math.max(0, (e.clientY - r.top) / r.height * 100)) }; };
    const draw = (a, b) => {
      const x = Math.min(a.x, b.x), y = Math.min(a.y, b.y), w = Math.abs(a.x - b.x), h = Math.abs(a.y - b.y);
      Object.assign(box.style, { display: 'block', left: x + '%', top: y + '%', width: w + '%', height: h + '%' });
      out.textContent = `box: { x: ${x.toFixed(0)}, y: ${y.toFixed(0)}, w: ${w.toFixed(0)}, h: ${h.toFixed(0)} }`;
    };
    stage.onpointerdown = e => { p0 = pt(e); stage.setPointerCapture(e.pointerId); };
    stage.onpointermove = e => { if (p0) draw(p0, pt(e)); };
    stage.onpointerup = e => { if (p0) { draw(p0, pt(e)); p0 = null; } };
  }

  function select(id) {
    sel = id;
    $$('#stage .hot').forEach(h => h.classList.toggle('on', h.dataset.id === id));
    $('#room').classList.toggle('has-sel', !!id);
    renderPanel(); updatePanel();
    if (id) { loadSched(); if (innerWidth < 1000) requestAnimationFrame(() => $('#bpanel').scrollIntoView({ behavior: 'smooth', block: 'start' })); }
  }

  /* ---------- Az adott redőny panelje (csak kattintás után jelenik meg) ---------- */
  function renderPanel() {
    const b = room && room.blinds.find(x => x.id === sel), p = $('#bpanel');
    if (!b) { p.innerHTML = ''; return; }
    p.innerHTML = `
      <div class="bp-top"><div><div class="muted small">${esc(room.name)}</div><h3>${esc(b.name)}</h3></div>
        <button type="button" class="x" id="bpClose" aria-label="Bezárás">${X}</button></div>
      <p id="bpState" class="bp-state"></p>
      <div id="bpVal" class="bp-val">-</div>
      <label for="bpRange">Nyitottság (100% = teljesen felhúzva)</label>
      <input id="bpRange" type="range" min="0" max="100" step="5" value="0">
      <div class="btns" style="margin-top:14px"><button type="button" data-act="open">Felhúzás</button><button type="button" data-act="stop">Megállítás</button><button type="button" data-act="close">Lehúzás</button></div>
      <div class="chips"><button type="button" data-pos="25">25%</button><button type="button" data-pos="50">50%</button><button type="button" data-pos="75">75%</button></div>
      <h4>Időzítés</h4>
      <form id="bpForm">
        <div class="row2"><div><label for="bpTime">Időpont</label><input id="bpTime" type="time" value="07:30" required></div>
        <div><label for="bpAction">Művelet</label><select id="bpAction"><option value="open">Felhúzás</option><option value="close">Lehúzás</option></select></div></div>
        <label for="bpDays">Napok</label>
        <select id="bpDays"><option value="1,2,3,4,5,6,7">Minden nap</option><option value="1,2,3,4,5">Hétköznap</option><option value="6,7">Hétvége</option></select>
        <button class="primary wide" type="submit">Időzítés mentése</button>
      </form>
      <ul id="bpSched" class="evlist"></ul>`;
  }
  function updatePanel() {
    if (!sel || !$('#bpState')) return;
    const s = states[sel], p = s ? s.position : null, r = $('#bpRange');
    $('#bpState').textContent = !s ? 'Nincs adat a szervertől.' : s.online === 'false' ? 'Az eszköz jelenleg nem érhető el.' : STATES[s.state] || 'Az állapot még ismeretlen.';
    if (document.activeElement !== r) {
      $('#bpVal').textContent = typeof p === 'number' ? Math.round(p) + '%' : '-';
      if (typeof p === 'number') r.value = p;
    }
  }
  function updatePins() {
    $$('#stage [data-val]').forEach(el => {
      const s = states[el.dataset.val];
      el.textContent = s && typeof s.position === 'number' ? Math.round(s.position) + '%' : '';
    });
  }
  async function refresh() {
    try { states = await net.status(); } catch (e) { states = {}; }
    updatePins(); updatePanel();
  }
  /* Adaptív lekérdezés: nem fix 3 mp-enként, hanem
       - mozgó redőnynél 1,5 mp (hogy a százalék követhető legyen),
       - állónál 8 mp,
       - ha az oldal nem látszik (másik lap, lezárt iPad), egyáltalán nem kérdez. */
  function schedule() {
    clearTimeout(timer);
    if (!room) return;
    const moving = Object.values(states).some(s => s && (s.state === 'opening' || s.state === 'closing'));
    timer = setTimeout(async () => { if (!document.hidden) await refresh(); schedule(); }, moving ? 1500 : 8000);
  }
  const refreshSoon = () => setTimeout(() => refresh().then(schedule), 700);
  async function cmd(body) {
    try { await net.cover(sel, body); refreshSoon(); } catch (e) { toast('A parancs nem jutott el az eszközhöz'); }
  }

  /* ---------- Időzítések ---------- */
  async function loadSched() {
    const id = sel, ul = $('#bpSched'); if (!ul) return;
    try {
      const l = await net.schedList(id); if (id !== sel) return;
      ul.innerHTML = l.length
        ? l.map(x => `<li><span class="t">${x.time}</span><span>${x.action === 'open' ? 'Felhúzás' : 'Lehúzás'}, ${DAYS[x.days] || x.days}</span><button type="button" data-sdel="${x.id}">Törlés</button></li>`).join('')
        : '<li><span class="none">Nincs beállított időzítés.</span></li>';
    } catch (e) { ul.innerHTML = '<li><span class="none">Az időzítések most nem tölthetők be.</span></li>'; }
  }

  /* ---------- Belépés a nézetbe, kilépés, eseménykezelők ---------- */
  function leave() { clearTimeout(timer); timer = null; }
  function init() {
    document.addEventListener('visibilitychange', () => { if (!document.hidden && room) { refresh().then(schedule); } });
    $('#roomGrid').addEventListener('click', ev => {
      const c = ev.target.closest('[data-room]'); if (!c) return;
      if (c.classList.contains('off')) return toast('Ez a szoba még nem érhető el');
      openRoom(c.dataset.room);
    });
    $('#backBtn').addEventListener('click', showRooms);
    $('#stage').addEventListener('click', ev => { const h = ev.target.closest('.hot'); if (h && !EDIT) select(h.dataset.id); });
    $$('[data-all]').forEach(b => b.onclick = async () => {
      try { await Promise.all(room.blinds.map(x => net.cover(x.id, { action: b.dataset.all }))); refreshSoon(); toast(b.dataset.all === 'open' ? 'Az összes redőny felhúzása indul' : 'Az összes redőny lehúzása indul'); }
      catch (e) { toast('A parancs nem jutott el az eszközhöz'); }
    });
    const p = $('#bpanel');
    p.addEventListener('click', ev => {
      const t = ev.target.closest('button'); if (!t) return;
      if (t.id === 'bpClose') return select(null);
      if (t.dataset.act) return cmd({ action: t.dataset.act });
      if (t.dataset.pos) return cmd({ action: 'open', position: +t.dataset.pos });
      if (t.dataset.sdel) net.schedDel(sel, t.dataset.sdel).then(loadSched).catch(() => toast('A törlés nem sikerült'));
    });
    p.addEventListener('input', ev => { if (ev.target.id === 'bpRange') $('#bpVal').textContent = ev.target.value + '%'; });
    p.addEventListener('change', ev => { if (ev.target.id === 'bpRange') cmd({ action: 'open', position: +ev.target.value }); });
    p.addEventListener('submit', async ev => {
      ev.preventDefault();
      try { await net.schedAdd(sel, { time: $('#bpTime').value, action: $('#bpAction').value, days: $('#bpDays').value }); loadSched(); toast('Időzítés mentve'); }
      catch (e) { toast('Az időzítés mentése nem sikerült'); }
    });
  }
  return { init, enter: showRooms, leave };
})();
