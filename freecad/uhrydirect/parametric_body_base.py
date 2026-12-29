# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Base associativa: conserva o objeto fonte, suas expressões e seu histórico."""
import FreeCAD as App

DIMENSIONS = ('Length', 'Width', 'Height', 'Radius', 'Radius1', 'Radius2',
              'Radius3', 'Angle', 'Angle1', 'Angle2', 'Angle3')


class ParametricBase:
    def __init__(self, obj, source):
        obj.addProperty('App::PropertyLink', 'Source', 'Direct',
                        'Objeto original editável; expandir Base_Direct na árvore.')
        obj.addProperty('App::PropertyInteger', 'SchemaVersion', 'Direct',
                        'Versão do esquema dos dados da Base_Direct')
        obj.SchemaVersion = 1
        obj.Source = source
        obj.setEditorMode('Source', 1)
        obj.Proxy = self
        self.sync_dimensions(obj)

    def sync_dimensions(self, obj):
        source = getattr(obj, 'Source', None)
        if source is None:
            return
        self._syncing = True
        try:
            expressions = dict(getattr(source, 'ExpressionEngine', []))
            for name in DIMENSIONS:
                if name not in source.PropertiesList:
                    continue
                kind = source.getTypeIdOfProperty(name)
                if kind not in ('App::PropertyLength', 'App::PropertyDistance',
                                'App::PropertyAngle', 'App::PropertyFloat',
                                'App::PropertyFloatConstraint'):
                    continue
                if name not in obj.PropertiesList:
                    # FloatConstraint requer uma tupla de limites, não um número.
                    mirror_kind = 'App::PropertyFloat' if kind == 'App::PropertyFloatConstraint' else kind
                    obj.addProperty(mirror_kind, name, 'Dimensões da fonte',
                                    'Edita a dimensão correspondente no objeto original.')
                value = getattr(source, name)
                if getattr(obj, name) != value:
                    setattr(obj, name, value)
                obj.setEditorMode(name, 1 if name in expressions else 0)
        finally:
            self._syncing = False

    def onChanged(self, obj, prop):
        if getattr(self, '_syncing', False) or prop not in DIMENSIONS:
            return
        source = getattr(obj, 'Source', None)
        if source is None or prop not in source.PropertiesList:
            return
        if prop in dict(getattr(source, 'ExpressionEngine', [])):
            self.sync_dimensions(obj)
            return
        # Alterar outro objeto dentro de onChanged precisa de transação própria
        # para não cair fora do histórico de desfazer.
        documento = getattr(obj, 'Document', None)
        abriu = False
        if documento is not None and not getattr(documento, 'Transacting', False):
            try:
                documento.openTransaction('Base_Direct - dimensão da fonte')
                abriu = True
            except Exception:
                abriu = False
        try:
            setattr(source, prop, getattr(obj, prop))
        finally:
            if abriu:
                documento.commitTransaction()

    def onDocumentRestored(self, obj):
        if 'SchemaVersion' not in obj.PropertiesList:
            obj.addProperty('App::PropertyInteger', 'SchemaVersion', 'Direct',
                            'Versão do esquema dos dados da Base_Direct')
            obj.SchemaVersion = 1
        self.sync_dimensions(obj)

    def execute(self, obj):
        source = obj.Source
        if source is None or source.Shape.isNull():
            raise RuntimeError('A fonte da Base_Direct está ausente ou sem geometria.')
        self.sync_dimensions(obj)
        shape = source.Shape.copy()
        # A transformação original fica no Body. A base trabalha em seu plano local.
        shape.Placement = App.Placement()
        obj.Shape = shape

    def dumps(self):
        return None

    def loads(self, state):
        pass


def __getattr__(nome):
    """Compatibilidade: o ViewProvider vive em modulo proprio, só com interface.

    Arquivos .FCStd antigos guardam o caminho
    ``uhrydirect.parametric_body_base.ViewProviderParametricBase``; este gancho
    devolve a classe a partir do módulo novo quando ela é pedida.
    """
    if nome == 'ViewProviderParametricBase':
        from .parametric_body_vp import ViewProviderParametricBase
        return ViewProviderParametricBase
    raise AttributeError("modulo 'parametric_body_base' nao tem atributo '%s'" % nome)


def create_base(body, source, copy_appearance):
    base = body.newObject('PartDesign::FeaturePython', 'Base_Direct')
    base.Label = 'Base_Direct'
    ParametricBase(base, source)
    try:
        from .parametric_body_vp import ViewProviderParametricBase
    except Exception:
        ViewProviderParametricBase = None
    if ViewProviderParametricBase is not None and hasattr(base, 'ViewObject'):
        ViewProviderParametricBase(base.ViewObject)
    copy_appearance(source, base)
    try:
        source.Visibility = False
    except Exception:
        pass
    body.Tip = base
    # execute() só deve rodar por recompute, não por chamada direta.
    if getattr(body, 'Document', None) is not None:
        body.Document.recompute()
    return base
