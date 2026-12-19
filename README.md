# La Bolsa Club

Competencia amistosa de portafolios de acciones a **1 año** entre **Sari, Arturo, Diego y Beto**, con el **S&P 500 (`VOO`)** como punto de referencia.

El sitio ya está desplegado en **GitHub Pages**:
- **Tablero en vivo:** https://lopez12.github.io/bolsa_club/
- **Repositorio:** https://github.com/lopez12/bolsa_club

No requiere cuentas, servidor propio ni base de datos. Los jugadores generan su distribución en un archivo JSON y GitHub Actions procesa y publica los resultados automáticamente.

## Reglas rápidas

- **Presupuesto virtual:** `$100,000 MXN` por participante (y para el benchmark `VOO`).
- **Distribución:** 8 acciones asignadas en el draft, entre **5% y 30%** cada una (máximo 2 decimales) y exactamente **100%** en total.
- **Rebalanceo único:** cada participante puede redistribuir su portafolio **una sola vez** durante la temporada. El nuevo reparto parte del valor total actual sin reiniciar el rendimiento.
- **Moneda y precios:** cada acción se mide por su cambio porcentual en su moneda original (`USD` o `MXN`), aplicado directamente al monto virtual en MXN. No incluye dividendos ni tipo de cambio.
- **Duración:** 365 días a partir del procesamiento de la primera asignación inicial (que también activa `VOO`).

## Cómo participar (jugadores)

1. Abre el [tablero en vivo](https://lopez12.github.io/bolsa_club/).
2. Haz clic en **Crear asignación**, elige tu nombre y entra a tu portafolio.
3. Reparte el **100%** entre tus 8 acciones (5%–30% por acción) y descarga el archivo JSON:
   - Primera asignación: `<Nombre>-initial.json` (ej. `Sari-initial.json`).
   - Único rebalanceo: `<Nombre>-rebalance.json` (ej. `Sari-rebalance.json`).
4. Envía ese archivo al administrador (o abre un Pull Request agregándolo a `submissions/` sin cambiar su nombre). **Descargar el archivo o abrir el PR no aplica el cambio.**

## Cómo procesar asignaciones (administrador)

1. Verifica que el archivo provenga del jugador correcto y súbelo **sin cambiar su nombre** a la carpeta `submissions/` en la rama principal (`main`).
2. Al hacer push a la rama principal, el workflow **Actualizar y publicar La Bolsa Club** se ejecuta automáticamente:
   - Valida el archivo y las reglas (`python -m unittest -v`).
   - Obtiene precios desde Yahoo Finance (`market.py`).
   - Registra el snapshot en `data/history.json` y republica GitHub Pages.
3. Confirma en la pestaña **Actions** que la ejecución haya terminado en verde.

**Importante:**
- Sube cada archivo **después** de que el anterior se haya procesado correctamente.
- No modifiques, renombres ni elimines archivos ya procesados ni edites `data/history.json`: el sistema valida su hash SHA-256 y detiene la publicación si cambia.
- Al ser un repositorio público, no subas información privada.

## Actualizaciones, fechas y precios

- **Automatización:** GitHub Actions actualiza y republica el tablero en cada push a `main`, manualmente (`workflow_dispatch`) y de forma programada cada 15 minutos. GitHub puede retrasar u omitir ejecuciones programadas.
- **Fecha de entrada efectiva:** la fecha del commit queda como referencia, pero **los precios y el inicio efectivo se fijan cuando GitHub Actions procesa el archivo**, no cuando el jugador lo descarga.
- **Cierre de temporada:** al cumplirse los 365 días desde el inicio de `VOO`, se rechazan nuevas asignaciones/rebalanceos y se usa el último cierre diario anterior al día UTC del vencimiento.
- **Cotizaciones:** provienen de Yahoo Finance (servicio no oficial que puede limitar o fallar). La etiqueta «Actualizado» indica cuándo se generó el tablero, no la hora exacta de cada cotización. Si falta un precio, se muestra un aviso y no se inventan valores.

## Desarrollo local

Requiere Python 3.11 o posterior:

```powershell
python -m unittest -v
python build_site.py
python -m http.server 8000 --directory _site
```

Abre `http://127.0.0.1:8000` en el navegador. Los archivos de `submissions/` deben estar en un commit de Git para que `build_site.py` registre su fecha de incorporación.

---

Competencia de entretenimiento con dinero virtual. No constituye asesoría financiera.
