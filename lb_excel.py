# -*- coding: utf-8 -*-
"""Exportacion de los calculos de Lookback in Arreas a un archivo .xlsx."""

from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# Paleta de marca ERS
PETROLEO = "0F3D3E"
MENTA = "DCEBE6"
BRUMA = "F2F4F3"
BLANCO = "FFFFFF"
GRAFITO = "253331"
BORDE = "768681"
FUENTE = "Calibri"

_THIN = Side(style="thin", color=BORDE)
_BORDE = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _formato_pct(dec):
    return "0." + "0" * dec + "%" if dec > 0 else "0%"


def _formato_num(dec):
    return "#,##0." + "0" * dec if dec > 0 else "#,##0"


def _formato_moneda():
    return '"$"#,##0.00'


def _titulo(ws, fila, texto, columnas, subtitulo=False):
    ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=columnas)
    c = ws.cell(row=fila, column=1, value=texto)
    c.font = Font(
        name=FUENTE, bold=True,
        color=PETROLEO if subtitulo else BLANCO,
        size=11 if subtitulo else 16,
    )
    c.fill = PatternFill("solid", fgColor=BRUMA if subtitulo else PETROLEO)
    c.alignment = Alignment(horizontal="left", vertical="center")
    return c


def _seccion(ws, fila, texto, columnas):
    ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=columnas)
    c = ws.cell(row=fila, column=1, value=texto)
    c.font = Font(name=FUENTE, bold=True, color=PETROLEO, size=11)
    c.fill = PatternFill("solid", fgColor=MENTA)
    c.alignment = Alignment(horizontal="left", vertical="center")
    return c


def _dato(ws, fila, etiqueta, valor, formato=None, negrita=False):
    a = ws.cell(row=fila, column=1, value=etiqueta)
    a.font = Font(name=FUENTE, bold=True, color=GRAFITO, size=10)
    a.border = _BORDE
    a.alignment = Alignment(horizontal="left", vertical="center")
    b = ws.cell(row=fila, column=2, value=valor)
    b.font = Font(name=FUENTE, bold=negrita, color=GRAFITO, size=10)
    b.border = _BORDE
    b.alignment = Alignment(horizontal="left", vertical="center")
    if formato:
        b.number_format = formato
    return b


def _hoja_resumen(wb, datos):
    ws = wb.active
    ws.title = "Resumen"
    ws.sheet_view.showGridLines = False

    _titulo(ws, 1, f"Lookback in Arreas — {datos['metodo']}", 4)
    _titulo(ws, 2, "Resumen del cálculo", 4, subtitulo=True)
    generado = datetime.now().strftime("%d/%m/%Y %H:%M")
    c = ws.cell(row=3, column=1, value=f"Generado: {generado}")
    c.font = Font(name=FUENTE, color=BORDE, size=9, italic=True)

    _seccion(ws, 5, "Datos de entrada", 4)
    _dato(ws, 6, "Metodología", datos["metodo"])
    _dato(ws, 7, "Calendario", datos["calendario"])
    _dato(ws, 8, "Fecha inicio", datos["inicio"], "dd/mm/yyyy")
    _dato(ws, 9, "Fecha fin (día de pago)", datos["final"], "dd/mm/yyyy")
    _dato(
        ws, 10, "Periodo de intereses",
        f"{datos['inicio'].strftime('%d/%m/%Y')} a "
        f"{datos['final_periodo'].strftime('%d/%m/%Y')}",
    )
    _dato(ws, 11, "Saldo insoluto", datos["capital"], _formato_moneda())
    _dato(ws, 12, "Margen (%)", datos["margen"] / 100.0, _formato_pct(datos["dec_tasa"]))
    _dato(ws, 13, "Lookback (días hábiles)", datos["lookback"], "#,##0")
    _dato(ws, 14, "Decimales cálculo", datos["dec_calc"], "#,##0")
    _dato(ws, 15, "Decimales tasa", datos["dec_tasa"], "#,##0")

    n = len(datos["detalle"])
    ultima = n + 1
    rango_factor = f"'Desglose diario'!E2:E{ultima}"
    rango_dias = f"'Desglose diario'!A2:A{ultima}"

    _seccion(ws, 17, "Resultados", 4)
    _dato(ws, 18, "Días hábiles (d_b)", f"=COUNTA({rango_dias})", "#,##0")
    _dato(ws, 19, "Días calendario (d_c)", "=B9-B8", "#,##0")
    _dato(ws, 20, "Producto de factores", f"=PRODUCT({rango_factor})",
          _formato_num(datos["dec_calc"]))
    _dato(ws, 21, "Tasa calculada (compuesta)",
          "=ROUND((B20-1)*360/B19*100,B15)/100",
          _formato_pct(datos["dec_tasa"]), negrita=True)
    _dato(ws, 22, "Tasa integrada",
          "=ROUND(B21*100+B12*100,B15)/100",
          _formato_pct(datos["dec_tasa"]), negrita=True)
    _dato(ws, 23, "Intereses", "=B11*B22*B19/360",
          _formato_moneda(), negrita=True)

    _seccion(ws, 25, "Fórmulas aplicadas", 4)
    notas = [
        "Factor_i = ROUND(1 + R_i × n_i / 360, decimales cálculo)",
        "Producto = PRODUCTO(Factor_i)",
        "Tasa calculada = ROUND((Producto − 1) × 360 / d_c × 100, decimales tasa)",
        "Tasa integrada = ROUND(Tasa calculada + Margen, decimales tasa)",
        "Intereses = Saldo insoluto × Tasa integrada × d_c / 360",
    ]
    fila = 26
    for nota in notas:
        ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=4)
        c = ws.cell(row=fila, column=1, value=nota)
        c.font = Font(name=FUENTE, color=GRAFITO, size=9)
        c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        fila += 1

    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 14
    ws.column_dimensions["D"].width = 14
    ws.row_dimensions[1].height = 26
    ws.sheet_view.zoomScale = 100


def _hoja_detalle(wb, datos):
    ws = wb.create_sheet("Desglose diario")
    ws.sheet_view.showGridLines = False

    titulos = ["Día periodo", "Tasa publicada en", "R (%)", "n_i", "Factor"]
    for col, titulo in enumerate(titulos, start=1):
        c = ws.cell(row=1, column=col, value=titulo)
        c.font = Font(name=FUENTE, bold=True, color=BLANCO, size=10)
        c.fill = PatternFill("solid", fgColor=PETROLEO)
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = _BORDE

    dec_calc = datos["dec_calc"]
    for idx, (dia, fecha_tas, R, n_i, factor) in enumerate(datos["detalle"], start=2):
        valores = (
            (1, dia, "dd/mm/yyyy", "left"),
            (2, fecha_tas, "dd/mm/yyyy", "left"),
            (3, R, "0.0000%", "right"),
            (4, n_i, "#,##0", "right"),
            (5, f"=ROUND(1+C{idx}*D{idx}/360,{dec_calc})",
             _formato_num(dec_calc), "right"),
        )
        for col, valor, formato, alinear in valores:
            c = ws.cell(row=idx, column=col, value=valor)
            c.font = Font(name=FUENTE, color=GRAFITO, size=10)
            c.border = _BORDE
            c.alignment = Alignment(horizontal=alinear, vertical="center")
            c.number_format = formato
        if idx % 2 == 0:
            for col in range(1, 6):
                ws.cell(row=idx, column=col).fill = PatternFill("solid", fgColor=BRUMA)

    for col, ancho in enumerate((14, 18, 12, 8, 18), start=1):
        ws.column_dimensions[get_column_letter(col)].width = ancho
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:E{len(datos['detalle']) + 1}"
    ws.sheet_view.zoomScale = 100


def exportar_calculos(ruta, datos):
    """Genera el archivo .xlsx con el resumen y el desglose diario."""
    wb = Workbook()
    wb.properties.creator = "Lookback in Arreas"
    wb.properties.title = f"Lookback in Arreas — {datos['metodo']}"
    _hoja_resumen(wb, datos)
    _hoja_detalle(wb, datos)
    # Excel recalcula las formulas al abrir el archivo.
    wb.calculation.fullCalcOnLoad = True
    wb.save(ruta)
