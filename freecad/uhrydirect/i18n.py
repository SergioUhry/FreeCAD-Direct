# -*- coding: utf-8 -*-
"""Ponto único de tradução da interface.

As chamadas usam ``translate`` do FreeCAD (Qt). Sem Qt, o texto original é
devolvido — assim as ferramentas continuam funcionando em console.
"""
try:
    from FreeCAD.Qt import translate as _translate
except Exception:
    def _translate(context, text, disambiguation=None, n=-1):
        return text

CONTEXTO = "Direct"


def tr(texto, contexto=CONTEXTO):
    try:
        return _translate(contexto, texto, None, -1)
    except Exception:
        return texto
