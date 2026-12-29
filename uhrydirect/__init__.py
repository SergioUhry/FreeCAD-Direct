# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Compatibilidade: o pacote agora vive em ``freecad.uhrydirect``.

Arquivos .FCStd salvos antes da v0.13.0 guardam o caminho do Proxy como
``uhrydirect.parametric_body_base.ParametricBase``. Este pacote mantém esse
caminho importável e aponta para a implementação nova.
"""
from freecad.uhrydirect import __version__  # noqa: F401
