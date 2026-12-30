# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Recorte com Molde (Direct).

Subtrai da peça 1 o espaço ocupado pela peça 2, sem consumir o molde e sem
criar peça extra. A peça 1 precisa ser um objeto simples (Part::Feature): a
geometria é trocada no próprio objeto, preservando rótulo, posição na árvore
e vínculos.

Objetos paramétricos (Part::Box, Part::Cylinder, PartDesign Body/Pad/Pocket
etc.) não são aceitos como peça 1: alterá-los exigiria substituir ou remover
recursos e perder histórico. Nesses casos a ferramenta recusa a operação e
não toca no documento.
"""

import FreeCAD as App
import FreeCADGui as Gui

from PySide import QtWidgets
from .diagnostics import registrar_falha
from .i18n import tr

_TIPO_ACEITO = "Part::Feature"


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


def _em_partdesign(obj):
    """Verdadeiro quando o objeto pertence a um PartDesign::Body."""
    try:
        for pai in obj.InList:
            if pai.TypeId.startswith("PartDesign::"):
                return True
            if getattr(pai, "TypeId", "") == "PartDesign::Body":
                return True
    except Exception:
        pass
    return False


def _pais_contêiner(obj):
    """Contêiner direto (App::Part, Body, grupo) que contém o objeto."""
    for candidato in obj.InList:
        grupo = getattr(candidato, "Group", None)
        if grupo is not None and obj in grupo and hasattr(candidato, "Placement"):
            return candidato
    return None


def colocacao_global(obj):
    """Colocação global do objeto, somando os contêineres até a raiz."""
    total = App.Placement(obj.Placement)
    atual = obj
    for _ in range(64):
        pai = _pais_contêiner(atual)
        if pai is None:
            break
        total = App.Placement(pai.Placement).multiply(total)
        atual = pai
    return total


def forma_global(obj):
    """Forma do objeto no referencial global.

    O TopoShape pode trazer a colocação própria embutida (é o caso das
    primitivas Part::Box); zera essa colocação e aplica a global, para não
    somar o placement duas vezes.
    """
    local = obj.Shape.copy()
    local.Placement = App.Placement()
    local.transformShape(colocacao_global(obj).toMatrix(), True)
    return local


def _colocacao_dos_pais(obj):
    """Colocação global sem a colocação própria do objeto."""
    global_obj = colocacao_global(obj)
    propria = App.Placement(obj.Placement)
    return global_obj.multiply(propria.inverse())


def validar_pecas(peca1, peca2):
    """Valida os dois objetos e devolve a mensagem de erro, ou None."""
    if peca1 is None or peca2 is None:
        return "Selecione a peça 1 (recebe o recorte) e a peça 2 (molde)."
    if peca1 is peca2:
        return "Escolha duas peças diferentes."
    if _forma(peca1) is None or _forma(peca2) is None:
        return "As duas peças precisam ter geometria sólida."
    if peca1.TypeId != _TIPO_ACEITO:
        return (
            "A peça 1 precisa ser um objeto simples (Part::Feature); "
            "'%s' é %s. Objetos paramétricos e recursos PartDesign não são "
            "alterados para não perder histórico. Use Part > Cópia simples "
            "na peça 1 e repita o recorte na cópia." % (peca1.Label, peca1.TypeId))
    if _em_partdesign(peca1):
        return (
            "A peça 1 '%s' pertence a um Body do PartDesign e não será alterada. "
            "Use Part > Cópia simples e repita o recorte na cópia." % peca1.Label)
    return None


def executar(peca1, peca2, manter_molde=True):
    """Recorta ``peca1`` com ``peca2`` mantendo o molde intacto."""
    doc = App.ActiveDocument
    if doc is None:
        raise ValueError("Nenhum documento aberto.")
    problema = validar_pecas(peca1, peca2)
    if problema:
        raise ValueError(problema)

    doc.openTransaction("Direct - Recorte com Molde")
    try:
        forma1 = forma_global(peca1)
        forma2 = forma_global(peca2)
        volume_antes = forma1.Volume
        cortada_global = forma1.cut(forma2)
        if cortada_global.isNull() or cortada_global.Volume <= 0:
            raise ValueError(
                "O recorte não gerou sólido — confira a posição das peças.")
        if abs(cortada_global.Volume - volume_antes) < 1e-6:
            raise ValueError(
                "As peças não se cruzam: nenhum material seria removido. "
                "Nada foi alterado.")

        # de volta para o referencial local do objeto (o contêiner continua
        # aplicando a colocação dele uma única vez)
        pais = _colocacao_dos_pais(peca1)
        cortada_local = cortada_global.copy()
        cortada_local.transformShape(pais.inverse().toMatrix(), True)

        peca1.Placement = App.Placement()
        peca1.Shape = cortada_local

        try:
            if peca2.ViewObject is not None:
                peca2.ViewObject.Visibility = bool(manter_molde)
            if peca1.ViewObject is not None:
                peca1.ViewObject.Visibility = True
        except Exception as exc:
            registrar_falha("recorte_molde.py:159", exc)

        doc.recompute()
        if not _forma(peca1):
            raise ValueError("O recorte deixou a peça 1 sem sólido válido.")
        doc.commitTransaction()
    except Exception:
        try:
            doc.abortTransaction()
        except Exception as exc:
            registrar_falha("recorte_molde.py:168", exc)
        raise

    removido = volume_antes - cortada_global.Volume
    App.Console.PrintMessage(
        "Direct - Recorte com Molde: %s recortada (%.1f mm3 removidos); "
        "molde %s intacto.\n" % (peca1.Label, removido, peca2.Label))
    return peca1, removido


class Dialogo(QtWidgets.QDialog):
    def __init__(self, objetos, parent=None):
        super().__init__(parent or Gui.getMainWindow())
        self.setWindowTitle(tr("Direct - Recorte com Molde"))
        self.resize(470, 260)
        self.objetos = objetos

        layout = QtWidgets.QVBoxLayout(self)
        texto = QtWidgets.QLabel(
            tr("Peça 1 perde o material onde a peça 2 ocupa espaço. A peça 1 "
               "continua sendo o mesmo objeto (só Part::Feature) e a peça 2 "
               "fica intacta.\n"
               "Objetos paramétricos (Part::Box, Body, Pad etc.) são "
               "recusados para não perder histórico."))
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
