/* Comportamento geral do site: cabeçalho, menu móvel, seletor de idioma,
   janela do currículo, cópia do e-mail, destaque da seção atual e animação de entrada. */
(function () {
  'use strict';
  var doc = document, root = doc.documentElement, body = doc.body;
  var PATHS = { 'pt-BR': '/', 'es': '/es/', 'en': '/en/' };
  var cur = root.getAttribute('data-lang') || 'pt-BR';
  var $ = function (s, c) { return (c || doc).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || doc).querySelectorAll(s)); };

  function store(k, v) { try { if (v == null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) {} }
  function read(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function track(path, title) {
    try { if (window.goatcounter && window.goatcounter.count) window.goatcounter.count({ path: path, title: title || path, event: true }); } catch (e) {}
  }

  /* Cabeçalho com sombra depois de rolar */
  var header = $('.site-header');
  function onScroll() { if (header) header.classList.toggle('scrolled', window.scrollY > 8); }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  /* Menu móvel */
  var menuBtn = $('.menu-btn'), nav = $('#main-nav');
  function setMenu(open) {
    if (!menuBtn) return;
    body.classList.toggle('nav-open', open);
    menuBtn.setAttribute('aria-expanded', String(open));
    menuBtn.setAttribute('aria-label', open ? menuBtn.dataset.labelClose : menuBtn.dataset.labelOpen);
  }
  if (menuBtn && nav) {
    menuBtn.addEventListener('click', function () { setMenu(!body.classList.contains('nav-open')); });
    nav.addEventListener('click', function (e) { if (e.target.closest('a')) setMenu(false); });
    doc.addEventListener('click', function (e) {
      if (body.classList.contains('nav-open') && !e.target.closest('#main-nav') && !e.target.closest('.menu-btn')) setMenu(false);
    });
    window.addEventListener('resize', function () { if (window.innerWidth > 1080) setMenu(false); });
  }

  /* Seletor de idioma */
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
        store('lang-pref', code);
        track('idioma/' + code, 'Idioma escolhido: ' + code);
        if (code === cur) { e.preventDefault(); setLangMenu(false); syncAuto(); return; }
        e.preventDefault();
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
  }
  doc.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    if (langMenu && !langMenu.hidden) { setLangMenu(false); langBtn.focus(); }
    if (body.classList.contains('nav-open')) { setMenu(false); menuBtn.focus(); }
  });

  /* Janela do currículo (sem suporte a <dialog>, o link leva à seção de contato) */
  var cvDlg = $('#cv-dlg');
  if (cvDlg && typeof cvDlg.showModal === 'function') {
    $$('[data-open-cv]').forEach(function (a) {
      a.addEventListener('click', function (e) { e.preventDefault(); setMenu(false); cvDlg.showModal(); track('curriculo/janela', 'Abriu a janela do currículo'); });
    });
    $$('[data-close]', cvDlg).forEach(function (b) { b.addEventListener('click', function () { cvDlg.close(); }); });
    cvDlg.addEventListener('click', function (e) { if (e.target === cvDlg) cvDlg.close(); });
  }
  $$('[data-cv-view],[data-cv-download]').forEach(function (a) {
    a.addEventListener('click', function () {
      var v = a.hasAttribute('data-cv-view'), code = a.getAttribute(v ? 'data-cv-view' : 'data-cv-download');
      track('curriculo/' + code + '/' + (v ? 'visualizar' : 'baixar'), 'Currículo ' + code + (v ? ' (visualizado)' : ' (baixado)'));
    });
  });

  /* Copiar e-mail */
  $$('[data-copy]').forEach(function (b) {
    var out = b.parentNode.querySelector('.copied'), ui = {};
    try { ui = JSON.parse(doc.getElementById('i18n-ui').textContent); } catch (e) {}
    function done(ok) {
      if (!out) return;
      out.textContent = ok ? (ui.copied || 'OK') : (ui.copy_fail || '');
      clearTimeout(b._t); b._t = setTimeout(function () { out.textContent = ''; }, 3500);
    }
    function fallback(text) {
      var ta = doc.createElement('textarea'); ta.value = text; ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.opacity = '0'; body.appendChild(ta); ta.select();
      var ok = false; try { ok = doc.execCommand('copy'); } catch (e) {}
      body.removeChild(ta); done(ok);
    }
    b.addEventListener('click', function () {
      var text = b.getAttribute('data-copy');
      if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(function () { done(true); }, function () { fallback(text); });
      else fallback(text);
      track('contato/copiar-email', 'Copiou o e-mail');
    });
  });

  /* Seção atual destacada no menu */
  var links = $$('.nav-list a[href^="#"]');
  if ('IntersectionObserver' in window && links.length) {
    var map = {};
    links.forEach(function (a) { var s = doc.getElementById(a.getAttribute('href').slice(1)); if (s) map[s.id] = a; });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        links.forEach(function (a) { a.removeAttribute('aria-current'); });
        var a = map[en.target.id]; if (a) a.setAttribute('aria-current', 'location');
      });
    }, { rootMargin: '-45% 0px -50% 0px' });
    Object.keys(map).forEach(function (id) { io.observe(doc.getElementById(id)); });
  }

  /* Entrada suave dos blocos */
  var rev = $$('.reveal');
  if ('IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    var ro = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add('in'); ro.unobserve(en.target); } });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.05 });
    rev.forEach(function (el) { ro.observe(el); });
  } else {
    rev.forEach(function (el) { el.classList.add('in'); });
  }
  window.addEventListener('beforeprint', function () { rev.forEach(function (el) { el.classList.add('in'); }); });
})();
