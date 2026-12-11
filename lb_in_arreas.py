import sys
from datetime import datetime, date, timedelta

import holidays
import requests
from holidays.countries.mexico import Mexico

SERIE = "SF331451"
URL = (
    "https://www.banxico.org.mx/SieAPIRest/service/v1/series/"
    + SERIE
    + "/datos/{ini}/{fin}"
)
URL_SOFR = "https://markets.newyorkfed.org/api/rates/secured/sofr/search.json"


class CalendarioCNBV(Mexico):
    """Calendario de dias inhabiles CNBV/Banxico.

    ``holidays.Mexico`` no incluye el 2 de noviembre (Dia de Muertos) ni el
    12 de diciembre (Virgen de Guadalupe), fechas en las que Banxico no
    publica tasa. Se agregan para que el calculo y la lista de feriados
    reflejen los dias realmente inhabiles.
    """

    def _populate(self, year):
        super()._populate(year)
        self[date(year, 11, 2)] = "Día de Muertos"
        self[date(year, 12, 12)] = "Día de la Virgen de Guadalupe"


def es_habil(d, feriados):
    return d.weekday() < 5 and d not in feriados


def dias_habiles(a, b, feriados):
    out = []
    d = a
    while d <= b:
        if es_habil(d, feriados):
            out.append(d)
        d += timedelta(days=1)
    return out


def desplazar_dias_habiles(fecha, n, feriados):
    """Retrocede n dias habiles desde fecha (lookback in arreas)."""
    d = fecha
    contados = 0
    while contados < n:
        d -= timedelta(days=1)
        if es_habil(d, feriados):
            contados += 1
    return d


def feriados_del_periodo(inicio, final, feriados):
    """Lista de feriados (fecha, nombre) dentro de [inicio, final]."""
    out = []
    d = inicio
    while d <= final:
        if d in feriados:
            out.append((d, feriados.get(d)))
        d += timedelta(days=1)
    return out


def feriados_relevantes(inicio, final, lookback, feriados):
    """Feriados que afectan el calculo del periodo.

    Incluye los feriados del periodo con intereses y los que caen en la
    ventana de observacion de tasas (desde la primera fecha de observacion
    hasta el ultimo dia del periodo). El dia de pago no se incluye.
    """
    final_periodo = final - timedelta(days=1)
    periodo = dias_habiles(inicio, final_periodo, feriados)
    if not periodo:
        return []
    primera_obs = desplazar_dias_habiles(periodo[0], lookback, feriados)
    return feriados_del_periodo(primera_obs, final_periodo, feriados)


def obtener_tasas_banxico(ini, fin, token):
    r = requests.get(
        URL.format(ini=ini.strftime("%Y-%m-%d"), fin=fin.strftime("%Y-%m-%d")),
        headers={"Bmx-Token": token},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    tasas = {}
    for dato in data["bmx"]["series"][0]["datos"]:
        if dato.get("dato") in (None, "", "N/E"):
            continue
        fecha = datetime.strptime(dato["fecha"], "%d/%m/%Y").date()
        tasas[fecha] = float(dato["dato"].replace(",", "")) / 100.0
    return tasas


def obtener_tasas_sofr(ini, fin):
    r = requests.get(
        URL_SOFR,
        params={"startDate": ini.strftime("%Y-%m-%d"), "endDate": fin.strftime("%Y-%m-%d")},
        timeout=30,
    )
    r.raise_for_status()
    tasas = {}
    for dato in r.json()["refRates"]:
        fecha = datetime.strptime(dato["effectiveDate"], "%Y-%m-%d").date()
        tasas[fecha] = float(dato["percentRate"]) / 100.0
    return tasas


def calcular_desde_detalle(capital, inicio, final, margen, dec_calc, dec_tasa,
                           detalle_base):
    """Recalcula con decimales/capital/margen nuevos sin consultar la API.

    ``detalle_base`` es la lista de tuplas (dia, fecha_tasa, R, n_i) ya
    resuelta con las tasas publicadas. Solo se re-redondean los factores.
    """
    final_periodo = final - timedelta(days=1)
    d_c = (final - inicio).days
    d_b = len(detalle_base)
    if d_c <= 0 or d_b == 0:
        raise ValueError("El periodo no tiene días hábiles.")

    producto = 1.0
    detalle = []
    for dia, fecha_tas, R, n_i in detalle_base:
        factor = round(1 + R * n_i / 360.0, dec_calc)
        producto *= factor
        detalle.append((dia, fecha_tas, R, n_i, factor))

    tasa_compuesta = (producto - 1) * 360.0 / d_c
    tasa_compuesta_pct = round(tasa_compuesta * 100, dec_tasa)
    tasa_final_pct = round(tasa_compuesta_pct + margen, dec_tasa)
    intereses = capital * (tasa_final_pct / 100.0) * d_c / 360.0

    return {
        "periodo": [t[0] for t in detalle_base],
        "final_periodo": final_periodo,
        "d_b": d_b,
        "d_c": d_c,
        "producto": producto,
        "detalle": detalle,
        "detalle_base": list(detalle_base),
        "tasa_pct": tasa_compuesta_pct,
        "tasa_final": tasa_final_pct,
        "intereses": intereses,
    }


def calcular_detalle(capital, inicio, final, margen, lookback, dec_calc, dec_tasa,
                     feriados, obtener_tasas):
    """Calculo Lookback in Arreas compartido por consola y GUI.

    Para cada dia habil del periodo se toma la tasa publicada lookback dias
    habiles antes (no se exige que el propio dia tenga tasa publicada, pues
    puede ser una fecha aun no publicada, p. ej. el dia de hoy o manana).
    """
    final_periodo = final - timedelta(days=1)
    periodo = dias_habiles(inicio, final_periodo, feriados)
    if not periodo:
        raise ValueError("No hay días hábiles en el periodo.")

    # Ventana de consulta amplia: garantiza historial suficiente para el
    # lookback aun contando fines de semana y feriados.
    margen_lookback = max(90, lookback * 4)
    ventana_ini_calc = final_periodo - timedelta(days=margen_lookback)
    ventana_ini_original = inicio - timedelta(days=max(60, lookback * 3))
    ventana_ini = min(ventana_ini_original, ventana_ini_calc)

    tasas_pub = obtener_tasas(ventana_ini, final_periodo)
    fechas_tasas = sorted(tasas_pub)
    if not fechas_tasas:
        raise ValueError("La API no devolvió tasas para el rango solicitado.")

    detalle_base = []
    for i, dia in enumerate(periodo):
        objetivo = desplazar_dias_habiles(dia, lookback, feriados)
        candidatas = [f for f in fechas_tasas if f <= objetivo]
        if not candidatas:
            raise ValueError(
                f"Faltan tasas publicadas para el día {dia} "
                f"(se requiere la tasa de {objetivo} o la última anterior)."
            )
        fecha_tas = candidatas[-1]
        R = tasas_pub[fecha_tas]
        siguiente = periodo[i + 1] if i + 1 < len(periodo) else final
        n_i = (siguiente - dia).days
        detalle_base.append((dia, fecha_tas, R, n_i))

    return calcular_desde_detalle(
        capital, inicio, final, margen, dec_calc, dec_tasa, detalle_base
    )


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    metodo = input("Metodología (TIIE/SOFR) [Enter=TIIE]: ").strip().upper() or "TIIE"
    if metodo not in ("TIIE", "SOFR"):
        print("Metodología no válida (usa TIIE o SOFR).")
        return
    es_tiie = metodo == "TIIE"
    token = input("Token de Banxico: ").strip() if es_tiie else None
    capital = float(input("Capital: "))
    inicio = datetime.strptime(input("Fecha inicio (AAAA-MM-DD): "), "%Y-%m-%d").date()
    final = datetime.strptime(input("Fecha fin (AAAA-MM-DD): "), "%Y-%m-%d").date()
    margen = float(input("Margen (%): "))
    lookback = int(input("Lookback (días hábiles): "))
    dec_calc_txt = input("Decimales cálculo (Enter=8): ").strip()
    dec_calc = int(dec_calc_txt) if dec_calc_txt else 8
    dec_tasa_txt = input("Decimales tasa (Enter=4): ").strip()
    dec_tasa = int(dec_tasa_txt) if dec_tasa_txt else 4
    if dec_calc < 0 or dec_tasa < 0:
        print("Los decimales deben ser enteros positivos.")
        return

    feriados = CalendarioCNBV() if es_tiie else holidays.US()
    obtener = (
        (lambda a, b: obtener_tasas_banxico(a, b, token))
        if es_tiie
        else obtener_tasas_sofr
    )

    try:
        res = calcular_detalle(
            capital, inicio, final, margen, lookback, dec_calc, dec_tasa,
            feriados, obtener,
        )
    except ValueError as e:
        print(f"Error: {e}")
        return

    d_b = res["d_b"]
    d_c = res["d_c"]
    producto = res["producto"]
    detalle = res["detalle"]
    tasa_compuesta_pct = res["tasa_pct"]
    tasa_final_pct = res["tasa_final"]
    intereses = res["intereses"]

    print("\n----- L O O K B A C K   I N   A R R E A S -----")
    print(f"Metodología:  {metodo} (calendario {'CNBV/México' if es_tiie else 'FED/EE. UU.'})")
    print(f"Capital:           ${capital:,.2f}")
    print(f"Periodo:           {inicio} a {final}")
    print(f"Días hábiles(d_b): {d_b} | Días calendario(d_c): {d_c} | Lookback: {lookback}")
    print(f"Decimales cálculo: {dec_calc} | Decimales tasa: {dec_tasa}")
    print("\n--- Paso 1: Desglose diario (lookback in arreas) ---")
    print(f"{'Día periodo':<12}{'Tasa pub. en':<14}{'R (%)':>8}{'n_i':>5}{'Factor (1+R·n/360)':>{20+max(dec_calc-8,0)}}")
    for dia, fecha_tas, R, n_i, factor in detalle:
        print(f"{dia!s:<12}{fecha_tas!s:<14}{R*100:>8.4f}{n_i:>5}{factor:>{20+max(dec_calc-8,0)}.{dec_calc}f}")
    print(f"\n--- Paso 2: Compuesto del periodo ---")
    print(f"Producto de factores:  {producto:.{max(dec_calc,10)}f}")
    print(f"Producto - 1:          {producto - 1:.{max(dec_calc,10)}f}")
    print(f"Tasa = (prod-1)×360/{d_c}: {tasa_compuesta_pct:.{dec_tasa}f} %")
    print(f"Tasa compuesta (redondeo {dec_tasa} dec): {tasa_compuesta_pct:.{dec_tasa}f} %")
    print(f"\n--- Paso 3: Tasa Integrada ---")
    print(f"Tasa final = {tasa_compuesta_pct:.{dec_tasa}f}% + {margen:.{dec_tasa}f}% = {tasa_final_pct:.{dec_tasa}f}%")
    print(f"\n--- Paso 4: Intereses (base 360) ---")
    print(f"Intereses = ${capital:,.2f} × {tasa_final_pct:.{dec_tasa}f}% × {d_c}/360")
    print(f"          = ${capital * (tasa_final_pct/100.0):,.2f} × {d_c}/360")
    print(f"          = ${intereses:,.2f}")


if __name__ == "__main__":
    main()
