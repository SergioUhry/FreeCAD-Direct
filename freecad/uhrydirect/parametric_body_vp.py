# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""ViewProvider da Base_Direct — separado do módulo de dados.

O módulo de dados pode ser carregado em console; o ViewProvider só é montado
quando há interface, sem arrastar a classe de GUI para o modo texto.
"""


class ViewProviderParametricBase:
    """Mostra a fonte como filho da Base_Direct e permite saltar para ela."""

    def __init__(self, view):
        self.Object = view.Object
        view.Proxy = self

    def attach(self, view):
        self.Object = view.Object

    def claimChildren(self):
        source = getattr(self.Object, 'Source', None)
        return [source] if source is not None else []

    def doubleClicked(self, view):
        import FreeCADGui as Gui
        source = getattr(view.Object, 'Source', None)
        if source is None:
            return False
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(source)
        return True

    def dumps(self):
        return None

    def loads(self, state):
        pass
