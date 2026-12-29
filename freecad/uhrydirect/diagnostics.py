# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Registro de falhas que antes eram silenciosas.

`except Exception: pass` escondia erros de geometria e de transação: a operação
seguia sem sentido sem deixar rastro. Aqui a falha vai para o log do FreeCAD,
com arquivo e linha, sem interromper o fluxo.
"""
import traceback


def registrar_falha(local, exc=None):
    """Anota uma exceção absorvida no Report view (aba Log)."""
    try:
        import FreeCAD as App
        detalhe = ""
        if exc is not None:
            detalhe = " | %s: %s" % (type(exc).__name__, exc)
            tb = traceback.extract_tb(getattr(exc, "__traceback__", None))
            if tb:
                ultimo = tb[-1]
                detalhe += " (%s:%d)" % (ultimo.filename.rsplit("/", 1)[-1], ultimo.lineno)
        App.Console.PrintLog("[Direct] falha absorvida em %s%s\n" % (local, detalhe))
    except Exception:
        pass
