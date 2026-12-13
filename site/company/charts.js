/* FinGod interactive price chart (13 Dec 2026). Progressive enhancement for company pages:
   the static weekly SVG stays if prices/<ISIN>.json or the chart library cannot be loaded.
   Facts only: no signals, no grades. */
(function () {
  var LIB = 'https://cdn.jsdelivr.net/npm/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js';
  function cv(n, d) { var v = getComputedStyle(document.documentElement).getPropertyValue(n).trim(); return v || d; }
  function loadLib() {
    return new Promise(function (res, rej) {
      if (window.LightweightCharts) return res();
      var s = document.createElement('script'); s.src = LIB; s.onload = res; s.onerror = rej; document.head.appendChild(s);
    });
  }
  var css = '.fgb{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:7px;padding:5px 9px;font:13px var(--fb);cursor:pointer}' +
    '.fgb.on{background:var(--acc);color:var(--panel);border-color:var(--acc);font-weight:600}.fgr{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}' +
    '.fgl{min-height:36px;font:12.5px var(--fm);color:var(--mut);margin:2px 0 4px;font-variant-numeric:tabular-nums}.fgl b{color:var(--ink)}';
  function n2(v) { return v == null ? '–' : v.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function n0(v) { return v == null ? '–' : Math.round(v).toLocaleString('en-IN'); }
  function f1(v) { return v == null ? '–' : (v > 0 ? '+' : '') + v.toFixed(1) + '%'; }
  function cl(v) { return v == null ? '' : v > 0 ? 'up' : v < 0 ? 'dn' : ''; }
  function fd(d) { var M = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], p = d.split('-'); return (+p[2]) + ' ' + M[+p[1] - 1] + ' ' + p[0]; }
  function sma(c, n) { var o = [], s = 0; for (var i = 0; i < c.length; i++) { s += c[i].v; if (i >= n) s -= c[i - n].v; if (i >= n - 1) o.push({ time: c[i].time, value: +(s / n).toFixed(2) }); } return o; }
  function build(el, PD, P) {
    var T = PD.t, N = T.length;
    if (!document.getElementById('fgcss')) { var st = document.createElement('style'); st.id = 'fgcss'; st.textContent = css; document.head.appendChild(st); }
    el.innerHTML = '<div class="fgr" id="fgR"></div><div class="fgr"><button class="fgb on" id="fgL">Line</button><button class="fgb" id="fgC">Candles</button><button class="fgb on" id="fgV">Volume</button><button class="fgb" id="fg50">50-day avg</button><button class="fgb" id="fg200">200-day avg</button></div><div class="fgl" id="fgG">Touch the chart for daily values. Tap a dot to see how the price moved after that result filing.</div><div id="fgX" style="width:100%;height:340px"></div>';
    var box = el.querySelector('#fgX'), ink = cv('--ink', '#222'), mut = cv('--mut', '#777'), line = cv('--line', '#ddd'), panel = cv('--panel', '#fff'), acc = cv('--acc', '#0f6b6e'), up = cv('--up', '#2e8b57'), dn = cv('--dn', '#c0392b');
    var ch = LightweightCharts.createChart(box, { width: box.clientWidth, height: 340, layout: { background: { color: panel }, textColor: mut }, grid: { vertLines: { color: line }, horzLines: { color: line } }, rightPriceScale: { borderColor: line, scaleMargins: { top: .06, bottom: .24 } }, timeScale: { borderColor: line }, crosshair: { mode: 0 } });
    var bars = T.map(function (t, i) { return { time: t, open: PD.o[i], high: PD.h[i], low: PD.l[i], close: PD.c[i] }; });
    var ln = T.map(function (t, i) { return { time: t, value: PD.c[i] }; });
    var cvv = T.map(function (t, i) { return { time: t, v: PD.c[i] }; });
    var vs = ch.addHistogramSeries({ priceFormat: { type: 'volume' }, priceScaleId: 'vol', lastValueVisible: false, priceLineVisible: false });
    ch.priceScale('vol').applyOptions({ scaleMargins: { top: .8, bottom: 0 } });
    vs.setData(T.map(function (t, i) { return { time: t, value: PD.v[i], color: (i > 0 && PD.c[i] < PD.c[i - 1]) ? dn + '66' : up + '66' }; }));
    var m50 = ch.addLineSeries({ color: '#d4a63c', lineWidth: 1, priceLineVisible: false, lastValueVisible: false, visible: false }); m50.setData(sma(cvv, 50));
    var m200 = ch.addLineSeries({ color: '#b07cc6', lineWidth: 1, priceLineVisible: false, lastValueVisible: false, visible: false }); m200.setData(sma(cvv, 200));
    var idx = {}; T.forEach(function (t, i) { idx[t] = i; });
    // result filing markers: first trading day on or after the filing date
    var mk = [], seen = {};
    (P.ev || []).forEach(function (d) { for (var i = 0; i < N; i++) { if (T[i] >= d) { if (!seen[T[i]]) { seen[T[i]] = 1; mk.push({ time: T[i], position: 'aboveBar', color: acc, shape: 'circle', size: 1.4 }); } break; } } });
    mk.sort(function (a, b) { return a.time < b.time ? -1 : 1; });
    var rxBy = {}; (P.rx || []).forEach(function (r) { for (var i = 0; i < N; i++) { if (T[i] >= r.d) { rxBy[T[i]] = r; break; } } });
    var main = null, style = 'L';
    function mkS() {
      if (main) ch.removeSeries(main);
      if (style === 'C') { main = ch.addCandlestickSeries({ upColor: up, downColor: dn, borderVisible: false, wickUpColor: up, wickDownColor: dn }); main.setData(bars); }
      else { main = ch.addLineSeries({ color: ink, lineWidth: 2 }); main.setData(ln); }
      main.setMarkers(mk);
    }
    mkS();
    var mkIdx = mk.map(function (m) { return idx[m.time]; });
    function show(i, tag) {
      var pr = i > 0 ? PD.c[i - 1] : null, chg = pr ? (PD.c[i] / pr - 1) * 100 : null, r = rxBy[T[i]];
      el.querySelector('#fgG').innerHTML = '<b>' + fd(T[i]) + '</b> &nbsp; O ' + n2(PD.o[i]) + ' &nbsp; H ' + n2(PD.h[i]) + ' &nbsp; L ' + n2(PD.l[i]) + ' &nbsp; C <b>' + n2(PD.c[i]) + '</b> &nbsp; <span class="' + cl(chg) + '">' + f1(chg) + '</span> &nbsp; Vol ' + n0(PD.v[i]) +
        (r ? '<br><b>Results filed ' + fd(r.d) + '</b> (price before ' + n2(r.b) + '): <span class="' + cl(r.r1) + '">+1d ' + f1(r.r1) + '</span> &nbsp; <span class="' + cl(r.r5) + '">+5d ' + f1(r.r5) + '</span> &nbsp; <span class="' + cl(r.r20) + '">+20d ' + f1(r.r20) + '</span>' : '');
    }
    function keyOf(t) { return typeof t === 'string' ? t : t.year + '-' + String(t.month).padStart(2, '0') + '-' + String(t.day).padStart(2, '0'); }
    ch.subscribeCrosshairMove(function (p) { if (!p.time) return; var i = idx[keyOf(p.time)]; if (i != null) show(i); });
    // a finger is wider than a dot: snap a tap to the nearest result-filing dot within 18 px
    ch.subscribeClick(function (p) {
      if (!p.point) return;
      var ts = ch.timeScale(), best = -1, bd = 18;
      mkIdx.forEach(function (j) { var x = ts.timeToCoordinate(T[j]); if (x != null && Math.abs(x - p.point.x) < bd) { bd = Math.abs(x - p.point.x); best = j; } });
      if (best >= 0) { show(best); return; }
      if (p.time) { var i = idx[keyOf(p.time)]; if (i != null) show(i); }
    });
    el._fg = { ch: ch, T: T, mk: mkIdx, show: show };
    var RG = [['1M', 30], ['3M', 91], ['6M', 182], ['1Y', 365], ['3Y', 1095], ['5Y', 1825], ['All', 0]], rb = el.querySelector('#fgR');
    function setR(days, btn) {
      [].forEach.call(rb.children, function (b) { b.classList.toggle('on', b === btn); });
      if (!days) { ch.timeScale().fitContent(); return; }
      var d = new Date(T[N - 1]); d.setDate(d.getDate() - days); var f = d.toISOString().slice(0, 10); if (f < T[0]) f = T[0];
      ch.timeScale().setVisibleRange({ from: f, to: T[N - 1] });
    }
    RG.forEach(function (r) { var b = document.createElement('button'); b.className = 'fgb'; b.textContent = r[0]; b.onclick = function () { setR(r[1], b); }; rb.appendChild(b); if (r[0] === '1Y') setR(r[1], b); });
    el.querySelector('#fgL').onclick = function () { style = 'L'; this.classList.add('on'); el.querySelector('#fgC').classList.remove('on'); mkS(); };
    el.querySelector('#fgC').onclick = function () { style = 'C'; this.classList.add('on'); el.querySelector('#fgL').classList.remove('on'); mkS(); };
    el.querySelector('#fgV').onclick = function () { var on = !this.classList.contains('on'); this.classList.toggle('on', on); vs.applyOptions({ visible: on }); };
    el.querySelector('#fg50').onclick = function () { var on = !this.classList.contains('on'); this.classList.toggle('on', on); m50.applyOptions({ visible: on }); };
    el.querySelector('#fg200').onclick = function () { var on = !this.classList.contains('on'); this.classList.toggle('on', on); m200.applyOptions({ visible: on }); };
    new ResizeObserver(function () { ch.applyOptions({ width: box.clientWidth }); }).observe(box);
    var note = document.createElement('p'); note.className = 'note';
    note.textContent = 'Daily prices from ' + fd(PD.from) + ' to ' + fd(PD.to) + ' (' + N.toLocaleString('en-IN') + ' trading days), adjusted for splits and bonuses. Source: Upstox.';
    el.appendChild(note);
  }
  window.FGprice = {
    mount: function (el, id, P) {
      if (!el) return;
      Promise.all([fetch('prices/' + id + '.json').then(function (r) { if (!r.ok) throw 0; return r.json(); }), loadLib()])
        .then(function (a) { if (a[0] && a[0].t && a[0].t.length > 20) { var old = el.innerHTML; try { build(el, a[0], P); } catch (e) { console.error(e); el.innerHTML = old; } } })
        .catch(function () { /* keep the static chart */ });
    }
  };
})();
