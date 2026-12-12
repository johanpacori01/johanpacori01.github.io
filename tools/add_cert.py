#!/usr/bin/env python3
"""Acrescenta um certificado ao site.

Gera a imagem do documento (c/cNN.jpg, 1400 px de largura) e a miniatura
(t/cNN.jpg, 360 px no lado maior), cobre com tarjas pretas o CPF, o RG e a
matrícula, e inclui o registro no fim de certs.json.

Uso:
  python tools/add_cert.py ARQUIVO.pdf --tipo PALESTRA --nome "Título" \
      --esp "Geotecnia" --data 2026-12-12 --horas 2 --inst "SINGEO-MG / CREA-MG"

Opções úteis:
  --pagina N           página do PDF que vira imagem (padrão: 1)
  --ocultar TEXTO      cobre também as palavras que contêm TEXTO (pode repetir)
  --caixa x0,y0,x1,y1  cobre um retângulo extra, em frações da página (0 a 1);
                       serve para certificados escaneados, sem texto
  --sem-horas          o certificado não informa carga horária
  --simular            mostra o que seria feito, sem gravar nada

Depois rode: python tools/build.py  e  python tools/test_site.py
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
LARGURA = 1400          # largura da imagem do documento
MINI = 360              # lado maior da miniatura
Q_DOC, Q_MINI = 78, 72  # qualidade JPEG usada nas imagens já publicadas

# Palavras que nunca podem aparecer na imagem publicada
SENSIVEIS = [
    re.compile(r'^\d{3}\.?\d{3}\.?\d{3}-?\d{2}[.,;]?$'),      # número de CPF
    re.compile(r'^\d{11,}[.,;]?$'),                           # matrícula ou CPF sem pontos
    re.compile(r'^\d{1,2}\.?\d{3}\.?\d{3}-?[\dxX][.,;]?$'),    # número de RG
]
ROTULOS = re.compile(r'^(CPF|RG|MATR[IÍ]CULA|MATR\.?)\W*$', re.I)


def palavras_sensiveis(page, extras):
    """Devolve os retângulos (em coordenadas da página) das palavras a cobrir."""
    words = page.get_text('words')
    alvo = []
    for i, w in enumerate(words):
        txt = w[4]
        hit = any(p.match(txt) for p in SENSIVEIS) or ROTULOS.match(txt)
        hit = hit or any(e.lower() in txt.lower() for e in extras)
        if hit:
            alvo.append((pymupdf.Rect(w[:4]), txt))
            # rótulo seguido do número na mesma linha: cobre o número também
            if ROTULOS.match(txt) and i + 1 < len(words) and words[i + 1][5:7] == w[5:7]:
                alvo.append((pymupdf.Rect(words[i + 1][:4]), words[i + 1][4]))
    unicos = {}
    for r, t in alvo:
        unicos.setdefault(tuple(round(v, 1) for v in r), (r, t))
    return list(unicos.values())


def mascara(txt):
    return re.sub(r'\d', '•', txt)


def proximo_numero(certs):
    usados = set()
    for c in certs:
        for campo in ('img', 'th'):
            m = re.search(r'c(\d+)\.jpg$', c.get(campo) or '')
            if m:
                usados.add(int(m.group(1)))
    for p in (ROOT / 'c').glob('c*.jpg'):
        m = re.match(r'c(\d+)$', p.stem)
        if m:
            usados.add(int(m.group(1)))
    return max(usados, default=0) + 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('pdf', type=Path)
    ap.add_argument('--tipo', required=True, help='PALESTRA, CURSO, MINICURSO, EVENTO, WORKSHOP...')
    ap.add_argument('--nome', required=True, help='título como está no certificado (":" vira " - ")')
    ap.add_argument('--esp', required=True, help='área, uma das já usadas em certs.json')
    ap.add_argument('--data', required=True, help='data de realização, AAAA-MM-DD')
    ap.add_argument('--horas', type=float, help='carga horária em horas')
    ap.add_argument('--sem-horas', action='store_true')
    ap.add_argument('--inst', required=True, help='instituição ou evento')
    ap.add_argument('--pagina', type=int, default=1)
    ap.add_argument('--ocultar', action='append', default=[])
    ap.add_argument('--caixa', action='append', default=[])
    ap.add_argument('--simular', action='store_true')
    a = ap.parse_args()

    dt.date.fromisoformat(a.data)  # recusa datas inválidas
    if a.horas is None and not a.sem_horas:
        sys.exit('Informe --horas ou use --sem-horas.')

    certs_path = ROOT / 'certs.json'
    certs = json.loads(certs_path.read_text(encoding='utf-8'))
    pt = json.loads((ROOT / 'i18n' / 'pt-BR.json').read_text(encoding='utf-8'))['ui']
    avisos = []
    if a.tipo not in pt['types']:
        avisos.append(f'tipo novo "{a.tipo}": acrescente a tradução em ui.types de pt-BR.json, es.json e en.json')
    if a.esp not in pt['areas']:
        avisos.append(f'área nova "{a.esp}": acrescente a tradução em ui.areas de pt-BR.json, es.json e en.json')
    if any(c['nome'] == a.nome and c['data'] == a.data for c in certs):
        sys.exit(f'Já existe em certs.json: {a.nome} ({a.data}).')

    doc = pymupdf.open(a.pdf)
    page = doc[a.pagina - 1]
    alvo = palavras_sensiveis(page, a.ocultar)
    for cx in a.caixa:
        x0, y0, x1, y1 = (float(v) for v in cx.split(','))
        r = page.rect
        alvo.append((pymupdf.Rect(r.x0 + x0 * r.width, r.y0 + y0 * r.height,
                                  r.x0 + x1 * r.width, r.y0 + y1 * r.height), '[caixa]'))
    if not alvo:
        avisos.append('nenhum CPF, RG ou matrícula encontrado no texto; se o certificado for escaneado, '
                      'olhe a imagem e use --caixa')

    zoom = LARGURA / page.rect.width
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    img = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    draw = ImageDraw.Draw(img)
    pad = 3
    for r, _ in alvo:
        rr = (r * page.rotation_matrix) * zoom if page.rotation else r * zoom
        draw.rectangle([rr.x0 - pad, rr.y0 - pad, rr.x1 + pad, rr.y1 + pad], fill=(0, 0, 0))

    n = proximo_numero(certs)
    nome_img = f'c{n:02d}.jpg'
    reg = {
        'tipo': a.tipo, 'nome': a.nome, 'esp': a.esp, 'data': a.data,
        'horas': None if a.sem_horas else (int(a.horas) if float(a.horas).is_integer() else a.horas),
        'inst': a.inst, 'img': f'c/{nome_img}', 'th': f't/{nome_img}',
    }

    print(f'{a.pdf.name} -> c/{nome_img} ({img.width}x{img.height})')
    print('ocultado:', ', '.join(mascara(t) for _, t in alvo) or 'nada')
    print('registro:', json.dumps(reg, ensure_ascii=False))
    for av in avisos:
        print('AVISO:', av)
    if a.simular:
        return

    img.save(ROOT / 'c' / nome_img, 'JPEG', quality=Q_DOC, optimize=True)
    mini = img.copy()
    mini.thumbnail((MINI, MINI), Image.LANCZOS)
    mini.save(ROOT / 't' / nome_img, 'JPEG', quality=Q_MINI, optimize=True)
    certs.append(reg)
    certs_path.write_text(json.dumps(certs, ensure_ascii=False, indent=0), encoding='utf-8')
    print('gravado: certs.json, c/' + nome_img + ', t/' + nome_img)


if __name__ == '__main__':
    main()
