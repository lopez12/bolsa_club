# La Bolsa Club

Sitio estático para una competencia virtual de portafolios. No requiere cuentas, servidor propio ni base de datos. Los jugadores descargan sus distribuciones; el administrador las incorpora al repositorio y GitHub Actions procesa y publica los resultados en GitHub Pages.

## Publicar en GitHub Pages

1. Crea un repositorio en GitHub y sube estos archivos a su rama principal. GitHub Pages debe estar disponible para el repositorio y su plan.
2. En **Settings → Pages → Build and deployment**, selecciona **GitHub Actions** como fuente.
3. En **Settings → Actions → General → Workflow permissions**, habilita escritura para `GITHUB_TOKEN` si el repositorio o la organización no la permite. Las reglas de protección de la rama deben permitir a GitHub Actions crear commits en ella; no desactives protecciones sin evaluar sus consecuencias.
4. En **Actions**, ejecuta el workflow **Actualizar y publicar La Bolsa Club** mediante **Run workflow**, o espera a que se ejecute después de subir los archivos. El enlace publicado aparece en el paso de despliegue. Si falla, consulta el registro del workflow y corrige el error antes de reintentarlo.

El workflow corre al actualizar la rama principal, manualmente y cada 15 minutos. GitHub puede retrasar o incluso saltarse ejecuciones programadas y Yahoo puede limitar o rechazar solicitudes; no se garantiza actualización en tiempo real. La fecha «Actualizado» indica cuándo se generó el tablero, no la hora de cada cotización.

## Flujo para jugadores y administrador

1. El jugador abre la página, elige **Crear asignación**, selecciona su nombre y distribuye el presupuesto. La interfaz exige 8 acciones, entre 5% y 30% por acción y exactamente 100% en total.
2. Descarga el archivo JSON y se lo envía al administrador, o abre un PR para añadirlo a `submissions` sin cambiar su nombre. Descargarlo o abrir el PR **no** aplica el cambio.
3. El administrador revisa que venga del jugador correcto y lo sube, sin cambiar su nombre, a la carpeta `submissions` de la rama principal. Ejemplo: `submissions/Sari-initial.json`. Solo el administrador debe tener permisos de escritura; no hay autenticación de jugadores.
4. El workflow valida nuevamente el archivo y obtiene precios. Si todo es correcto guarda un registro en `data/history.json` y publica el tablero. Verifica que la ejecución haya terminado correctamente. Si falla, no se acepta la solicitud ni se publican precios inventados: corrige el problema y ejecuta el workflow de nuevo.
5. Para el único rebalanceo, el jugador vuelve a crear su distribución desde su portafolio y envía el archivo `Sari-rebalance.json` (o el nombre correspondiente). El administrador lo sube de la misma manera. El valor total anterior se calcula con los mismos precios que sirven como nueva base.

Sube cada archivo después de que el anterior se haya procesado correctamente. No modifiques, renombres ni elimines archivos ya procesados ni edites el historial: el sistema verifica el contenido de cada solicitud y detiene la publicación si cambia. El historial y los archivos subidos son públicos en un repositorio público, así que no incluyas información privada.

## Fechas y precios

La fecha del commit que agrega cada archivo queda registrada como referencia; **los precios y el inicio efectivo se fijan cuando GitHub Actions procesa exitosamente el archivo**, no cuando se descarga ni necesariamente en el instante exacto de la subida. GitHub puede tardar en ejecutar la tarea o el proveedor puede fallar. Un reintento usa los precios disponibles al reintentar, no finge recuperar una cotización histórica del instante de subida. Si un retraso no es aceptable, revisa la ejecución antes de dar por iniciada la competencia.

El primer archivo inicial procesado fija también VOO y arranca una temporada de 365 días. Después se rechazan asignaciones y rebalanceos. Para el resultado final se utiliza el último cierre diario anterior al día UTC del vencimiento. Cada posición conserva su precio y fecha de mercado; las fechas de procesamiento y de incorporación están en el historial.

Los precios provienen de Yahoo Finance en su moneda original, sin conversión cambiaria ni dividendos. El servicio no es oficial y puede dejar de funcionar, limitar solicitudes o retirar símbolos. Si falta una cotización durante una actualización, el tablero indica el error y no calcula el valor de ese portafolio.

## Probar localmente

Requiere Python 3.11 o posterior. Para construir el sitio vacío y verlo:

```powershell
python build_site.py
python -m http.server 8000 --directory _site
```

Abre `http://127.0.0.1:8000`. Los archivos de solicitudes deben estar en un commit de Git para que el generador pueda registrar su incorporación. Para validar las reglas ejecuta `python -m unittest -v`.

Si existe una base SQLite de una versión anterior, no se importa automáticamente; consérvala como respaldo y no la subas al repositorio.

Competencia de entretenimiento con dinero virtual. No constituye asesoría financiera.
