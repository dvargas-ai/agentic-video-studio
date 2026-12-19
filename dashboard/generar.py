"""Fase 5: genera el proyecto de Power BI (modelo TMDL + informe PBIR) a partir de data/marts/.

    python dashboard/generar.py                     → datos desde GitHub (funciona en cualquier equipo)
    python dashboard/generar.py --origen C:/ruta/   → datos desde una carpeta local
    python dashboard/generar.py --salida otra/ruta  → escribe en otra carpeta

Es código en vez de un .pbix binario: cada cambio del modelo, las medidas o las páginas se ve en el diff.
Si editas el informe dentro de Power BI Desktop, Power BI guarda en estos mismos archivos; en ese caso no
vuelvas a ejecutar el generador con --forzar, porque sobrescribe esos cambios.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
MARTS = REPO / "data" / "marts"
GITHUB = "https://raw.githubusercontent.com/dvargas-ai/agentic-video-studio/main/data/marts/"
NAME = "AgenticVideoStudio"
SCHEMAS = "https://developer.microsoft.com/json-schemas/fabric"

# Paleta validada para daltonismo. El color sigue a la red, no a su puesto en la gráfica.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
RED_COLORS = {"TikTok": AQUA, "YouTube": ORANGE, "Instagram": BLUE}
INK, INK2, GRID, PAGE_BG = "#191919", "#666666", "#e7e7e7", "#f9f9f9"

# ── modelo ─────────────────────────────────────────────────────────────────────────────────

TABLES = ["dim_video", "dim_platform", "dim_date", "fact_publication", "fact_window", "fact_hourly_views",
          "fact_daily_views", "fact_cost", "fact_production_run", "fact_agent_usage", "fact_video_summary"]
DATES = {"date": "date", "first_published_at": "datetime", "published_at": "datetime",
         "observed_at": "datetime", "started_at": "datetime", "snapshot": "date"}
INTEGERS = {"tanda", "publish_hour", "publish_weekday", "script_chars", "sabias_que"}

# Columnas legibles que se añaden en Power Query: (nombre, tipo, expresión M).
# Los datos guardan claves sin tildes; aquí se traducen a lo que se lee en pantalla.
FORMATOS = {
    "si_situacion": "Si te pasa…",
    "cuando_situacion": "Cuando…",
    "sabias_que": "¿Sabías que…?",
    "falso_consejo": "Falso consejo",
    "invento": "Invento",
    "micro_sketch": "Microescena",
    "comedia_absurda": "Comedia absurda",
    "historia_real": "Historia real",
    "terror": "Terror",
}
TEMAS = {
    "familia": "Familia",
    "amigos": "Amigos",
    "relaciones": "Relaciones",
    "verguenza": "Vergüenza",
    "cotidiano": "Vida cotidiana",
    "objeto": "Objetos",
    "invento": "Inventos",
    "dato": "Nombres y signos",
}
ESTADOS = {
    "publicado": "Publicado",
    "programado": "Programado",
    "exportado_sin_publicacion_encontrada": "Sin publicar",
    "animatic_sin_master": "Sin terminar",
}


def _legible(col: str, names: dict[str, str]) -> str:
    """Expresión M que traduce una clave; una clave sin traducir se muestra tal cual, no se esconde."""
    pairs = ", ".join(f'#"{k}" = "{v}"' for k, v in names.items())
    return f'if [{col}] = null then "Sin clasificar" else Record.FieldOrDefault([{pairs}], [{col}], [{col}])'


EXTRA = {
    "dim_video": [
        ("formato", "string", _legible("format", FORMATOS)),
        ("tema", "string", _legible("theme", TEMAS)),
        ("tanda_nombre", "string", 'if [tanda] = null then "Previos" else "T" & Number.ToText([tanda])'),
        ("estado", "string", _legible("status", ESTADOS)),
        ("video", "string", '[episode_number] & " · " & [display_title]'),
        ("tramo_orden", "int64", 'if [duration_seconds] = null then 5 else if [duration_seconds] < 20 then 1 '
                                 'else if [duration_seconds] < 30 then 2 else if [duration_seconds] < 45 then 3 else 4'),
    ],
    "dim_platform": [
        ("red", "string", 'if [platform_family] = "tiktok" then "TikTok" else if [platform_family] = "youtube" '
                          'then "YouTube" else "Instagram"'),
    ],
    "fact_cost": [
        ("proveedor", "string",
         'if Text.StartsWith([category], "agente_claude") then "Claude Code" '
         'else if Text.StartsWith([category], "agente_codex") then "Codex" '
         'else if [category] = "voz_elevenlabs" then "ElevenLabs" '
         'else if [category] = "voz_gemini" then "Gemini" else "Electricidad"'),
        ("destino", "string", 'if [video_id] = null then "Gasto general" else "Un video concreto"'),
    ],
}


def _con_muestra(col: str) -> str:
    """DAX: «Familia (9)», con los videos de 7 días o más que hay detrás de la barra."""
    n = f"CALCULATE ( COUNTROWS ( dim_video ), ALLEXCEPT ( dim_video, dim_video[{col}] ), dim_video[is_mature_7d] = TRUE () )"
    return f'dim_video[{col}] & " (" & COALESCE ( {n}, 0 ) & ")"'


# Columnas calculadas en DAX (necesitan mirar otras filas): nombre -> expresión.
CALCULATED = {"dim_video": {"formato_n": _con_muestra("formato"), "tema_n": _con_muestra("tema")}}
SORT_BY = {("dim_video", "duration_bucket"): "tramo_orden", ("dim_date", "weekday_name"): "weekday"}

RELATIONSHIPS = (
    [(t, "video_id", "dim_video", "video_id") for t in TABLES if t.startswith("fact_")]
    + [(t, "platform", "dim_platform", "platform") for t in ("fact_publication", "fact_window", "fact_daily_views")]
    + [("fact_publication", "publish_date_key", "dim_date", "date_key")]
    + [(t, "date_key", "dim_date", "date_key") for t in ("fact_daily_views", "fact_production_run", "fact_agent_usage")]
)

PAID = 'fact_cost[amount_type] IN { "prorrateo_suscripcion", "pago_real" }'
# nombre, expresión, formato, carpeta, descripción
MEASURES = [
    ("Vistas", "SUM ( fact_publication[views] )", "#,0", "Audiencia", "Última lectura de cada publicación."),
    ("Vistas en YouTube", 'CALCULATE ( [Vistas], KEEPFILTERS ( dim_platform[red] = "YouTube" ) )', "#,0", "Audiencia", ""),
    ("Publicaciones", "COUNTROWS ( fact_publication )", "#,0", "Audiencia", "Un video publicado en tres redes cuenta tres."),
    ("Videos publicados", "DISTINCTCOUNT ( fact_publication[video_id] )", "#,0", "Audiencia",
     "Videos con al menos una publicación."),
    ("Me gusta", "SUM ( fact_publication[likes] )", "#,0", "Audiencia", ""),
    ("Seguidores ganados", "SUM ( fact_publication[follows] )", "#,0", "Audiencia",
     "Seguidores que cada panel atribuye a la publicación."),
    ("Interacción", "DIVIDE ( SUM ( fact_publication[likes] ) + SUM ( fact_publication[comments] ), [Vistas] )", "0.0%",
     "Audiencia", "(me gusta + comentarios) / vistas: lo único que las tres redes miden igual."),
    ("Mediana de vistas por publicación", "MEDIAN ( fact_publication[views] )", "#,0", "Audiencia", ""),
    ("Videos maduros",
     "CALCULATE ( DISTINCTCOUNT ( fact_publication[video_id] ), KEEPFILTERS ( dim_video[is_mature_7d] = TRUE () ) )",
     "#,0", "Audiencia", "Videos cuyas publicaciones tienen todas 7 días o más."),
    ("Mediana de vistas por video",
     "MEDIANX (\n\tFILTER (\n\t\tVALUES ( dim_video[video_id] ),\n"
     "\t\tCALCULATE ( SELECTEDVALUE ( dim_video[is_mature_7d] ) ) && NOT ISBLANK ( [Vistas] )\n\t),\n\t[Vistas]\n)",
     "#,0", "Audiencia", "Solo videos maduros: un video de dos días no compite con uno de veinte."),
    ("YouTube: se quedó a mirar %", "MEDIAN ( fact_publication[yt_stayed_pct] )", "0.0", "Retención",
     "Mediana. No es comparable con la retención de TikTok."),
    ("TikTok: vio el video completo %", "MEDIAN ( fact_publication[tt_full_watch_pct] )", "0.0", "Retención",
     "Mediana. No es comparable con la retención de YouTube."),
    ("Pagado", f"CALCULATE ( SUM ( fact_cost[amount] ), {PAID} )", '"$"#,0.00', "Coste",
     "Suscripciones prorrateadas y pagos reales. Provisional hasta cerrar cada periodo."),
    ("Equivalente API", 'CALCULATE ( SUM ( fact_cost[amount] ), fact_cost[amount_type] = "equivalente_api" )', '"$"#,0',
     "Coste", "Lo que costarían los mismos tokens por API. Es una referencia: no se pagó."),
    ("Electricidad estimada", 'CALCULATE ( SUM ( fact_cost[amount] ), fact_cost[amount_type] = "estimado_supuesto" )',
     '"$"#,0.00', "Coste", "Estimación con supuestos, no medición."),
    ("Coste medio por video", "AVERAGE ( fact_video_summary[paid_total] )", '"$"#,0.00', "Coste",
     "Incluye la parte de gastos generales. Excluye los videos sin registro de uso: su coste es desconocido, no cero."),
    ("Pagado por 1.000 vistas",
     "IF (\n\tNOT ISCROSSFILTERED ( dim_platform ),\n\tCALCULATE (\n"
     "\t\tDIVIDE ( SUM ( fact_video_summary[paid_total] ), [Vistas] ) * 1000,\n"
     "\t\tKEEPFILTERS ( dim_video[cost_covered] = TRUE () ),\n"
     "\t\tKEEPFILTERS ( dim_video[is_mature_7d] = TRUE () )\n\t)\n)",
     '"$"#,0.00', "Coste",
     "Solo videos maduros y con coste conocido. Vacío al filtrar por red: el coste no se reparte entre redes."),
    ("Mensajes del director", "SUM ( fact_video_summary[human_messages] )", "#,0", "Supervisión humana",
     "Mensajes de la persona que dirige, asignados a un video."),
    ("Mensajes por video", "AVERAGE ( fact_video_summary[human_messages] )", "0.0", "Supervisión humana", ""),
    ("Horas de render final", "DIVIDE ( SUM ( fact_video_summary[final_render_minutes] ), 60 )", "#,0.0", "Producción", ""),
    ("Minutos de render final por video", "AVERAGE ( fact_video_summary[final_render_minutes] )", "0.0", "Producción", ""),
]

M_TYPES = {"date": "type date", "datetime": "type datetime", "int64": "Int64.Type", "boolean": "type logical",
           "double": "type number", "string": "type text"}


def _type(col: str, s: pd.Series) -> str:
    if col in DATES:
        return DATES[col]
    if pd.api.types.is_bool_dtype(s):
        return "boolean"
    if col in INTEGERS or col.endswith("date_key") or pd.api.types.is_integer_dtype(s):
        return "int64"
    if pd.api.types.is_numeric_dtype(s):
        return "double"
    return "string"


def _indent(text: str, n: int) -> str:
    return "\n".join("\t" * n + line if line else "" for line in text.split("\n"))


def table_tmdl(name: str) -> str:
    df = pd.read_csv(MARTS / f"{name}.csv")
    cols = [(c, _type(c, df[c])) for c in df.columns]
    extra = EXTRA.get(name, [])
    out = [f"table {name}", ""]
    for col, typ in cols + [(c, t) for c, t, _ in extra]:
        out += [f"\tcolumn {col}", f"\t\tdataType: {'dateTime' if typ in ('date', 'datetime') else typ}"]
        if typ in ("date", "datetime"):
            out.append("\t\tformatString: " + ("dd/mm/yyyy" if typ == "date" else "dd/mm/yyyy hh:nn"))
        if col.endswith(("_id", "_key")) or col == "tramo_orden":
            out.append("\t\tisHidden")
        out += ["\t\tsummarizeBy: none", f"\t\tsourceColumn: {col}"]
        if (name, col) in SORT_BY:
            out.append(f"\t\tsortByColumn: {SORT_BY[name, col]}")
        out.append("")
    for col, expr in CALCULATED.get(name, {}).items():
        out += [f"\tcolumn {col} = {expr}", "\t\tdataType: string", "\t\tsummarizeBy: none", ""]
    types = ", ".join(f'{{"{c}", {M_TYPES[t]}}}' for c, t in cols)
    steps, prev = [f'Datos = LeerTabla("{name}", {{{types}}})'], "Datos"
    for i, (c, t, expr) in enumerate(extra, 1):
        steps.append(f'Paso{i} = Table.AddColumn({prev}, "{c}", each {expr}, {M_TYPES[t]})')
        prev = f"Paso{i}"
    m = "let\n\t" + ",\n\t".join(steps) + f"\nin\n\t{prev}"
    out += [f"\tpartition {name} = m", "\t\tmode: import", "\t\tsource =", _indent(m, 4), ""]
    return "\n".join(out)


def measures_tmdl() -> str:
    out = ["table Medidas", ""]
    for name, expr, fmt, folder, desc in MEASURES:
        if desc:
            out.append(f"\t/// {desc}")
        if "\n" in expr:
            out += [f"\tmeasure '{name}' =", _indent(expr, 3)]
        else:
            out.append(f"\tmeasure '{name}' = {expr}")
        out += [f"\t\tformatString: {fmt}", f"\t\tdisplayFolder: {folder}", ""]
    out += ["\tcolumn vacia", "\t\tdataType: string", "\t\tisHidden", "\t\tsummarizeBy: none", "\t\tsourceColumn: vacia", "",
            "\tpartition Medidas = m", "\t\tmode: import", "\t\tsource =",
            _indent("let\n\tTabla = #table(type table [vacia = text], {})\nin\n\tTabla", 4), ""]
    return "\n".join(out)


def expressions_tmdl(origin: str) -> str:
    fn = """(nombre as text, tipos as list) as table =>
let
	Archivo = nombre & ".csv",
	Contenido = if Text.StartsWith(OrigenDatos, "http") then Web.Contents(OrigenDatos, [RelativePath = Archivo]) else File.Contents(OrigenDatos & Archivo),
	Csv = Csv.Document(Contenido, [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
	Encabezados = Table.PromoteHeaders(Csv, [PromoteAllScalars = false]),
	SinVacios = Table.ReplaceValue(Encabezados, "", null, Replacer.ReplaceValue, Table.ColumnNames(Encabezados)),
	Tipado = Table.TransformColumnTypes(SinVacios, tipos, "en-US")
in
	Tipado"""
    return (f'/// Carpeta o URL de data/marts/, terminada en barra.\nexpression OrigenDatos = "{origin}" '
            'meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\n'
            f"/// Lee un CSV de data/marts/: vacío = null, decimales con punto.\nexpression LeerTabla =\n{_indent(fn, 2)}\n")


def write_model(root: Path, origin: str) -> None:
    d = root / f"{NAME}.SemanticModel"
    put(d / "definition.pbism", {"$schema": f"{SCHEMAS}/item/semanticModel/definitionProperties/1.0.0/schema.json",
                                 "version": "4.2", "settings": {}})
    f = d / "definition"
    put(f / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    put(f / "expressions.tmdl", expressions_tmdl(origin))
    for t in TABLES:
        put(f / "tables" / f"{t}.tmdl", table_tmdl(t))
    put(f / "tables" / "Medidas.tmdl", measures_tmdl())
    put(f / "model.tmdl", "model Model\n\tculture: es-ES\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
        "\tdiscourageImplicitMeasures\n\tsourceQueryCulture: es-ES\n\n"
        "annotation __PBI_TimeIntelligenceEnabled = 0\n\n"
        + "".join(f"ref table {t}\n" for t in ["Medidas", *TABLES]))
    put(f / "relationships.tmdl", "\n".join(
        f"relationship {a}_{b}\n\tfromColumn: {a}.{ac}\n\ttoColumn: {b}.{bc}\n" for a, ac, b, bc in RELATIONSHIPS))


# ── informe ────────────────────────────────────────────────────────────────────────────────

def lit(v) -> dict:
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, (int, float)):
        s = f"{v}D"
    else:
        s = "'" + v.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def color(hex_: str) -> dict:
    return {"solid": {"color": lit(hex_)}}


def field(ref: str) -> dict:
    """'tabla.columna' o '[Medida]'."""
    if ref.startswith("["):
        return {"Measure": {"Expression": {"SourceRef": {"Entity": "Medidas"}}, "Property": ref[1:-1]}}
    t, c = ref.split(".")
    return {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}


def proj(ref) -> dict:
    """Campo de un visual; con una tupla (campo, etiqueta) se muestra la etiqueta."""
    ref, label = ref if isinstance(ref, tuple) else (ref, None)
    name = ref[1:-1] if ref.startswith("[") else ref.split(".")[1]
    p = {"field": field(ref), "queryRef": f"Medidas.{name}" if ref.startswith("[") else ref, "nativeQueryRef": name}
    if label:
        p["displayName"] = label
    return p


def props(**kw) -> list:
    return [{"properties": {k: v if isinstance(v, dict) else lit(v) for k, v in kw.items()}}]


def visual(name, kind, box, roles: dict, title=None, sort=None, objects=None, alt=None) -> dict:
    x, y, w, h = box
    v: dict = {"visualType": kind}
    if roles:
        state = {}
        for role, refs in roles.items():
            state[role] = {"projections": [proj(r) for r in (refs if isinstance(refs, list) else [refs])]}
            if role == "Category" or kind == "slicer":
                state[role]["projections"][0]["active"] = True
        v["query"] = {"queryState": state}
        if sort:
            v["query"]["sortDefinition"] = {"sort": [{"field": field(sort[0]), "direction": sort[1]}]}
    if objects:
        v["objects"] = objects
    container = {"title": props(show=True, text=title, fontColor=color(INK), fontSize=11, bold=True) if title else props(show=False)}
    if alt or title:
        container["general"] = props(altText=alt or title)
    v["visualContainerObjects"] = container
    v["drillFilterOtherVisuals"] = True
    return {"$schema": f"{SCHEMAS}/item/report/definition/visualContainer/2.4.0/schema.json", "name": name,
            "position": {"x": x, "y": y, "z": 0, "width": w, "height": h, "tabOrder": 0}, "visual": v}


def platform_colors() -> list:
    return [{"properties": {"fill": color(c)},
             "selector": {"data": [{"scopeId": {"Comparison": {
                 "ComparisonKind": 0, "Left": field("dim_platform.red"), "Right": {"Literal": {"Value": f"'{n}'"}}}}}]}}
            for n, c in RED_COLORS.items()]


def chart(name, kind, box, category, value, title, series=None, sort=None, fill=BLUE, labels=True, by_platform=False):
    # Más margen para que no se corten las etiquetas largas en las barras horizontales.
    objects = {"categoryAxis": props(showAxisTitle=False, **({"maxMarginFactor": 45} if "Bar" in kind or "bar" in kind else {})),
               "valueAxis": props(show=not labels, showAxisTitle=False, gridlineShow=not labels),
               "labels": props(show=labels, labelDisplayUnits=1),
               "legend": props(show=bool(series), position="Top", showTitle=False)}
    roles = {"Category": category, "Y": value}
    if series:
        roles["Series"] = series
    if by_platform:
        objects["dataPoint"] = platform_colors()
    elif not series:
        objects["dataPoint"] = props(fill=color(fill))
    return visual(name, kind, box, roles, title, sort, objects)


def textbox(name, box, lines: list[tuple[str, str, bool, str]]) -> dict:
    paragraphs = [{"textRuns": [{"value": t, "textStyle": {"fontSize": size, "color": c, **({"fontWeight": "bold"} if b else {})}}]}
                  for t, size, b, c in lines]
    v = visual(name, "textbox", box, {}, None, None, {"general": [{"properties": {"paragraphs": paragraphs}}]})
    v["visual"]["visualContainerObjects"] = {k: props(show=False) for k in ("title", "background", "border")}
    return v


def slicer(name, box, ref, label) -> dict:
    return visual(name, "slicer", box, {"Values": (ref, label)}, None, None,
                  {"data": props(mode="Dropdown"), "header": props(show=True, text=label)}, alt=f"Filtro: {label}")


def header(title, subtitle, width=1010) -> dict:
    return textbox("encabezado", (16, 8, width, 70), [(title, "20pt", True, INK), (subtitle, "10pt", False, INK2)])


def cards(names: list, y=84) -> list:
    gap = 12
    w = (1232 - gap * (len(names) - 1)) / len(names)
    return [visual(f"tarjeta{i}", "card", (round(24 + i * (w + gap)), y, round(w), 88), {"Values": n}, None, None,
                   {"labels": props(fontSize=22, labelDisplayUnits=1), "categoryLabels": props(show=True, fontSize=10)},
                   alt=n[1:-1])
            for i, n in enumerate(names)]


def table(name, box, refs, title, sort=None) -> dict:
    return visual(name, "tableEx", box, {"Values": refs}, title, sort)


def pages(cut: str) -> list[tuple[str, str, list]]:
    net = slicer("filtro_red", (1056, 12, 200, 62), "dim_platform.red", "Red")
    median, desc = "[Mediana de vistas por video]", "Descending"
    return [
        ("resumen", "Resumen", [
            header("Agentic Video Studio · Resumen", f"Videos 3D hechos con agentes de IA y dirección humana. {cut}"), net,
            *cards(["[Videos publicados]", "[Vistas]", "[Me gusta]", "[Seguidores ganados]", "[Pagado]",
                    "[Pagado por 1.000 vistas]"]),
            chart("vistas_red", "clusteredBarChart", (24, 184, 400, 252), "dim_platform.red", "[Vistas]", "Vistas por red",
                  sort=("[Vistas]", desc), by_platform=True),
            chart("vistas_dia", "columnChart", (436, 184, 820, 252), "dim_date.date", "[Vistas]",
                  "Vistas totales según el día en que se publicó el video", series="dim_platform.red", labels=False,
                  by_platform=True),
            table("tabla_red", (24, 448, 610, 252), [
                ("dim_platform.platform_name", "Red"), ("[Publicaciones]", "Publicaciones"), ("[Vistas]", "Vistas"),
                ("[Mediana de vistas por publicación]", "Mediana"), ("[Interacción]", "Interacción"),
                ("[Seguidores ganados]", "Seguidores")], "Cada red en cifras", ("[Vistas]", desc)),
            table("mejores", (646, 448, 610, 252), [
                ("dim_video.video", "Video"), ("[Vistas]", "Vistas"), ("[Seguidores ganados]", "Seguidores")],
                "Videos ordenados por vistas", ("[Vistas]", desc)),
        ]),
        ("contenido", "Contenido", [
            header("Qué contenido funciona", "Vistas: solo videos con 7 días o más. Con pocos videos por grupo son pistas, "
                   "no conclusiones: el número entre paréntesis dice cuántos hay."), net,
            chart("por_formato", "clusteredBarChart", (24, 84, 404, 300), "dim_video.formato_n", median,
                  "Mediana de vistas, según formato (n.º de videos)", sort=(median, desc)),
            chart("por_tema", "clusteredBarChart", (440, 84, 404, 300), "dim_video.tema_n", median,
                  "Mediana de vistas, según tema (n.º de videos)", sort=(median, desc)),
            table("muestra", (856, 84, 400, 300), [
                ("dim_video.formato", "Formato"), ("[Videos maduros]", "Videos"), (median, "Mediana")],
                "Cuántos videos hay detrás de cada formato", ("[Videos maduros]", desc)),
            visual("dispersion", "scatterChart", (24, 396, 612, 304), {
                "Category": "dim_video.video", "X": ("[YouTube: se quedó a mirar %]", "Se quedó a mirar (%)"),
                "Y": ("[Vistas en YouTube]", "Vistas en YouTube")}, "YouTube: gente que se queda a mirar y vistas, por video", None,
                {"dataPoint": props(fill=color(ORANGE)), "legend": props(show=False),
                 "categoryAxis": props(showAxisTitle=True), "valueAxis": props(showAxisTitle=True)}),
            chart("yt_duracion", "columnChart", (648, 396, 298, 304), "dim_video.duration_bucket",
                  "[YouTube: se quedó a mirar %]", "YouTube: % que se queda, por duración",
                  sort=("dim_video.duration_bucket", "Ascending"), fill=ORANGE),
            chart("tt_duracion", "columnChart", (958, 396, 298, 304), "dim_video.duration_bucket",
                  "[TikTok: vio el video completo %]", "TikTok: % que lo ve entero, por duración",
                  sort=("dim_video.duration_bucket", "Ascending"), fill=AQUA),
        ]),
        ("produccion", "Producción y coste", [
            header("Qué cuesta producir", "Lo pagado, el equivalente API y la electricidad son cifras distintas y nunca se suman. "
                   "Diciembre es provisional hasta que cierren los periodos.", 1230),
            *cards(["[Pagado]", "[Coste medio por video]", "[Equivalente API]", "[Electricidad estimada]",
                    "[Horas de render final]", "[Mensajes del director]"]),
            chart("pagado_proveedor", "barChart", (24, 184, 610, 252), "fact_cost.proveedor", "[Pagado]",
                  "Pagado por proveedor (USD)", series="fact_cost.destino", sort=("[Pagado]", desc)),
            chart("coste_tanda", "columnChart", (646, 184, 610, 252), "dim_video.tanda_nombre", "[Coste medio por video]",
                  "Coste medio por video, por tanda (USD)", sort=("dim_video.tanda_nombre", "Ascending")),
            chart("render_tanda", "columnChart", (24, 448, 610, 252), "dim_video.tanda_nombre",
                  "[Minutos de render final por video]", "Minutos de render final por video, por tanda",
                  sort=("dim_video.tanda_nombre", "Ascending")),
            chart("mensajes_tanda", "columnChart", (646, 448, 610, 252), "dim_video.tanda_nombre", "[Mensajes por video]",
                  "Supervisión humana: mensajes del director por video", sort=("dim_video.tanda_nombre", "Ascending")),
        ]),
        ("detalle", "Detalle por video", [
            header("Detalle por video", "Vacío = sin dato, no cero. Algunos títulos, en versión neutra. Total de coste y render = media.", 560),
            slicer("filtro_universo", (596, 12, 156, 62), "dim_video.universe", "Universo"),
            slicer("filtro_tanda", (764, 12, 156, 62), "dim_video.tanda_nombre", "Tanda"),
            slicer("filtro_formato", (932, 12, 156, 62), "dim_video.formato", "Formato"),
            slicer("filtro_red", (1100, 12, 156, 62), "dim_platform.red", "Red"),
            table("detalle", (24, 84, 1232, 616), [
                ("dim_video.episode_number", "Episodio"), ("dim_video.display_title", "Título"), ("dim_video.formato", "Formato"),
                ("dim_video.tanda_nombre", "Tanda"), ("dim_video.estado", "Estado actual"), ("dim_video.first_published_at", "Publicado"), ("[Vistas]", "Vistas"),
                ("[Interacción]", "Interac."), ("[Seguidores ganados]", "Seguid."),
                ("[YouTube: se quedó a mirar %]", "YT se queda %"), ("[TikTok: vio el video completo %]", "TT entero %"),
                ("[Coste medio por video]", "Coste"), ("[Mensajes del director]", "Mensajes"),
                ("[Minutos de render final por video]", "Render min")], "Todos los videos", ("[Vistas]", desc)),
        ]),
    ]


THEME = {
    "name": "Agentic Video Studio",
    "dataColors": [BLUE, ORANGE, AQUA, "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
    "background": "#ffffff", "foreground": INK, "tableAccent": BLUE,
    "textClasses": {"label": {"fontFace": "Segoe UI", "fontSize": 10, "color": INK2},
                    "title": {"fontFace": "Segoe UI Semibold", "fontSize": 11, "color": INK},
                    "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 22, "color": INK}},
    "visualStyles": {"*": {"*": {
        "background": [{"show": True, "color": {"solid": {"color": "#ffffff"}}, "transparency": 0}],
        "border": [{"show": True, "color": {"solid": {"color": GRID}}, "radius": 6}]}}},
}


def write_report(root: Path, cut: str) -> None:
    d = root / f"{NAME}.Report"
    put(d / "definition.pbir", {"$schema": f"{SCHEMAS}/item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
                                "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    put(d / "StaticResources" / "RegisteredResources" / "tema.json", THEME)
    f = d / "definition"
    put(f / "version.json", {"$schema": f"{SCHEMAS}/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    put(f / "report.json", {
        "$schema": f"{SCHEMAS}/item/report/definition/report/3.0.0/schema.json",
        "themeCollection": {"customTheme": {
            "name": "tema.json", "reportVersionAtImport": {"visual": "2.4.0", "report": "3.0.0", "page": "2.0.0"},
            "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": "tema.json", "path": "tema.json", "type": "CustomTheme"}]}]})
    all_pages = pages(cut)
    put(f / "pages" / "pages.json", {"$schema": f"{SCHEMAS}/item/report/definition/pagesMetadata/1.0.0/schema.json",
                                     "pageOrder": [p[0] for p in all_pages], "activePageName": all_pages[0][0]})
    for name, title, visuals in all_pages:
        put(f / "pages" / name / "page.json", {
            "$schema": f"{SCHEMAS}/item/report/definition/page/2.0.0/schema.json", "name": name, "displayName": title,
            "displayOption": "FitToPage", "height": 720, "width": 1280,
            "objects": {"background": props(color=color(PAGE_BG), transparency=0)}})
        for i, v in enumerate(visuals):
            v["position"]["tabOrder"] = v["position"]["z"] = i * 100
            put(f / "pages" / name / "visuals" / v["name"] / "visual.json", v)


def put(path: Path, content) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(content, str):
        content = json.dumps(content, ensure_ascii=False, indent=2) + "\n"
    path.write_text(content, encoding="utf-8", newline="\n")


def reading_dates() -> str:
    d = pd.to_datetime(pd.read_csv(MARTS / "fact_publication.csv")["observed_at"])
    return f"Datos leídos de los paneles entre el {d.min():%d/%m/%Y} y el {d.max():%d/%m/%Y}."


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--origen", default=GITHUB, help="carpeta o URL con los CSV de data/marts/")
    ap.add_argument("--salida", type=Path, default=Path(__file__).resolve().parent)
    ap.add_argument("--forzar", action="store_true", help="sobrescribe el proyecto si ya existe")
    a = ap.parse_args()
    targets = [a.salida / f"{NAME}.{k}" for k in ("SemanticModel", "Report")]
    if any(t.exists() for t in targets) and not a.forzar:
        raise SystemExit("El proyecto ya existe. Usa --forzar para sobrescribirlo (se pierden los cambios hechos en Power BI).")
    for t in targets:
        if t.exists():
            shutil.rmtree(t)
    origin = a.origen if a.origen.endswith(("/", "\\")) else a.origen + "/"
    write_model(a.salida, origin)
    write_report(a.salida, reading_dates())
    put(a.salida / f"{NAME}.pbip", {"$schema": f"{SCHEMAS}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                    "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                                    "settings": {"enableAutoRecovery": True}})
    print(f"Proyecto escrito en {a.salida / (NAME + '.pbip')}")


if __name__ == "__main__":
    main()
