import base64
import io
import tkinter as tk
import webbrowser
from datetime import datetime, timedelta
from tkinter import filedialog, messagebox, ttk

import holidays
from matplotlib.figure import Figure
from PIL import ImageTk
from tkcalendar import Calendar

from lb_brand import imagen_icono, imagen_logo
from lb_excel import exportar_calculos
from lb_in_arreas import (
    CalendarioCNBV,
    calcular_desde_detalle,
    calcular_detalle,
    feriados_relevantes,
    obtener_tasas_banxico,
    obtener_tasas_sofr,
)

URL_TOKEN_BANXICO = "https://www.banxico.org.mx/SieAPIRest/service/v1/token"

# Paleta de marca ERS (seccion A: herramientas de calculo y cruce de informacion)
COMUN = {
    "fondo": "#F2F4F3",      # Bruma
    "campo": "#FFFFFF",      # Blanco
    "caja": "#FFFFFF",       # Blanco (area de resultados)
    "texto": "#253331",      # Grafito
    "ayuda": "#53645F",      # Pizarra
    "borde": "#768681",      # Gris mineral
    "info": "#245F85",       # Azul tinta
    "enc_tabla": "#DCEBE6",  # Menta palida
    "fila_par": "#FFFFFF",   # Blanco
    "fila_imp": "#F2F4F3",   # Bruma
    "resaltado": "#DCEBE6",  # Menta palida
    "tab": "#F2F4F3",        # Pestana activa sobre barra petroleo
    "tab_sel": "#E4E9E7",
    "tab_unsel": "#0F3D3E",  # Petroleo profundo (barra)
    "tab_unsel_txt": "#DCEBE6",
    "tab_unsel_hover": "#16504F",
}

PALETA_TIIE = {
    **COMUN,
    "acento": "#0F3D3E",      # Petroleo profundo
    "acento_osc": "#0A2C2D",
    "tab_txt": "#0F3D3E",
    "nota": "Tasa TIIE diaria (Banxico, serie SF331451) · feriados CNBV · token requerido",
    "dec_calc": 8,
    "dec_tasa": 4,
}

PALETA_SOFR = {
    **COMUN,
    "acento": "#245F85",      # Azul tinta (segunda categoria)
    "acento_osc": "#1B4A68",
    "tab_txt": "#245F85",
    "nota": "Tasa SOFR diaria (New York Fed) · feriados FED · sin token · ACT/360",
    "dec_calc": 9,
    "dec_tasa": 5,
}


def latex_photo(tex, dpi=150):
    fig = Figure(figsize=(2, 1))
    fig.text(0.5, 0.5, f"${tex}$", fontsize=15)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, transparent=True, bbox_inches="tight", pad_inches=0.08)
    return tk.PhotoImage(data=base64.b64encode(buf.getvalue()))


def abrir_calendario(entry, titulo):
    top = tk.Toplevel()
    top.title(titulo)
    top.configure(bg=COMUN["tab_unsel"])
    top.grab_set()
    hoy = datetime.now()
    cal = Calendar(
        top, date_pattern="yyyy-mm-dd", year=hoy.year, month=hoy.month,
        day=hoy.day, font=("Segoe UI", 13), showweeknumbers=False,
        background=COMUN["fondo"], foreground=COMUN["texto"],
        headersbackground=COMUN["tab_unsel"], headersforeground="#FFFFFF",
        selectbackground=COMUN["tab_unsel"], selectforeground="#FFFFFF",
        normalbackground=COMUN["campo"], normalforeground=COMUN["texto"],
        weekendbackground=COMUN["fondo"], weekendforeground=COMUN["texto"],
        othermonthbackground=COMUN["resaltado"],
        othermonthforeground=COMUN["borde"],
        othermonthwebackground=COMUN["resaltado"],
        othermonthweforeground=COMUN["borde"],
        bordercolor=COMUN["tab_unsel"],
    )
    cal.pack(padx=10, pady=10)

    def seleccionar():
        entry.delete(0, tk.END)
        entry.insert(0, cal.get_date())
        top.destroy()

    tk.Button(
        top, text="Aceptar", bg=COMUN["resaltado"], fg=COMUN["tab_unsel"],
        activebackground=COMUN["campo"], activeforeground=COMUN["tab_unsel"],
        bd=0, padx=16, pady=4, cursor="hand2", command=seleccionar,
    ).pack(pady=(0, 10))


def formatear_capital(entry):
    try:
        v = float(entry.get().replace(",", "").replace("$", "").strip())
        entry.delete(0, tk.END)
        entry.insert(0, f"{v:,.2f}")
    except ValueError:
        pass


def leer_entero(valor, nombre):
    try:
        n = int(valor)
    except ValueError:
        raise ValueError(f"{nombre} debe ser un número entero.")
    if n < 0:
        raise ValueError(f"{nombre} debe ser un entero positivo.")
    return n


class Pestana(tk.Frame):
    def __init__(self, master, metodo, paleta, con_token, feriados):
        super().__init__(master, bg=paleta["fondo"])
        self.metodo = metodo
        self.p = paleta
        self.con_token = con_token
        self._feriados = feriados
        self._formulas = []
        self._ultimo = None
        self._export_data = None
        self.intereses_texto = ""
        self.tasa_texto = ""
        self._construir()

    def _entry(self, parent, var, show=""):
        p = self.p
        return tk.Entry(
            parent, textvariable=var, width=20, bg=p["campo"], fg=p["texto"],
            insertbackground=p["texto"], relief="flat", bd=0,
            highlightthickness=1, highlightbackground=p["borde"],
            highlightcolor=p["info"], show=show,
        )

    def _construir(self):
        p = self.p
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        izq = tk.Frame(self, bg=p["fondo"])
        izq.grid(row=0, column=0, sticky="nw", padx=20, pady=10)
        der = tk.Frame(self, bg=p["fondo"])
        der.grid(row=0, column=1, sticky="nsew", padx=20, pady=10)
        der.grid_columnconfigure(0, weight=1)
        self.der = der

        tk.Label(
            izq, text=f"Lookback in Arreas — {self.metodo}",
            font=("Segoe UI", 14, "bold"), fg=p["acento"], bg=p["fondo"],
        ).grid(row=0, column=0, columnspan=3, pady=(10, 2))
        tk.Label(
            izq, text=p["nota"], font=("Segoe UI", 8), fg=p["ayuda"], bg=p["fondo"],
        ).grid(row=1, column=0, columnspan=3, pady=(0, 8))

        self.vars = {}

        tk.Label(izq, text="Fecha inicio:", bg=p["fondo"], fg=p["texto"],
                 font=("Segoe UI", 10)).grid(row=2, column=0, padx=10, pady=4, sticky="e")
        self.vars["inicio"] = tk.StringVar()
        e_inicio = self._entry(izq, self.vars["inicio"])
        e_inicio.grid(row=2, column=1, padx=5, pady=4, sticky="w")
        tk.Button(
            izq, text="📅", width=3, bg=p["acento"], fg="#FFFFFF", font=("Segoe UI", 8),
            activebackground=p["acento_osc"], activeforeground="#FFFFFF", bd=0, relief="flat",
            cursor="hand2",
            command=lambda: abrir_calendario(e_inicio, f"{self.metodo} – Fecha inicio"),
        ).grid(row=2, column=2, padx=5, pady=4)

        tk.Label(izq, text="Fecha fin (día de pago):", bg=p["fondo"], fg=p["texto"],
                 font=("Segoe UI", 10)).grid(row=3, column=0, padx=10, pady=4, sticky="e")
        self.vars["final"] = tk.StringVar()
        e_final = self._entry(izq, self.vars["final"])
        e_final.grid(row=3, column=1, padx=5, pady=4, sticky="w")
        tk.Button(
            izq, text="📅", width=3, bg=p["acento"], fg="#FFFFFF", font=("Segoe UI", 8),
            activebackground=p["acento_osc"], activeforeground="#FFFFFF", bd=0, relief="flat",
            cursor="hand2",
            command=lambda: abrir_calendario(e_final, f"{self.metodo} – Fecha fin"),
        ).grid(row=3, column=2, padx=5, pady=4)

        campos = [
            ("Saldo Insoluto:", "capital"),
            ("Margen (%):", "margen"),
            ("Lookback (días):", "lookback"),
        ]
        if self.con_token:
            campos.append(("Token Banxico:", "token"))
        campos += [
            ("Decimales cálculo:", "dec_calc"),
            ("Decimales tasa:", "dec_tasa"),
        ]
        fila = 4
        for label, key in campos:
            if key == "token":
                lbl = tk.Label(
                    izq, text="Token Banxico ↗", bg=p["fondo"], fg=p["info"],
                    font=("Segoe UI", 10, "underline"), cursor="hand2",
                )
                lbl.grid(row=fila, column=0, padx=10, pady=4, sticky="e")
                lbl.bind("<Button-1>", lambda ev: webbrowser.open(URL_TOKEN_BANXICO))
            else:
                tk.Label(izq, text=label, bg=p["fondo"], fg=p["texto"],
                         font=("Segoe UI", 10)).grid(row=fila, column=0, padx=10, pady=4, sticky="e")
            v = tk.StringVar()
            self.vars[key] = v
            e = self._entry(izq, v, show="*" if key == "token" else "")
            e.grid(row=fila, column=1, padx=5, pady=4, sticky="w")
            if key == "capital":
                e.bind("<FocusOut>", lambda ev, e=e: formatear_capital(e))
            fila += 1
        self.vars["dec_calc"].set(str(p["dec_calc"]))
        self.vars["dec_tasa"].set(str(p["dec_tasa"]))

        fila_boton = fila
        marco_btns = tk.Frame(izq, bg=p["fondo"])
        marco_btns.grid(row=fila_boton, column=0, columnspan=3, pady=(12, 8))
        self.btn_calcular = tk.Button(
            marco_btns, text="Calcular", bg=p["acento"], fg="#FFFFFF",
            activebackground=p["acento_osc"], activeforeground="#FFFFFF",
            font=("Segoe UI", 10, "bold"), padx=14, pady=4, bd=0, relief="flat",
            cursor="hand2", command=self.on_calcular,
        )
        self.btn_calcular.pack(side="left", padx=(0, 6))
        self.btn_recalcular = tk.Button(
            marco_btns, text="Recalcular", state="disabled",
            bg=p["campo"], fg=p["acento"], disabledforeground=p["borde"],
            activebackground=p["resaltado"], activeforeground=p["acento"],
            font=("Segoe UI", 10, "bold"), padx=14, pady=4, bd=0, relief="flat",
            highlightthickness=1, highlightbackground=p["borde"],
            cursor="hand2", command=self.on_recalcular,
        )
        self.btn_recalcular.pack(side="left")
        self.btn_detalle = tk.Button(
            marco_btns, text="Detalle tasa", state="disabled",
            bg=p["campo"], fg=p["acento"], disabledforeground=p["borde"],
            activebackground=p["resaltado"], activeforeground=p["acento"],
            font=("Segoe UI", 10, "bold"), padx=14, pady=4, bd=0, relief="flat",
            highlightthickness=1, highlightbackground=p["borde"],
            cursor="hand2", command=self.abrir_detalle_tasa,
        )
        self.btn_detalle.pack(side="left", padx=(6, 0))
        self.btn_excel = tk.Button(
            marco_btns, text="Descargar cálculos", state="disabled",
            bg=p["campo"], fg=p["acento"], disabledforeground=p["borde"],
            activebackground=p["resaltado"], activeforeground=p["acento"],
            font=("Segoe UI", 10, "bold"), padx=14, pady=4, bd=0, relief="flat",
            highlightthickness=1, highlightbackground=p["borde"],
            cursor="hand2", command=self.descargar_calculos,
        )
        self.btn_excel.pack(side="left", padx=(6, 0))

        resaltado = tk.Frame(izq, bg=p["resaltado"], highlightbackground=p["acento"],
                             highlightthickness=2, bd=0)
        resaltado.grid(row=fila_boton + 1, column=0, columnspan=3, sticky="we", padx=5, pady=(0, 6))
        tk.Label(
            resaltado, text="Intereses", font=("Segoe UI", 9, "bold"),
            fg=p["acento_osc"], bg=p["resaltado"],
        ).grid(row=0, column=0, padx=(10, 8), pady=6, sticky="w")
        self.lbl_intereses = tk.Label(
            resaltado, text="—", font=("Segoe UI", 16, "bold"), fg=p["acento_osc"],
            bg=p["resaltado"],
        )
        self.lbl_intereses.grid(row=0, column=1, padx=4, pady=6, sticky="w")
        self.btn_copiar = tk.Button(
            resaltado, text="Copiar", bg=p["acento"], fg="#FFFFFF",
            activebackground=p["acento_osc"], activeforeground="#FFFFFF",
            font=("Segoe UI", 9, "bold"), padx=8, pady=2, bd=0, relief="flat",
            cursor="hand2", command=self.copiar_intereses,
        )
        self.btn_copiar.grid(row=0, column=2, padx=(8, 10), pady=6, sticky="e")
        resaltado.grid_columnconfigure(1, weight=1)

        resaltado_tasa = tk.Frame(izq, bg=p["resaltado"], highlightbackground=p["acento"],
                                  highlightthickness=2, bd=0)
        resaltado_tasa.grid(row=fila_boton + 2, column=0, columnspan=3,
                            sticky="we", padx=5, pady=(0, 6))
        tk.Label(
            resaltado_tasa, text="Tasa calculada", font=("Segoe UI", 9, "bold"),
            fg=p["acento_osc"], bg=p["resaltado"],
        ).grid(row=0, column=0, padx=(10, 8), pady=6, sticky="w")
        self.lbl_tasa = tk.Label(
            resaltado_tasa, text="—", font=("Segoe UI", 16, "bold"), fg=p["acento_osc"],
            bg=p["resaltado"],
        )
        self.lbl_tasa.grid(row=0, column=1, padx=4, pady=(6, 0), sticky="w")
        self.lbl_tasa_detalle = tk.Label(
            resaltado_tasa, text="", font=("Segoe UI", 8), fg=p["ayuda"],
            bg=p["resaltado"],
        )
        self.lbl_tasa_detalle.grid(row=1, column=0, columnspan=3, padx=(10, 10),
                                   pady=(0, 6), sticky="w")
        self.btn_copiar_tasa = tk.Button(
            resaltado_tasa, text="Copiar", bg=p["acento"], fg="#FFFFFF",
            activebackground=p["acento_osc"], activeforeground="#FFFFFF",
            font=("Segoe UI", 9, "bold"), padx=8, pady=2, bd=0, relief="flat",
            cursor="hand2", command=self.copiar_tasa,
        )
        self.btn_copiar_tasa.grid(row=0, column=2, padx=(8, 10), pady=6, sticky="e")
        resaltado_tasa.grid_columnconfigure(1, weight=1)

        marco_fer = tk.LabelFrame(
            izq, text="Días feriados (periodo y observación de tasa)",
            font=("Segoe UI", 9, "bold"),
            bg=p["fondo"], fg=p["acento_osc"], bd=1, relief="solid",
        )
        marco_fer.grid(row=fila_boton + 3, column=0, columnspan=3, sticky="we", padx=5, pady=(0, 6))
        self.vars["feriados"] = tk.StringVar(
            value="Pulsa «Calcular» para ver los feriados del periodo."
        )
        self.lbl_feriados = tk.Label(
            marco_fer, textvariable=self.vars["feriados"], justify="left", anchor="w",
            bg=p["fondo"], fg=p["texto"], wraplength=330, font=("Segoe UI", 9),
        )
        self.lbl_feriados.pack(anchor="w", fill="x", padx=8, pady=4)

        marcos = tk.Frame(der, bg=p["fondo"])
        marcos.grid(row=0, column=0, sticky="new", pady=(6, 0))
        marcos.grid_columnconfigure(0, weight=1)

        caja_1 = tk.Frame(marcos, bg=p["fondo"])
        caja_1.grid(row=1, column=0, sticky="new")
        caja_1.grid_columnconfigure(0, weight=1)
        tk.Label(
            caja_1, text="Desglose diario", font=("Segoe UI", 11, "bold"),
            fg=p["acento"], bg=p["fondo"],
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        marco_tabla = tk.Frame(caja_1, bg=p["fondo"])
        marco_tabla.grid(row=1, column=0, sticky="new")

        columnas = ("dia", "tasapub", "r", "ni", "factor")
        self.tabla = ttk.Treeview(
            marco_tabla, columns=columnas, show="headings", height=10,
            style=f"{self.metodo}.Treeview",
        )
        encabezados = [
            ("dia", "Día periodo", 105, "w"),
            ("tasapub", "Tasa pub. en", 105, "w"),
            ("r", "R (%)", 75, "e"),
            ("ni", "n_i", 50, "e"),
            ("factor", "Factor", 145, "e"),
        ]
        for col, titulo, ancho, alinear in encabezados:
            self.tabla.heading(col, text=titulo)
            self.tabla.column(col, width=ancho, anchor=alinear, stretch=True)
        scroll_tabla = ttk.Scrollbar(marco_tabla, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=scroll_tabla.set)
        scroll_tabla.pack(side="right", fill="y")
        self.tabla.pack(side="left", fill="both", expand=True)
        self.tabla.tag_configure("par", background=p["fila_par"])
        self.tabla.tag_configure("impar", background=p["fila_imp"])

        caja_2 = tk.Frame(marcos, bg=p["fondo"])
        caja_2.grid(row=0, column=0, sticky="new", pady=(0, 16))
        caja_2.grid_columnconfigure(0, weight=1)
        tk.Label(
            caja_2, text="Cálculo de intereses", font=("Segoe UI", 11, "bold"),
            fg=p["acento"], bg=p["fondo"],
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        marco_resumen = tk.Frame(caja_2, bg=p["fondo"])
        marco_resumen.grid(row=1, column=0, sticky="new")

        self.resumen = tk.Text(
            marco_resumen, width=90, height=14, bg=p["caja"], fg=p["texto"],
            font=("Consolas", 9), relief="flat", bd=0, highlightthickness=1,
            highlightbackground=p["borde"], padx=8, pady=6,
        )
        scroll_resumen = ttk.Scrollbar(marco_resumen, orient="vertical", command=self.resumen.yview)
        self.resumen.configure(yscrollcommand=scroll_resumen.set)
        scroll_resumen.pack(side="right", fill="y")
        self.resumen.pack(side="left", fill="both", expand=True)
        self.resumen.tag_configure("titulo", font=("Segoe UI", 9, "bold"), foreground=p["acento_osc"])
        self.resumen.tag_configure("dato", font=("Consolas", 9, "bold"), foreground=p["texto"])
        self.resumen.insert("end", "Sin cálculos. Pulsa «Calcular» para ver el detalle.")
        self.resumen.config(state="disabled")

    def copiar_intereses(self):
        if not self.intereses_texto:
            return
        self.clipboard_clear()
        self.clipboard_append(self.intereses_texto)
        self.btn_copiar.config(text="¡Copiado!")
        self.after(1500, lambda: self.btn_copiar.config(text="Copiar"))

    def copiar_tasa(self):
        if not self.tasa_texto:
            return
        self.clipboard_clear()
        self.clipboard_append(self.tasa_texto)
        self.btn_copiar_tasa.config(text="¡Copiado!")
        self.after(1500, lambda: self.btn_copiar_tasa.config(text="Copiar"))

    def mostrar_latex(self, formulas):
        self._formulas = formulas
        self.btn_detalle.config(state="normal")
        self.btn_excel.config(state="normal")

    def descargar_calculos(self):
        if not self._export_data:
            return
        d = self._export_data
        nombre = f"calculos_{self.metodo}_{d['inicio']}_{d['final']}.xlsx"
        ruta = filedialog.asksaveasfilename(
            title="Descargar cálculos",
            defaultextension=".xlsx",
            initialfile=nombre,
            filetypes=[("Archivo de Excel", "*.xlsx")],
        )
        if not ruta:
            return
        try:
            exportar_calculos(ruta, d)
        except PermissionError:
            messagebox.showerror(
                "Error",
                "No se pudo escribir el archivo. Verifica que no esté abierto en Excel.",
            )
            return
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo generar el archivo: {e}")
            return
        messagebox.showinfo("Descargar cálculos", f"Archivo guardado en:\n{ruta}")

    def abrir_detalle_tasa(self):
        """Abre una ventana aparte con las formulas LaTeX del calculo."""
        if not self._formulas:
            return
        p = self.p
        top = tk.Toplevel(self)
        top.title(f"Detalle tasa — {self.metodo}")
        top.configure(bg=p["fondo"])
        top.geometry("1000x620")
        top.minsize(560, 380)

        tk.Label(
            top, text=f"Detalle tasa — {self.metodo}", font=("Segoe UI", 14, "bold"),
            fg=p["acento"], bg=p["fondo"],
        ).pack(anchor="w", padx=20, pady=(16, 2))
        tk.Label(
            top, text="Fórmulas del cálculo con los valores actuales.",
            font=("Segoe UI", 9), fg=p["ayuda"], bg=p["fondo"],
        ).pack(anchor="w", padx=20, pady=(0, 8))

        canvas = tk.Canvas(top, bg=p["fondo"], highlightthickness=0, bd=0)
        scroll = ttk.Scrollbar(top, orient="vertical", command=canvas.yview)
        panel = tk.Frame(canvas, bg=p["fondo"])
        panel.bind(
            "<Configure>",
            lambda ev: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        ventana = canvas.create_window((0, 0), window=panel, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.bind(
            "<Configure>",
            lambda ev: canvas.itemconfigure(ventana, width=ev.width),
        )
        canvas.pack(side="left", fill="both", expand=True, padx=(14, 0), pady=(0, 16))
        scroll.pack(side="right", fill="y", pady=(0, 16))

        top.update_idletasks()
        ancho = max(canvas.winfo_width() - 24, 300)
        fotos = []
        for tex in self._formulas:
            try:
                foto = latex_photo(tex, dpi=160)
                if foto.width() > ancho:
                    dpi = max(int(160 * ancho * 0.98 / foto.width()), 30)
                    foto = latex_photo(tex, dpi=dpi)
            except Exception as e:
                tk.Label(
                    panel, text=f"[Error al renderizar: {e}]",
                    fg=p["acento_osc"], bg=p["fondo"], wraplength=ancho,
                ).pack(anchor="w", pady=6, padx=8)
                continue
            fotos.append(foto)
            tk.Label(panel, image=foto, bg=p["fondo"]).pack(anchor="w", pady=12, padx=8)
        top._fotos = fotos

    def _actualizar_feriados(self, inicio, final, lookback):
        lista = feriados_relevantes(inicio, final, lookback, self._feriados)
        if not lista:
            self.vars["feriados"].set(
                "No hay días inhábiles en el periodo ni en la ventana de observación de tasa."
            )
            return
        texto = "\n".join(f"{d.strftime('%d/%m/%Y')} — {nombre}" for d, nombre in lista)
        self.vars["feriados"].set(texto)

    def _leer_campos(self):
        dec_calc = leer_entero(self.vars["dec_calc"].get().strip(), "Decimales cálculo")
        dec_tasa = leer_entero(self.vars["dec_tasa"].get().strip(), "Decimales tasa")
        inicio = datetime.strptime(self.vars["inicio"].get().strip(), "%Y-%m-%d").date()
        final = datetime.strptime(self.vars["final"].get().strip(), "%Y-%m-%d").date()
        capital = float(self.vars["capital"].get().replace(",", "").replace("$", ""))
        margen = float(self.vars["margen"].get())
        lookback = int(self.vars["lookback"].get())
        return dec_calc, dec_tasa, inicio, final, capital, margen, lookback

    def on_calcular(self):
        token = None
        if self.con_token:
            token = self.vars["token"].get().strip()
            if not token:
                messagebox.showerror("Error", "Ingresa tu token de Banxico.")
                return
        try:
            dec_calc, dec_tasa, inicio, final, capital, margen, lookback = self._leer_campos()
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return

        # Mostrar los dias feriados del periodo y su ventana de observacion.
        self._actualizar_feriados(inicio, final, lookback)

        obtener = (
            (lambda a, b: obtener_tasas_banxico(a, b, token))
            if self.con_token
            else obtener_tasas_sofr
        )
        try:
            res = calcular_detalle(
                capital, inicio, final, margen, lookback, dec_calc, dec_tasa,
                self._feriados, obtener,
            )
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return
        except Exception as e:
            messagebox.showerror("Error", f"Fallo al consultar la API: {e}")
            return

        self._ultimo = {
            "detalle_base": res["detalle_base"],
            "inicio": inicio,
            "final": final,
            "lookback": lookback,
        }
        self.btn_recalcular.config(state="normal")
        self._mostrar_resultado(res, capital, margen, dec_calc, dec_tasa, inicio, final, lookback)

    def on_recalcular(self):
        if not self._ultimo:
            return
        try:
            dec_calc, dec_tasa, inicio, final, capital, margen, lookback = self._leer_campos()
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return

        guardado = self._ultimo
        if (inicio, final, lookback) != (guardado["inicio"], guardado["final"], guardado["lookback"]):
            messagebox.showinfo(
                "Recalcular",
                "Cambiaste la fecha inicio, la fecha fin o el lookback.\n"
                "Esos campos requieren consultar las tasas de nuevo; pulsa «Calcular».",
            )
            return

        try:
            res = calcular_desde_detalle(
                capital, inicio, final, margen, dec_calc, dec_tasa,
                guardado["detalle_base"],
            )
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return

        self._mostrar_resultado(res, capital, margen, dec_calc, dec_tasa, inicio, final, lookback)

    def _mostrar_resultado(self, res, capital, margen, dec_calc, dec_tasa, inicio, final, lookback):
        d_b = res["d_b"]
        d_c = res["d_c"]
        tasa = res["tasa_pct"]
        tasa_final = res["tasa_final"]
        intereses = res["intereses"]
        producto = res["producto"]
        detalle = res["detalle"]
        final_periodo = res["final_periodo"]

        self.intereses_texto = f"{intereses:,.2f}"
        self.lbl_intereses.config(text=f"${self.intereses_texto}")

        self.tasa_texto = f"{tasa_final:.{dec_tasa}f}"
        self.lbl_tasa.config(text=f"{self.tasa_texto} %")
        self.lbl_tasa_detalle.config(
            text=f"Compuesta {tasa:.{dec_tasa}f} % + margen {margen:.{dec_tasa}f} %"
        )

        self._export_data = {
            "metodo": self.metodo,
            "calendario": "CNBV/Banxico" if self.con_token else "FED/EE. UU.",
            "inicio": inicio,
            "final": final,
            "final_periodo": final_periodo,
            "capital": capital,
            "margen": margen,
            "lookback": lookback,
            "dec_calc": dec_calc,
            "dec_tasa": dec_tasa,
            "d_b": d_b,
            "d_c": d_c,
            "producto": producto,
            "tasa_pct": tasa,
            "tasa_final": tasa_final,
            "intereses": intereses,
            "detalle": detalle,
        }

        d = dec_tasa
        for fila in self.tabla.get_children():
            self.tabla.delete(fila)
        for idx, (dia, fecha_tas, R, n_i, factor) in enumerate(detalle):
            self.tabla.insert(
                "", "end",
                tags=("par" if idx % 2 == 0 else "impar",),
                values=(dia, fecha_tas, f"{R * 100:.4f}", n_i, f"{factor:.{dec_calc}f}"),
            )

        resumen = self.resumen
        resumen.config(state="normal")
        resumen.delete("1.0", "end")

        def linea(texto, tag=None):
            resumen.insert("end", texto + "\n", tag)

        linea(f"Periodo de intereses: {inicio} a {final_periodo}  (pago: {final})")
        linea(f"Días hábiles: {d_b} | Días calendario: {d_c} | Lookback: {lookback}")
        calendario = "CNBV/México" if self.con_token else "FED/EE. UU."
        linea(f"Metodología: {self.metodo} (calendario {calendario})")
        linea(f"Decimales cálculo: {dec_calc} | Decimales tasa: {dec_tasa}")
        linea("")
        linea("--- Paso 2: Compuesto del periodo ---", "titulo")
        linea(f"Producto de factores: {producto:.{max(dec_calc, 8)}f}")
        linea(f"Tasa compuesta {self.metodo}: {tasa:.{d}f} %", "dato")
        linea("")
        linea("--- Paso 3: Tasa Integrada ---", "titulo")
        linea(f"Tasa integrada: {tasa:.{d}f}% + {margen:.{d}f}% = {tasa_final:.{d}f}%", "dato")
        linea("")
        linea("--- Paso 4: Intereses (base 360) ---", "titulo")
        linea(f"Intereses = ${capital:,.2f} × {tasa_final:.{d}f}% × {d_c}/360 = ${intereses:,.2f}", "dato")
        resumen.yview_moveto(0)
        resumen.config(state="disabled")

        formulas = [
            r"\prod_{i=1}^{" + str(d_b) + r"}\left(1+\frac{R_i\,n_i}{360}\right)"
            + r" = " + f"{producto:.{max(dec_calc, 8)}f}",
            r"\text{Tasa} = \left[\prod_{i=1}^{" + str(d_b) + r"}\left(1+\frac{R_i\,n_i}{360}\right)-1\right]"
            + r"\times\frac{360}{" + str(d_c) + r"} = " + rf"{tasa:.{d}f}\%",
            r"\text{Tasa integrada} = " + rf"{tasa:.{d}f}\%" + r" + " + rf"{margen:.{d}f}\%"
            + r" = " + rf"{tasa_final:.{d}f}\%",
        ]
        self.mostrar_latex(formulas)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Lookback in Arreas")
        self.configure(bg=COMUN["fondo"])
        try:
            self.state("zoomed")
        except tk.TclError:
            self.attributes("-zoomed", True)
        self._cargar_icono()

        style = ttk.Style(self)
        style.theme_use("clam")
        for metodo, p in (("TIIE", PALETA_TIIE), ("SOFR", PALETA_SOFR)):
            style.configure(
                f"{metodo}.Treeview",
                background=p["campo"], fieldbackground=p["campo"], foreground=p["texto"],
                font=("Consolas", 9), rowheight=20,
            )
            style.configure(
                f"{metodo}.Treeview.Heading",
                background=p["enc_tabla"], foreground=p["acento"],
                font=("Segoe UI", 9, "bold"),
            )
        style.configure("TNotebook", background=COMUN["fondo"])

        barra = tk.Frame(self, bg=COMUN["tab_unsel"])
        barra.pack(fill="x")
        self.contenido = tk.Frame(self, bg=COMUN["fondo"])
        self.contenido.pack(fill="both", expand=True)

        self.tab_tiie = Pestana(self.contenido, "TIIE", PALETA_TIIE, True, CalendarioCNBV())
        self.tab_sofr = Pestana(self.contenido, "SOFR", PALETA_SOFR, False, holidays.US())

        self.btns = {}
        for metodo, texto in (("TIIE", "TIIE (Banxico)"), ("SOFR", "SOFR (FED)")):
            btn = tk.Button(
                barra, text=texto, bd=0, relief="flat", cursor="hand2",
                font=("Segoe UI", 9, "bold"), padx=10, pady=3,
                command=lambda m=metodo: self.mostrar(m),
            )
            btn.pack(side="left", padx=(8, 0), pady=4)
            self.btns[metodo] = btn

        alto_logo = round(27 * self.winfo_fpixels("1i") / 96)
        try:
            self._logo = ImageTk.PhotoImage(imagen_logo(alto_logo))
            marca = tk.Label(barra, image=self._logo, bg=COMUN["tab_unsel"], bd=0)
        except (OSError, tk.TclError):
            marca = tk.Label(barra, text="ERΣ", bg=COMUN["tab_unsel"],
                             fg="#FFFFFF", font=("Segoe UI", 12, "bold"))
        marca.pack(side="right", padx=(0, 14), pady=2)

        self.actual = None
        self.mostrar("TIIE")

    def _cargar_icono(self):
        try:
            self._icono = ImageTk.PhotoImage(imagen_icono(256))
            self.iconphoto(True, self._icono)
        except (OSError, tk.TclError):
            pass

    def mostrar(self, metodo):
        if self.actual == metodo:
            return
        if self.actual == "TIIE":
            self.tab_tiie.pack_forget()
        elif self.actual == "SOFR":
            self.tab_sofr.pack_forget()
        if metodo == "TIIE":
            self.tab_tiie.pack(fill="both", expand=True)
            self.actual = metodo
        else:
            self.tab_sofr.pack(fill="both", expand=True)
            self.actual = metodo

        for m, btn in self.btns.items():
            p = PALETA_TIIE if m == "TIIE" else PALETA_SOFR
            activo = m == metodo
            btn.configure(
                bg=p["tab"] if activo else p["tab_unsel"],
                fg=p["tab_txt"] if activo else p["tab_unsel_txt"],
                activebackground=p["tab_sel"] if activo else p["tab_unsel_hover"],
                activeforeground=p["tab_txt"] if activo else p["tab_unsel_txt"],
            )


if __name__ == "__main__":
    App().mainloop()
