#!/usr/bin/env python3
"""Testes automáticos do site: idiomas, troca manual e automática, conteúdo que não pode
ser traduzido, certificados, currículos em PDF, links, responsividade, erros de console,
SEO e acessibilidade.

Uso (na pasta do projeto, depois de rodar tools/build.py --all):
  python tools/test_site.py
  python tools/test_site.py --shots /tmp/capturas --axe /caminho/axe.min.js

Requisitos: Playwright com Chromium e PyMuPDF. O teste de acessibilidade usa o axe-core
(npm i axe-core) e só roda quando --axe é informado.
"""
import argparse
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402

ROOT = build.ROOT
RESULTS = []
CONSOLE = []
GC_STUB = 'window.__gc=window.__gc||[];window.goatcounter={count:function(o){window.__gc.push(o)}};'
BOT_UAS = {
    'Googlebot': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)',
    'LinkedInBot': 'LinkedInBot/1.0 (compatible; Mozilla/5.0; Apache-HttpClient +http://www.linkedin.com)',
}
PROFS = ['Prof. Dr. Paulo Junges', 'Prof. Me. Julio Cesar Bizarreta Ortega', 'Profa. Dra. Adriana Zemiani Challiol']


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok), detail))
    print(('  ok    ' if ok else '  FALHA ') + name + (f'  [{detail}]' if detail else ''))


def section(title):
    print('\n' + title)


def get(url):
    with urllib.request.urlopen(url) as r:
        return r.status, r.headers.get('Content-Type', ''), r.read()


def path_of(url, base):
    return url.replace(base, '').split('#')[0].split('?')[0] or '/'


def strip_tags(html):
    html = re.sub(r'<script\b.*?</script>', ' ', html, flags=re.S)
    html = re.sub(r'<style\b.*?</style>', ' ', html, flags=re.S)
    text = re.sub(r'<[^>]+>', ' ', html)
    return re.sub(r'\s+', ' ', text.replace('&amp;', '&').replace('&#39;', "'").replace('&quot;', '"'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shots', default='', help='pasta para salvar capturas de tela')
    ap.add_argument('--axe', default='', help='caminho do axe.min.js para o teste de acessibilidade')
    a = ap.parse_args()
    shots = Path(a.shots) if a.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright
    import pymupdf

    common, texts, certs = build.load()
    langs = {l['code']: l for l in common['languages']}
    srv, base = build.serve()

    with sync_playwright() as p:
        browser = p.chromium.launch()

        def new_ctx(locale='pt-BR', w=1280, h=900, ua=None, **kw):
            opts = dict(locale=locale, viewport={'width': w, 'height': h}, reduced_motion='reduce', **kw)
            if ua:
                opts['user_agent'] = ua
            ctx = browser.new_context(**opts)
            ctx.route(re.compile(r'.*gc\.zgo\.at.*'), lambda route: route.fulfill(status=200, content_type='application/javascript', body=GC_STUB))
            return ctx

        def watch(pg, label):
            pg.on('console', lambda m: CONSOLE.append((label, m.type, m.text)) if m.type in ('error', 'warning') else None)
            pg.on('pageerror', lambda e: CONSOLE.append((label, 'pageerror', str(e))))
            return pg

        def open_page(ctx, path, label=None, wait_certs=False):
            pg = watch(ctx.new_page(), label or path)
            pg.goto(base + path, wait_until='load')
            time.sleep(0.25)
            pg.wait_for_load_state('load')
            if wait_certs:
                pg.wait_for_function("document.querySelectorAll('#out .it').length>0", timeout=10000)
            return pg

        # 1. Idioma automático
        section('1. Idioma automático (primeira visita, sem escolha guardada)')
        cases = [('pt-BR', '/', '/'), ('pt-PT', '/', '/'), ('es-ES', '/', '/es/'), ('es-MX', '/', '/es/'),
                 ('es-AR', '/', '/es/'), ('en-US', '/', '/en/'), ('en-GB', '/', '/en/'), ('fr-FR', '/', '/'),
                 ('de-DE', '/', '/'), ('ja-JP', '/', '/'), ('pt-BR', '/en/', '/en/'), ('en-US', '/es/', '/es/')]
        for loc, start, expect in cases:
            ctx = new_ctx(locale=loc)
            pg = open_page(ctx, start, f'auto {loc}')
            got = path_of(pg.url, base)
            lang = pg.evaluate('document.documentElement.lang')
            check(f'navegador {loc} abrindo {start} fica em {expect}', got == expect, f'{got}, lang={lang}')
            ctx.close()
        for name, ua in BOT_UAS.items():
            ctx = new_ctx(locale='en-US', ua=ua)
            pg = open_page(ctx, '/', name)
            check(f'{name} não é redirecionado (indexa cada idioma)', path_of(pg.url, base) == '/', path_of(pg.url, base))
            ctx.close()

        # 2. Troca manual, persistência e retorno ao automático
        section('2. Troca manual, persistência e volta ao automático')
        ctx = new_ctx(locale='pt-BR')
        pg = open_page(ctx, '/', 'manual')
        pg.click('#lang-btn')
        check('menu de idiomas abre', pg.is_visible('#lang-menu') and pg.get_attribute('#lang-btn', 'aria-expanded') == 'true')
        names = pg.eval_on_selector_all('#lang-menu [data-set-lang]', 'els=>els.map(e=>e.textContent.trim())')
        check('menu mostra os nomes dos idiomas', names == ['PTPortuguês', 'ESEspañol', 'ENEnglish'], str(names))
        check('“Automático” marcado quando não há escolha guardada', pg.get_attribute('[data-lang-auto]', 'aria-pressed') == 'true')
        pg.click('#lang-menu [data-set-lang="en"]')
        pg.wait_for_url(base + '/en/')
        check('escolher English leva para /en/', path_of(pg.url, base) == '/en/')
        check('escolha guardada (lang-pref=en)', pg.evaluate("localStorage.getItem('lang-pref')") == 'en')
        pg.goto(base + '/', wait_until='load'); time.sleep(0.3)
        check('nova visita à página principal abre em inglês', path_of(pg.url, base) == '/en/', path_of(pg.url, base))
        pg.goto(base + '/es/', wait_until='load'); time.sleep(0.3)
        check('link para /es/ respeita a escolha manual (vai para /en/)', path_of(pg.url, base) == '/en/', path_of(pg.url, base))
        pg.click('#lang-btn')
        check('“Automatic” desmarcado com escolha manual', pg.get_attribute('[data-lang-auto]', 'aria-pressed') == 'false')
        pg.click('#lang-menu [data-set-lang="es"]')
        pg.wait_for_url(base + '/es/')
        check('trocar para Español leva para /es/ e guarda es', path_of(pg.url, base) == '/es/' and pg.evaluate("localStorage.getItem('lang-pref')") == 'es')
        pg.click('#lang-btn')
        pg.click('[data-lang-auto]')
        pg.wait_for_url(base + '/')
        check('“Automático” volta ao idioma do navegador (pt-BR → /)', path_of(pg.url, base) == '/')
        check('preferência volta para auto', pg.evaluate("localStorage.getItem('lang-pref')") == 'auto')
        pg.goto(base + '/', wait_until='load'); time.sleep(0.3)
        check('em modo automático a página principal fica em português', path_of(pg.url, base) == '/')
        pg.goto(base + '/en/', wait_until='load'); time.sleep(0.3)
        check('em modo automático um link direto para /en/ é respeitado', path_of(pg.url, base) == '/en/')
        pg.goto(base + '/es/#projetos', wait_until='load'); time.sleep(0.2)
        pg.click('#lang-btn'); pg.click('#lang-menu [data-set-lang="pt-BR"]'); pg.wait_for_url(re.compile(r'.*/#projetos$'))
        check('a troca de idioma mantém a seção atual (#projetos)', pg.url.endswith('/#projetos'), pg.url.replace(base, ''))
        pg.click('#lang-btn')
        pg.keyboard.press('ArrowDown')
        focused = pg.evaluate('document.activeElement.textContent.trim()')
        pg.keyboard.press('Escape')
        check('menu de idiomas funciona pelo teclado (setas e Esc)', pg.is_hidden('#lang-menu') and pg.evaluate("document.activeElement.id") == 'lang-btn', focused)
        ctx.close()

        # 3. Conteúdo: o que é traduzido e o que não pode ser
        section('3. Conteúdo traduzido e nomes que não se traduzem')
        keep = [common['institution'], 'UNILA', 'Laboratórios da UNILA', 'ABNT', 'DNIT 133/2025-ME', 'B-WIM',
                common['tcc_title'], common['email'], common['linkedin_label'], 'PID4204-2025', 'PID3858-2024', 'PID3329-2023',
                'Foz do Iguaçu', 'Engenharia Civil de Infraestrutura'] + PROFS + [pr['title'] for pr in common['projects']]
        expect = {
            'pt-BR': ['Perfil profissional', 'Formação acadêmica', 'Competências técnicas', 'Projetos e pesquisa', 'Certificados e formação complementar', 'Contato', 'Disponível para oportunidades', 'Atividades técnicas desenvolvidas'],
            'es': ['Perfil profesional', 'Formación académica', 'Competencias técnicas', 'Proyectos e investigación', 'Certificados y formación complementaria', 'Contacto', 'Ingeniería Civil de Infraestructura', 'Actividades técnicas desarrolladas'],
            'en': ['Professional profile', 'Education', 'Technical skills', 'Projects and research', 'Certificates and continuing education', 'Contact', 'Civil Infrastructure Engineering', 'Technical activities'],
        }
        forbidden_site = ['JRO', 'esporádic', 'esporadic', '20 horas semanais', '20 h semanais', '20 horas semanales', '20 hours/week',
                          'Relatório final entregue', 'CREA-PR', 'registro no CREA', 'engenheiro registrado']
        for code, lang in langs.items():
            st, ct, body = get(base + lang['path'])
            html = body.decode('utf-8')
            text = strip_tags(html)
            check(f'{code}: página responde 200 com HTML', st == 200 and 'text/html' in ct)
            check(f'{code}: <html lang> correto', f'<html lang="{code}"' in html)
            miss = [k for k in keep if k not in text] + [u for u in [common['linkedin_url'], 'mailto:' + common['email'], 'tel:' + common['phone_e164']] if u not in html]
            check(f'{code}: nomes, instituições, siglas, títulos oficiais e contatos sem tradução', not miss, ', '.join(miss)[:200])
            miss = [k for k in expect[code] if k not in text]
            check(f'{code}: textos da interface no idioma certo', not miss, ', '.join(miss))
            bad = [k for k in forbidden_site if k.lower() in html.lower()]
            check(f'{code}: sem nome da empresa do estágio, sem “20 h semanais” e sem registro profissional', not bad, ', '.join(bad))
            title = re.search(r'<title>(.*?)</title>', html, re.S).group(1)
            desc = re.search(r'<meta name="description" content="([^"]*)"', html).group(1)
            check(f'{code}: título ({len(title)} car.) e descrição ({len(desc)} car.) com tamanho adequado', 30 <= len(title) <= 90 and 110 <= len(desc) <= 200)
            canon = re.search(r'<link rel="canonical" href="([^"]+)"', html).group(1)
            check(f'{code}: canonical', canon == common['site_url'] + lang['path'], canon)
            hl = re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)"', html)
            check(f'{code}: hreflang pt-BR, es, en e x-default', sorted(h for h, _ in hl) == sorted(['pt-BR', 'es', 'en', 'x-default']), str(hl))
            og = dict(re.findall(r'<meta property="(og:[a-z:_]+)" content="([^"]*)"', html))
            img = og.get('og:image', '').replace(common['site_url'], base)
            st_img = get(img)[0] if img.startswith(base) else 0
            check(f'{code}: Open Graph completo e imagem existe', all(k in og for k in ['og:title', 'og:description', 'og:url', 'og:image', 'og:locale']) and st_img == 200, og.get('og:locale'))
            ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))
            check(f'{code}: dados estruturados (ProfilePage + Person)', ld.get('@type') == 'ProfilePage' and ld['mainEntity']['@type'] == 'Person' and ld['inLanguage'] == code)
            check(f'{code}: um único h1', len(re.findall(r'<h1\b', html)) == 1)

        # 4. Certificados (lista dinâmica)
        section('4. Certificados: filtros, busca, ordenação e visualização')
        n = len(certs)
        n_ic = sum(1 for c in certs if c['tipo'] == build.IC_TYPE)
        n_areas = len({c['esp'] for c in certs if c['tipo'] != build.IC_TYPE})
        for code, lang in langs.items():
            ui = texts[code]['ui']
            ctx = new_ctx(locale=code if code != 'pt-BR' else 'pt-BR')
            pg = open_page(ctx, lang['path'], f'certs {code}', wait_certs=True)
            check(f'{code}: lista mostra todos os {n} documentos', pg.locator('#out .it').count() == n and pg.text_content('#cnt') == build.fill(ui['count'], n=n, total=n), pg.text_content('#cnt'))
            check(f'{code}: {n_areas} áreas + iniciação científica', pg.locator('#areas .ar').count() == n_areas + 1)
            pg.click('#areas .ar.ic')
            check(f'{code}: filtro de iniciação científica mostra {n_ic}', pg.locator('#out .it').count() == n_ic and pg.get_attribute('#areas .ar.ic', 'aria-pressed') == 'true')
            clr = pg.text_content('#clr').strip()
            check(f'{code}: botão limpar filtros visível e com texto certo', pg.is_visible('#clr') and clr == ui['clear'], clr)
            meta = pg.eval_on_selector_all('#out .it .me', 'els=>els.map(e=>e.textContent)')
            check(f'{code}: orientadores com título e período nas iniciações', all(any(pf in m for m in meta) for pf in PROFS) and all(re.search(r'\(\S.*\S\)$', m) for m in meta), meta[0][:90])
            pg.click('#clr')
            pg.fill('#q', 'qgis')
            check(f'{code}: busca sem distinguir maiúsculas encontra “Noções Básicas de QGIS”', pg.locator('#out .it').count() == 1 and 'Noções Básicas de QGIS' in pg.text_content('#out'))
            pg.fill('#q', 'geotecnia' if code == 'pt-BR' else ('geotecnia' if code == 'es' else 'geotechnics'))
            check(f'{code}: busca encontra pela área traduzida', pg.locator('#out .it').count() >= 11)
            pg.fill('#q', '')
            pg.select_option('#tp', 'PALESTRA')
            n_pal = sum(1 for c in certs if c['tipo'] == 'PALESTRA')
            check(f'{code}: filtro por tipo ({ui["types"]["PALESTRA"]}) mostra {n_pal}', pg.locator('#out .it').count() == n_pal)
            pg.select_option('#tp', '')
            pg.select_option('#so', 'horas:-1')
            first = pg.text_content('#out .it .ti')
            check(f'{code}: ordenar por carga horária', first.startswith('ITI') or first.startswith('IC'), first[:50])
            pg.select_option('#so', 'data:-1')
            pg.click('#vL')
            check(f'{code}: lista única', pg.locator('#out .grp').count() == 1 and pg.text_content('#out .gh h3') == ui['all_docs'])
            pg.click('#vG')
            check(f'{code}: agrupado por área', pg.locator('#out .grp').count() == n_areas)
            pg.click('#out a.it >> nth=0')
            pg.wait_for_function("document.getElementById('dlg').open && document.getElementById('dI').complete && document.getElementById('dI').naturalWidth>0")
            t1 = pg.text_content('#dT')
            check(f'{code}: clique abre o certificado na janela com a imagem', pg.evaluate("document.getElementById('dlg').open") and bool(t1))
            pg.click('#nx')
            t2 = pg.text_content('#dT')
            pg.keyboard.press('ArrowLeft')
            t3 = pg.text_content('#dT')
            check(f'{code}: navegação próximo/anterior (botões e setas)', t1 != t2 and t3 == t1)
            check(f'{code}: visita ao certificado é contada no GoatCounter', pg.evaluate("(window.__gc||[]).some(e=>e.event && /^certificado: /.test(e.path))"))
            pg.keyboard.press('Escape')
            check(f'{code}: Esc fecha a janela', not pg.evaluate("document.getElementById('dlg').open"))
            pg.click('#out button.it')
            note = pg.text_content('#dN')
            date = '1 Jan 2027' if code == 'en' else '01/01/2027'
            check(f'{code}: iniciação sem certificado mostra aviso com a data ({date})', pg.is_visible('#dN') and date in note and pg.is_hidden('#dI'), note)
            pg.keyboard.press('Escape')
            pg.click('[data-open-cert="c/c20.jpg"]')
            pg.wait_for_function("document.getElementById('dlg').open")
            check(f'{code}: botão do projeto abre a declaração na mesma janela', pg.get_attribute('#dI', 'src') == '/c/c20.jpg')
            pg.keyboard.press('Escape')
            if code != 'pt-BR':
                check(f'{code}: tipos traduzidos e títulos dos certificados no original', ui['types']['PALESTRA'] in pg.text_content('#out') and 'Introdução à Análise de Estabilidade de Taludes' in pg.text_content('#out'))
            ctx.close()

        # 5. Janela do currículo e PDFs
        section('5. Currículo em PDF')
        ctx = new_ctx(locale='pt-BR')
        pg = open_page(ctx, '/', 'cv')
        pg.click('.hdr-cv')
        check('botão Currículo abre a escolha de idioma', pg.evaluate("document.getElementById('cv-dlg').open") and pg.locator('#cv-dlg .cv-row').count() == 3)
        hrefs = pg.eval_on_selector_all('#cv-dlg a', 'els=>els.map(e=>[e.getAttribute("href"),e.hasAttribute("download"),e.getAttribute("target")])')
        check('cada idioma tem Visualizar (nova aba) e Baixar', len(hrefs) == 6 and sum(1 for h in hrefs if h[1]) == 3 and sum(1 for h in hrefs if h[2] == '_blank') == 3)
        with pg.expect_download() as dl:
            pg.click('#cv-dlg [data-cv-download="es"]')
        check('download do currículo em espanhol funciona', dl.value.suggested_filename == 'CV_Michael_Pacori_Arapa_ES.pdf', dl.value.suggested_filename)
        check('abrir/baixar currículo é contado no GoatCounter', pg.evaluate("(window.__gc||[]).some(e=>/curriculo\\/es\\/baixar/.test(e.path))"))
        ctx.close()
        mm = 72 / 25.4
        for code, lang in langs.items():
            st, ct, body = get(f'{base}/cv/{lang["cv_file"]}')
            check(f'{code}: {lang["cv_file"]} responde 200 como PDF', st == 200 and 'pdf' in ct, ct)
            d = pymupdf.open(stream=body, filetype='pdf')
            w, h = d[0].rect.width / mm, d[0].rect.height / mm
            check(f'{code}: A4 ({w:.0f} x {h:.0f} mm), {d.page_count} páginas', abs(w - 210) < 1 and abs(h - 297) < 1 and d.page_count == 2)
            txt = ''.join(pg_.get_text() for pg_ in d)
            check(f'{code}: texto selecionável', len(txt) > 2500 and common['email'] in txt and 'Michael Pacori Arapa' in txt)
            uris = {l.get('uri') for pg_ in d for l in pg_.get_links()}
            need = {f'mailto:{common["email"]}', f'tel:{common["phone_e164"]}', common['linkedin_url'], f'{common["site_url"]}{lang["path"]}#certificados'}
            check(f'{code}: links funcionando (e-mail, telefone, LinkedIn, certificados)', need <= uris, ', '.join(sorted(need - uris)))
            out = []
            for i, pg_ in enumerate(d):
                for b_ in pg_.get_text('blocks'):
                    if b_[4].strip() and (b_[0] < 0 or b_[2] > pg_.rect.width + 0.5 or b_[3] > pg_.rect.height - 5 * mm or b_[1] < 4 * mm):
                        out.append(f'p{i + 1}:{b_[4].strip()[:30]}')
            check(f'{code}: nada cortado nas bordas (margem mínima de 5 mm)', not out, '; '.join(out[:3]))
            side2 = [b_ for b_ in d[1].get_text('blocks') if b_[4].strip() and b_[0] < 70 * mm]
            check(f'{code}: coluna lateral inteira na página 1', not side2)
            body2 = [b_ for b_ in d[1].get_text('blocks') if b_[4].strip()]
            check(f'{code}: página 2 com conteúdo (sem página desnecessária)', len(body2) >= 5 and max(b_[3] for b_ in body2) > 90 * mm)
            fonts = {f[3] for pg_ in d for f in pg_.get_fonts()}
            check(f'{code}: fontes incorporadas', fonts and all('+' in f for f in fonts), ', '.join(sorted(fonts)))
            bad = [k for k in ['JRO', 'Junges', 'Bizarreta', 'Challiol', 'esporádic'] if k in txt]
            check(f'{code}: sem orientadores e sem nome da empresa no currículo', not bad, ', '.join(bad))
            check(f'{code}: mantém “20 horas semanais” equivalente no currículo', any(k in txt for k in ['20 horas semanais', '20 horas semanales', '20 hours/week']))
            titles = [pr['title'][:40] for pr in common['projects']]
            check(f'{code}: títulos oficiais dos projetos em português', all(t_.replace('\n', ' ') in txt.replace('\n', ' ') for t_ in titles))
            meta = d.metadata
            check(f'{code}: metadados do PDF (título e autor)', meta.get('author') == common['full_name'] and 'Michael Pacori Arapa' in meta.get('title', ''), meta.get('title'))
            if shots:
                for i in range(d.page_count):
                    d[i].get_pixmap(dpi=60).save(str(shots / f'cv-{code}-p{i + 1}.png'))

        # 6. Responsividade
        section('6. Responsividade (320 a 1920 px)')
        widths = [320, 360, 390, 414, 480, 640, 768, 820, 1024, 1080, 1180, 1280, 1366, 1440, 1920]
        js = '''() => {
          const h=document.querySelector('.hdr');
          const items=[...h.querySelectorAll('.brand,.main-nav,.hdr-actions')].filter(e=>getComputedStyle(e).display!=='none'&&getComputedStyle(e).position!=='fixed');
          let over=0; for(let i=1;i<items.length;i++){if(items[i].getBoundingClientRect().left<items[i-1].getBoundingClientRect().right-0.5)over++}
          const nav=[...document.querySelectorAll('.nav-list a')].filter(a=>a.offsetParent);
          for(let i=1;i<nav.length;i++){const a=nav[i-1].getBoundingClientRect(),b=nav[i].getBoundingClientRect();if(Math.abs(a.top-b.top)<2&&b.left<a.right-0.5)over++}
          const wide=[...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.right>innerWidth+1&&getComputedStyle(e).position!=='fixed'&&!e.closest('dialog')&&!e.closest('.hero::before')}).slice(0,3).map(e=>e.className||e.tagName);
          return {sw:document.documentElement.scrollWidth,iw:innerWidth,over,wide};
        }'''
        bad_all = []
        for code, lang in langs.items():
            ctx = new_ctx(locale=code)
            pg = open_page(ctx, lang['path'], f'resp {code}', wait_certs=True)
            for w in widths:
                pg.set_viewport_size({'width': w, 'height': 900})
                time.sleep(0.05)
                r = pg.evaluate(js)
                if r['sw'] > r['iw'] or r['over']:
                    bad_all.append(f'{code}@{w}: {r}')
                if shots and w in (360, 768, 1280):
                    pg.evaluate('window.scrollTo(0,0)')
                    pg.screenshot(path=str(shots / f'site-{code}-{w}.png'))
            ctx.close()
        check('sem rolagem horizontal nem sobreposição no cabeçalho em 15 larguras x 3 idiomas', not bad_all, '; '.join(bad_all[:4]))

        ctx = new_ctx(locale='pt-BR', w=390, h=844)
        pg = open_page(ctx, '/', 'mobile')
        check('390 px: botão de menu visível e navegação recolhida', pg.is_visible('.menu-btn') and pg.is_hidden('#main-nav'))
        pg.click('.menu-btn')
        check('390 px: menu abre', pg.is_visible('#main-nav') and pg.get_attribute('.menu-btn', 'aria-expanded') == 'true')
        pg.click('#main-nav a[href="#contato"]')
        time.sleep(0.2)
        check('390 px: clicar num item leva à seção e fecha o menu', pg.url.endswith('#contato') and pg.is_hidden('#main-nav'))
        pg.click('.menu-btn')
        pg.click('#main-nav .nav-cv a')
        check('390 px: item Currículo do menu abre a janela do currículo', pg.evaluate("document.getElementById('cv-dlg').open"))
        pg.keyboard.press('Escape')
        if shots:
            pg.click('.menu-btn'); pg.screenshot(path=str(shots / 'mobile-menu.png')); pg.click('.menu-btn')
        ctx.close()

        # 7. Links e recursos
        section('7. Links e recursos')
        broken, anchors, external = [], [], set()
        for code, lang in langs.items():
            ctx = new_ctx(locale=code)
            pg = open_page(ctx, lang['path'], f'links {code}', wait_certs=True)
            urls = pg.evaluate('''() => [...document.querySelectorAll('a[href],link[href],script[src],img[src]')].map(e=>e.getAttribute('href')||e.getAttribute('src'))''')
            ids = set(pg.evaluate("[...document.querySelectorAll('[id]')].map(e=>e.id)"))
            for u in set(urls):
                if u.startswith('#'):
                    if u != '#' and u[1:] not in ids:
                        anchors.append(f'{code}:{u}')
                elif u.startswith(('mailto:', 'tel:')) or u.startswith('https://www.linkedin.com') or 'gc.zgo.at' in u:
                    external.add(u.split('?')[0])
                elif u.startswith('http') and not u.startswith(common['site_url']):
                    external.add(u)
                else:
                    full = base + u.replace(common['site_url'], '') if not u.startswith('http') else u.replace(common['site_url'], base)
                    try:
                        st = get(full.split('#')[0])[0]
                    except Exception as e:  # noqa: BLE001
                        st = str(e)
                    if st != 200:
                        broken.append(f'{code}:{u} ({st})')
            ctx.close()
        check('todos os arquivos locais (CSS, JS, imagens, PDFs, certificados) respondem 200', not broken, '; '.join(broken[:5]))
        check('todas as âncoras internas apontam para seções existentes', not anchors, '; '.join(anchors[:5]))
        check('links externos com formato válido', all(re.match(r'^(mailto:[^@]+@[^@]+\.\w+|tel:\+\d{12,13}|https://www\.linkedin\.com/in/[\w-]+|//gc\.zgo\.at/count\.js)$', u) for u in external), ', '.join(sorted(external)))
        missing = [c['img'] for c in certs if c.get('img') and not (ROOT / c['img']).exists()] + [c['th'] for c in certs if c.get('th') and not (ROOT / c['th']).exists()]
        check('todas as imagens de certificados e miniaturas existem', not missing, ', '.join(missing[:5]))

        # 8. Dados e textos de interface completos
        section('8. Dados dos certificados e traduções completas')
        types = {c['tipo'] for c in certs}
        areas = {c['esp'] for c in certs}
        for code in langs:
            ui = texts[code]['ui']
            check(f'{code}: todos os tipos e áreas têm tradução', types <= set(ui['types']) and areas <= set(ui['areas']), ', '.join(sorted((types - set(ui['types'])) | (areas - set(ui['areas'])))))
        req = all((c.get('horas') is None or isinstance(c['horas'], (int, float))) and re.match(r'^\d{4}-\d{2}-\d{2}$', c['data']) and c['nome'] and c['tipo'] and c['esp'] for c in certs)
        sem_h = [c['nome'][:40] for c in certs if c.get('horas') is None]
        check(f'certs.json: {len(certs)} registros com tipo, nome, área e data', req, f'sem carga horária no certificado: {len(sem_h)} ({"; ".join(sem_h)})')
        ic = [c for c in certs if c['tipo'] == build.IC_TYPE]
        check('iniciações com orientador, início e fim', all(c.get('orient') in PROFS and c.get('ini') and c.get('fim') for c in ic))

        # 9. Arquivos de SEO
        section('9. SEO: sitemap, robots, 404, favicon')
        st, ct, body = get(base + '/sitemap.xml')
        tree = ET.fromstring(body)
        ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9', 'x': 'http://www.w3.org/1999/xhtml'}
        locs = [e.text for e in tree.findall('s:url/s:loc', ns)]
        alts = tree.findall('s:url/x:link', ns)
        check('sitemap.xml válido com as 3 páginas e alternativas de idioma', len(locs) == 3 and len(alts) == 12, str(locs))
        st, ct, body = get(base + '/robots.txt')
        check('robots.txt aponta o sitemap', b'Sitemap: https://johanpacori01.github.io/sitemap.xml' in body)
        check('404.html e favicon existem', (ROOT / '404.html').exists() and get(base + '/assets/img/favicon.svg')[0] == 200)

        # 10. Desempenho
        section('10. Desempenho do primeiro carregamento')
        ctx = new_ctx(locale='pt-BR')
        pg = watch(ctx.new_page(), 'perf')
        sizes = {}
        pg.on('response', lambda r: sizes.__setitem__(r.url, len(r.body())) if r.ok and r.request.resource_type in ('document', 'stylesheet', 'script', 'font', 'image', 'fetch') else None)
        t0 = time.time()
        pg.goto(base + '/', wait_until='load')
        pg.wait_for_function("document.querySelectorAll('#out .it').length>0")
        load_ms = int((time.time() - t0) * 1000)
        total = sum(sizes.values())
        thumbs = sum(1 for u in sizes if '/t/c' in u)
        check(f'peso inicial {total // 1024} KB em {len(sizes)} arquivos (meta: menos de 700 KB)', total < 700 * 1024, f'{thumbs} miniaturas carregadas de imediato, {load_ms} ms em servidor local')
        lazy = pg.evaluate("[...document.querySelectorAll('#out img')].every(i=>i.loading==='lazy')")
        check('miniaturas com carregamento sob demanda (lazy)', lazy)
        ctx.close()

        # 11. Teclado e cópia do e-mail
        section('11. Teclado e cópia do e-mail')
        ctx = new_ctx(locale='pt-BR', permissions=['clipboard-read', 'clipboard-write'])
        pg = open_page(ctx, '/', 'kbd')
        pg.keyboard.press('Tab')
        check('primeiro Tab mostra “Pular para o conteúdo”', pg.evaluate("document.activeElement.className") == 'skip' and pg.is_visible('.skip'))
        pg.click('[data-copy]')
        pg.wait_for_function("document.querySelector('.copied').textContent.length>0")
        clip = pg.evaluate('navigator.clipboard.readText()')
        check('copiar e-mail mostra confirmação e copia o endereço', clip == common['email'] and pg.text_content('.copied') == texts['pt-BR']['ui']['copied'], clip)
        ctx.close()

        # 12. Acessibilidade (axe-core)
        if a.axe and Path(a.axe).exists():
            section('12. Acessibilidade (axe-core, WCAG 2.1 AA)')
            axe = Path(a.axe).read_text(encoding='utf-8')
            for code, lang in langs.items():
                ctx = new_ctx(locale=code)
                pg = open_page(ctx, lang['path'], f'axe {code}', wait_certs=True)
                pg.add_script_tag(content=axe)
                res = pg.evaluate("async()=>{const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','best-practice']}});return r.violations.map(v=>({id:v.id,impact:v.impact,n:v.nodes.length,t:v.nodes.slice(0,2).map(x=>x.target.join(' '))}))}")
                serious = [v for v in res if v['impact'] in ('serious', 'critical')]
                check(f'{code}: sem violações graves de acessibilidade', not serious, json.dumps(serious, ensure_ascii=False)[:300])
                if res:
                    print('        avisos menores:', ', '.join(f"{v['id']}({v['impact']},{v['n']})" for v in res if v not in serious) or 'nenhum')
                pg.click('.hdr-cv')
                res = pg.evaluate("async()=>{const r=await axe.run(document.getElementById('cv-dlg'));return r.violations.filter(v=>['serious','critical'].includes(v.impact)).map(v=>v.id)}")
                check(f'{code}: janela do currículo acessível', not res, ', '.join(res))
                ctx.close()

        # 13. Erros de console
        section('13. Erros no console')
        check('nenhum erro ou aviso de JavaScript em todas as páginas abertas', not CONSOLE, '; '.join(f'{l}: {m}' for l, _, m in CONSOLE[:5]))
        browser.close()
    srv.shutdown()

    ok = sum(1 for _, r, _ in RESULTS if r)
    print(f'\nResultado: {ok} de {len(RESULTS)} verificações passaram.')
    return 0 if ok == len(RESULTS) else 1


if __name__ == '__main__':
    sys.exit(main())
