# SPDX-License-Identifier: LGPL-2.1-or-later
"""Teste real em FreeCADCmd: caminhos texto e fixture salvo antes da 0.13.0.

Rodar com:  freecadcmd tests/freecad/test_imports_e_fixture.py
Sai com código 1 se algo falhar.
"""
import importlib
import importlib.util
import re
import shutil
import sys
import tempfile
from pathlib import Path

import FreeCAD as App

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import freecad  # noqa: E402

if str(RAIZ / "freecad") not in freecad.__path__:
    freecad.__path__.insert(0, str(RAIZ / "freecad"))

PACOTE = RAIZ / "freecad" / "uhrydirect"
FIXTURE = RAIZ / "tests" / "fixtures" / "Base_Direct_pre013.FCStd"

falhas = []


def checar(nome, condicao, extra=""):
    print("%-58s %s %s" % (nome, "OK" if condicao else "FALHOU", extra), flush=True)
    if not condicao:
        falhas.append(nome)


def caminhos_usados_em_texto():
    padrao = re.compile(r'["\']((?:freecad\.)?uhrydirect(?:\.[a-z_]+)+)["\']')
    achados = set()
    for arquivo in PACOTE.glob("*.py"):
        for nome in padrao.findall(arquivo.read_text(encoding="utf-8")):
            achados.add(nome)
    return sorted(achados)


# 1. Todo caminho de módulo citado como texto precisa importar.
caminhos = caminhos_usados_em_texto()
for caminho in caminhos:
    especificacao = importlib.util.find_spec(caminho)
    checar("módulo existe: %s" % caminho, especificacao is not None)
    if especificacao is None:
        continue
    try:
        importlib.import_module(caminho)
        checar("importa: %s" % caminho, True)
    except Exception as exc:
        seria_gui = isinstance(exc, AttributeError) and "FreeCADGui" in str(exc)
        checar("importa: %s" % caminho, seria_gui,
               "| depende de GUI (esperado em console)" if seria_gui
               else "| %s: %s" % (type(exc).__name__, exc))

checar("o caminho de move.py foi encontrado", "freecad.uhrydirect.move" in caminhos,
       "| %s" % caminhos)
checar("o alias antigo continua importável",
       importlib.import_module("uhrydirect.parametric_body_base") is not None)
velho = importlib.import_module("uhrydirect.parametric_body_base")
checar("ViewProvider antigo resolve pelo módulo antigo",
       hasattr(velho, "ViewProviderParametricBase"))

# 2. Fixture salvo pela v0.12.1 (proxy e ViewProvider com o caminho antigo).
checar("fixture existe", FIXTURE.exists(), "| %s" % FIXTURE)
if FIXTURE.exists():
    temporaria = Path(tempfile.mkdtemp(prefix="direct_fixture_")) / "copia.FCStd"
    shutil.copy2(FIXTURE, temporaria)
    doc = App.openDocument(str(temporaria))
    base = doc.getObject("Base_Direct")
    checar("Base_Direct existe", base is not None)
    checar("proxy restaurado pelo caminho antigo",
           base is not None and type(base.Proxy).__name__ == "ParametricBase",
           "| %s" % (type(base.Proxy).__module__ if base is not None else None))
    doc.recompute()
    checar("SchemaVersion migrada", getattr(base, "SchemaVersion", None) == 1)
    checar("geometria restaurada (X=100)", base is not None and abs(base.Shape.BoundBox.XLength - 100.0) < 1e-6)
    caixa = doc.getObject("Caixa")
    base.Length = 150.0
    doc.recompute()
    checar("dimensão propaga para a fonte", abs(float(caixa.Length) - 150.0) < 1e-6,
           "| %.1f" % float(caixa.Length))
    checar("geometria acompanha (X=150)", abs(base.Shape.BoundBox.XLength - 150.0) < 1e-6)
    salva = temporaria.with_name("copia_salva.FCStd")
    doc.saveAs(str(salva))
    App.closeDocument(doc.Name)
    doc2 = App.openDocument(str(salva))
    base2 = doc2.getObject("Base_Direct")
    checar("reabrir mantém proxy e geometria",
           base2 is not None and type(base2.Proxy).__name__ == "ParametricBase"
           and abs(base2.Shape.BoundBox.XLength - 150.0) < 1e-6)

print("FALHAS:", falhas if falhas else "nenhuma", flush=True)
sys.stdout.flush()
sys.exit(1 if falhas else 0)
