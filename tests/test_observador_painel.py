# SPDX-License-Identifier: LGPL-2.1-or-later
"""Testa o ciclo de vida dos observadores do painel de parâmetros (API simulada)."""

import importlib.util
import sys
import unittest.mock
import types
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
MODULO = RAIZ / "freecad" / "uhrydirect" / "parameters_panel.py"


class TesteObservadorPainel(unittest.TestCase):
    def setUp(self):
        self.adicionados = []
        self.removidos = []
        self.gui = types.ModuleType("FreeCADGui")
        self.gui.Selection = types.SimpleNamespace(
            addObserver=self.adicionados.append,
            removeObserver=self.removidos.append,
        )
        self.app = types.ModuleType("FreeCAD")
        self.app.addDocumentObserver = lambda o: self.adicionados.append(o)
        self.app.removeDocumentObserver = lambda o: self.removidos.append(o)
        self.app.Console = types.SimpleNamespace(PrintMessage=lambda *a, **k: None)
        self.app.GuiUp = 0
        pyside = types.ModuleType("PySide")
        pyside.QtCore = types.SimpleNamespace(QObject=object)
        pyside.QtWidgets = types.SimpleNamespace(QWidget=object)
        pyside.QtGui = types.SimpleNamespace()
        pacote = types.ModuleType("freecad")
        pacote.__path__ = [str(RAIZ / "freecad")]
        subpacote = types.ModuleType("freecad.uhrydirect")
        subpacote.__path__ = [str(RAIZ / "freecad" / "uhrydirect")]
        self.patched = unittest.mock.patch.dict(sys.modules, {
            "FreeCAD": self.app,
            "FreeCADGui": self.gui,
            "PySide": pyside,
            "freecad": pacote,
            "freecad.uhrydirect": subpacote,
        })
        self.patched.start()
        sys.modules.pop("freecad.uhrydirect.parameters_panel", None)
        self.mod = importlib.import_module("freecad.uhrydirect.parameters_panel")

    def tearDown(self):
        self.patched.stop()
        sys.modules.pop("freecad.uhrydirect.parameters_panel", None)

    def test_show_registra_quando_faltam(self):
        self.mod._garantir_observadores()
        self.assertEqual(len(self.adicionados), 2)   # seleção + documento
        self.assertIsNotNone(self.mod._OBS)
        self.assertIsNotNone(self.mod._OBS_DOC)

    def test_hide_e_show_de_novo_volta_a_observar(self):
        self.mod._garantir_observadores()
        self.mod._OBS = None                     # como hide() deixa
        self.mod._garantir_observadores()
        self.assertIsNotNone(self.mod._OBS)
        self.assertEqual(len(self.adicionados), 3)

    def test_documento_fechado_solta_o_painel(self):
        self.mod._garantir_observadores()
        self.mod._PANEL = types.SimpleNamespace(doc=types.SimpleNamespace(Name="Doc"))
        self.mod._DOCK = types.SimpleNamespace(hide=lambda: None, deleteLater=lambda: None)
        selecao = self.mod._OBS
        observador = self.mod._OBS_DOC
        observador.slotClosedDocument(types.SimpleNamespace(Name="Doc"))
        self.assertIsNone(self.mod._PANEL)
        self.assertIsNone(self.mod._DOCK)
        self.assertIn(selecao, self.removidos)
        self.assertIsNone(self.mod._OBS)


if __name__ == "__main__":
    unittest.main()
