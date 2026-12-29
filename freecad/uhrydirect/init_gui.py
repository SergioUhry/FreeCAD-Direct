# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later

import os
import FreeCAD as App
import FreeCADGui

from . import __version__ as _verDirect
from .i18n import tr
from .diagnostics import registrar_falha


try:
    from FreeCADGui import Workbench  # noqa: F401  (carregador do FreeCAD)
except Exception:
    class Workbench:
        pass


class DirectWorkbench(Workbench):
    MenuText = None
    ToolTip = None
    try:
        Icon = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "Resources", "icons", "Direct.svg")
    except Exception:
        Icon = ""

    def Initialize(self):
        from .commands import register_commands, COMMAND_IDS
        from .guide_intersection_snap import (
            reset_runtime_state,
            schedule_force_ui_unchecked,
        )

        # O Snap Direct sempre inicia desligado. Ele só deve ser ativado
        # manualmente quando o usuário precisar dos cruzamentos das guias.
        reset_runtime_state()
        register_commands()

        commands = [
            COMMAND_IDS["create_body_face"],
            COMMAND_IDS["draw_on_face"],
            COMMAND_IDS["convert_to_body"],
            COMMAND_IDS["recorte_molde"],
            COMMAND_IDS["parameters"],
            "Separator",
            COMMAND_IDS["move_points"],
            COMMAND_IDS["transform"],
            COMMAND_IDS["position_piece"],
            "Separator",
            COMMAND_IDS["guide_line"],
            COMMAND_IDS["guide_snap"],
            COMMAND_IDS["piece_from_guides"],
            COMMAND_IDS["isolar_peca"],
            COMMAND_IDS["mostrar_ramo"],
            "Separator",
            COMMAND_IDS["medidor_xyz"],
            COMMAND_IDS["matriz_leve"],
            COMMAND_IDS["matriz_furacao"],
            COMMAND_IDS["mover_arvore"],
        ]

        self.appendToolbar("Direct", commands)
        self.appendMenu("Direct", commands)

        try:
            FreeCADGui.updateCommands()
        except Exception as exc:
            import FreeCAD as _App
            _App.Console.PrintWarning("Direct: falha ao atualizar comandos: %s\n" % exc)

        # Ações checkable podem conservar estado visual entre sessões.
        # O Snap Direct deve aparecer sempre desligado ao carregar a bancada.
        schedule_force_ui_unchecked()

    def Deactivated(self):
        # Restaura os snaps nativos ao sair da bancada (o Snap Direct é global).
        try:
            from .guide_intersection_snap import is_active, set_enabled
            if is_active():
                set_enabled(False)
        except Exception as exc:
            registrar_falha("init_gui.py:80", exc)

    def ContextMenu(self, recipient):
        from .commands import COMMAND_IDS

        self.appendContextMenu(
            "Direct",
            [
                COMMAND_IDS["create_body_face"],
                COMMAND_IDS["draw_on_face"],
                COMMAND_IDS["convert_to_body"],
            COMMAND_IDS["recorte_molde"],
                COMMAND_IDS["parameters"],
                "Separator",
                COMMAND_IDS["move_points"],
                COMMAND_IDS["transform"],
                COMMAND_IDS["position_piece"],
                "Separator",
                COMMAND_IDS["guide_line"],
                COMMAND_IDS["guide_snap"],
                COMMAND_IDS["piece_from_guides"],
                COMMAND_IDS["isolar_peca"],
                COMMAND_IDS["mostrar_ramo"],
                "Separator",
                COMMAND_IDS["medidor_xyz"],
                COMMAND_IDS["matriz_leve"],
                COMMAND_IDS["matriz_furacao"],
                COMMAND_IDS["mover_arvore"],
                ],
        )

    def GetClassName(self):
        return "Gui::PythonWorkbench"


FreeCADDirectWorkbench.MenuText = tr("Direct")
DirectWorkbench.ToolTip = tr("Modelagem direta, linhas guia, posicionamento e medição")

Gui.addWorkbench(DirectWorkbench())


