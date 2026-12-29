# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Matriz Leve Uhry 1.13b — FreeCAD 1.1+

Matriz ortogonal leve baseada em Draft Link Array e modo especial
"Face oposta" para criar uma Draft Link Array nativa com a 2ª peça invertida (esquerda/direita).

No modo Par oposto:
- há sempre 2 peças: a original + 1 espelhada;
- escolhe-se o eixo X/Y/Z em que a duplicata ficará;
- a segunda ocorrência usa escala vetorial negativa no eixo escolhido;
- as ocorrências são expostas na árvore com aparência herdada da origem;
- assim, a face extrema da origem fica frente a frente com a face extrema
  correspondente da peça oposta.

Sem proxies persistentes personalizados.
"""

import math
import traceback
import FreeCAD as App
import FreeCADGui as Gui
import Part
from draftmake.make_orthoarray import make_ortho_array
from .diagnostics import registrar_falha
from .i18n import tr

try:
    from PySide import QtWidgets
except ImportError:
    from PySide import QtWidgets

AXES = 'XYZ'


def measure(spans, counts, values, gap_mode=False, reverse=None):
    reverse = reverse or [False] * 3
    steps = [(values[i] + spans[i] if gap_mode else values[i]) for i in range(3)]
    totals = [spans[i] + (counts[i] - 1) * steps[i] for i in range(3)]
    gaps = [steps[i] - spans[i] for i in range(3)]
    return [(-v if reverse[i] else v) for i, v in enumerate(steps)], totals, gaps


def fmt(value):
    return ('%.3f' % value).rstrip('0').rstrip('.').replace('.', ',')


def parent_part(obj):
    try:
        p = obj.getParentGeoFeatureGroup()
        return p if p and p.TypeId == 'App::Part' else None
    except Exception:
        return None


def body_for(obj):
    try:
        p = obj.getParentGeoFeatureGroup()
        if p and p.TypeId == 'PartDesign::Body':
            return p
    except Exception as exc:
        registrar_falha("matriz_leve.py:58", exc)
    return obj


def shape_for(obj):
    shape = Part.getShape(obj)
    if shape is None or shape.isNull():
        raise ValueError('A seleção não possui geometria utilizável.')
    return shape


def _length_value(value):
    try:
        return float(value.Value)
    except Exception:
        return float(value)


def spans_for(obj):
    """Dimensões usadas pela lógica da macro.

    Para uma Matriz Uhry já existente, a fonte de verdade é UhryTotalX/Y/Z.
    Isso evita usar o BoundBox visual da Link Array (que pode variar com ScaleList
    e espelhamento) e garante que matriz sobre matriz use exatamente o total
    calculado pela etapa anterior. Para peças comuns, usa o BoundBox real.
    """
    if obj is not None and getattr(obj, 'UhryMatrizLeve', False):
        vals = []
        ok = True
        for axis in AXES:
            name = 'UhryTotal' + axis
            if name not in getattr(obj, 'PropertiesList', []):
                ok = False
                break
            try:
                vals.append(abs(_length_value(getattr(obj, name))))
            except Exception:
                ok = False
                break
        if ok and all(math.isfinite(v) and v >= 0 for v in vals):
            return vals

    box = shape_for(obj).BoundBox
    spans = [box.XLength, box.YLength, box.ZLength]
    if not all(math.isfinite(v) and v >= 0 for v in spans):
        raise ValueError('Não foi possível calcular as dimensões da seleção.')
    return spans


def bbox_for(obj):
    return shape_for(obj).BoundBox


def property_value(obj, name, default):
    return getattr(obj, name, default) if obj else default


def add_prop(obj, typ, name, description, group='Matriz Uhry'):
    if name not in obj.PropertiesList:
        obj.addProperty(typ, name, group, description)


def copy_view_style(source, target):
    """Copia apenas propriedades visuais simples quando disponíveis."""
    sv = getattr(source, 'ViewObject', None)
    tv = getattr(target, 'ViewObject', None)
    if sv is None or tv is None:
        return
    for prop in ('ShapeColor', 'LineColor', 'PointColor', 'Transparency', 'LineWidth', 'PointSize'):
        try:
            if hasattr(sv, prop) and hasattr(tv, prop):
                setattr(tv, prop, getattr(sv, prop))
        except Exception as exc:
            registrar_falha("matriz_leve.py:131", exc)


def _inherit_material(obj):
    view = getattr(obj, 'ViewObject', None)
    if view is None:
        return
    if hasattr(view, 'OverrideMaterial'):
        view.OverrideMaterial = False
    if hasattr(view, 'OverrideMaterialList'):
        values = list(view.OverrideMaterialList)
        if values:
            view.OverrideMaterialList = [False] * len(values)


def prepare_opposite(array):
    """Expande duas ocorrências sem perder vetores de escala ou posicionamento.

    O Draft mapeia ShowElement para ExpandArray. A expansão do núcleo pode
    inicializar Scale apenas com a componente X; reaplicamos ScaleVector para
    preservar exatamente os espelhamentos em X, Y ou Z.
    A transação é de responsabilidade do chamador.
    """
    doc = array.Document
    if not hasattr(array, 'ExpandArray'):
        raise RuntimeError('A matriz selecionada não oferece ExpandArray.')
    if not getattr(array, 'UhryParOposto', False):
        raise RuntimeError('A matriz não está identificada como par oposto.')
    count = 1
    for axis in 'XYZ':
        count *= int(getattr(array, 'Number' + axis, 1))
    if count != 2:
        raise RuntimeError('O par oposto precisa ter exatamente duas ocorrências.')

    existing = list(getattr(array, 'ElementList', []))
    expanded = bool(array.ExpandArray)
    scales = list(getattr(array, 'ScaleList', []))
    if expanded and len(existing) == 2:
        scales = [App.Vector(item.ScaleVector) for item in existing]
    elif len(scales) != 2:
        # Não inventar uma transformação quando não houver informação suficiente.
        raise RuntimeError('Não foi possível recuperar as escalas das duas ocorrências.')
    scales = [App.Vector(value) for value in scales]

    _inherit_material(array)
    if not expanded:
        array.ExpandArray = True
    doc.recompute()
    elements = list(getattr(array, 'ElementList', []))
    if len(elements) != 2:
        raise RuntimeError('O FreeCAD não disponibilizou as duas ocorrências da matriz.')
    for element, scale in zip(elements, scales, strict=False):
        if not hasattr(element, 'ScaleVector'):
            raise RuntimeError('A ocorrência não oferece escala vetorial compatível.')
        element.ScaleVector = scale
        _inherit_material(element)

    if hasattr(array, 'AlwaysSyncPlacement'):
        array.AlwaysSyncPlacement = True
    doc.recompute()
    for element, scale in zip(elements, scales, strict=False):
        actual = element.ScaleVector
        if any(abs(getattr(actual, axis) - getattr(scale, axis)) > 1e-9 for axis in 'xyz'):
            raise RuntimeError('O FreeCAD não preservou a escala da ocorrência.')
    return elements


def _find_pairs(objects):
    seen = set()
    pairs = []
    pending = list(objects)
    while pending:
        obj = pending.pop(0)
        key = (obj.Document.Name, obj.Name)
        if key in seen:
            continue
        seen.add(key)
        if getattr(obj, 'UhryParOposto', False):
            pairs.append(obj)
        # Uma matriz externa aponta para o par interno por Base.
        source = getattr(obj, 'Base', None)
        if source is not None and hasattr(source, 'Document'):
            pending.append(source)
    return pairs



def ensure_opposite_properties(container):
    """Adiciona propriedades compatíveis com a Central Uhry e com esta macro."""
    add_prop(container, 'App::PropertyBool', 'UhryMatrizLeve', 'Matriz criada pela macro Uhry')
    add_prop(container, 'App::PropertyBool', 'UhryParOposto', 'Par esquerda/direita com segunda peça espelhada')
    add_prop(container, 'App::PropertyBool', 'UhryNomeAutomatico', 'Atualizar nome ao aplicar pela macro')
    add_prop(container, 'App::PropertyBool', 'UhryModoVao', 'Entrada por vão externo')
    add_prop(container, 'App::PropertyString', 'UhryUltimoNome', 'Último nome atribuído pela macro')
    add_prop(container, 'App::PropertyString', 'UhryMedidasInfo', 'Referência das medidas')
    add_prop(container, 'App::PropertyString', 'UhryEixoOposto', 'Eixo do espelhamento X/Y/Z')
    add_prop(container, 'App::PropertyLink', 'Base', 'Peça original da matriz')
    add_prop(container, 'App::PropertyLink', 'UhryEspelho', 'Peça oposta espelhada')

    for axis in AXES:
        add_prop(container, 'App::PropertyInteger', 'Number' + axis, 'Quantidade no eixo ' + axis)
        add_prop(container, 'App::PropertyVectorDistance', 'Interval' + axis, 'Intervalo no eixo ' + axis)
        add_prop(container, 'App::PropertyLength', 'UhryTotal' + axis, 'Total externo ao aplicar pela macro')
        try:
            container.setEditorMode('UhryTotal' + axis, 1)
        except Exception as exc:
            registrar_falha("matriz_leve.py:237", exc)


def is_opposite_array(obj):
    return bool(obj and getattr(obj, 'UhryParOposto', False))



def _clear_expression(obj, prop):
    try:
        obj.setExpression(prop, None)
    except Exception as exc:
        registrar_falha("matriz_leve.py:249", exc)


def _set_expression(obj, prop, expr):
    """Define expressão e devolve True se o FreeCAD aceitou."""
    try:
        obj.setExpression(prop, expr)
        return True
    except Exception as exc:
        App.Console.PrintWarning('Matriz Uhry: não foi possível vincular %s = %s (%s)\n' % (prop, expr, exc))
        return False


def ensure_dynamic_totals(array, source=None):
    """Mantém os totais Uhry coerentes com a regra:

        Total = tamanho da origem + intervalo lógico * (quantidade - 1)

    Em matriz normal, o intervalo lógico é o Interval nativo do Draft.
    Em Par oposto, usa UhryIntervaloX/Y/Z, pois o Interval nativo recebe
    uma compensação geométrica para o espelhamento.
    """
    if array is None:
        return

    try:
        own_spans = spans_for(source if source is not None else array)
    except Exception:
        own_spans = [0.0, 0.0, 0.0]

    is_opposite = bool(getattr(array, 'UhryParOposto', False))

    for i, axis in enumerate(AXES):
        span_name = 'UhrySpan' + axis
        total_name = 'UhryTotal' + axis
        logical_name = 'UhryIntervalo' + axis

        add_prop(array, 'App::PropertyLength', span_name,
                 'Tamanho externo da origem usado no cálculo')
        add_prop(array, 'App::PropertyLength', total_name,
                 'Total externo da matriz')

        linked = False
        if source is not None and source is not array and ('UhryTotal' + axis) in getattr(source, 'PropertiesList', []):
            linked = _set_expression(array, span_name, '%s.%s' % (source.Name, total_name))
        if not linked:
            _clear_expression(array, span_name)
            try:
                setattr(array, span_name, own_spans[i])
            except Exception as exc:
                registrar_falha("matriz_leve.py:299", exc)

        component = axis.lower()
        if is_opposite and logical_name in getattr(array, 'PropertiesList', []):
            expr = '%s + (Number%s - 1) * abs(%s)' % (span_name, axis, logical_name)
            try:
                logical_value = abs(_length_value(getattr(array, logical_name)))
            except Exception:
                logical_value = 0.0
        else:
            expr = '%s + (Number%s - 1) * abs(Interval%s.%s)' % (
                span_name, axis, axis, component)
            try:
                interval = getattr(array, 'Interval' + axis)
                logical_value = abs(getattr(interval, component))
            except Exception:
                logical_value = 0.0

        if not _set_expression(array, total_name, expr):
            try:
                count = int(getattr(array, 'Number' + axis))
                setattr(array, total_name, own_spans[i] + (count - 1) * logical_value)
            except Exception as exc:
                registrar_falha("matriz_leve.py:322", exc)

        try:
            array.setEditorMode(span_name, 1)
            array.setEditorMode(total_name, 1)
        except Exception as exc:
            registrar_falha("matriz_leve.py:328", exc)

def configure_follow_source(array, source, gaps, steps, counts):
    """Em matriz sobre matriz, preserva o VÃO entre conjuntos.

    O Interval nativo da matriz externa passa a ser uma expressão:
        Uhry Total atual da matriz interna + vão desejado
    Portanto, se a matriz interna ficar maior/menor, a matriz externa se reposiciona.
    """
    if array is None or source is None or not getattr(source, 'UhryMatrizLeve', False):
        return

    add_prop(array, 'App::PropertyBool', 'UhrySegueBase',
             'Intervalos acompanham automaticamente o tamanho da matriz de origem')
    array.UhrySegueBase = True

    for i, axis in enumerate(AXES):
        gap_name = 'UhryVao' + axis
        add_prop(array, 'App::PropertyLength', gap_name,
                 'Vão preservado entre os limites externos dos conjuntos no eixo ' + axis)
        _clear_expression(array, gap_name)
        try:
            setattr(array, gap_name, gaps[i])
        except Exception as exc:
            registrar_falha("matriz_leve.py:352", exc)

        if counts[i] <= 1:
            continue

        total_name = 'UhryTotal' + axis
        if total_name not in getattr(source, 'PropertiesList', []):
            continue

        component = axis.lower()
        sign = '-' if steps[i] < 0 else ''
        expr = '%s(%s.%s + %s)' % (sign, source.Name, total_name, gap_name)
        _set_expression(array, 'Interval%s.%s' % (axis, component), expr)

    add_prop(array, 'App::PropertyString', 'UhryEncadeamentoInfo',
             'Como a matriz externa acompanha a matriz interna')
    array.UhryEncadeamentoInfo = (
        'Matriz encadeada: IntervalX/Y/Z repetidos usam o total atual da base + UhryVaoX/Y/Z. '
        'Ao alterar a matriz interna, esta matriz se reposiciona automaticamente.'
    )


class MatrixDialog(QtWidgets.QDialog):
    def __init__(self, source, array=None):
        super().__init__(Gui.getMainWindow())
        self.source, self.array = source, array
        self.doc = source.Document
        self.spans = spans_for(source)
        self.box = bbox_for(source)
        self._array_is_opposite = is_opposite_array(array)

        self.setWindowTitle(tr('Matriz Leve — ' + ('Editar' if array else 'Criar')))
        self.resize(860, 500)
        layout = QtWidgets.QVBoxLayout(self)

        layout.addWidget(QtWidgets.QLabel('Peça original: ' + source.Label))
        p = parent_part(source)
        layout.addWidget(QtWidgets.QLabel(
            'Direções X/Y/Z: ' + ('eixos do conjunto ' + p.Label if p else 'eixos globais')
        ))

        # Mostra as dimensões máximas reais da seleção antes de preencher a matriz.
        # Para uma peça: limites externos da peça. Para uma matriz: limites externos
        # atuais do conjunto selecionado. Isso facilita calcular passo/vão desejado.
        size_box = QtWidgets.QGroupBox(tr('Dimensões máximas da seleção'))
        size_layout = QtWidgets.QHBoxLayout(size_box)
        self.max_size_labels = []
        for i, axis in enumerate(AXES):
            lab = QtWidgets.QLabel('<b>%s:</b> %s mm' % (axis, fmt(self.spans[i])))
            lab.setToolTip('Extensão máxima projetada da seleção no eixo %s.' % axis)
            self.max_size_labels.append(lab)
            size_layout.addWidget(lab)
        size_layout.addStretch(1)
        layout.addWidget(size_box)

        # Modo especial: par oposto / esquerda-direita.
        special_box = QtWidgets.QGroupBox(tr('Duplicação especial'))
        special_layout = QtWidgets.QHBoxLayout(special_box)
        self.opposite = QtWidgets.QCheckBox(tr('2ª peça com face oposta (matriz nativa)'))
        self.opposite.setToolTip(
            'Cria a peça original + uma segunda peça espelhada.\n'
            'Ideal para pares esquerda/direita, como catracas, suportes e ferragens.'
        )
        self.opposite_axis = QtWidgets.QComboBox()
        self.opposite_axis.addItems([tr('X'), tr('Y'), tr('Z')])
        self.opposite_axis.setToolTip(tr('Eixo em que a segunda peça ficará em relação à original.'))
        special_layout.addWidget(self.opposite, 1)
        special_layout.addWidget(QtWidgets.QLabel(tr('Eixo da duplicata:')))
        special_layout.addWidget(self.opposite_axis)
        layout.addWidget(special_box)

        self.mode = QtWidgets.QComboBox()
        self.mode.addItems([tr('Preencher por intervalo'), tr('Preencher por vão'), tr('Preencher por total')])
        
        saved_mode = property_value(array, 'UhryModoEntrada', None)
        if saved_mode is None:
            saved_mode = 1 if property_value(array, 'UhryModoVao', False) else 0
        try:
            saved_mode = int(saved_mode)
        except Exception:
            saved_mode = 0
        self.mode.setCurrentIndex(saved_mode if saved_mode in (0, 1, 2) else 0)
        layout.addWidget(self.mode)

        grid = QtWidgets.QGridLayout()
        layout.addLayout(grid)
        headers = ['Eixo', 'Máx. seleção', 'Quantidade', 'Distância (mm)', 'Inverter', 'Intervalo', 'Vão', 'Uhry Total']
        self.input_header = QtWidgets.QLabel(headers[3])
        for col, label in enumerate(headers):
            widget = self.input_header if col == 3 else QtWidgets.QLabel(label)
            grid.addWidget(widget, 0, col)

        self.n, self.value, self.rev, self.results = [], [], [], []
        self._old_mode = self.mode.currentIndex()

        saved_axis = str(property_value(array, 'UhryEixoOposto', 'X') or 'X').upper()
        if saved_axis not in AXES:
            saved_axis = 'X'
        self.opposite_axis.setCurrentIndex(AXES.index(saved_axis))

        for i, axis in enumerate(AXES):
            grid.addWidget(QtWidgets.QLabel(axis), i + 1, 0)

            size_label = QtWidgets.QLabel(fmt(self.spans[i]) + ' mm')
            size_label.setToolTip('Dimensão máxima da seleção no eixo %s.' % axis)
            grid.addWidget(size_label, i + 1, 1)

            n = QtWidgets.QSpinBox()
            n.setRange(1, 10000)
            n.setValue(int(property_value(array, 'Number' + axis, 2 if i == 0 else 1)))

            value = QtWidgets.QDoubleSpinBox()
            value.setRange(0, 10000000)
            value.setDecimals(3)
            interval = property_value(array, 'Interval' + axis, None)
            step = getattr(interval, axis.lower()) if interval is not None else self.spans[i] + 25
            step_abs = abs(step)
            count0 = n.value()
            if self._old_mode == 1:
                initial_value = max(0.0, step_abs - self.spans[i])
            elif self._old_mode == 2:
                initial_value = self.spans[i] + max(0, count0 - 1) * step_abs
            else:
                initial_value = step_abs
            value.setValue(initial_value)

            rev = QtWidgets.QCheckBox()
            rev.setChecked(step < 0)

            self.n.append(n)
            self.value.append(value)
            self.rev.append(rev)

            for col, widget in enumerate([n, value, rev], 2):
                grid.addWidget(widget, i + 1, col)

            labels = [QtWidgets.QLabel() for _ in range(3)]
            self.results.append(labels)
            for col, widget in enumerate(labels, 5):
                grid.addWidget(widget, i + 1, col)

            n.valueChanged.connect(self.refresh)
            value.valueChanged.connect(self.refresh)
            rev.toggled.connect(self.refresh)

        self.auto = QtWidgets.QCheckBox(tr('Nome automático: quantidade × nome da peça'))
        automatic = property_value(array, 'UhryNomeAutomatico', True)
        if array and property_value(array, 'UhryUltimoNome', '') != array.Label:
            automatic = False
        self.auto.setChecked(automatic)
        layout.addWidget(self.auto)

        self.name = QtWidgets.QLineEdit(array.Label if array else source.Label + ' — Matriz')
        layout.addWidget(self.name)

        self.summary = QtWidgets.QLabel()
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)

        self.opposite_info = QtWidgets.QLabel()
        self.opposite_info.setWordWrap(True)
        self.opposite_info.setStyleSheet('color:#555;')
        layout.addWidget(self.opposite_info)

        note = QtWidgets.QLabel(
            'Máx. seleção usa Uhry Total quando a seleção já é uma Matriz Uhry; para peça comum usa o tamanho real em X/Y/Z.\n'
            'REGRA ÚNICA: Uhry Total = tamanho da seleção + intervalo × (quantidade - 1).\n'
            'Exemplo: peça 92 mm, intervalo 1318 mm, quantidade 2 -> total 1410 mm.\n'
            'Modo Total desejado: você informa o total final e a macro calcula intervalo = (total - tamanho) / (quantidade - 1).\n'
            'Face oposta altera somente a orientação visual da 2ª posição; não altera a fórmula de intervalo/total.\n'
            'Em matriz sobre matriz, o tamanho da seleção é o Uhry Total da matriz interna e a mesma fórmula é aplicada novamente.'
        )
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        buttons.button(QtWidgets.QDialogButtonBox.Ok).setText('Atualizar matriz' if array else 'Criar matriz')
        buttons.button(QtWidgets.QDialogButtonBox.Cancel).setText('Cancelar')
        buttons.accepted.connect(self.apply)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.mode.currentIndexChanged.connect(self.change_mode)
        self.auto.toggled.connect(self.refresh)
        self.opposite.toggled.connect(self.special_changed)
        self.opposite_axis.currentIndexChanged.connect(self.special_changed)

        # Ao editar, não converte automaticamente um tipo de matriz no outro.
        if array:
            self.opposite.setChecked(self._array_is_opposite)
            self.opposite.setEnabled(False)
            if not self._array_is_opposite:
                self.opposite_axis.setEnabled(False)
        else:
            self.opposite.setChecked(False)

        self.special_changed()
        self.refresh()

    def _opposite_axis_index(self):
        return self.opposite_axis.currentIndex()

    def special_changed(self, *_):
        special = self.opposite.isChecked()
        axis_i = self._opposite_axis_index()
        self.opposite_axis.setEnabled(special and (self.array is None or self._array_is_opposite))

        if special:
            for i in range(3):
                self.n[i].blockSignals(True)
                self.n[i].setValue(2 if i == axis_i else 1)
                self.n[i].setEnabled(False)
                self.value[i].setEnabled(i == axis_i)
                self.rev[i].setEnabled(i == axis_i)
                self.n[i].blockSignals(False)
        else:
            for i in range(3):
                self.n[i].setEnabled(True)
                self.value[i].setEnabled(True)
                self.rev[i].setEnabled(True)

        self.refresh()

    def _step_from_input(self, span, count, value, mode_index):
        if count <= 1:
            return 0.0
        if mode_index == 0:  # intervalo nativo
            return max(0.0, value)
        if mode_index == 1:  # vão externo
            return max(0.0, value + span)
        # Total desejado -> calcula matematicamente o intervalo
        # Total = span + (count-1)*intervalo
        return max(0.0, (value - span) / float(count - 1))

    def _input_from_step(self, span, count, step_abs, mode_index):
        if mode_index == 0:
            return step_abs
        if mode_index == 1:
            return max(0.0, step_abs - span)
        return span + max(0, count - 1) * step_abs

    def data(self):
        counts = [n.value() for n in self.n]
        values = [v.value() for v in self.value]
        reverse = [v.isChecked() for v in self.rev]
        mode_index = self.mode.currentIndex()

        if self.opposite.isChecked():
            axis_i = self._opposite_axis_index()
            counts = [2 if i == axis_i else 1 for i in range(3)]

        steps, totals, gaps = [], [], []
        for i in range(3):
            count = counts[i]
            span = self.spans[i]
            step_abs = self._step_from_input(span, count, values[i], mode_index)
            step = -step_abs if reverse[i] else step_abs
            total = span + max(0, count - 1) * step_abs
            gap = step_abs - span if count > 1 else 0.0
            steps.append(step)
            totals.append(total)
            gaps.append(gap)

        return counts, steps, totals, gaps

    def change_mode(self, index):
        # Converte o valor exibido sem alterar a geometria pretendida.
        old_mode = self._old_mode
        for i, widget in enumerate(self.value):
            count = self.n[i].value()
            old_value = widget.value()
            step_abs = self._step_from_input(self.spans[i], count, old_value, old_mode)
            new_value = self._input_from_step(self.spans[i], count, step_abs, index)
            widget.blockSignals(True)
            widget.setValue(new_value)
            widget.blockSignals(False)
        self._old_mode = index
        self.refresh()

    def refresh(self, *_):
        mode_index = self.mode.currentIndex()
        if hasattr(self, 'input_header'):
            self.input_header.setText(['Intervalo (mm)', 'Vão (mm)', 'Total desejado (mm)'][mode_index])
        counts, steps, totals, gaps = self.data()
        for i in range(3):
            for label, val in zip(self.results[i], [abs(steps[i]), gaps[i], totals[i]], strict=False):
                label.setText(fmt(val) + ' mm')
            self.results[i][1].setText(fmt(gaps[i]) + ' mm' if counts[i] > 1 else '—')

        total = math.prod(counts)
        overlap = any(counts[i] > 1 and gaps[i] < 0 for i in range(3))
        self.summary.setText('%d peças (incluindo a primeira).%s' % (
            total,
            ' Há sobreposição dos limites externos.' if overlap else '',
        ))

        if self.opposite.isChecked():
            axis = AXES[self._opposite_axis_index()]
            direction = '-' + axis if steps[self._opposite_axis_index()] < 0 else '+' + axis
            self.opposite_info.setText(
                '<b>Par oposto:</b> a segunda peça será espelhada no eixo %s e posicionada no sentido %s. '
                'As duas faces extremas internas ficam frente a frente.' % (axis, direction)
            )
        else:
            self.opposite_info.setText('')

        self.name.setReadOnly(self.auto.isChecked())
        if self.auto.isChecked():
            if self.opposite.isChecked():
                self.name.setText('2 × %s — Par oposto' % self.source.Label)
            else:
                self.name.setText('%d × %s' % (total, self.source.Label))

    def _create_or_update_opposite(self, counts, steps, totals):
        """Cria Link Array nativa com a 2ª peça espelhada e total físico coerente.

        O valor digitado na janela continua sendo o intervalo lógico Uhry.
        No eixo espelhado, o Interval nativo do Draft recebe automaticamente
        a largura da peça somada ao intervalo lógico. Exemplo:

            peça 92 mm + intervalo 1318 mm = Interval nativo 1410 mm
            Uhry Total = 92 + 1318 = 1410 mm

        Assim a geometria real e o Uhry Total ficam iguais, sem depender de
        calibração posterior.
        """
        axis_i = self._opposite_axis_index()
        axis = AXES[axis_i]

        # Intervalos lógicos informados pelo usuário.
        logical_steps = list(steps)

        # Para a peça espelhada, o Draft precisa deslocar a 2ª instância também
        # pela dimensão da peça naquele eixo, senão ela cresce para trás e o
        # comprimento físico fica igual apenas ao intervalo.
        draft_steps = list(steps)
        sign = -1.0 if steps[axis_i] < 0 else 1.0
        draft_steps[axis_i] = sign * (abs(steps[axis_i]) + self.spans[axis_i])

        vectors = [
            App.Vector(draft_steps[0], 0, 0),
            App.Vector(0, draft_steps[1], 0),
            App.Vector(0, 0, draft_steps[2]),
        ]

        array = self.array if self._array_is_opposite else None
        if array is None:
            array = make_ortho_array(
                self.source,
                v_x=vectors[0], v_y=vectors[1], v_z=vectors[2],
                n_x=counts[0], n_y=counts[1], n_z=counts[2],
                use_link=True,
            )
            if array is None:
                raise RuntimeError('O Draft não conseguiu criar a matriz de vínculos.')
            p = parent_part(self.source)
            if p is not None:
                p.addObject(array)

        for a, count, vector in zip(AXES, counts, vectors, strict=False):
            setattr(array, 'Number' + a, count)
            setattr(array, 'Interval' + a, vector)

        if 'Fuse' in array.PropertiesList:
            array.Fuse = False
        if 'ExpandArray' in array.PropertiesList:
            array.ExpandArray = False
        if 'ShowElement' in array.PropertiesList:
            array.ShowElement = False

        for typ, name, description in [
            ('App::PropertyBool', 'UhryMatrizLeve', 'Matriz criada pela macro Uhry'),
            ('App::PropertyBool', 'UhryParOposto', 'A segunda instância da Link Array está invertida'),
            ('App::PropertyBool', 'UhryNomeAutomatico', 'Atualizar nome ao aplicar pela macro'),
            ('App::PropertyBool', 'UhryModoVao', 'Entrada por vão externo'),
            ('App::PropertyInteger', 'UhryModoEntrada', '0=Intervalo, 1=Vão, 2=Total'),
            ('App::PropertyString', 'UhryUltimoNome', 'Último nome atribuído pela macro'),
            ('App::PropertyString', 'UhryMedidasInfo', 'Referência das medidas'),
            ('App::PropertyString', 'UhryEixoOposto', 'Eixo da inversão X/Y/Z'),
        ]:
            add_prop(array, typ, name, description)

        array.UhryMatrizLeve = True
        array.UhryParOposto = True
        array.UhryNomeAutomatico = self.auto.isChecked()
        array.UhryModoVao = (self.mode.currentIndex() == 1)
        array.UhryModoEntrada = int(self.mode.currentIndex())
        array.UhryEixoOposto = axis

        # Guarda os intervalos lógicos separados dos intervalos técnicos do Draft.
        for i, a in enumerate(AXES):
            pname = 'UhryIntervalo' + a
            add_prop(array, 'App::PropertyLength', pname,
                     'Intervalo lógico informado pelo usuário no eixo ' + a)
            _clear_expression(array, pname)
            setattr(array, pname, abs(float(logical_steps[i])))

        self.doc.recompute()
        if 'ScaleList' not in array.PropertiesList:
            raise RuntimeError('Esta Link Array não expõe ScaleList nesta versão do FreeCAD.')

        normal = App.Vector(1.0, 1.0, 1.0)
        mirrored = App.Vector(1.0, 1.0, 1.0)
        if axis_i == 0:
            mirrored.x = -1.0
        elif axis_i == 1:
            mirrored.y = -1.0
        else:
            mirrored.z = -1.0
        array.ScaleList = [normal, mirrored]

        array.Label = self.name.text().strip()
        array.UhryUltimoNome = array.Label
        array.UhryMedidasInfo = (
            'Par oposto: UhryIntervalo guarda o intervalo lógico; Interval do Draft recebe a compensação da dimensão da peça. '
            'Regra: Total = tamanho da origem + intervalo lógico × (quantidade - 1).'
        )

        ensure_dynamic_totals(array, self.source)
        prepare_opposite(array)

        self.source.ViewObject.Visibility = False
        array.ViewObject.Visibility = True
        return array

    def apply(self):
        counts, steps, totals, gaps = self.data()

        if math.prod(counts) > 10000:
            QtWidgets.QMessageBox.warning(self, tr('Quantidade'), tr('Esta versão aceita até 10.000 instâncias no total.'))
            return

        if any(counts[i] > 1 and abs(steps[i]) < 1e-9 for i in range(3)):
            QtWidgets.QMessageBox.warning(self, tr('Passo zero'), tr('Informe um passo maior que zero no eixo repetido.'))
            return

        if not self.name.text().strip():
            QtWidgets.QMessageBox.warning(self, tr('Nome'), tr('Informe um nome para a matriz.'))
            return

        if self.opposite.isChecked():
            axis_i = self._opposite_axis_index()
            expected = [2 if i == axis_i else 1 for i in range(3)]
            if counts != expected:
                QtWidgets.QMessageBox.warning(
                    self,
                    tr('Par oposto'),
                    tr('No modo Par oposto deve existir somente a peça original + 1 duplicata em um único eixo.')
                )
                return

        self.doc.openTransaction('Matriz Leve')
        try:
            # Pares antigos compactos são preparados no fluxo normal da matriz.
            # Pares já expandidos conservam suas personalizações visuais.
            for pair in _find_pairs([self.source]):
                if not bool(getattr(pair, 'ExpandArray', False)):
                    prepare_opposite(pair)
            if self.opposite.isChecked():
                array = self._create_or_update_opposite(counts, steps, totals)
            else:
                vectors = [
                    App.Vector(steps[0], 0, 0),
                    App.Vector(0, steps[1], 0),
                    App.Vector(0, 0, steps[2]),
                ]
                array = self.array

                if array is None:
                    array = make_ortho_array(
                        self.source,
                        v_x=vectors[0],
                        v_y=vectors[1],
                        v_z=vectors[2],
                        n_x=counts[0],
                        n_y=counts[1],
                        n_z=counts[2],
                        use_link=True,
                    )
                    if array is None:
                        raise RuntimeError('O Draft não conseguiu criar a matriz de vínculos.')
                    p = parent_part(self.source)
                    if p is not None:
                        p.addObject(array)

                for axis, count, vector in zip(AXES, counts, vectors, strict=False):
                    setattr(array, 'Number' + axis, count)
                    setattr(array, 'Interval' + axis, vector)

                if 'Fuse' in array.PropertiesList:
                    array.Fuse = False
                if 'ExpandArray' in array.PropertiesList:
                    array.ExpandArray = False

                for typ, name, description in [
                    ('App::PropertyBool', 'UhryMatrizLeve', 'Matriz criada pela macro Uhry'),
                    ('App::PropertyBool', 'UhryNomeAutomatico', 'Atualizar nome ao aplicar pela macro'),
                    ('App::PropertyBool', 'UhryModoVao', 'Entrada por vão externo'),
                    ('App::PropertyInteger', 'UhryModoEntrada', '0=Intervalo, 1=Vão, 2=Total'),
                    ('App::PropertyString', 'UhryUltimoNome', 'Último nome atribuído pela macro'),
                    ('App::PropertyString', 'UhryMedidasInfo', 'Referência das medidas'),
                ]:
                    add_prop(array, typ, name, description)

                array.UhryMatrizLeve = True
                array.UhryNomeAutomatico = self.auto.isChecked()
                array.UhryModoVao = (self.mode.currentIndex() == 1)
                array.UhryModoEntrada = int(self.mode.currentIndex())
                array.Label = self.name.text().strip()
                array.UhryUltimoNome = array.Label
                array.UhryMedidasInfo = (
                    'Regra: Uhry Total = tamanho da origem + intervalo × (quantidade - 1). '
                    'Reabrir após mudar a origem.'
                )

                # Totais dinâmicos: UhryTotal muda junto com Number/Interval.
                ensure_dynamic_totals(array, self.source)

                # Se a origem é outra Matriz Uhry, preserva o vão entre conjuntos
                # e faz a matriz externa acompanhar automaticamente o tamanho da base.
                configure_follow_source(array, self.source, gaps, steps, counts)

                self.source.ViewObject.Visibility = False
                array.ViewObject.Visibility = True

            self.doc.recompute()
            if 'Invalid' in array.State:
                raise RuntimeError('O FreeCAD marcou a matriz como inválida.')

            self.doc.commitTransaction()
            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(array)
            App.Console.PrintMessage('\nMatriz Uhry: %s\n' % array.Label)
            self.accept()

        except Exception as exc:
            self.doc.abortTransaction()
            self.doc.recompute()
            App.Console.PrintError(traceback.format_exc())
            QtWidgets.QMessageBox.critical(self, 'Não foi possível aplicar', str(exc))


def run():
    if App.ActiveDocument is None:
        raise ValueError('Abra um documento e selecione uma peça, Body, Part ou uma matriz Uhry.')

    selected = Gui.Selection.getSelection()
    if len(selected) != 1:
        raise ValueError('Selecione uma peça, Body, Part ou uma matriz Uhry.')

    obj = selected[0]

    # v1.8: matriz selecionada = ORIGEM de uma nova matriz.
    # Não entra automaticamente em modo de edição.
    # Fluxo desejado: peça -> par oposto -> nova matriz repetindo o par.
    if getattr(obj, 'UhryMatrizLeve', False):
        source = obj
        array = None
        App.Console.PrintMessage('\nMatriz Uhry 1.13b: criando nova matriz encadeada sobre: %s\n' % obj.Label)
    else:
        source = body_for(obj)
        array = None

    if source is None:
        raise ValueError('A origem da matriz não está disponível.')

    # Ao usar uma matriz como origem, atualiza primeiro os totais dela para
    # que qualquer alteração manual em Interval/Number propague à matriz seguinte.
    if getattr(source, 'UhryMatrizLeve', False):
        ensure_dynamic_totals(source, getattr(source, 'Base', None))
        App.ActiveDocument.recompute()

    dialog = MatrixDialog(source, array)

    # Quando a origem já é uma matriz, a nova matriz deve repetir o conjunto
    # inteiro. Face oposta fica desligada por padrão, pois isso pertence à
    # matriz interna (por exemplo, o par esquerda/direita).
    if getattr(source, 'UhryMatrizLeve', False):
        try:
            dialog.opposite.setChecked(False)
            dialog.opposite.setEnabled(False)
            dialog.opposite_axis.setEnabled(False)
            dialog.opposite.setToolTip(tr('A origem já é uma matriz. Esta etapa repete o conjunto inteiro.'))
            dialog.setWindowTitle(tr('Matriz Leve — Criar matriz sobre matriz'))
        except Exception as exc:
            registrar_falha("matriz_leve.py:937", exc)

    (dialog.exec if hasattr(dialog, 'exec') else dialog.exec_)()


# A execução é feita por run(), chamada pelo comando da bancada.
