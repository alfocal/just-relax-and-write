# just-relax-and-write

Retos semanales de microrrelatos en español entre amigos, con una web estática de lectura en GitHub Pages.

Todo el contenido visible (README, guías, textos de la web, retos, mensajes de validación y comentarios) está en **español**. Consulta `GLOSSARY.md` para mantener intactos los términos canónicos (en especial **Apariencia** frente a **Tema**).

## Cómo funciona

```text
banco/retos.json                                  → Banco de retos (Temas y Restricciones)
retos/<año>/w<semana>/reto.md                     → ficha del Reto semanal
retos/<año>/w<semana>/<autor>/*.md                → Microrrelatos
        │
        ▼  scripts/build_site.py
docs/data.json + docs/feed.xml + docs/r/          (generados, en .gitignore: no se commitean)
        │
        ▼  docs/index.html + docs/style.css + docs/app.js (vanilla, sin bundler)
GitHub Pages (.github/workflows/deploy-pages.yml)
```

El despliegue copia `docs/*` y `.nojekyll` a `_site/` (no hace falta copiar `retos/` porque todo el texto ya va pre-renderizado en `docs/data.json`).

Cada Pull Request ejecuta `.github/workflows/validate-submissions.yml`, que pasa `unittest` y `scripts/build_site.py --strict`, emite anotaciones en los archivos y escribe un Job Summary centrado en los archivos de la PR.

Cada lunes a las 07:15 (`Europe/Madrid`), el Mac del autor lanza con `workflow_dispatch` `.github/workflows/weekly-challenge.yml`, y lo reintenta a las 09:15, 10:30 y 13:30 si falta la Release de la semana. No tiene `schedule` porque GitHub lo retrasaba casi un día. El workflow ejecuta `scripts/generate_challenge.py` para crear `retos/<año>/w<semana>/reto.md`, valida con `build_site.py --strict`, hace commit y push directo a `main` como `github-actions[bot]`, despliega GitHub Pages llamando a `deploy-pages.yml` vía `workflow_call` y publica la GitHub Release `YYYY-wWW`. También admite `workflow_dispatch` con parámetros opcionales.

## Comandos

```bash
python3 scripts/build_site.py                  # genera docs/data.json, docs/feed.xml y docs/r/
python3 scripts/build_site.py --strict         # igual, con código de salida 1 si hay errores (PRs)
python3 scripts/build_site.py --strict --changed-files cambios.txt  # además, Job Summary centrado en esos archivos (CI)
python3 scripts/generate_challenge.py --dry-run # prueba el sorteo semanal sin escribir archivos
python3 -m unittest discover -s tests          # pruebas unitarias de parsers, validación y sorteo

# Previsualizar en http://localhost:8000/ (busca otro puerto si está ocupado)
python3 scripts/preview.py                     # abre el navegador; --sin-navegador para no abrirlo
python3 scripts/preview.py --movil             # escucha en la red local para probar en el móvil
```

Para validar cambios antes de abrir una PR, ejecuta `python3 -m unittest discover -s tests`, `python3 scripts/build_site.py --strict` y prueba la web con `python3 scripts/preview.py`.

## Convenciones

- Python ≥ 3.11 solo con librería estándar; HTML/CSS/JS sin dependencias ni bundler. No añadas dependencias sin motivo.
- **Apariencias** de la web: variables CSS bajo `[data-appearance="papel|sepia|noche"]` en `docs/style.css` (nunca `data-theme`, para no confundirlo con **Tema**). `docs/app.js` actualiza `<meta name="theme-color">` al cambiar de **Apariencia**.
- Rutas hash de la web: `#/<YYYY>/w<WW>`, `#/<YYYY>/w<WW>/fin`, `#/<YYYY>/w<WW>/<autor>/<slug>`, `#/autor/<autor>`, `#/autor/<autor>/<YYYY>/w<WW>/<slug>` y `#/buscar/<texto>` (abre el menú ☰ con el buscador, que encuentra **Microrrelatos** por título, texto, **Autor**, **Tema** o **Restricción**, y el **Reto** de una semana por su **Tema**, su **Restricción** o su categoría cuando ninguno de sus **Microrrelatos** ha salido ya). `docs/app.js` guarda en `localStorage` la **Apariencia**, el usuario de GitHub y si ya se vio la hoja de participación (claves `relax-and-write:*`); `docs/index.html` aplica la **Apariencia** guardada antes de pintar.
- Tipografía: **Literata** (SIL OFL) autoalojada en `docs/fonts/` en formato WOFF2 variable (normal y cursiva), sin peticiones a servidores externos.
- Iconos PWA y Open Graph: `favicon.svg` es la fuente del plumín; `apple-touch-icon.png` (180 px) e `icon-maskable.png` (512 px, zona segura 80 %) llevan fondo opaco; `docs/og-image.png` (1200×630) sirve de imagen compartida para `docs/r/`. Todas las rutas internas son relativas porque la web vive bajo `/just-relax-and-write/`.

## Commits y Pull Requests

- **Sin atribución a agentes**: no añadas `Co-Authored-By:` de un agente, `Claude-Session:`, "Generated with Claude Code" ni nada parecido de ningún agente (Claude, Codex, Antigravity…) en commits, descripciones de PR o comentarios.
- **Ningún agente es autor**: los commits no pueden ir a nombre de un agente. Antes de commitear, comprueba `git config user.name` / `git config user.email`; si es un agente o no está configurado, pregunta a nombre de quién deben ir.

## Supuestos de los scripts

- `scripts/frontmatter.py` parsea frontmatter YAML ligero sin PyYAML (incluyendo `nota: |`), tolera mayúsculas/tildes en las claves y trata valores vacíos como ausentes.
- `scripts/site_info.py` es la única fuente de las URL públicas (`SITE_URL`, `REPO_URL`), la zona `Europe/Madrid`, el formato UTC de las fechas, el rango de fechas en español y el nombre de cada semana («Semana N (AAAA)»), que comparten la web, el feed, `docs/r/` y el sorteo.
- `scripts/markdown_lite.py` es la única implementación que produce `bodyHtml`, `authorNoteHtml`, `plainText` y `wordCount`; escapa todo HTML crudo, convierte saltos simples en `<br>` dentro del cuerpo y no renderiza imágenes.
- `scripts/messages.py` centraliza los textos de validación en tuteo compartidos por `build_site.py` y `preview.py`: cada código de problema tiene título, qué pasa, cómo arreglarlo y enlace a su sección de `retos/README.md` o `banco/README.md`. Dentro de GitHub Actions (`GITHUB_ACTIONS=true`) `build_site.py` emite `::error::`/`::warning::`; fuera, texto legible. El Job Summary solo se escribe con `--changed-files`.
- `scripts/bank.py` es el **Banco de retos**: `load_bank(root)` valida `banco/retos.json` (si no existe, no hay error) y devuelve `(banco, problemas)`; `CATEGORIES` fija las 5 categorías canónicas y `normalize_text` compara textos sin tildes, mayúsculas ni espacios de más. Lo usan `build_site.py` y `generate_challenge.py`.
- `slug` se deriva del nombre del archivo `.md` en minúsculas ASCII con guiones; `--strict` falla si queda vacío, si colisiona con otro archivo del mismo **Autor** en la misma semana o si la carpeta del **Autor** se llama literalmente `tu-usuario`.
- `arrivedAt` sale del historial de Git (`git log --follow`), por lo que `deploy-pages.yml` hace checkout con `fetch-depth: 0`. La vista de **Autor** ordena por `arrivedAt` descendente agrupando carpetas de **Autor** sin distinguir mayúsculas.
- `scripts/share_pages.py` regenera `docs/r/` desde cero en cada build (retirar un relato deja sin servicio su enlace); la carpeta de **Autor** va tal cual en disco y codificada con porcentajes en `og:url` y en el hash. Con **Aviso de contenido**, la tarjeta nunca muestra texto del relato (sin título, usa `Microrrelato de <autor>`).
- `scripts/feed.py` publica los últimos 52 **Retos** con fechas de la llegada en Git de `reto.md` (o `inicio` a las 07:17 `Europe/Madrid`); el `<updated>` del feed es el de su entrada más reciente.
- `reto.md` admite cualquier `categoria` no vacía (para retos manuales o `"Especial"`); la validación estricta de las 5 categorías aplica solo a `banco/retos.json`.
- `scripts/generate_challenge.py` deduce el historial de los `reto.md` ya publicados (sin archivo de estado): cada vuelta de **Temas** y de **Restricciones** por categoría empieza de nuevo al agotarse, lo que no está en el Banco (retos manuales) no cuenta, y con `--forzar` la semana rehecha no cuenta en su propio sorteo. Deja sus resultados en `GITHUB_OUTPUT` para `weekly-challenge.yml` y su plantilla de participación debe coincidir con `PARTICIPATION_TEMPLATE` de `docs/app.js` (lo comprueban las pruebas).

## Agent skills

### Gestor de issues

Las issues y specs viven en GitHub Issues (`alfocal/just-relax-and-write`), con la CLI `gh`. Ver `.agents/issue-tracker.md`.

### Etiquetas de triage

Las cinco etiquetas canónicas por defecto (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). Ver `.agents/triage-labels.md`.

### Documentación de dominio

Un solo contexto: `GLOSSARY.md` y `docs/adr/` en la raíz. Ver `.agents/domain.md`.
