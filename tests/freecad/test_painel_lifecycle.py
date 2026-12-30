# SPDX-License-Identifier: LGPL-2.1-or-later
"""Painel de Parâmetros em FreeCADCmd + Qt fora de tela: ciclo dos observadores.

Rodar com:  QT_QPA_PLATFORM=offscreen freecadcmd tests/freecad/test_painel_lifecycle.py
"""
import os
import sys
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtWidgets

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


app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
janela = QtWidgets.QMainWindow()
Gui.getMainWindow = lambda: janela

observadores = {"adicionados": [], "removidos": []}


class _Selecao:
    def addObserver(self, observador):
        observadores["adicionados"].append(observador)

    def removeObserver(self, observador):
        observadores["removidos"].append(observador)

    def getSelection(self, *args):
        return []

    def getSelectionEx(self, *args):
        return []


Gui.Selection = _Selecao()

from freecad.uhrydirect import parameters_panel as pp  # noqa: E402

doc = App.newDocument("T")
App.setActiveDocument(doc.Name)

pp.show()
checar("mostrar registra seleção e documento",
       pp._OBS is not None and pp._OBS_DOC is not None)
pp.show()
checar("mostrar de novo não duplica a seleção",
       len([o for o in observadores["adicionados"] if o is pp._OBS]) == 1)

pp.hide()
checar("ocultar remove o observador de seleção", pp._OBS is None)
pp.show()
checar("mostrar de novo volta a observar", pp._OBS is not None)
checar("o observador de documento continua único", pp._OBS_DOC is not None)

App.closeDocument(doc.Name)
checar("fechar o documento solta o painel", pp._PANEL is None and pp._DOCK is None)
checar("fechar o documento remove a seleção", pp._OBS is None)

print("FALHAS:", falhas if falhas else "nenhuma", flush=True)
sys.stdout.flush()
# O encerramento do Qt fora de tela pode derrubar o processo na saída;
# o código de retorno é dado aqui, depois de imprimir o resultado.
os._exit(1 if falhas else 0)
