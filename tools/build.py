#!/usr/bin/env python3
"""Gera o site em três idiomas a partir dos modelos e dos arquivos de tradução.

Uso (na pasta do projeto):
  python tools/build.py          páginas HTML (site e currículo), sitemap.xml, robots.txt e 404.html
  python tools/build.py --pdf    também os currículos em PDF (cv/*.pdf)
  python tools/build.py --og     também as imagens de compartilhamento (assets/img/og-*.png)
  python tools/build.py --all    tudo

Requisitos: Python 3.9+ e Jinja2. Para --pdf e --og: Playwright com Chromium
(pip install playwright && python -m playwright install chromium) e PyMuPDF.

Os textos ficam em i18n/: common.json (nomes, contatos e títulos oficiais, que não
são traduzidos) e pt-BR.json, es.json e en.json (textos traduzidos).
"""
import argparse
import datetime
import functools
import hashlib
import json
import shutil
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

ROOT = Path(__file__).resolve().parent.parent
ORDER = ['pt-BR', 'es', 'en']
IC_TYPE = 'INICIAÇÃO CIENTÍFICA'


def load_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def load():
    common = load_json(ROOT / 'i18n' / 'common.json')
    texts = {code: load_json(ROOT / 'i18n' / f'{code}.json') for code in ORDER}
    certs = load_json(ROOT / 'certs.json')
    return common, texts, certs


def fill(template, **values):
    out = template
    for k, v in values.items():
        out = out.replace('{' + k + '}', str(v))
    return out


def fmt_num(n, code):
    n = int(round(n))
    s = f'{n:,}'
    if code == 'pt-BR':
        return s.replace(',', '.')
    if code == 'es':
        return str(n) if n < 10000 else s.replace(',', ' ')
    return s


def fmt_date(iso, ui):
    if not iso:
        return ''
    y, m, d = iso.split('-')
    if ui.get('date') == 'd_mon_y':
        return f'{int(d)} {ui["months"][int(m) - 1]} {y}'
    return f'{d}/{m}/{y}'


def fmt_month(ym, ui):
    y, m = ym.split('-')[:2]
    return fill(ui['month_year'], m=ui['months'][int(m) - 1], y=y)


def stats(certs, code):
    ic = [c for c in certs if c['tipo'] == IC_TYPE]
    rest = [c for c in certs if c['tipo'] != IC_TYPE]
    years = [int(c['data'][:4]) for c in certs]
    return {
        'n_docs': len(certs),
        'n_areas': len({c['esp'] for c in rest}),
        'n_research': len(ic),
        'h_courses': fmt_num(sum(c.get('horas') or 0 for c in rest), code),
        'h_ic': fmt_num(sum(c.get('horas') or 0 for c in ic), code),
        'period': f'{min(years)}–{max(years)}',
    }


def projects(common, t):
    ui = t['ui']
    out = []
    for p in common['projects']:
        d = dict(p)
        d.update(t['projects']['items'][p['id']])
        d['period_fmt'] = fill(ui['period'], start=fmt_month(p['start'], ui), end=fmt_month(p['end'], ui))
        d['available_fmt'] = fmt_date(p.get('available_from'), ui)
        out.append(d)
    return out


def research(common, t, code):
    titles = {p['id']: p['title'] for p in common['projects']}
    out = []
    for r in t['cvdoc']['research_items']:
        d = dict(r)
        d['official'] = titles[r['id']]
        d['translated'] = code != 'pt-BR'
        out.append(d)
    return out


def jsonld(common, t, lang, today):
    url = common['site_url']
    skills = []
    for g in t['skills']['groups']:
        if g['icon'] in ('soil', 'gauge', 'plan', 'cad'):
            skills.extend(g['items'])
    return {
        '@context': 'https://schema.org',
        '@type': 'ProfilePage',
        '@id': f'{url}{lang["path"]}#pagina',
        'url': f'{url}{lang["path"]}',
        'name': t['meta']['title'],
        'description': t['meta']['description'],
        'inLanguage': lang['code'],
        'dateModified': today,
        'mainEntity': {
            '@type': 'Person',
            '@id': f'{url}/#pessoa',
            'name': common['full_name'],
            'alternateName': common['name'],
            'givenName': 'Michael Johan',
            'familyName': 'Pacori Arapa',
            'jobTitle': t['hero']['title'],
            'description': t['hero']['summary'],
            'image': f'{url}/assets/img/michael-pacori-arapa.jpg',
            'url': f'{url}{lang["path"]}',
            'email': f'mailto:{common["email"]}',
            'telephone': common['phone_e164'],
            'sameAs': [common['linkedin_url']],
            'address': {
                '@type': 'PostalAddress',
                'addressLocality': common['city'],
                'addressRegion': common['region'],
                'addressCountry': common['country_code'],
            },
            'affiliation': {
                '@type': 'CollegeOrUniversity',
                'name': common['institution'],
                'alternateName': common['institution_short'],
            },
            'knowsLanguage': ['pt-BR', 'es', 'en'],
            'knowsAbout': skills,
        },
    }


def version():
    h = hashlib.sha1()
    for p in ['assets/css/site.css', 'assets/js/site.js', 'assets/js/certificados.js', 'certs.json']:
        h.update((ROOT / p).read_bytes())
    return h.hexdigest()[:8]


def environment():
    env = Environment(loader=FileSystemLoader(str(ROOT / 'templates')),
                      autoescape=select_autoescape(['html', 'j2']),
                      undefined=StrictUndefined, trim_blocks=False, lstrip_blocks=False)
    return env


def context(common, texts, certs, code, today, v):
    t = texts[code]
    langs = common['languages']
    lang = next(l for l in langs if l['code'] == code)
    site = common['site_url'].replace('https://', '')
    site_data = {
        'titles': {'perfil': t['meta']['title'], **t['meta']['tab_titles']},
        'cv': {l['code']: {'src': '/' + l['cv_html'],
                           'title': t['cv']['frame_title'].replace('{lang}', t['cv']['lang_names'][l['code']])}
               for l in langs},
        'copied': t['contact']['copied'],
        'copy_fail': t['ui']['copy_fail'],
    }
    return dict(
        L=lang, langs=langs, t=t, c=common, s=stats(certs, code),
        projects=projects(common, t), research=research(common, t, code), v=v,
        jsonld=jsonld(common, t, lang, today), site_data=site_data,
        cert_link_label=f'{site}{lang["path"]}',
    )


def build_pages(common, texts, certs):
    env = environment()
    today = datetime.date.today().isoformat()
    v = version()
    page = env.get_template('page.html.j2')
    cv = env.get_template('cv.html.j2')
    written = []
    for code in ORDER:
        ctx = context(common, texts, certs, code, today, v)
        out = ROOT / ctx['L']['path'].strip('/') / 'index.html'
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page.render(**ctx), encoding='utf-8')
        written.append(out)
        out = ROOT / ctx['L']['cv_html']
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(cv.render(**ctx), encoding='utf-8')
        written.append(out)

    url = common['site_url']
    alt = ''.join(f'\n    <xhtml:link rel="alternate" hreflang="{l["hreflang"]}" href="{url}{l["path"]}"/>' for l in common['languages'])
    alt += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{url}/"/>'
    urls = ''.join(f'\n  <url>\n    <loc>{url}{l["path"]}</loc>\n    <lastmod>{today}</lastmod>{alt}\n  </url>' for l in common['languages'])
    (ROOT / 'sitemap.xml').write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'
        f'{urls}\n</urlset>\n', encoding='utf-8')
    (ROOT / 'robots.txt').write_text(f'User-agent: *\nAllow: /\n\nSitemap: {url}/sitemap.xml\n', encoding='utf-8')
    (ROOT / '404.html').write_text(env.get_template('404.html.j2').render(c=common, v=v), encoding='utf-8')
    written += [ROOT / 'sitemap.xml', ROOT / 'robots.txt', ROOT / '404.html']
    return written


class Handler(SimpleHTTPRequestHandler):
    pages = {}

    def do_GET(self):
        path = self.path.split('?')[0]
        if path in self.pages:
            body = self.pages[path].encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        return super().do_GET()

    def log_message(self, *args):
        pass


def serve(pages=None):
    """Servidor local da pasta do projeto, com páginas extras guardadas em memória."""
    Handler.pages = pages or {}
    srv = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_address[1]}'


def build_media(common, texts, certs, pdf=True, og=True):
    from playwright.sync_api import sync_playwright
    env = environment()
    today = datetime.date.today().isoformat()
    v = version()
    pages = {}
    for code in ORDER:
        ctx = context(common, texts, certs, code, today, v)
        pages[f'/__cv/{code}.html'] = env.get_template('cv.html.j2').render(**ctx)
        pages[f'/__og/{code}.html'] = env.get_template('og.html.j2').render(**ctx)
    srv, base = serve(pages)
    made = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            if pdf:
                (ROOT / 'cv').mkdir(exist_ok=True)
                for code in ORDER:
                    lang = next(l for l in common['languages'] if l['code'] == code)
                    page = browser.new_page()
                    page.goto(f'{base}/__cv/{code}.html', wait_until='networkidle')
                    page.evaluate('document.fonts.ready')
                    tmp = ROOT / 'cv' / ('_' + lang['cv_file'])
                    try:
                        page.pdf(path=str(tmp), prefer_css_page_size=True, print_background=True, tagged=True, outline=False)
                    except TypeError:
                        page.pdf(path=str(tmp), prefer_css_page_size=True, print_background=True)
                    page.close()
                    finish_pdf(tmp, ROOT / 'cv' / lang['cv_file'], texts[code], common, code)
                    made.append(ROOT / 'cv' / lang['cv_file'])
            if og:
                page = browser.new_page(viewport={'width': 1200, 'height': 627}, device_scale_factor=1)
                for code in ORDER:
                    lang = next(l for l in common['languages'] if l['code'] == code)
                    page.goto(f'{base}/__og/{code}.html', wait_until='networkidle')
                    page.evaluate('document.fonts.ready')
                    out = ROOT / lang['og_image']
                    page.screenshot(path=str(out), type='png')
                    made.append(out)
                    if code == 'pt-BR':
                        shutil.copyfile(out, ROOT / 'og.png')
                        made.append(ROOT / 'og.png')
                page.close()
            browser.close()
    finally:
        srv.shutdown()
    return made


def finish_pdf(tmp, out, t, common, code):
    """Grava título, autor, assunto e palavras-chave no PDF."""
    import pymupdf
    doc = pymupdf.open(str(tmp))
    doc.set_metadata({
        'title': t['cvdoc']['file_title'],
        'author': common['full_name'],
        'subject': t['cvdoc']['subtitle'],
        'keywords': ', '.join(t['hero']['areas'] + [common['institution_short'], common['city']]),
        'creator': 'johanpacori01.github.io',
        'producer': 'johanpacori01.github.io',
    })
    try:
        doc.xref_set_key(doc.pdf_catalog(), 'Lang', pymupdf.get_pdf_str(code))
    except Exception:
        pass
    doc.save(str(out), garbage=3, deflate=True)
    doc.close()
    tmp.unlink()


def main():
    ap = argparse.ArgumentParser(description='Gera o site, os currículos em PDF e as imagens de compartilhamento.')
    ap.add_argument('--pdf', action='store_true', help='gera também os currículos em PDF')
    ap.add_argument('--og', action='store_true', help='gera também as imagens de compartilhamento')
    ap.add_argument('--all', action='store_true', help='gera tudo')
    a = ap.parse_args()
    common, texts, certs = load()
    for p in build_pages(common, texts, certs):
        print('ok', p.relative_to(ROOT))
    if a.pdf or a.og or a.all:
        for p in build_media(common, texts, certs, pdf=a.pdf or a.all, og=a.og or a.all):
            print('ok', p.relative_to(ROOT))


if __name__ == '__main__':
    sys.exit(main())
