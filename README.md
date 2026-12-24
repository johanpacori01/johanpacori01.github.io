# Portfólio de Michael Pacori Arapa

Site pessoal com currículo, projetos de pesquisa e certificados, em português, espanhol e inglês.
Publicado em https://johanpacori01.github.io pelo GitHub Pages.

## Endereços

| Página | Endereço |
|---|---|
| Português | https://johanpacori01.github.io/ |
| Español | https://johanpacori01.github.io/es/ |
| English | https://johanpacori01.github.io/en/ |
| Currículo (na página) | aba Currículo, com os arquivos `/cv/curriculo-pt.html`, `-es.html` e `-en.html` |
| Currículo em PDF | `/cv/CV_Michael_Pacori_Arapa_PT.pdf`, `_ES.pdf`, `_EN.pdf` (não aparecem no site; servem para enviar) |

O site tem três abas: Perfil (com o submenu Formação, Experiência, Competências e Projetos),
Certificados e Currículo. O currículo aparece dentro da página e pode ser trocado entre português,
espanhol e inglês. Cada aba tem endereço próprio (`#perfil`, `#certificados`, `#curriculo`).

Na primeira visita, a página principal abre no idioma do navegador (português, espanhol ou inglês;
qualquer outro idioma abre em português). Quem escolhe um idioma no seletor fica com essa escolha
nas próximas visitas, e a opção "Automático" volta a seguir o navegador. Robôs de busca e de
pré-visualização (Google, LinkedIn) não são redirecionados, para que cada idioma seja indexado.

## Onde ficam os textos

- `i18n/common.json`: dados que não se traduzem (nome, contatos, instituição, títulos oficiais dos
  projetos e do TCC, orientadores, arquivos de cada idioma).
- `i18n/pt-BR.json`, `i18n/es.json`, `i18n/en.json`: todos os textos traduzidos do site e do currículo
  (seção `cvdoc`). Os três arquivos têm as mesmas chaves.
- O currículo do site tem as mesmas seções e o mesmo texto do currículo em Word que é enviado às
  empresas. O resumo, o objetivo, as competências por área e as tarefas do estágio são escritos uma vez
  só (`profile`, `skills.areas` e `experience`) e aparecem no Perfil e no currículo.
- `certs.json`: lista de certificados. Os títulos ficam como estão no documento original.
  As imagens estão em `c/` (documento) e `t/` (miniatura), com CPF e matrícula ocultados.

## Como atualizar

Depois de mudar um texto ou um certificado, gere as páginas de novo:

```
pip install jinja2 playwright pymupdf
python -m playwright install chromium

python tools/build.py          # páginas HTML (site e currículo), sitemap.xml, robots.txt e 404.html
python tools/build.py --all    # também os três currículos em PDF e as imagens de compartilhamento
python tools/test_site.py      # testes automáticos
```

Para incluir um certificado novo:

```
python tools/add_cert.py CERTIFICADO.pdf --tipo PALESTRA --nome "Título" --esp "Geotecnia" \
    --data 2026-12-12 --horas 2 --inst "SINGEO-MG / CREA-MG"
python tools/build.py
python tools/test_site.py
```

O `add_cert.py` gera a imagem e a miniatura com CPF, RG e matrícula cobertos por tarjas pretas e
acrescenta o registro no fim de `certs.json`. Abra a imagem gerada antes de publicar: em certificado
escaneado (sem texto) as tarjas precisam ser indicadas com `--caixa`.

O teste de acessibilidade usa o axe-core (`npm i axe-core`) e roda com
`python tools/test_site.py --axe node_modules/axe-core/axe.min.js`.

## Estrutura

```
index.html, es/, en/        páginas geradas (não editar à mão)
templates/                  modelos: página, currículo (HTML e PDF), imagem de compartilhamento e 404
assets/css/site.css         estilos
assets/js/site.js           abas, submenu do Perfil, seletor de idioma, currículo na página, copiar e-mail
assets/js/certificados.js   filtros, busca e visualização dos certificados
assets/fonts/               IBM Plex Sans e IBM Plex Serif (licença OFL, arquivo incluído)
assets/img/                 foto, imagens de compartilhamento e ícone
cv/                         currículo em HTML (exibido na aba Currículo) e em PDF (A4)
tools/                      geração do site e testes
```

## Visitas

O contador é o GoatCounter (https://michael01.goatcounter.com), sem cookies. Além das visitas,
ele registra a abertura de cada aba e de cada certificado, a troca de idioma, a cópia do e-mail e em
qual idioma o currículo foi visto.
