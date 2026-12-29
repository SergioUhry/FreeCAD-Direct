# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Direct - Isolar Peca v0.1

Clique 1: isola o Body/Part/objeto da face selecionada.
Clique 2: restaura a visibilidade original de todos os objetos existentes.
Nao modifica geometria nem apaga objetos.
Estado temporario mantido durante a sessao do FreeCAD.
"""
import FreeCAD as App
import FreeCADGui as Gui

STATE_KEY = '_direct_isolar_peca_v01'


def _has_visibility(obj):
    try:
        return 'Visibility' in obj.ViewObject.PropertiesList
    except Exception:
        return False


def _visible(obj):
    return bool(obj.ViewObject.Visibility)


def _set_visible(obj, value):
    if _has_visibility(obj) and _visible(obj) != bool(value):
        obj.ViewObject.Visibility = bool(value)


def _group_children(obj):
    try:
        return list(obj.Group)
    except Exception:
        return []


def _is_container(obj):
    try:
        return (obj.isDerivedFrom('App::Part') or
                obj.isDerivedFrom('PartDesign::Body') or
                obj.isDerivedFrom('App::DocumentObjectGroup'))
    except Exception:
        return False


def _parents(obj):
    result = []
    for candidate in getattr(obj, 'InList', []):
        if _is_container(candidate) and obj in _group_children(candidate):
            result.append(candidate)
    return result


def _resolve_target(obj):
    """Promove Pad/Pocket/Sketch interno ao Body, mas nao ao Part externo."""
    seen = set()
    queue = [obj]
    while queue:
        current = queue.pop(0)
        if current.Name in seen:
            continue
        seen.add(current.Name)
        if current.isDerivedFrom('PartDesign::Body'):
            return current
        for parent in _parents(current):
            if parent.isDerivedFrom('PartDesign::Body'):
                return parent
            queue.append(parent)
    return obj


def _family(obj):
    """Alvos e conteudo do container; nao percorre dependencias externas."""
    found = {}
    todo = [obj]
    while todo:
        current = todo.pop()
        if current.Name in found:
            continue
        found[current.Name] = current
        if _is_container(current):
            todo.extend(_group_children(current))
    return found


def _ancestors(obj):
    found = {}
    todo = list(_parents(obj))
    while todo:
        current = todo.pop()
        if current.Name in found:
            continue
        found[current.Name] = current
        todo.extend(_parents(current))
    return found


def _depth(obj, cache, stack=None):
    if obj.Name in cache:
        return cache[obj.Name]
    stack = set() if stack is None else stack
    if obj.Name in stack:
        return 0
    stack.add(obj.Name)
    parents = _parents(obj)
    depth = 0 if not parents else 1 + max(_depth(p, cache, stack) for p in parents)
    stack.remove(obj.Name)
    cache[obj.Name] = depth
    return depth


def _ordered(objects, parents_first=True):
    cache = {}
    return sorted(objects, key=lambda o: _depth(o, cache), reverse=not parents_first)


def _restore(doc, record):
    previous = record['visibility']
    # Pais antes dos filhos: importante para App::Part, Group e Body.
    existing = [o for o in doc.Objects if o.Name in previous and _has_visibility(o)]
    errors = []
    for obj in _ordered(existing, parents_first=True):
        try:
            _set_visible(obj, previous[obj.Name])
        except Exception as exc:
            errors.append('%s: %s' % (obj.Name, exc))
    return errors


def _run():
    doc = App.ActiveDocument
    if doc is None or Gui.ActiveDocument is None:
        App.Console.PrintWarning('Direct Isolar Peca: abra um documento primeiro.\n')
        return

    states = getattr(App, STATE_KEY, None)
    if not isinstance(states, dict):
        states = {}
        setattr(App, STATE_KEY, states)

    # A segunda execucao sempre restaura, mesmo sem selecao.
    if doc.Name in states:
        record = states[doc.Name]
        if record.get('document') is not doc:
            del states[doc.Name]  # documento fechado e reaberto com mesmo nome
        else:
            errors = _restore(doc, record)
            del states[doc.Name]
            if errors:
                App.Console.PrintWarning('Direct: restauracao parcial: %s\n' % '; '.join(errors))
            else:
                App.Console.PrintMessage('Direct: visibilidade anterior restaurada.\n')
            return

    selection = Gui.Selection.getSelectionEx()
    if len(selection) != 1:
        App.Console.PrintWarning('Direct: selecione UMA face, Body, Part ou objeto antes de isolar.\n')
        return

    selected = selection[0].Object
    if selected is None or selected.Document is not doc:
        App.Console.PrintWarning('Direct: selecao invalida.\n')
        return
    target = _resolve_target(selected)
    if not _has_visibility(target):
        App.Console.PrintWarning('Direct: objeto selecionado nao possui visibilidade.\n')
        return

    all_objects = [o for o in doc.Objects if _has_visibility(o)]
    previous = {o.Name: _visible(o) for o in all_objects}
    record = {'document': doc, 'visibility': previous, 'target': target.Name}
    states[doc.Name] = record

    family = _family(target)
    ancestors = _ancestors(target)
    keep = set(family) | set(ancestors)
    keep.add(target.Name)

    try:
        # Ocultar primeiro filhos e depois containers, evitando cascatas.
        for obj in _ordered([o for o in all_objects if o.Name not in keep], parents_first=False):
            _set_visible(obj, False)

        # Reabrir caminho hierarquico ate a peca selecionada.
        for obj in _ordered(list(ancestors.values()) + [target], parents_first=True):
            _set_visible(obj, True)

        # Alguns containers alteram a visibilidade dos filhos em cascata.
        # Reaplicar o estado interno da peca e manter o restante oculto.
        for obj in _ordered([o for o in all_objects if o.Name not in keep], parents_first=False):
            _set_visible(obj, False)
        for obj in _ordered([o for o in family.values() if o.Name != target.Name and o.Name in previous], parents_first=True):
            _set_visible(obj, previous[obj.Name])

        Gui.Selection.clearSelection()
        App.Console.PrintMessage('Direct: ISOLADO %s (%s). Execute novamente para restaurar.\n' %
                                 (target.Label, target.Name))
    except Exception as exc:
        App.Console.PrintError('Direct: falha ao isolar: %s. Tentando restaurar.\n' % exc)
        _restore(doc, record)
        del states[doc.Name]


def run():
    """Executa Isolar/Restaurar via botao da bancada Direct."""
    return _run()
