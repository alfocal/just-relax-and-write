# Cómo participar en Just Relax and Write

Aquí tienes todo lo que necesitas para enviar, editar o retirar un **Microrrelato**, entender el formato y cuidar este espacio entre amigos.

## Reglas

- **Un Reto cada lunes**: cada semana ISO (de lunes a domingo) se publica un **Reto** con un **Tema** y una **Restricción**.
  - El **Tema** es una palabra evocadora de inspiración libre; no hace falta que aparezca literalmente en tu texto.
  - La **Restricción** es un pequeño juego creativo elegido de forma rotativa entre cinco categorías. Sirve para encender ideas, no para pasar un examen: nadie va a vigilar con lupa cómo la interpretas.
- **Extensión orientativa de hasta 250 palabras**: no hay mínimo y el límite de 250 palabras es solo una guía para el cuerpo del **Microrrelato** (no cuentan el frontmatter, el título ni la **Nota del autor**). La web muestra el recuento y la validación te avisará si te pasas, pero **nunca bloquea** tu envío.
- **Sin prisas ni cupos**: puedes enviar más de un **Microrrelato** para la misma semana, y todas las semanas pasadas siguen abiertas indefinidamente.
- **Idioma**: la web y los **Retos** están en español, pero si algún día te apetece escribir un **Microrrelato** puntual en otro idioma, tampoco se bloquea.

### Autoría humana

Este proyecto existe por el gusto de escribir y leernos entre personas. Escribe tú: pasar el corrector ortográfico o consultar un diccionario vale perfectamente, pero usar IA generativa para que escriba el texto por ti, no. No pedimos casillas ni declaraciones; nos basamos en la confianza.

## Participar desde el navegador

Es el camino más cómodo y no requiere instalar nada. El único requisito es tener una cuenta de GitHub ([puedes crear una gratis aquí](https://github.com/signup)).

1. Abre [la web de Just Relax and Write](https://alfocal.github.io/just-relax-and-write/) y ve al **Reto** en el que quieres participar.
2. Pulsa **«Participa con el tuyo»**.
   - La primera vez la web te mostrará una hoja breve donde puedes guardar tu usuario de GitHub (se guarda solo en tu navegador para rellenar la ruta automáticamente; más adelante podrás cambiarlo desde el menú `☰`).
   - Si prefieres no escribirlo ahí, la ruta aparecerá con `tu-usuario/` y tendrás que cambiarlo a mano en el paso siguiente.
3. GitHub abrirá su editor con una plantilla ya rellena. Comprueba arriba, en el campo del nombre de archivo, que la carpeta sea tu usuario de GitHub y ponle un nombre a tu archivo terminado en `.md` (por ejemplo, `ana/el-faro.md`).
4. Escribe tu **Microrrelato** en el editor.
5. Pulsa el botón verde **Commit changes…** / **Propose changes**. Si es tu primera vez en el repositorio, GitHub creará una copia (*fork*) automáticamente sin que tengas que configurar nada.
6. En la pantalla siguiente pulsa **Create pull request**. No hace falta seguir ningún formato para el título ni rellenar ninguna plantilla.

Quien mantiene el proyecto revisa y acepta manualmente cada Pull Request para cuidar la web pública. Tu **Microrrelato** aparecerá en la web en cuanto se acepte la PR, normalmente en uno o dos días.

## Formato del microrrelato

Cada **Microrrelato** es un archivo de texto plano en Markdown (`.md`) codificado en UTF-8. Puedes empezar directamente a escribir tu texto o añadir al principio un pequeño bloque opcional de datos (frontmatter):

```markdown
---
titulo: El último farero
aviso:
nota: |
  Escrito en un tren con retraso, mirando llover por la ventanilla.
---

Nadie recordaba cuándo había dejado de girar la lámpara, pero el pueblo seguía dejando aceite junto a la puerta cada primer domingo de mes.

Aquella noche la brújula señaló hacia tierra firme.
```

### Carpeta y nombre del archivo

Tu archivo vive siempre dentro de la semana correspondiente y de una carpeta con tu usuario de GitHub:

```text
retos/<YYYY>/w<WW>/<tu-usuario>/<nombre-del-archivo>.md
```

Por ejemplo: `retos/2026/w50/ana/el-ultimo-farero.md`.

Ten en cuenta estos detalles:

- **Cambia `tu-usuario` por tu usuario real de GitHub**: si la carpeta se llama literalmente `tu-usuario`, la validación detendrá la PR para avisarte. Puedes corregirla desde la propia Pull Request en GitHub: abre la pestaña **Files changed**, pulsa `⋯` → **Edit file** en tu archivo, sustituye `tu-usuario` por tu usuario en la barra de ruta de arriba y guarda el cambio (*Commit changes*).
- **Sin subcarpetas**: pon tus archivos `.md` directamente dentro de `retos/<YYYY>/w<WW>/<tu-usuario>/`.
- **Nombre de archivo y enlace**: a partir del nombre del archivo (sin `.md`) se genera el enlace del **Microrrelato** en minúsculas, sin tildes y con guiones (por ejemplo, `El último farero.md` pasa a `el-ultimo-farero`). Asegúrate de que contenga al menos una letra o número y de que dos archivos tuyos en la misma semana no generen el mismo enlace.

### Frontmatter opcional

El bloque entre `---` y `---` al principio del archivo es completamente opcional. Admite tres claves, y puedes dejar vacía o borrar la que no uses:

- `titulo`: título del **Microrrelato**.
- `aviso`: **Aviso de contenido** breve.
- `nota`: **Nota del autor**. Si ocupa varias líneas, escribe `nota: |` y deja dos espacios delante de cada línea debajo.

Cómo se decide el título en la web:

1. Si pones `titulo:` en el frontmatter, se usa ese.
2. Si no pones `titulo:`, pero el cuerpo empieza por un encabezado `# Mi título`, ese encabezado pasa a ser el título (y no se repite dentro del texto).
3. Si no pones ninguno, el **Microrrelato** se publica sin título. Nunca se inventa uno a partir del nombre del archivo.

### Aviso de contenido

El **Aviso de contenido** (`aviso:`) es una cortesía opcional para advertir con discreción si tu texto aborda temas sensibles (por ejemplo, `aviso: muerte de una mascota`).

Cuando un **Microrrelato** tiene **Aviso de contenido**:

- En la web aparece una cubierta discreta con tu aviso y el cuerpo queda oculto hasta que quien lee pulsa **«Leer el microrrelato»**.
- Al compartir su enlace o buscar en la web, se muestra el aviso sin exponer el texto sensible.

### Nota del autor

La **Nota del autor** (`nota:`) es un espacio breve opcional que aparece separado por una línea debajo del **Microrrelato**. No suma al recuento de palabras y admite formato ligero (*cursiva*, **negrita**, saltos de línea y enlaces).

### Markdown admitido

Para que la lectura en el **Cuadernillo** sea limpia y segura, el cuerpo del **Microrrelato** admite:

- Párrafos separados por una línea en blanco.
- Saltos de línea simples dentro de un párrafo (se conservan tal cual, útil para diálogos cortos o versos).
- *Cursiva* (`*texto*` o `_texto_`), **negrita** (`**texto**` o `__texto__`) y ~~tachado~~ (`~~texto~~`).
- Citas empezando la línea con `>`.
- Separadores de escena con `---` o `* * *` en una línea aparte.
- Rayas de diálogo: escribe `—` directamente o tres guiones pegados al texto (`---Hola`), que se convierten en `—`.
- Listas simples con `-` o `*`.
- Una barra delante de un signo para mostrarlo tal cual (`\*` muestra `*`).
- Entidades HTML como `&mdash;` o `&nbsp;`, que se convierten en su carácter.

No se interpreta HTML crudo (se muestra como texto literal) ni se renderizan imágenes.

## Qué revisa la validación

Cuando abres una Pull Request, una comprobación automática revisa tu archivo y deja un resumen amable en la propia PR.

**Avisos que no bloquean** (tu **Microrrelato** se publicará igualmente):

- Pasar de 250 palabras en el cuerpo (por ejemplo: *«Tu microrrelato tiene 263 palabras; el objetivo son 250. No pasa nada, se publicará igual»*).
- Alguna clave desconocida en el frontmatter.
- Algún archivo extra que no sea `.md` junto a tus **Microrrelatos** válidos.

**Errores que sí tendrás que arreglar antes de aceptar la PR**:

- La carpeta se llama literalmente `tu-usuario` (ver [cómo renombrarla desde la propia PR](#carpeta-y-nombre-del-archivo)).
- El archivo no está en UTF-8 válido o tiene un frontmatter abierto con `---` sin cerrar.
- El cuerpo del **Microrrelato** está vacío.
- Hay subcarpetas dentro de tu carpeta de **Autor** o la carpeta no contiene ningún `.md`.
- El nombre del archivo no produce un enlace válido o choca con otro archivo tuyo de la misma semana.
- El archivo está fuera de una semana existente con `reto.md` válido.

Si surge algún error, el resumen de la PR te dirá exactamente qué ocurre y cómo arreglarlo.

## Si ya usas Git

Si prefieres escribir en local con tu editor habitual:

1. Haz un *fork* del repositorio y clónalo en tu equipo.
2. Crea tu archivo en `retos/<YYYY>/w<WW>/<tu-usuario>/<archivo>.md`.
3. Comprueba cómo se ve en el navegador con el servidor local (muestra los mismos avisos y errores que la PR):
   ```bash
   python3 scripts/preview.py
   ```
   Si quieres probarlo desde el móvil en tu misma red local, usa `python3 scripts/preview.py --movil`. También puedes pasar la validación estricta con `python3 scripts/build_site.py --strict`.
4. Haz commit, sube tu rama y abre una Pull Request contra `main`.

## Editar o retirar un microrrelato

- **Editar**: abre tu archivo `.md` en GitHub, pulsa el icono del lápiz (**Edit this file**), haz los cambios y envía una nueva Pull Request.
- **Retirar**: abre tu archivo `.md` en GitHub, despliega el menú `⋯` → **Delete file** y envía una Pull Request borrándolo. Ten en cuenta que, al retirar un **Microrrelato**, el archivo se elimina y su enlace compartido deja de funcionar (no existe un estado «retirado»).

## Convivencia

Queremos que este sea un rincón acogedor donde apetezca compartir textos:

- **Respeto básico** hacia todas las personas que leen y escriben aquí.
- **Los temas difíciles son bienvenidos**: la ficción puede ser oscura, triste o incómoda; basta con acompañarla de un **Aviso de contenido** cuando convenga.
- **Nada de ataques a personas reales**, acoso ni exposición de datos personales.
- Si alguna Pull Request se pasa de la raya, no se acepta y lo comentamos con amabilidad en la propia PR.

## Licencia

Cada **Autor** conserva íntegramente los derechos sobre sus **Microrrelatos**. Al enviar tu microrrelato aceptas que se publique aquí bajo la licencia [Creative Commons Reconocimiento-NoComercial-SinObraDerivada 4.0 Internacional (CC BY-NC-ND 4.0)](LICENSE).
