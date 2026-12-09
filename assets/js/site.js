/* Comportamento geral do site: abas (Perfil, Certificados, Currículo), submenu do Perfil,
   seletor de idioma, currículo exibido na página e cópia do e-mail. */
(function () {
  'use strict';
  var doc = document, root = doc.documentElement;
  var PATHS = { 'pt-BR': '/', 'es': '/es/', 'en': '/en/' };
  var TABS = ['perfil', 'certificados', 'curriculo'];
  var SUBS = ['formacao', 'experiencia', 'competencias', 'projetos'];
  var cur = root.getAttribute('data-lang') || 'pt-BR';
  var $ = function (s, c) { return (c || doc).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || doc).querySelectorAll(s)); };
  var data = {};
  try { data = JSON.parse(doc.getElementById('site-data').textContent); } catch (e) {}
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function read(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function track(path, title) {
    try { if (window.goatcounter && window.goatcounter.count) window.goatcounter.count({ path: path, title: title || path, event: true }); } catch (e) {}
  }

  /* Altura do cabeçalho fixo (sem a linha que some ao rolar no celular) */
  var header = $('.site-header'), hdr = $('.hdr'), subIn = $('.subnav-in');
  function stuck(tab) {
    var top = parseFloat(getComputedStyle(header).top) || 0;
    var h = hdr.offsetHeight + top + 1;
    if ((tab || root.getAttribute('data-tab')) === 'perfil' && subIn) h += subIn.offsetHeight + 1;
    return Math.max(0, Math.round(h));
  }
  function syncStick() { root.style.setProperty('--stick', stuck() + 'px'); }
  function onScroll() {
    header.classList.toggle('scrolled', window.scrollY > 4);
    markSub();
  }

  /* Abas */
  var current = null;
  function tabFor(id) {
    if (TABS.indexOf(id) >= 0) return id;
    var el = id ? doc.getElementById(id) : null;
    var panel = el ? el.closest('[data-panel]') : null;
    return panel ? panel.getAttribute('data-panel') : 'perfil';
  }
  function setTab(tab) {
    var changed = tab !== current;
    root.setAttribute('data-tab', tab);
    $$('.tabs [data-tab-link]').forEach(function (a) {
      if (a.getAttribute('data-tab-link') === tab) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
    if (data.titles && data.titles[tab]) doc.title = data.titles[tab];
    if (changed && current !== null) track('aba/' + tab, 'Aba: ' + tab);
    current = tab;
    if (tab === 'curriculo') cvShow(cvLang, changed);
    syncStick();
    markSub();
  }
  function goTo(id, smooth) {
    var el = doc.getElementById(id);
    if (!el) return;
    var y = el.getBoundingClientRect().top + window.scrollY - stuck(current) - 10;
    window.scrollTo({ top: Math.max(0, y), behavior: smooth && !reduced ? 'smooth' : 'auto' });
  }
  function focusOn(el) {
    if (!el) return;
    if (!el.hasAttribute('tabindex')) el.setAttribute('tabindex', '-1');
    try { el.focus({ preventScroll: true }); } catch (e) { el.focus(); }
  }
  function route(smooth, fromClick) {
    var id = decodeURIComponent(location.hash.slice(1));
    var tab = tabFor(id || 'perfil');
    var first = current === null;
    var changed = !first && tab !== current;
    setTab(tab);
    if (id && TABS.indexOf(id) < 0 && doc.getElementById(id)) {
      requestAnimationFrame(function () { goTo(id, smooth); });
      if (fromClick) focusOn(doc.querySelector('#' + id + ' h2, #' + id + ' h3'));
    } else if (!first && (changed || TABS.indexOf(id) >= 0)) {
      window.scrollTo({ top: 0, behavior: smooth && !changed && !reduced ? 'smooth' : 'auto' });
      if (fromClick && changed) focusOn(doc.querySelector('[data-panel="' + tab + '"] h1'));
    }
  }
  doc.addEventListener('click', function (e) {
    var a = e.target.closest('a[href^="#"]');
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var id = a.getAttribute('href').slice(1);
    if (!id || a.classList.contains('skip')) return;
    var el = doc.getElementById(id);
    if (!el || (TABS.indexOf(id) < 0 && !el.closest('[data-panel]'))) return;
    e.preventDefault();
    var isTab = TABS.indexOf(id) >= 0;
    if (location.hash !== '#' + id) history[isTab ? 'pushState' : 'replaceState'](null, '', '#' + id);
    route(true, true);
  });
  window.addEventListener('popstate', function () { route(false); });

  /* Submenu do Perfil: marca a parte que está na tela */
  var subLinks = $$('.subnav-in a');
  function markSub() {
    if (current !== 'perfil' || !subLinks.length) return;
    var line = stuck('perfil') + 60, on = null;
    SUBS.forEach(function (id) { var el = doc.getElementById(id); if (el && el.getBoundingClientRect().top <= line) on = id; });
    if (window.innerHeight + window.scrollY >= doc.documentElement.scrollHeight - 4) on = SUBS[SUBS.length - 1];
    subLinks.forEach(function (a) {
      if (a.getAttribute('href') === '#' + on) a.setAttribute('aria-current', 'location');
      else a.removeAttribute('aria-current');
    });
  }

  /* Currículo exibido na página, com troca de idioma */
  var cvView = $('#cv-view'), cvLang = cvView ? cvView.getAttribute('data-default') : cur, frames = {};
  function cvShow(code, count) {
    if (!cvView || !data.cv || !data.cv[code]) return;
    cvLang = code;
    $$('[data-cv-lang]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-cv-lang') === code)); });
    var f = frames[code];
    if (!f) {
      /* O quadro novo só aparece depois de carregado; até lá fica o anterior */
      f = doc.createElement('iframe');
      f.className = 'cv-frame';
      f.title = data.cv[code].title;
      f.setAttribute('lang', code);
      f.hidden = true;
      f.addEventListener('load', function () {
        f.dataset.ready = '1';
        cvView.classList.add('ready');
        if (cvLang === code) swap(code);
      });
      f.src = data.cv[code].src;
      cvView.appendChild(f);
      frames[code] = f;
    } else if (f.dataset.ready) {
      swap(code);
    }
    if (count) track('curriculo/' + code + '/ver', 'Currículo visto: ' + code);
  }
  function swap(code) {
    Object.keys(frames).forEach(function (k) { frames[k].hidden = k !== code; });
    requestAnimationFrame(function () { fit(frames[code]); });
  }
  function fit(f) {
    try {
      var sheet = f.contentDocument && f.contentDocument.querySelector('.sheet');
      if (sheet && sheet.offsetHeight) f.style.height = Math.ceil(sheet.getBoundingClientRect().height) + 'px';
    } catch (e) {}
  }
  window.addEventListener('message', function (e) {
    if (e.origin !== location.origin || !e.data || !e.data.cvHeight) return;
    Object.keys(frames).forEach(function (k) { if (frames[k].contentWindow === e.source) frames[k].style.height = e.data.cvHeight + 'px'; });
  });
  $$('[data-cv-lang]').forEach(function (b) {
    b.addEventListener('click', function () { var code = b.getAttribute('data-cv-lang'); if (code !== cvLang) cvShow(code, true); });
  });

  /* Seletor de idioma do site */
  var langBtn = $('#lang-btn'), langMenu = $('#lang-menu'), autoBtn = $('[data-lang-auto]');
  function detect() {
    var list = (navigator.languages && navigator.languages.length) ? navigator.languages : [navigator.language || ''];
    for (var i = 0; i < list.length; i++) {
      var l = String(list[i] || '').toLowerCase();
      if (l.indexOf('pt') === 0) return 'pt-BR';
      if (l.indexOf('es') === 0) return 'es';
      if (l.indexOf('en') === 0) return 'en';
    }
    return 'pt-BR';
  }
  function setLangMenu(open) {
    if (!langBtn || !langMenu) return;
    langMenu.hidden = !open;
    langBtn.setAttribute('aria-expanded', String(open));
  }
  function syncAuto() {
    var p = read('lang-pref');
    if (autoBtn) autoBtn.setAttribute('aria-pressed', String(!p || p === 'auto'));
  }
  if (langBtn && langMenu) {
    syncAuto();
    langBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      var open = langMenu.hidden;
      setLangMenu(open);
      if (open) { var first = $('[aria-current="true"]', langMenu) || $('a', langMenu); if (first) first.focus(); }
    });
    $$('[data-set-lang]', langMenu).forEach(function (a) {
      a.addEventListener('click', function (e) {
        var code = a.getAttribute('data-set-lang');
        e.preventDefault();
        store('lang-pref', code);
        track('idioma/' + code, 'Idioma escolhido: ' + code);
        if (code === cur) { setLangMenu(false); syncAuto(); return; }
        location.href = PATHS[code] + location.hash;
      });
    });
    if (autoBtn) autoBtn.addEventListener('click', function () {
      store('lang-pref', 'auto');
      var target = detect();
      syncAuto();
      if (target !== cur) location.href = PATHS[target] + location.hash;
      else setLangMenu(false);
    });
    doc.addEventListener('click', function (e) { if (!langMenu.hidden && !e.target.closest('.lang')) setLangMenu(false); });
    langMenu.addEventListener('keydown', function (e) {
      var items = $$('a,button', langMenu), i = items.indexOf(doc.activeElement);
      if (e.key === 'ArrowDown') { e.preventDefault(); items[(i + 1) % items.length].focus(); }
      if (e.key === 'ArrowUp') { e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); }
    });
    doc.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !langMenu.hidden) { setLangMenu(false); langBtn.focus(); }
    });
  }

  /* Copiar e-mail */
  $$('[data-copy]').forEach(function (b) {
    var out = b.parentNode.querySelector('.copied');
    function done(ok) {
      if (!out) return;
      out.textContent = ok ? (data.copied || 'OK') : (data.copy_fail || '');
      clearTimeout(b._t);
      b._t = setTimeout(function () { out.textContent = ''; }, 3500);
    }
    function fallback(text) {
      var ta = doc.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.opacity = '0';
      doc.body.appendChild(ta); ta.select();
      var ok = false;
      try { ok = doc.execCommand('copy'); } catch (e) {}
      doc.body.removeChild(ta);
      done(ok);
    }
    b.addEventListener('click', function () {
      var text = b.getAttribute('data-copy');
      if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(function () { done(true); }, function () { fallback(text); });
      else fallback(text);
      track('contato/copiar-email', 'Copiou o e-mail');
    });
  });

  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', function () { syncStick(); markSub(); });
  route(false);
  onScroll();
})();
