"""Fase 5: cada campo que usa el informe de Power BI existe en el modelo, y nada apunta a una ruta personal."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

pytest.importorskip("pandas")

spec = importlib.util.spec_from_file_location("generar", Path(__file__).resolve().parents[1] / "dashboard" / "generar.py")
generar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generar)


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    out = tmp_path_factory.mktemp("pbi")
    generar.write_model(out, generar.GITHUB)
    generar.write_report(out, generar.reading_dates())
    return out


def _model(project):
    found = {}
    for f in project.rglob("tables/*.tmdl"):
        text = f.read_text(encoding="utf-8")
        found[f.stem] = {a or b for a, b in re.findall(r"^\t(?:column|measure) (?:'([^']+)'|(\S+))", text, re.M)}
    return found


def _fields(node):
    if isinstance(node, dict):
        if "Property" in node and "Expression" in node:
            yield node["Expression"]["SourceRef"]["Entity"], node["Property"]
        for v in node.values():
            yield from _fields(v)
    elif isinstance(node, list):
        for v in node:
            yield from _fields(v)


def test_los_campos_del_informe_existen(project):
    model = _model(project)
    used = {f for p in project.rglob("visual.json") for f in _fields(json.loads(p.read_text(encoding="utf-8")))}
    assert used
    assert [f"{t}[{c}]" for t, c in sorted(used) if c not in model.get(t, set())] == []


def test_las_relaciones_y_medidas_usan_columnas_reales(project):
    model = _model(project)
    for a, ac, b, bc in generar.RELATIONSHIPS:
        assert ac in model[a] and bc in model[b], (a, ac, b, bc)
    for name, expr, *_ in generar.MEASURES:
        for t, c in re.findall(r"(\w+)\[([^\]]+)\]", expr):
            assert c in model[t], f"{name}: {t}[{c}]"


def test_sin_rutas_personales(project):
    for f in project.rglob("*"):
        if f.is_file():
            assert "Users" not in f.read_text(encoding="utf-8"), f


def test_claves_traducidas_y_titulos_neutros():
    """Toda clave de los datos tiene nombre legible, y ninguna grosería llega al título del dashboard."""
    dv = generar.pd.read_csv(generar.MARTS / "dim_video.csv")
    for col, names in (("format", generar.FORMATOS), ("theme", generar.TEMAS), ("status", generar.ESTADOS)):
        assert set(dv[col].dropna()) <= set(names), col
    assert not dv["display_title"].str.contains(r"\bput[oa]s?\b|cojones", case=False, regex=True).any()
