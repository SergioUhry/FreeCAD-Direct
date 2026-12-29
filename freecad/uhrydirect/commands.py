# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later

import os
import sys
import importlib
import FreeCAD as App
import FreeCADGui as Gui

from .i18n import tr

from .move import MoveByPointsTool
from .transform import NativeTransformAdapter
from .create_body_on_face import run as create_body_on_face
from .position_piece import run as position_piece
from .draw_on_face import run as draw_on_face
from .convert_to_body import run as convert_to_body
from .recorte_molde import run as recorte_molde
from .piece_from_guides import run as piece_from_guides
from .isolar_peca import run as isolar_peca
from .mostrar_ramo import iniciar_selecao as mostrar_ramo
from .guide_intersection_snap import run_command as toggle_guide_snap, is_active as guide_snap_is_active
from .guide_line import run as guide_line


COMMAND_IDS = {
    "move_points": "UhryDirect_MovePoints",
    "transform": "UhryDirect_Transform",
    "create_body_face": "UhryDirect_CreateBodyOnFace",
    "position_piece": "UhryDirect_PositionPiece",
    "draw_on_face": "UhryDirect_DrawOnFace",
    "convert_to_body": "UhryDirect_ConvertToBody",
    "recorte_molde": "UhryDirect_RecorteMolde",
    "parameters": "UhryDirect_Parameters",
    "piece_from_guides": "UhryDirect_PieceFromGuides",
    "isolar_peca": "UhryDirect_IsolarPeca",
    "mostrar_ramo": "UhryDirect_MostrarRamo",
    "guide_snap": "UhryDirect_GuideIntersectionSnap",
    "guide_line": "UhryDirect_GuideLine",
    "medidor_xyz": "UhryDirect_MedidorXYZ",
    "matriz_leve": "UhryDirect_MatrizLeve",
    "matriz_furacao": "UhryDirect_MatrizFuracao",
    "mover_arvore": "UhryDirect_MoverArvore",
}


# Diretório da bancada.
MOD_DIR = os.path.dirname(os.path.abspath(__file__))


def _icon(name):
    return os.path.join(
        MOD_DIR,
        "Resources",
        "icons",
        name,
    )


def _run_integrated_module(short_name):
    """Executa uma ferramenta integrada chamando a função run().

    Nada roda no import do módulo; recarregar em cada uso redefinia classes
    com instâncias vivas (isinstance quebrado e sinais duplicados).
    """
    full_name = __package__ + "." + short_name
    modulo = importlib.import_module(full_name)
    funcao = getattr(modulo, "run", None)
    if not callable(funcao):
        raise RuntimeError(
            "A ferramenta %s não expõe run()." % short_name)
    funcao()


class CmdMovePoints:
    def GetResources(self):
        return {
            "CmdType": "AlterDoc",
            "Pixmap": _icon("MovePoints.svg"),
            "MenuText": tr("Mover por Pontos"),
            "ToolTip": (
                "Move por ponto-base e ponto-destino usando a infraestrutura "
                "do Draft."
            ),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        MoveByPointsTool().start()


class CmdTransform:
    def GetResources(self):
        return {
            "CmdType": "AlterDoc",
            "Pixmap": _icon("Transform.svg"),
            "MenuText": tr("Manipulador"),
            "ToolTip": (
                "Abre o Transform Manipulator nativo do FreeCAD "
                "(U/V/W, Local/Global, translação e rotação)."
            ),
        }

    def IsActive(self):
        return (
            App.ActiveDocument is not None
            and len(Gui.Selection.getSelection()) == 1
        )

    def Activated(self):
        NativeTransformAdapter().begin()


class CmdCreateBodyOnFace:
    def GetResources(self):
        return {
            "CmdType": "AlterDoc",
            "Pixmap": _icon("CreateBodyOnFace.svg"),
            "MenuText": tr("Extrudar Face"),
            "ToolTip": (
                "Extruda diretamente uma face plana. Reutiliza o Body existente; "
                "se o objeto estiver fora de Body, converte-o para Body e remove o original. "
                "Copia o contorno da face para um Sketch e abre o Pad para configuração."
            ),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        create_body_on_face()


class CmdPositionPiece:
    def GetResources(self):
        return {
            "CmdType": "AlterDoc",
            "Pixmap": _icon("PositionPiece.svg"),
            "MenuText": tr("Posicionar Peça"),
            "ToolTip": (
                "Posiciona peça por Face→Face ou por Ponto→Ponto. "
                "Selecione primeiro a referência da peça móvel e depois "
                "a referência de destino."
            ),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        position_piece()


class CmdDrawOnFace:
    def GetResources(self):
        return {
            "CmdType": "AlterDoc",
            "Pixmap": _icon("DrawOnFace.svg"),
            "MenuText": tr("Desenhar na Face"),
            "ToolTip": (
                "Cria um novo Body independente com Sketch na face selecionada, "
                "oculta temporariamente objetos à frente do plano e abre Pad ao fechar o Sketch."
            ),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        draw_on_face()


class CmdConvertToBody:
    def GetResources(self):
        return {
            "CmdType": "AlterDoc",
            "Pixmap": _icon("ConvertToBody.svg"),
            "MenuText": tr("Converter para Body"),
            "ToolTip": (
                "Converte um sólido comum/importado em PartDesign Body com "
                "Base_Direct interna. Se Sketches também estiverem selecionados, "
                "eles entram no mesmo Body preservando a posição."
            ),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        convert_to_body()


class CmdGuideIntersectionSnap:
    def GetResources(self):
        return {
            "Pixmap": _icon("GuideIntersectionSnap.svg"),
            "MenuText": tr("Snap Cruzamento de Guias"),
            "ToolTip": (
                "Liga/desliga um snap exclusivo para cruzamentos reais entre "
                "Linhas Guia. Enquanto ativo, bloqueia temporariamente todos "
                "os snaps nativos Draft/BIM e restaura o estado anterior ao desligar."
            ),
            "Checkable": True,
            # Permite ligar/desligar o Snap Direct enquanto um comando Draft
            # (por exemplo Mover por Pontos) esta ativo no painel Tarefas.
            "CmdType": "ForEdit",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def IsChecked(self):
        return guide_snap_is_active()

    def Activated(self, checked=None):
        # Comandos checkable do FreeCAD recebem o estado (0/1) na ativacao.
        # Aceitamos esse argumento para permitir ligar/desligar o Snap Direct
        # inclusive durante um comando Draft ativo, como Mover por Pontos.
        return toggle_guide_snap(checked)


class CmdParameters:
    def GetResources(self):
        from . import parameters_panel
        return {
            "Pixmap": parameters_panel.icon_path(),
            "MenuText": tr("Parâmetros"),
            "ToolTip": tr("Parâmetros e vínculos paramétricos Direct"),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        from . import parameters_panel
        parameters_panel.toggle()


class CmdRecorteMolde:
    def GetResources(self):
        return {
            "CmdType": "AlterDoc",
            "Pixmap": _icon("RecorteMolde.svg"),
            "MenuText": tr("Recorte com Molde"),
            "ToolTip": (
                "Subtrai da peça 1 o espaço ocupado pela peça 2. A peça 1 continua "
                "sendo a mesma peça, só modificada; a peça 2 (molde) fica intacta. "
                "Selecione a peça 1 e depois a peça 2 (Ctrl+clique)."
            ),
        }

    def IsActive(self):
        return (App.ActiveDocument is not None
                and len(Gui.Selection.getSelection()) >= 2)

    def Activated(self):
        recorte_molde()


class CmdPieceFromGuides:
    def GetResources(self):
        return {
            "CmdType": "AlterDoc",
            "Pixmap": _icon("PieceFromGuides.svg"),
            "MenuText": tr("Peça pelas Guias"),
            "ToolTip": (
                "Cria Body + Sketch a partir de exatamente 4 Linhas Guia "
                "(dois pares paralelos) e abre o Pad nativo."
            ),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        piece_from_guides()


class CmdIsolarPeca:
    def GetResources(self):
        return {
            "Pixmap": _icon("IsolarPeca.svg"),
            "MenuText": tr("Isolar / Restaurar Peça"),
            "ToolTip": (
                "Selecione uma face, Body ou Part e clique para isolar. "
                "Clique outra vez, mesmo sem seleção, para restaurar "
                "exatamente a visibilidade anterior."
            ),
        }

    def IsActive(self):
        # Restaurar nao precisa de selecao.
        return App.ActiveDocument is not None

    def Activated(self):
        isolar_peca()


class CmdMostrarRamo:
    def GetResources(self):
        return {
            "Pixmap": _icon("MostrarRamo.svg"),
            "MenuText": tr("Mostrar ramo (Part / Body / Array)"),
            "ToolTip": (
                "Clique e depois escolha na arvore um Part, Body ou Array. "
                "Abre a cadeia de pais e os solidos finais, sem referencias. "
                "F8: iniciar/cancelar a escolha; Esc: cancelar."
            ),
            "Accel": "F8",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        mostrar_ramo()


class CmdGuideLine:
    def GetResources(self):
        return {
            "CmdType": "AlterDoc",
            "Pixmap": _icon("GuideLine.svg"),
            "MenuText": tr("Linha Guia"),
            "ToolTip": (
                "Linha Guia direta: selecione uma aresta reta ou uma Linha Guia. "
                "A medida acompanha o cursor; X/Y/Z trava o eixo e Enter confirma."
            ),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        guide_line()



class CmdMedidorXYZ:
    def GetResources(self):
        return {
            "Pixmap": _icon("MeasureXYZ.svg"),
            "MenuText": tr("Medidor XYZ Pro"),
            "ToolTip": (
                "Mede a menor distância 3D e as componentes X/Y/Z. "
                "Também permite criar cotas de conferência no 3D."
            ),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        _run_integrated_module("medidor_xyz")


class CmdMatrizLeve:
    def GetResources(self):
        return {
            "CmdType": "AlterDoc",
            "Pixmap": _icon("MatrixLight.svg"),
            "MenuText": tr("Matriz Leve"),
            "ToolTip": tr("Cria e edita matrizes leves, inclusive matriz sobre matriz e par oposto."),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        _run_integrated_module("matriz_leve")


class CmdMatrizFuracao:
    def GetResources(self):
        return {
            "CmdType": "AlterDoc",
            "Pixmap": _icon("MatrixHole.svg"),
            "MenuText": tr("Matriz de Furação"),
            "ToolTip": tr("Abre a Matriz de Furação Leve X/Y integrada, mantendo a lógica atual."),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        _run_integrated_module("matriz_furacao")


class CmdMoverArvore:
    def GetResources(self):
        return {
            "CmdType": "AlterDoc",
            "Pixmap": _icon("MoveTree.svg"),
            "MenuText": tr("Mover na Árvore"),
            "ToolTip": (
                "Move um ou vários objetos entre contêineres da árvore, "
                "preservando a posição/orientação global."
            ),
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        _run_integrated_module("mover_arvore")


_registered = False


def register_commands():
    global _registered

    if _registered:
        return

    Gui.addCommand(
        COMMAND_IDS["move_points"],
        CmdMovePoints(),
    )

    Gui.addCommand(
        COMMAND_IDS["transform"],
        CmdTransform(),
    )

    Gui.addCommand(
        COMMAND_IDS["create_body_face"],
        CmdCreateBodyOnFace(),
    )

    Gui.addCommand(
        COMMAND_IDS["position_piece"],
        CmdPositionPiece(),
    )

    Gui.addCommand(
        COMMAND_IDS["draw_on_face"],
        CmdDrawOnFace(),
    )

    Gui.addCommand(
        COMMAND_IDS["convert_to_body"],
        CmdConvertToBody(),
    )

    Gui.addCommand(
        COMMAND_IDS["parameters"],
        CmdParameters(),
    )

    Gui.addCommand(
        COMMAND_IDS["recorte_molde"],
        CmdRecorteMolde(),
    )

    Gui.addCommand(
        COMMAND_IDS["guide_snap"],
        CmdGuideIntersectionSnap(),
    )

    Gui.addCommand(
        COMMAND_IDS["piece_from_guides"],
        CmdPieceFromGuides(),
    )

    Gui.addCommand(
        COMMAND_IDS["isolar_peca"],
        CmdIsolarPeca(),
    )

    Gui.addCommand(
        COMMAND_IDS["mostrar_ramo"],
        CmdMostrarRamo(),
    )

    Gui.addCommand(
        COMMAND_IDS["guide_line"],
        CmdGuideLine(),
    )

    Gui.addCommand(
        COMMAND_IDS["medidor_xyz"],
        CmdMedidorXYZ(),
    )

    Gui.addCommand(
        COMMAND_IDS["matriz_leve"],
        CmdMatrizLeve(),
    )

    Gui.addCommand(
        COMMAND_IDS["matriz_furacao"],
        CmdMatrizFuracao(),
    )

    Gui.addCommand(
        COMMAND_IDS["mover_arvore"],
        CmdMoverArvore(),
    )

    _registered = True
