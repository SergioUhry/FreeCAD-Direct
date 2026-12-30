# SPDX-License-Identifier: LGPL-2.1-or-later
"""Base_Direct: mudar dimensão não abre/encerra transação do usuário.

Rodar com:  freecadcmd tests/freecad/test_base_direct_transacao.py
"""
import sys
from pathlib import Path

import FreeCAD as App

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import freecad  # noqa: E402

if str(RAIZ / "freecad") not in freecad.__path__:
    freecad.__path__.insert(0, str(RAIZ / "freecad"))

from freecad.uhrydirect import parametric_body_base as pbb  # noqa: E402

falhas = []


def checar(nome, condicao, extra=""):
    print("%-58s %s %s" % (nome, "OK" if condicao else "FALHOU", extra), flush=True)
    if not condicao:
        falhas.append(nome)


doc = App.newDocument("T")
doc.UndoMode = 1   # o teste de undo não depende da preferência do perfil
caixa = doc.addObject("Part::Box", "Caixa")
caixa.Length = 100
caixa.Width = 200
caixa.Height = 300
doc.recompute()
body = doc.addObject("PartDesign::Body", "Body")
base = pbb.create_base(body, caixa, lambda *a: None)
doc.recompute()
checar("Base_Direct criada com geometria", abs(base.Shape.BoundBox.XLength - 100.0) < 1e-6)

# Transação do usuário em andamento: mudar a dimensão não pode abrir nem
# encerrar a transação dele, e o undo tem de voltar os dois objetos juntos.
doc.openTransaction("Edição do usuário")
base.Length = 150.0
checar("transação do usuário continua aberta", bool(doc.HasPendingTransaction))
checar("mudança já vale no documento", abs(float(caixa.Length) - 150.0) < 1e-6,
       "| %.1f" % float(caixa.Length))
doc.recompute()
doc.commitTransaction()
checar("transação encerrada pelo dono", not doc.HasPendingTransaction)

doc.undo()
checar("um undo volta base e fonte",
       abs(float(base.Length) - 100.0) < 1e-6 and abs(float(caixa.Length) - 100.0) < 1e-6,
       "| base=%.1f fonte=%.1f" % (float(base.Length), float(caixa.Length)))

print("FALHAS:", falhas if falhas else "nenhuma", flush=True)
sys.stdout.flush()
sys.exit(1 if falhas else 0)
