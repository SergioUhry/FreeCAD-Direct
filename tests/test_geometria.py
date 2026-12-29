# SPDX-License-Identifier: LGPL-2.1-or-later
"""Testes de funções puras: medições, passos da matriz e nomes de propriedade."""

import sys
import types
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _instalar_falsos():
    """FreeCAD/FreeCADGui/PySide mínimos para importar os módulos sem o programa."""
    if "freecad" not in sys.modules:
        pacote = types.ModuleType("freecad")
        pacote.__path__ = [str(RAIZ / "freecad")]
        sys.modules["freecad"] = pacote
        pacote_uhry = types.ModuleType("freecad.uhrydirect")
        pacote_uhry.__path__ = [str(RAIZ / "freecad" / "uhrydirect")]
        sys.modules["freecad.uhrydirect"] = pacote_uhry

    if "FreeCAD" not in sys.modules:
        fc = types.ModuleType("FreeCAD")
        fc.GuiUp = 0
        fc.Console = types.SimpleNamespace(
            PrintMessage=lambda *a, **k: None,
            PrintWarning=lambda *a, **k: None,
            PrintError=lambda *a, **k: None,
            PrintLog=lambda *a, **k: None,
        )
        sys.modules["FreeCAD"] = fc
    if "FreeCADGui" not in sys.modules:
        sys.modules["FreeCADGui"] = types.ModuleType("FreeCADGui")
    for nome_modulo in ("Part", "Sketcher", "Draft", "pivy", "pivy.coin"):
        sys.modules.setdefault(nome_modulo, types.ModuleType(nome_modulo))
    if "draftmake" not in sys.modules:
        pacote_draft = types.ModuleType("draftmake")
        pacote_draft.__path__ = []
        sys.modules["draftmake"] = pacote_draft
        make_array = types.ModuleType("draftmake.make_orthoarray")
        make_array.make_ortho_array = lambda *a, **k: None
        sys.modules["draftmake.make_orthoarray"] = make_array
    if "PySide" not in sys.modules:
        pyside = types.ModuleType("PySide")
        pyside.QtCore = types.SimpleNamespace(QObject=object, Qt=types.SimpleNamespace())
        pyside.QtWidgets = types.SimpleNamespace(
            QDialog=object, QWidget=object, QLabel=object, QComboBox=object,
            QDoubleSpinBox=object, QSpinBox=object, QGridLayout=object,
            QFormLayout=object, QCheckBox=object, QLineEdit=object,
            QVBoxLayout=object, QHBoxLayout=object, QDialogButtonBox=object,
            QPushButton=object, QMessageBox=object, QMainWindow=object,
            QDockWidget=object, QFileDialog=object, QTreeWidget=object,
            QTreeWidgetItem=object, QTableWidget=object, QTabWidget=object,
            QListWidget=object, QGroupBox=object, QAction=object, QStyle=object,
            QApplication=object, QListWidgetItem=object, QFrame=object,
            QSizePolicy=object, QScrollArea=object, QToolButton=object,
        )
        pyside.QtGui = types.SimpleNamespace(
            QIcon=object, QPixmap=object, QImage=object, QPainter=object,
            QDesktopServices=object, QColor=object, QColorDialog=object,
            QStandardItemModel=object, QStandardItem=object, QBrush=object,
            QFont=object, QGuiApplication=object,
        )
        sys.modules["PySide"] = pyside


_instalar_falsos()

from freecad.uhrydirect import matriz_leve, matriz_furacao, parameters_panel  # noqa: E402


class TesteMedidas(unittest.TestCase):
    def test_measure_intervalo(self):
        passos, totais, vaos = matriz_leve.measure([100, 200, 300], [2, 1, 1], [50, 0, 0])
        self.assertEqual(passos, [50, 0, 0])
        self.assertEqual(totais, [150, 200, 300])
        self.assertEqual(vaos, [-50, -200, -300])

    def test_measure_vao_soma_o_tamanho(self):
        passos, totais, _vaos = matriz_leve.measure(
            [100, 200, 300], [2, 2, 1], [50, 20, 0], gap_mode=True)
        self.assertEqual(passos, [150, 220, 300])
        self.assertEqual(totais, [250, 420, 300])

    def test_measure_inverte_eixo(self):
        passos, _totais, _vaos = matriz_leve.measure(
            [100, 200, 300], [2, 2, 2], [10, 20, 30], reverse=[True, False, True])
        self.assertEqual(passos, [-10, 20, -30])

    def test_fmt_formata_com_virgula(self):
        self.assertEqual(matriz_leve.fmt(1.5), "1,5")
        self.assertEqual(matriz_leve.fmt(2000.0), "2000")
        self.assertEqual(matriz_leve.fmt(0.125), "0,125")


class TesteMatrizFuracao(unittest.TestCase):
    def test_medidas_com_quatro_por_tres(self):
        medidas = matriz_furacao.medidas_da_matriz(
            {"nx": 4, "ny": 3, "dx": 100.0, "dy": -60.0}, 10.0, 8.0)
        self.assertEqual(medidas["centros_x"], 300.0)
        self.assertEqual(medidas["centros_y"], 120.0)
        self.assertEqual(medidas["total_x"], 310.0)
        self.assertEqual(medidas["total_y"], 128.0)

    def test_medidas_centralizadas(self):
        medidas = matriz_furacao.medidas_da_matriz(
            {"nx": 2, "ny": 1, "dx": 50.0, "dy": 0.0, "centralizar": True}, 10.0, 8.0)
        self.assertEqual(medidas["centros_x"], 50.0)
        self.assertEqual(medidas["centros_y"], 0.0)

    def test_medidas_com_um_furo(self):
        medidas = matriz_furacao.medidas_da_matriz(
            {"nx": 1, "ny": 1, "dx": 0.0, "dy": 0.0}, 10.0, 8.0)
        self.assertEqual(medidas["centros_x"], 0.0)
        self.assertEqual(medidas["total_x"], 10.0)


class TesteNomesDePropriedade(unittest.TestCase):
    class Objeto:
        PropertiesList = ("Label", "Placement", "Length", "Comprimento")

    def test_nome_valido(self):
        nome = parameters_panel.internal_name("Comprimento (mm)", self.Objeto())
        self.assertEqual(nome, "ComprimentoMm")

    def test_nome_com_acento(self):
        nome = parameters_panel.internal_name("Ângulo máximo", self.Objeto())
        self.assertEqual(nome, "AnguloMaximo")

    def test_nome_reservado_recebe_prefixo(self):
        nome = parameters_panel.internal_name("Label", self.Objeto())
        self.assertEqual(nome, "ParamLabel")

    def test_nome_existente_recebe_numero(self):
        nome = parameters_panel.internal_name("Comprimento", self.Objeto())
        self.assertEqual(nome, "Comprimento2")

    def test_nome_comecando_com_digito(self):
        nome = parameters_panel.internal_name("2 comprimentos", self.Objeto())
        self.assertTrue(nome.startswith("P"))


if __name__ == "__main__":
    unittest.main()
