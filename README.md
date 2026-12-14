# LB-in-arreas

Programa para calcular intereses bajo la metodología de tasa **Lookback in Arreas**, con dos variantes:

| Pestaña | Tasa | Fuente | Calendario | Token |
|---|---|---|---|---|
| **TIIE** | TIIE diaria (serie `SF331451`) | [API de Banxico](https://www.banxico.org.mx/SieAPIRest/service/v1/token) | Días hábiles de la CNBV/Banxico (sin fines de semana ni feriados de México, incluidos el 2 de noviembre y el 12 de diciembre) | Requerido |
| **SOFR** | SOFR diaria | [NY Fed Markets Data API](https://markets.newyorkfed.org/static/docs/markets-api.html) | Días inhábiles de la Reserva Federal (sin fines de semana ni feriados de EE. UU.) | No requiere |

## Características

- Periodo de intereses calculado solo con días hábiles del calendario correspondiente (CNBV/Banxico para TIIE, FED para SOFR). Para TIIE se agregan el 2 de noviembre (Día de Muertos) y el 12 de diciembre (Virgen de Guadalupe), fechas en las que Banxico no publica tasa.
- Obtención de tasas vía APIs:
  - **TIIE**: `GET https://www.banxico.org.mx/SieAPIRest/service/v1/series/SF331451/datos/{ini}/{fin}` (requiere el token que se genera en la [página oficial de la SIE-API de Banxico](https://www.banxico.org.mx/SieAPIRest/service/v1/token); fechas de respuesta en formato `dd/mm/aaaa`).
  - **SOFR**: `GET https://markets.newyorkfed.org/api/rates/secured/sofr/search.json?startDate=aaaa-mm-dd&endDate=aaaa-mm-dd` (sin token; fechas de respuesta en formato `aaaa-mm-dd`).
- Tasa compuesta capitalizando en cada día hábil del periodo:

  $$\text{Tasa}=\left[\prod _{i=1}^{d_{b}}\left(1+\frac{R_{i}\times n_{i}}{N}\right)-1\right]\times \frac{N}{d_{c}}$$

- Redondeo configurable: decimales de cálculo (factores) y decimales de tasa, con valores por defecto 8/4 en TIIE y 9/5 en SOFR. La tasa compuesta se redondea **antes** de sumar el margen y la tasa integrada se vuelve a redondear (doble redondeo); los intereses se calculan con esa tasa integrada.
- Intereses con base 360 días (convención ACT/360).
- Desplazamiento del lookback por **días hábiles del calendario**: para cada día del periodo se toma la tasa publicada `lookback` días hábiles antes, sin exigir que el propio día ya tenga tasa publicada (por ejemplo, si el último día del periodo aún no se ha publicado).
- Campo **Días feriados** que incluye tanto los feriados del periodo con intereses como los de la ventana de observación de tasas (desde la fecha de observación del primer día del periodo hasta su último día), de modo que se ven, por ejemplo, el feriado del periodo y el inhábil que desplaza la tasa de su primer día.
- Interfaz gráfica en Tkinter con la **paleta de marca ERS** (bruma, petróleo profundo, menta pálida y azul tinta; TIIE en petróleo y SOFR en azul), calendarios desplegables (`tkcalendar`), tabla del desglose diario y fórmulas LaTeX de la tasa. El logo ERS se muestra a la derecha de la barra de pestañas y el monograma se usa como icono de la ventana. Debajo de los botones se resaltan dos resultados copiables: **Intereses** y **Tasa calculada** (la tasa integrada usada en el cálculo, con la tasa compuesta y el margen como referencia), cada uno con su botón «Copiar». Se muestra el campo **Días feriados** con los feriados que afectan el cálculo (o la leyenda «No hay días inhábiles en el periodo ni en la ventana de observación de tasa»). En el panel derecho, **Cálculo de intereses** va primero y debajo **Desglose diario**, ambos a todo el ancho disponible.
- Botones separados **Calcular**, **Recalcular**, **Detalle tasa** y **Descargar cálculos**: «Calcular» consulta las tasas a la API; «Recalcular» (se habilita tras el primer cálculo) vuelve a calcular con los decimales, capital o margen actuales reutilizando las tasas ya consultadas, sin volver a llamar a la API; «Detalle tasa» (también se habilita tras calcular) abre en una ventana aparte las fórmulas del resultado, liberando espacio en la ventana principal; «Descargar cálculos» exporta un archivo `.xlsx` con el resumen y el desglose diario, usando fórmulas de Excel para que el cálculo sea auditable.
- El archivo `.xlsx` incluye dos hojas: **Resumen** (periodo, saldo insoluto, margen, tasa calculada, tasa integrada, días e intereses) y **Desglose diario** (día del periodo, tasa publicada, R, n_i y factor). Los factores, el producto, las tasas y los intereses quedan como fórmulas de Excel para poder revisar el cálculo dentro del archivo.
- En la pestaña TIIE, el texto **Token Banxico ↗** es un enlace que abre la página oficial donde se genera el token.
- Desglose paso a paso del cálculo.

## Documentación técnica

La metodología completa —definiciones, fórmula, equivalencia con la variante Compound Balance de ARRC/NY Fed, fuentes de datos, calendarios, doble redondeo, supuestos y limitaciones— está en [`Technical-note.pdf`](Technical-note.pdf) (versión compilada) y [`Technical-note.tex`](Technical-note.tex) (fuente LaTeX). Supuestos principales: saldo constante, sin paydowns, sin Payment Delay ni Lockout, base ACT/360 y Lookback Without Observation Shift.

## Instalación

```bash
pip install -r requirements.txt
```

Al ejecutar, la consola pregunta primero por la metodología (`TIIE` o `SOFR`, por defecto TIIE). Solo en TIIE pide el token de Banxico (se genera una sola vez en la [página oficial del token](https://www.banxico.org.mx/SieAPIRest/service/v1/token); cada usuario ingresa el suyo). SOFR no requiere token.

## Uso

Consola:

```bash
python lb_in_arreas.py
```

Interfaz gráfica:

```bash
python lb_gui.py
```

La interfaz tiene dos pestañas —**TIIE** y **SOFR**— con los mismos campos (fecha inicio, fecha fin como día de pago, saldo insoluto, margen, lookback, decimales de cálculo y de tasa). La pestaña TIIE incluye además el campo de token, cuyo texto **Token Banxico ↗** abre la página oficial para generarlo; SOFR no lo necesita. Debajo de los botones se muestran los **Intereses** y la **Tasa calculada** (integrada), ambos copiables. A la derecha se muestran el **Cálculo de intereses** y, debajo, el **Desglose diario** a todo el ancho; las fórmulas del resultado se abren en una ventana aparte con el botón **Detalle tasa**. Usa **Calcular** para consultar tasas y **Recalcular** para repetir el cálculo con otros decimales, capital o margen sin consultar la API de nuevo (si cambias fechas o lookback, vuelve a pulsar «Calcular»). Con **Descargar cálculos** eliges dónde guardar el archivo `.xlsx`.

## Estructura

- `lb_in_arreas.py` — lógica de cálculo (consola).
- `lb_gui.py` — interfaz gráfica Tkinter.
- `lb_brand.py` — recursos de marca: logo de la barra e icono de la ventana.
- `lb_excel.py` — exportación del resumen y desglose diario a `.xlsx`.
- `assets/` — imágenes del logo ERS y guía de recursos de marca.
- `Technical-note.tex` — fuente LaTeX de la nota técnica con la metodología, los supuestos y las limitaciones del cálculo.
- `Technical-note.pdf` — nota técnica compilada, lista para lectura y auditoría.
- `requirements.txt` — dependencias.

## Licencia

Distribuido bajo la licencia [MIT](LICENSE).
