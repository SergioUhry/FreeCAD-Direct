# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Recorte com Molde (Direct).

Subtrai da **peça 1** o espaço ocupado pela **peça 2**, sem consumir o molde e
sem criar peça extra: a peça 1 continua sendo a mesma peça, só modificada, e a
peça 2 permanece inteira e independente.

Diferença para o boleano do Part: não nasce um objeto novo de resultado nem um
contêiner com três itens — o projeto continua com as duas peças.
"""

import FreeCAD as App
import FreeCADGui as Gui
import Part

from PySide import QtWidgets
from .diagnostics import registrar_falha
from .i18n import tr


# Tipos que aceitam receber Shape novo sem perder a identidade da peça.
_TIPOS_EDITAVEIS = ("Part::Feature", "Part::FeaturePython", "Part::Compound",
                    "Part::MultiFuse", "Part::MultiCommon")


def _forma(obj):
    try:
        forma = obj.Shape
    except Exception:
        return None
    if forma is None:
        return None
    try:
        if forma.isNull() or forma.Volume <= 0:
            return None
    except Exception:
        return None
    return forma


def _nome_livre(doc, base):
    nome = base
    numero = 1
    while doc.getObject(nome) is not None:
        numero += 1
        nome = "%s%03d" % (base, numero)
    return nome


def _em_modo_local(obj):
    """Devolve (shape_local, placement) para poder trocar a geometria sem mexer
    na posição da peça."""
    return obj.Shape.copy(), obj.Placement


def _aplicar_na_peca(doc, peca, cortada):
    """Troca a geometria da própria peça.

    Em ``Part::Feature`` a troca é direta. Em primitivas paramétricas
    (``Part::Box`` etc.) o Shape é recalculado, então a peça é substituída por
    um ``Part::Feature`` com o mesmo rótulo e a mesma posição.
    """
    rotulo_original = peca.Label
    if peca.TypeId in _TIPOS_EDITAVEIS:
        peca.Placement = App.Placement()
        peca.Shape = cortada
        try:
            doc.recompute()
        except Exception as exc:
            registrar_falha("recorte_molde.py:67", exc)
        if abs(peca.Shape.Volume - cortada.Volume) < 1e-6:
            return peca, False

    nova = doc.addObject("Part::Feature", _nome_livre(doc, peca.Name + "_rec"))
    nova.Label = peca.Label + " (recorte)"
    nova.Placement = App.Placement()
    nova.Shape = cortada
    # mantém a peça no mesmo lugar da árvore (dentro do mesmo grupo/Part)
    try:
        pai = None
        for grupo in doc.Objects:
            if getattr(grupo, "Group", None) and peca in grupo.Group:
                pai = grupo
                break
        if pai is not None and hasattr(pai, "addObject"):
            pai.addObject(nova)
    except Exception as exc:
        registrar_falha("recorte_molde.py:85", exc)
    try:
        if peca.ViewObject is not None:
            peca.ViewObject.Visibility = False
    except Exception as exc:
        registrar_falha("recorte_molde.py:90", exc)
    doc.removeObject(peca.Name)
    nova.Label = rotulo_original     # retoma o nome da peça, agora sem conflito
    doc.recompute()
    return nova, True


def executar(peca1, peca2, manter_molde=True):
    """Recorta ``peca1`` com ``peca2`` mantendo o molde intacto.

    Devolve ``(peca_recortada, volume_removido)``.
    """
    doc = App.ActiveDocument
    if doc is None:
        raise ValueError("Nenhum documento aberto.")
    if peca1 is None or peca2 is None:
        raise ValueError("Selecione a peça 1 (recebe o recorte) e a peça 2 (molde).")
    if peca1 is peca2:
        raise ValueError("Escolha duas peças diferentes.")
    if _forma(peca1) is None or _forma(peca2) is None:
        raise ValueError("As duas peças precisam ter geometria sólida.")

    doc.openTransaction("Direct - Recorte com Molde")
    try:
        volume_antes = peca1.Shape.Volume
        cortada = peca1.Shape.cut(peca2.Shape)
        if cortada.isNull() or cortada.Volume <= 0:
            raise ValueError("O recorte não gerou sólido — confira a posição das peças.")

        recortada, substituida = _aplicar_na_peca(doc, peca1, cortada)

        # o molde continua inteiro; a visibilidade é escolha do usuário
        if peca2.ViewObject is not None:
            peca2.ViewObject.Visibility = bool(manter_molde)
        if recortada.ViewObject is not None:
            recortada.ViewObject.Visibility = True

        doc.recompute()
        doc.commitTransaction()
    except Exception:
        try:
            doc.abortTransaction()
        except Exception as exc:
            registrar_falha("recorte_molde.py:133", exc)
        raise

    removido = volume_antes - cortada.Volume
    App.Console.PrintMessage(
        "Direct - Recorte com Molde: %s recortada (%.1f mm3 removidos); "
        "molde %s intacto.\n" % (recortada.Label, removido, peca2.Label))
    return recortada, removido


class Dialogo(QtWidgets.QDialog):
    def __init__(self, objetos, parent=None):
        super().__init__(parent or Gui.getMainWindow())
        self.setWindowTitle(tr("Direct - Recorte com Molde"))
        self.resize(470, 240)
        self.objetos = objetos

        layout = QtWidgets.QVBoxLayout(self)
        texto = QtWidgets.QLabel(
            "Peça 1 perde o material onde a peça 2 ocupa espaço.\n"
            "A peça 1 continua sendo a mesma peça; a peça 2 fica intacta.")
        texto.setWordWrap(True)
        layout.addWidget(texto)

        form = QtWidgets.QFormLayout()
        self.combo_peca1 = QtWidgets.QComboBox()
        self.combo_peca2 = QtWidgets.QComboBox()
        for indice, obj in enumerate(objetos):
            rotulo = "%s (%s)" % (obj.Label, obj.Name)
            self.combo_peca1.addItem(rotulo, indice)
            self.combo_peca2.addItem(rotulo, indice)
        if len(objetos) >= 2:
            self.combo_peca2.setCurrentIndex(1)

        self.caixa_molde = QtWidgets.QCheckBox(tr("Deixar o molde visível"))
        self.caixa_molde.setChecked(True)

        form.addRow(tr("Peça 1 (recebe o recorte):"), self.combo_peca1)
        form.addRow(tr("Peça 2 (molde):"), self.combo_peca2)
        form.addRow(tr(""), self.caixa_molde)
        layout.addLayout(form)

        botoes = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)

    def escolhas(self):
        return (self.objetos[self.combo_peca1.currentData()],
                self.objetos[self.combo_peca2.currentData()],
                self.caixa_molde.isChecked())


def run():
    doc = App.ActiveDocument
    if doc is None:
        App.Console.PrintError("Direct - nenhum documento aberto.\n")
        return False

    objetos = [obj for obj in Gui.Selection.getSelection() if _forma(obj) is not None]
    if len(objetos) < 2:
        App.Console.PrintError(
            "Direct - selecione a peça 1 e a peça 2 (Ctrl+clique) e repita.\n")
        return False

    dialogo = Dialogo(objetos[:2])
    if dialogo.exec() != QtWidgets.QDialog.Accepted:
        return False
    peca1, peca2, manter = dialogo.escolhas()
    try:
        executar(peca1, peca2, manter_molde=manter)
    except Exception as exc:
        App.Console.PrintError("Direct - Recorte com Molde: %s\n" % exc)
        QtWidgets.QMessageBox.warning(Gui.getMainWindow(), "Recorte com Molde", str(exc))
        return False
    return True
