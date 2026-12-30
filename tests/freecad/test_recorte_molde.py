# SPDX-License-Identifier: LGPL-2.1-or-later
"""Teste real em FreeCADCmd do Recorte com Molde.

Rodar com:  freecadcmd tests/freecad/test_recorte_molde.py
"""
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

from freecad.uhrydirect import recorte_molde as rm  # noqa: E402

falhas = []


def checar(nome, condicao, extra=""):
    print("%-58s %s %s" % (nome, "OK" if condicao else "FALHOU", extra), flush=True)
    if not condicao:
        falhas.append(nome)


def novo():
    d = App.newDocument("T")
    App.setActiveDocument(d.Name)
    d.UndoMode = 1   # o teste de undo não depende da preferência do perfil
    return d


def body_com_pad(d):
    body = d.addObject("PartDesign::Body", "Body")
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    xy = [f for f in body.Origin.OriginFeatures if f.Role == "XY_Plane"][0]
    sk.AttachmentSupport = [(xy, "")]
    sk.MapMode = "FlatFace"
    for a, b in (((0, 0, 0), (20, 0, 0)), ((20, 0, 0), (20, 20, 0)),
                 ((20, 20, 0), (0, 20, 0)), ((0, 20, 0), (0, 0, 0))):
        sk.addGeometry(Part.LineSegment(App.Vector(*a), App.Vector(*b)), False)
    pad = body.newObject("PartDesign::Pad", "Pad")
    pad.Profile = sk
    pad.Length = 10
    d.recompute()
    return body, pad


# Paramétricos e PartDesign são recusados sem tocar no documento.
d = novo()
caixa = d.addObject("Part::Box", "Caixa")
caixa.Length = caixa.Width = caixa.Height = 20
molde = d.addObject("Part::Box", "Molde")
molde.Length = molde.Width = molde.Height = 10
molde.Placement.Base = App.Vector(10, 10, 10)
d.recompute()
vol = caixa.Shape.Volume
antes = len(d.Objects)
try:
    rm.executar(caixa, molde)
    checar("Part::Box como peça 1 é recusada", False)
except ValueError as exc:
    checar("Part::Box como peça 1 é recusada", "Part::Feature" in str(exc))
checar("Box intacta", abs(caixa.Shape.Volume - vol) < 1e-6 and len(d.Objects) == antes)

d = novo()
body, pad = body_com_pad(d)
molde = d.addObject("Part::Feature", "Molde")
molde.Shape = Part.makeBox(5, 5, 5)
molde.Placement.Base = App.Vector(10, 10, 5)
d.recompute()
for alvo, nome in ((body, "Body"), (pad, "Pad")):
    vol = body.Shape.Volume
    antes = len(d.Objects)
    try:
        rm.executar(alvo, molde)
        checar("%s como peça 1 é recusado" % nome, False)
    except ValueError:
        checar("%s como peça 1 é recusado" % nome, True)
    checar("%s intacto" % nome, abs(body.Shape.Volume - vol) < 1e-6 and len(d.Objects) == antes)

# Part::Feature: recorte com volume e posição corretos.
d = novo()
p1 = d.addObject("Part::Feature", "Peca1")
p1.Shape = Part.makeBox(20, 20, 20)
p2 = d.addObject("Part::Feature", "Molde")
p2.Shape = Part.makeBox(10, 10, 10)
p2.Placement.Base = App.Vector(10, 10, 10)
d.recompute()
rm.executar(p1, p2)
checar("recorte remove 1000 mm3", abs(p1.Shape.Volume - 7000.0) < 1e-6,
       "| %.0f" % p1.Shape.Volume)
checar("bbox continua 0..20", abs(p1.Shape.BoundBox.XMin) < 1e-6
       and abs(p1.Shape.BoundBox.XMax - 20.0) < 1e-6)
checar("molde intacto", abs(p2.Shape.Volume - 1000.0) < 1e-6)

# Peças em Parts deslocados e rotacionados.
d = novo()
pa = d.addObject("App::Part", "ParteA")
pa.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation(App.Vector(0, 0, 1), 90))
pb = d.addObject("App::Part", "ParteB")
pb.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
a = d.addObject("Part::Feature", "A")
a.Shape = Part.makeBox(20, 20, 20)
pa.addObject(a)
m = d.addObject("Part::Feature", "M")
m.Shape = Part.makeBox(10, 10, 10)
m.Placement.Base = App.Vector(-10, 5, 5)
pb.addObject(m)
d.recompute()
g_antes = rm.forma_global(a)
esperado = g_antes.cut(rm.forma_global(m)).Volume
rm.executar(a, m)
checar("parts deslocados: volume", abs(a.Shape.Volume - esperado) < 1e-6,
       "| %.0f" % a.Shape.Volume)
g_depois = rm.forma_global(a)
checar("posição global preservada",
       abs(g_depois.BoundBox.XMin - g_antes.BoundBox.XMin) < 1e-6
       and abs(g_depois.BoundBox.XMax - g_antes.BoundBox.XMax) < 1e-6)
checar("molde intacto na mesma Part", abs(m.Shape.Volume - 1000.0) < 1e-6
       and m.getParentGeoFeatureGroup() is pb)

# Sem interseção: erro e documento intacto.
d = novo()
p1 = d.addObject("Part::Feature", "Peca1")
p1.Shape = Part.makeBox(10, 10, 10)
p2 = d.addObject("Part::Feature", "Molde")
p2.Shape = Part.makeBox(10, 10, 10)
p2.Placement.Base = App.Vector(50, 0, 0)
d.recompute()
try:
    rm.executar(p1, p2)
    checar("sem interseção é recusada", False)
except ValueError:
    checar("sem interseção é recusada", True)
checar("documento intacto", abs(p1.Shape.Volume - 1000.0) < 1e-6)

# Undo/redo.
d = novo()
p1 = d.addObject("Part::Feature", "Peca1")
p1.Shape = Part.makeBox(20, 20, 20)
p2 = d.addObject("Part::Feature", "Molde")
p2.Shape = Part.makeBox(10, 10, 10)
p2.Placement.Base = App.Vector(10, 10, 10)
d.recompute()
rm.executar(p1, p2)
v = p1.Shape.Volume
d.undo()
checar("undo restaura", abs(p1.Shape.Volume - 8000.0) < 1e-6)
d.redo()
checar("redo refaz", abs(p1.Shape.Volume - v) < 1e-6)

print("FALHAS:", falhas if falhas else "nenhuma", flush=True)
sys.stdout.flush()
sys.exit(1 if falhas else 0)
