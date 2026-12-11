# Banco de retos

El **Banco de retos** guarda la colección curada de **Temas** y **Restricciones** desde la que cada lunes se sortea el **Reto** semanal en `banco/retos.json`.

En cada sorteo:

- No se repite un **Tema** hasta haber recorrido todos los disponibles.
- No se repite la misma categoría de **Restricción** dos semanas seguidas.
- No se repite una **Restricción** hasta haber agotado las de su categoría.

## Estructura de `banco/retos.json`

El archivo está codificado en UTF-8 y tiene dos claves: una lista de `temas` y un objeto de `restricciones` agrupado por las 5 categorías canónicas.

```json
{
  "temas": ["Brújula", "Ventana"],
  "restricciones": {
    "Tono o género": ["En tono de humor seco"],
    "Elemento obligatorio": ["Debe aparecer una llave oxidada"],
    "Inicio o cierre": ["Termina con una pregunta"],
    "Voz / punto de vista": ["En segunda persona"],
    "Regla formal ligera": ["Todo ocurre en menos de un minuto"]
  }
}
```

## Las 5 categorías canónicas de Restricción

Todas las **Restricciones** deben ser ligeras, inspiradoras y compatibles con un **Microrrelato** de unas 250 palabras. Se clasifican exactamente en estas cinco categorías:

1. **`Tono o género`**: sugiere el registro, el ambiente o el molde narrativo (por ejemplo, humor seco, carta íntima o crónica breve).
2. **`Elemento obligatorio`**: introduce un objeto, detalle o presencia concreta que aparece en la escena.
3. **`Inicio o cierre`**: propone cómo empieza o cómo termina el texto.
4. **`Voz / punto de vista`**: plantea desde qué perspectiva se cuenta (segunda persona, un testigo secundario, una voz coral...).
5. **`Regla formal ligera`**: añade un pequeño juego de forma, ritmo o tiempo fácil de cumplir sin encorsetar la escritura.

## Cómo proponer nuevas ideas

Puedes aportar nuevos **Temas** o **Restricciones** de dos maneras:

1. **Con el formulario de GitHub Issue** (la forma más rápida): abre [«Proponer Tema o Restricción»](https://github.com/alfocal/just-relax-and-write/issues/new?template=proponer-reto.yml). La propuesta recibe automáticamente la etiqueta `banco` y quien mantiene el proyecto incorpora al JSON las ideas aceptadas.
2. **Con una Pull Request editando `banco/retos.json`**: ideal si ya usas GitHub o quieres añadir varias propuestas de una vez. Recuerda mantener el JSON en UTF-8, usar solo las 5 categorías canónicas exactas y evitar textos vacíos o duplicados (puedes comprobarlo en local con `python3 scripts/build_site.py --strict`).
