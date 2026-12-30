# SPDX-License-Identifier: LGPL-2.1-or-later
"""Teste real em FreeCADCmd do Move by Points (caminho de módulo, mover, copiar).

Rodar com:  freecadcmd tests/freecad/test_move_by_points.py
"""
import importlib
import sys
from pathlib import Path

import FreeCAD as App
import Part

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import freecad  # noqa: E402

if str(RAIZ / "freecad") not in freecad.__path__:
    freecad.__path__.insert(0, str(RAIZ / "freecad"))

falhas = []


def checar(nome, condicao, extra=""):
    print("%-58s %s %s" % (nome, "OK" if condicao else "FALHOU", extra), flush=True)
    if not condicao:
        falhas.append(nome)


modulo = importlib.import_module("freecad.uhrydirect.move")
checar("módulo do comando importa", hasattr(modulo, "move_objects_by_name"))

d = App.newDocument("T")
App.setActiveDocument(d.Name)
d.UndoMode = 1   # o teste de undo não depende da preferência do perfil
pa = d.addObject("App::Part", "Parte")
pa.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation(App.Vector(0, 0, 1), 90))
a = d.addObject("Part::Feature", "A")
a.Shape = Part.makeBox(10, 10, 10)
pa.addObject(a)
d.recompute()

antes = modulo._placement_global(a)
# A string exata que o comando executa (Gui.addModule já importou o módulo).
comando = "freecad.uhrydirect.move.move_objects_by_name(%r, App.Vector(10, 0, 0), copy=False)" % ([a.Name],)
# Mesmo caminho do comando real: importa o módulo no namespace e executa a
# string sem ter "freecad" previamente ligado.
espaco = {"App": App}
exec("import freecad.uhrydirect.move", espaco)
d.openTransaction("Move by Points")
exec(comando, espaco)
d.commitTransaction()
depois = modulo._placement_global(a)
checar("mover: deslocamento global +10 X",
       abs((depois.Base.x - antes.Base.x) - 10.0) < 1e-6,
       "| dx=%.2f" % (depois.Base.x - antes.Base.x))

comando = "freecad.uhrydirect.move.move_objects_by_name(%r, App.Vector(0, 20, 0), copy=True)" % ([a.Name],)
d.openTransaction("Copy with Move by Points")
exec(comando, espaco)
d.commitTransaction()
copias = [o for o in d.Objects if o is not a and o.TypeId == "Part::Feature"]
checar("copiar cria uma cópia", len(copias) == 1)
if copias:
    c = copias[0]
    gc = modulo._placement_global(c)
    checar("cópia deslocada +20 em Y", abs((gc.Base.y - depois.Base.y) - 20.0) < 1e-6,
           "| dy=%.2f" % (gc.Base.y - depois.Base.y))
d.undo()
checar("undo remove a cópia", len([o for o in d.Objects if o.TypeId == "Part::Feature"]) == 1)
d.redo()
checar("redo devolve a cópia", len([o for o in d.Objects if o.TypeId == "Part::Feature"]) == 2)

print("FALHAS:", falhas if falhas else "nenhuma", flush=True)
sys.stdout.flush()
sys.exit(1 if falhas else 0)
