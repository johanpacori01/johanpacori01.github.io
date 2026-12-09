/* Lista de certificados: filtros por área, tipo e busca, ordenação, agrupamento
   e visualização do documento. Os títulos dos certificados ficam no idioma original. */
(function () {
  'use strict';
  var doc = document, $ = function (id) { return doc.getElementById(id); };
  var out = $('out'), dlg = $('dlg');
  if (!out || !dlg) return;
  var ui = {};
  try { ui = JSON.parse($('i18n-ui').textContent); } catch (e) {}
  var T = ui.types || {}, A = ui.areas || {}, IM = ui.inst_map || {};
  var ICT = 'INICIAÇÃO CIENTÍFICA', ICK = '__ic';
  var D = [], view = 'g', area = '', shown = [], cur = -1;
  var hasDialog = typeof dlg.showModal === 'function';
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var collator;
  try { collator = new Intl.Collator(ui.locale || 'pt-BR', { sensitivity: 'base', numeric: true }); }
  catch (e) { collator = { compare: function (a, b) { return a < b ? -1 : a > b ? 1 : 0; } }; }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function fmt(s, o) { return String(s || '').replace(/\{(\w+)\}/g, function (m, k) { return o[k] != null ? o[k] : m; }); }
  function hh(h) {
    if (h == null) return '';
    var m = Math.round(h * 60), H = Math.floor(m / 60), M = m % 60;
    return M ? H + 'h' + (M < 10 ? '0' : '') + M : H + 'h';
  }
  function fd(s) {
    if (!s) return '';
    var p = s.split('-');
    if (ui.date === 'd_mon_y' && ui.months) return (+p[2]) + ' ' + ui.months[+p[1] - 1] + ' ' + p[0];
    return p[2] + '/' + p[1] + '/' + p[0];
  }
  function typeLabel(t) { return T[t] || (t.charAt(0) + t.slice(1).toLowerCase()); }
  function areaLabel(e) { return A[e] || e; }
  function inst(c) { return c.inst_na ? (ui.issuer_na || '') : (IM[c.inst] || c.inst || ''); }
  function meta(c) {
    if (!c.orient) return inst(c);
    return fmt(ui.ic_meta || '{inst} · {advisor} ({period})', {
      inst: inst(c), advisor: c.orient,
      period: fmt(ui.period || '{start} – {end}', { start: fd(c.ini), end: fd(c.fim) })
    });
  }
  function norm(s) {
    s = String(s || '');
    try { s = s.normalize('NFD').replace(/[̀-ͯ]/g, ''); } catch (e) {}
    return s.toLowerCase();
  }
  function hours(list) { return list.reduce(function (s, c) { return s + (c.horas || 0); }, 0); }
  function track(c) {
    try { if (window.goatcounter && window.goatcounter.count) window.goatcounter.count({ path: 'certificado: ' + c.nome, title: c.nome, event: true }); } catch (e) {}
  }

  function filtered() {
    var q = norm($('q').value.trim()), tp = $('tp').value, so = $('so').value.split(':'), k = so[0], d = +so[1];
    return D.filter(function (c) {
      if (area && (area === ICK ? c.tipo !== ICT : c.esp !== area)) return false;
      if (tp && c.tipo !== tp) return false;
      if (q && c._q.indexOf(q) < 0) return false;
      return true;
    }).sort(function (a, b) {
      var r;
      if (k === 'horas') r = ((a.horas || 0) - (b.horas || 0)) * d;
      else if (k === 'nome') r = collator.compare(a.nome, b.nome) * d;
      else if (k === 'tipo') r = collator.compare(typeLabel(a.tipo), typeLabel(b.tipo)) * d;
      else r = a.data.localeCompare(b.data) * d;
      return r || b.data.localeCompare(a.data);
    });
  }

  function item(c) {
    var i = D.indexOf(c);
    var thumb = c.th
      ? '<img src="/' + esc(c.th) + '" alt="" loading="lazy" decoding="async" width="92" height="64">'
      : '<span class="ph">' + esc(fmt(ui.placeholder, { date: fd(c.disponivel) })) + '</span>';
    var inner = '<span class="dt">' + esc(fd(c.data)) + '</span>' + thumb +
      '<span class="tx"><span class="ti" lang="pt-BR">' + esc(c.nome) + '</span>' +
      '<span class="me">' + esc(meta(c)) + (view === 'l' ? ' · ' + esc(areaLabel(c.esp)) : '') + '</span></span>' +
      '<span class="rt"><span class="ty">' + esc(typeLabel(c.tipo)) + '</span><span class="hr">' + esc(hh(c.horas)) + '</span></span>';
    return c.img
      ? '<a class="it" href="/' + esc(c.img) + '" data-i="' + i + '">' + inner + '</a>'
      : '<button type="button" class="it" data-i="' + i + '">' + inner + '</button>';
  }

  function render() {
    var F = filtered();
    $('cnt').textContent = fmt(ui.count, { n: F.length, total: D.length });
    $('clr').hidden = !(area || $('tp').value || $('q').value);
    Array.prototype.forEach.call(doc.querySelectorAll('.ar'), function (b) { b.setAttribute('aria-pressed', String(b.dataset.e === area)); });
    if (!F.length) { shown = []; out.innerHTML = '<p class="none">' + esc(ui.none) + '</p>'; return; }
    if (view === 'l') {
      shown = F;
      out.innerHTML = '<section class="grp" aria-labelledby="g-all"><div class="gh"><h3 id="g-all">' + esc(ui.all_docs) + '</h3></div>' + F.map(item).join('') + '</section>';
      return;
    }
    var g = {};
    F.forEach(function (c) { var k = area === ICK ? ICK : c.esp; (g[k] = g[k] || []).push(c); });
    var order = Object.keys(g).sort(function (a, b) { return hours(g[b]) - hours(g[a]); });
    shown = [];
    out.innerHTML = order.map(function (e, n) {
      shown = shown.concat(g[e]);
      var len = g[e].length, name = e === ICK ? ui.ic_area : areaLabel(e);
      return '<section class="grp" aria-labelledby="g' + n + '"><div class="gh"><h3 id="g' + n + '">' + esc(name) + '</h3><small>' +
        len + ' ' + esc(len > 1 ? ui.doc_many : ui.doc_one) + ' · ' + hh(hours(g[e])) + '</small></div>' + g[e].map(item).join('') + '</section>';
    }).join('');
  }

  function areas() {
    var g = {};
    D.forEach(function (c) { if (c.tipo === ICT) return; var o = g[c.esp] = g[c.esp] || { n: 0, h: 0 }; o.n++; o.h += c.horas || 0; });
    var E = Object.keys(g).map(function (k) { return [k, g[k]]; }).sort(function (a, b) { return b[1].h - a[1].h; });
    var mx = E.length ? E[0][1].h : 1;
    var I = D.filter(function (c) { return c.tipo === ICT; });
    var html = I.length
      ? '<button type="button" class="ar ic" data-e="' + ICK + '" aria-pressed="false"><span class="nm">' + esc(ui.ic_area) + '</span><span class="st">' + I.length + ' · ' + hh(hours(I)) + '</span><span class="tr" aria-hidden="true"><i style="width:100%"></i></span></button>'
      : '';
    html += E.map(function (x) {
      return '<button type="button" class="ar" data-e="' + esc(x[0]) + '" aria-pressed="false"><span class="nm">' + esc(areaLabel(x[0])) + '</span><span class="st">' + x[1].n + ' · ' + hh(x[1].h) + '</span><span class="tr" aria-hidden="true"><i style="width:' + Math.max(1.5, x[1].h / mx * 100).toFixed(1) + '%"></i></span></button>';
    }).join('');
    $('areas').innerHTML = html;
  }

  function openC(i) {
    var c = D[i];
    cur = shown.indexOf(c);
    $('dT').textContent = c.nome;
    $('dT').setAttribute('lang', 'pt-BR');
    $('dM').textContent = [typeLabel(c.tipo), areaLabel(c.esp), fd(c.data), hh(c.horas), meta(c)].filter(Boolean).join(' · ');
    var img = $('dI'), note = $('dN');
    img.hidden = !c.img; note.hidden = !!c.img;
    if (c.img) { img.src = '/' + c.img; img.alt = fmt(ui.doc_alt, { name: c.nome }); }
    else { img.removeAttribute('src'); img.alt = ''; note.textContent = fmt(ui.ic_notice, { date: fd(c.disponivel) }); }
    var multi = shown.length > 1;
    $('pv').hidden = !multi; $('nx').hidden = !multi;
    if (!dlg.open) dlg.showModal();
    track(c);
  }
  function step(d) {
    if (shown.length < 2) return;
    cur = (cur + d + shown.length) % shown.length;
    openC(D.indexOf(shown[cur]));
  }

  out.addEventListener('click', function (e) {
    var a = e.target.closest('.it');
    if (!a || !hasDialog) return;
    e.preventDefault();
    openC(+a.dataset.i);
  });
  $('areas').addEventListener('click', function (e) {
    var b = e.target.closest('.ar');
    if (!b) return;
    area = area === b.dataset.e ? '' : b.dataset.e;
    render();
    out.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' });
  });
  $('q').addEventListener('input', render);
  $('tp').addEventListener('change', render);
  $('so').addEventListener('change', render);
  $('clr').addEventListener('click', function () { area = ''; $('q').value = ''; $('tp').value = ''; render(); $('q').focus(); });
  function setView(v) {
    view = v;
    $('vG').setAttribute('aria-pressed', String(v === 'g'));
    $('vL').setAttribute('aria-pressed', String(v === 'l'));
    render();
  }
  $('vG').addEventListener('click', function () { setView('g'); });
  $('vL').addEventListener('click', function () { setView('l'); });
  $('cl').addEventListener('click', function () { dlg.close(); });
  $('pv').addEventListener('click', function () { step(-1); });
  $('nx').addEventListener('click', function () { step(1); });
  dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });
  doc.addEventListener('keydown', function (e) {
    if (!dlg.open) return;
    if (e.key === 'ArrowLeft') step(-1);
    if (e.key === 'ArrowRight') step(1);
  });

  /* Botões "ver documento" dos projetos abrem a mesma janela */
  doc.addEventListener('click', function (e) {
    var a = e.target.closest('[data-open-cert]');
    if (!a || !D.length || !hasDialog) return;
    var src = a.getAttribute('data-open-cert');
    for (var k = 0; k < D.length; k++) {
      if (D[k].img === src) {
        e.preventDefault();
        shown = D.filter(function (c) { return c.tipo === ICT; }).sort(function (x, y) { return y.data.localeCompare(x.data); });
        openC(k);
        return;
      }
    }
  });

  fetch(out.getAttribute('data-src') || '/certs.json')
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (data) {
      D = data;
      D.forEach(function (c) {
        c._q = norm([c.nome, c.inst, inst(c), c.esp, areaLabel(c.esp), c.tipo, typeLabel(c.tipo), c.orient].join(' '));
      });
      var types = [];
      D.forEach(function (c) { if (types.indexOf(c.tipo) < 0) types.push(c.tipo); });
      types.sort(function (a, b) { return collator.compare(typeLabel(a), typeLabel(b)); }).forEach(function (t) {
        var o = doc.createElement('option'); o.value = t; o.textContent = typeLabel(t); $('tp').appendChild(o);
      });
      areas();
      render();
    })
    .catch(function () { out.innerHTML = '<p class="none">' + esc(ui.error) + '</p>'; });
})();
