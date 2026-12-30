# SPDX-License-Identifier: LGPL-2.1-or-later
"""Testes automatizados com API FreeCAD/Qt simulada; não substituem teste GUI."""

import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch


MODULO = (
    Path(__file__).resolve().parents[1]
    / "freecad" / "uhrydirect" / "mostrar_ramo.py"
)


class Forma:
    def __init__(self, solido=True):
        self.Solids = [object()] if solido else []

    def isNull(self):
        return False


class Vista:
    def __init__(self, visible=True, modo="Tip"):
        self.Visibility = visible
        self.DisplayModeBody = modo
        self.PropertiesList = ["Visibility", "DisplayModeBody"]


class Objeto:
    def __init__(self, name, tipo, visible=True, shape=None, modo="Tip"):
        self.Name = name
        self.Label = name
        self.TypeId = tipo
        self.ViewObject = Vista(visible, modo)
        self.Group = []
        if shape is not None:
            self.Shape = Forma(shape)


class Documento:
    def __init__(self, objetos):
        self.Name = "Prototipo"
        self.Objects = objetos
        self.transactions = []

    def getObject(self, name):
        return next((obj for obj in self.Objects if obj.Name == name), None)

    def openTransaction(self, name):
        self.transactions.append(name)

    def commitTransaction(self):
        self.transactions.append("commit")

    def abortTransaction(self):
        self.transactions.append("abort")


class Selecao:
    def __init__(self):
        self.observadores = []
        self.clears = 0

    def addObserver(self, obj):
        self.observadores.append(obj)

    def removeObserver(self, obj):
        self.observadores.remove(obj)

    def clearSelection(self):
        self.clears += 1

    def clicar(self, obj):
        for observador in self.observadores[:]:
            observador.addSelection("Prototipo", obj.Name, "", None)


class AplicacaoQt:
    instancia = None

    def __init__(self):
        self.filtros = []

    @classmethod
    def instance(cls):
        return cls.instancia

    def installEventFilter(self, filtro):
        self.filtros.append(filtro)

    def removeEventFilter(self, filtro):
        self.filtros.remove(filtro)


class QObject:
    pass


class TestarMostrarRamo(unittest.TestCase):
    def setUp(self):
        self.balcao = Objeto("Balcao", "App::Part", False)
        self.bojo = Objeto("Bojo", "App::Part", False)
        self.lateral = Objeto("Lateral", "App::Part")
        self.pu = Objeto("PU", "PartDesign::Body", False)
        self.inox = Objeto("Inox", "PartDesign::Body")
        self.pad = Objeto("Pad", "PartDesign::Feature", shape=True)
        self.pocket = Objeto("Pocket", "PartDesign::Feature", False, shape=True)
        self.inox_tip = Objeto("InoxTip", "PartDesign::Feature", False, shape=True)
        self.pu.Group = [self.pad, self.pocket]
        self.pu.Tip = self.pocket
        self.inox.Group = [self.inox_tip]
        self.inox.Tip = self.inox_tip
        self.referencia = Objeto("SketchPU", "Sketcher::SketchObject")
        self.referencia.getParentGeoFeatureGroup = lambda: self.pu
        self.bojo.Group = [self.pu, self.inox]
        self.balcao.Group = [self.bojo, self.lateral]
        self.doc = Documento([
            self.balcao, self.bojo, self.lateral, self.pu, self.inox,
            self.pad, self.pocket, self.inox_tip, self.referencia,
        ])
        self.selecao = Selecao()
        self.mensagens = []
        self.status = []
        self.app = types.ModuleType("FreeCAD")
        self.app.ActiveDocument = self.doc
        self.app.getDocument = lambda nome: self.doc if nome == self.doc.Name else None
        self.app.Console = types.SimpleNamespace(
            PrintMessage=self.mensagens.append, PrintError=self.mensagens.append
        )
        self.gui = types.ModuleType("FreeCADGui")
        self.gui.Selection = self.selecao
        self.gui.getMainWindow = lambda: types.SimpleNamespace(
            statusBar=lambda: types.SimpleNamespace(
                showMessage=lambda msg, duracao: self.status.append((msg, duracao))
            )
        )
        AplicacaoQt.instancia = AplicacaoQt()
        qtcore = types.SimpleNamespace(
            QObject=QObject,
            QEvent=types.SimpleNamespace(KeyPress=6),
            Qt=types.SimpleNamespace(Key_Escape=27),
            QTimer=types.SimpleNamespace(singleShot=lambda delay, fn: fn()),
        )
        pyside = types.ModuleType("PySide")
        pyside.QtCore = qtcore
        pyside.QtWidgets = types.SimpleNamespace(QApplication=AplicacaoQt)
        self.patched = patch.dict(sys.modules, {
            "FreeCAD": self.app, "FreeCADGui": self.gui, "PySide": pyside
        })
        self.patched.start()
        spec = importlib.util.spec_from_file_location("direct_mostrar_teste", MODULO)
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)

    def tearDown(self):
        self.mod.cancelar_selecao()
        self.patched.stop()

    def test_pu_visivel_sem_referencias_com_ancestrais(self):
        self.mod.mostrar_objeto(self.pu)
        self.assertTrue(self.balcao.ViewObject.Visibility)
        self.assertTrue(self.bojo.ViewObject.Visibility)
        self.assertTrue(self.pu.ViewObject.Visibility)
        self.assertTrue(self.pocket.ViewObject.Visibility)
        self.assertFalse(self.pad.ViewObject.Visibility)
        self.assertFalse(self.inox.ViewObject.Visibility)
        self.assertFalse(self.lateral.ViewObject.Visibility)
        self.assertFalse(self.referencia.ViewObject.Visibility)
        self.assertEqual(self.pu.ViewObject.DisplayModeBody, "Through")
        self.assertEqual(self.doc.transactions[-1], "commit")

    def test_part_principal_reabre_descendentes(self):
        self.mod.mostrar_objeto(self.balcao)
        self.assertTrue(self.pu.ViewObject.Visibility)
        self.assertTrue(self.inox.ViewObject.Visibility)
        self.assertTrue(self.inox_tip.ViewObject.Visibility)
        self.assertTrue(self.lateral.ViewObject.Visibility)

    def test_array_draft_no_ramo_direto(self):
        array = Objeto("GradeArray", "Part::FeaturePython", False, shape=False)
        array.Type = "Array"
        self.bojo.Group.append(array)
        self.doc.Objects.append(array)
        self.assertTrue(self.mod._array(array))
        self.mod.mostrar_objeto(array)
        self.assertTrue(array.ViewObject.Visibility)
        self.assertTrue(self.balcao.ViewObject.Visibility)
        self.assertTrue(self.bojo.ViewObject.Visibility)
        self.assertFalse(self.pu.ViewObject.Visibility)
        self.assertFalse(self.lateral.ViewObject.Visibility)

    def test_link_array_sem_shape(self):
        array = Objeto("LinkArray", "App::LinkGroup", False)
        self.bojo.Group.append(array)
        self.doc.Objects.append(array)
        self.mod.mostrar_objeto(array)
        self.assertTrue(array.ViewObject.Visibility)

    def test_clicar_icone_armar_e_clique_na_arvore_executar(self):
        self.mod.iniciar_selecao()
        self.assertEqual(len(self.selecao.observadores), 1)
        self.assertEqual(len(AplicacaoQt.instancia.filtros), 1)
        self.selecao.clicar(self.pu)
        self.assertEqual(self.selecao.observadores, [])
        self.assertEqual(AplicacaoQt.instancia.filtros, [])
        self.assertTrue(self.pocket.ViewObject.Visibility)
        self.assertGreaterEqual(self.selecao.clears, 2)

    def test_selecao_invalida_sem_popup_nem_modificar_documento(self):
        wire = Objeto("Wire", "Part::Feature", True, shape=False)
        self.doc.Objects.append(wire)
        self.mod.iniciar_selecao()
        self.selecao.clicar(wire)
        self.assertEqual(self.doc.transactions, [])
        self.assertEqual(len(self.selecao.observadores), 1)
        self.selecao.clicar(self.pu)
        self.assertEqual(self.doc.transactions[-1], "commit")

    def test_icone_ou_esc_cancela(self):
        self.mod.iniciar_selecao()
        self.mod.iniciar_selecao()
        self.assertEqual(self.selecao.observadores, [])
        self.mod.iniciar_selecao()
        filtro = AplicacaoQt.instancia.filtros[0]
        ev = types.SimpleNamespace(type=lambda: 6, key=lambda: 27)
        self.assertTrue(filtro.eventFilter(None, ev))
        self.assertEqual(self.selecao.observadores, [])

    def test_observador_de_documento_global_e_removido(self):
        adicionados, removidos = [], []
        self.app.addDocumentObserver = adicionados.append
        self.app.removeDocumentObserver = removidos.append
        self.mod.iniciar_selecao()
        observador = self.mod._observador_documento
        self.assertIsNotNone(observador)
        self.assertEqual(adicionados, [observador])
        self.mod.cancelar_selecao()
        self.assertEqual(removidos, [observador])
        self.assertIsNone(self.mod._observador_documento)
        # repetir não acumula observadores
        self.mod.iniciar_selecao()
        self.mod.cancelar_selecao()
        self.mod.iniciar_selecao()
        self.mod.cancelar_selecao()
        self.assertEqual(len(adicionados), len(removidos))
        self.assertEqual(len(self.selecao.observadores), 0)

    def test_documento_fechado_cancela_a_espera(self):
        self.app.addDocumentObserver = lambda *a: None
        self.app.removeDocumentObserver = lambda *a: None
        self.mod.iniciar_selecao()
        observador = self.mod._observador_documento
        self.assertIsNotNone(observador)
        observador.slotClosedDocument(self.doc)
        self.assertIsNone(self.mod._selecionador)
        self.assertEqual(len(self.selecao.observadores), 0)

    def test_pocket_pode_representar_body(self):
        self.mod.mostrar_objeto(self.pocket)
        self.assertTrue(self.pocket.ViewObject.Visibility)
        self.assertFalse(self.inox.ViewObject.Visibility)

    def test_body_vazio_nao_impede_outro(self):
        vazio = Objeto("EmConstrucao", "PartDesign::Body")
        self.bojo.Group.append(vazio)
        self.doc.Objects.append(vazio)
        self.mod.mostrar_objeto(self.bojo)
        self.assertEqual(self.doc.transactions[-1], "commit")
        self.assertTrue(self.pocket.ViewObject.Visibility)
        self.assertFalse(vazio.ViewObject.Visibility)


if __name__ == "__main__":
    unittest.main()
