# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Direct | Mostrar ramo — seleção após clicar na ferramenta.

Ferramenta de exibição: não altera geometrias, Tip, posicionamento nem vínculos.
Na árvore, escolha um App::Part, PartDesign::Body ou Draft/Link Array.
Abre os ancestrais e apenas os sólidos finais do ramo escolhido.
"""

import FreeCAD as App
import FreeCADGui as Gui


_selecionador = None
_filtro_escape = None
_observador_documento = None


def _eh(obj, tipo):
    return obj is not None and getattr(obj, "TypeId", "") == tipo


def _part(obj):
    return _eh(obj, "App::Part")


def _body(obj):
    return _eh(obj, "PartDesign::Body")


def _array(obj):
    """Draft Arrays são objetos Python; Link Arrays podem ser LinkGroups."""
    if obj is None:
        return False
    tipo = getattr(obj, "TypeId", "")
    if tipo == "App::LinkGroup":
        return True
    if tipo not in ("Part::FeaturePython", "Part::Part2DObjectPython", "App::FeaturePython"):
        return False
    try:
        if "array" in str(getattr(obj, "Type", "")).lower():
            return True
        if "array" in str(getattr(getattr(obj, "Proxy", None), "Type", "")).lower():
            return True
        if "ArrayType" in getattr(obj, "PropertiesList", []):
            return True
    except (AttributeError, RuntimeError, TypeError):
        return False
    return False


def _nome(obj):
    return getattr(obj, "Name", "")


def _grupo(obj):
    try:
        return list(obj.Group)
    except (AttributeError, TypeError, RuntimeError):
        return []


def _tem_visibilidade(obj):
    return hasattr(getattr(obj, "ViewObject", None), "Visibility")


def _exibir(obj, valor):
    if not _tem_visibilidade(obj):
        return 0
    vista = obj.ViewObject
    if bool(vista.Visibility) == bool(valor):
        return 0
    vista.Visibility = bool(valor)
    return 1


def _solido_real(obj):
    try:
        forma = obj.Shape
        return not forma.isNull() and bool(forma.Solids)
    except (AttributeError, TypeError, RuntimeError):
        return False


def _referencia(obj):
    tipo = getattr(obj, "TypeId", "")
    return (
        tipo.startswith("Sketcher::")
        or tipo in ("App::Origin", "App::Line", "App::Plane", "App::Point")
        or tipo in (
            "PartDesign::Plane", "PartDesign::Line", "PartDesign::Point",
            "PartDesign::CoordinateSystem", "PartDesign::ShapeBinder",
            "PartDesign::SubShapeBinder",
        )
    )


def _auxiliares_da_origem(conteiner):
    origem = getattr(conteiner, "Origin", None)
    if origem is None:
        return []
    resultado = [origem]
    try:
        resultado.extend(list(origem.OriginFeatures))
    except (AttributeError, TypeError, RuntimeError):
        pass
    return resultado


def _body_dono(feature, doc):
    for obj in doc.Objects:
        if _body(obj) and feature in _grupo(obj):
            return obj
    try:
        conteiner = feature.getParentGeoFeatureGroup()
        if _body(conteiner):
            return conteiner
    except (AttributeError, TypeError, RuntimeError):
        pass
    return None


def _resolver_alvo(obj, doc):
    if _part(obj) or _body(obj) or _array(obj):
        return obj
    dono = _body_dono(obj, doc)
    if dono is not None:
        return dono
    # Uma peça sólida isolada pode estar diretamente em um App::Part.
    if _solido_real(obj) and _nome(obj) in _pais(doc):
        return obj
    return None


def _pais(doc):
    indice = {}
    for parte in doc.Objects:
        if _part(parte):
            for filho in _grupo(parte):
                chave = _nome(filho)
                if chave and chave not in indice:
                    indice[chave] = parte
    return indice


def _caminho(alvo, pais):
    caminho = [alvo]
    vistos = {_nome(alvo)}
    atual = alvo
    while _nome(atual) in pais:
        pai = pais[_nome(atual)]
        if _nome(pai) in vistos:
            raise RuntimeError("Ciclo detectado na hierarquia de Parts")
        caminho.append(pai)
        vistos.add(_nome(pai))
        atual = pai
    return list(reversed(caminho))


def _descendentes(alvo):
    partes, corpos, solidos, auxiliares = [], [], [], []
    vistos = set()
    pilha = [alvo]
    while pilha:
        atual = pilha.pop()
        chave = _nome(atual)
        if not chave or chave in vistos:
            continue
        vistos.add(chave)
        if _part(atual):
            partes.append(atual)
            pilha.extend(reversed(_grupo(atual)))
        elif _body(atual):
            corpos.append(atual)
        elif _referencia(atual) or not (_array(atual) or _solido_real(atual)):
            auxiliares.append(atual)
        else:
            solidos.append(atual)
    return partes, corpos, solidos, auxiliares


def _auxiliares_pertencentes(doc, corpos):
    alvos = {_nome(body): body for body in corpos}
    encontrados = {}
    for objeto in doc.Objects:
        if not _referencia(objeto):
            continue
        try:
            dono = objeto.getParentGeoFeatureGroup()
        except (AttributeError, TypeError, RuntimeError):
            continue
        if dono is not None and _nome(dono) in alvos:
            if objeto is getattr(dono, "Tip", None):
                continue
            encontrados[_nome(objeto)] = objeto
    return list(encontrados.values())


def _mostrar_body(body):
    alteracoes = 0
    vista = body.ViewObject
    if "DisplayModeBody" in getattr(vista, "PropertiesList", []):
        if vista.DisplayModeBody != "Through":
            vista.DisplayModeBody = "Through"
            alteracoes += 1
    ponta = getattr(body, "Tip", None)
    if ponta is None:
        # Um Body ainda não modelado não deve interromper outros Bodies do Part.
        return _exibir(body, False)

    for etapa in _grupo(body):
        if etapa is not ponta:
            alteracoes += _exibir(etapa, False)

    alteracoes += _exibir(ponta, True)
    alteracoes += _exibir(body, True)
    return alteracoes


def mostrar_objeto(selecionado, doc=None):
    """Aplica o mesmo comportamento da macro Uhry Mostrar Ramo 0.3."""
    doc = doc or App.ActiveDocument
    if doc is None:
        raise ValueError("Nenhum documento aberto.")

    selecionado = _resolver_alvo(selecionado, doc)
    if selecionado is None:
        raise ValueError("Objeto sem Part, Body, Array ou sólido do Part.")

    caminho = _caminho(selecionado, _pais(doc))
    partes, corpos, solidos, auxiliares = _descendentes(selecionado)
    if not corpos and not solidos:
        raise ValueError("O ramo não contém Body, Array nem sólido final.")

    para_ocultar = {_nome(obj): obj for obj in auxiliares}
    for container in caminho[:-1] + partes + corpos:
        for obj in _auxiliares_da_origem(container):
            para_ocultar[_nome(obj)] = obj
    for obj in _auxiliares_pertencentes(doc, corpos):
        para_ocultar[_nome(obj)] = obj

    irmaos = {}
    for indice in range(len(caminho) - 1):
        pai, escolhido = caminho[indice], caminho[indice + 1]
        for filho in _grupo(pai):
            if filho is not escolhido and _tem_visibilidade(filho):
                irmaos[_nome(filho)] = filho

    alteracoes = 0
    doc.openTransaction("Direct - Mostrar ramo")
    try:
        for irmao in irmaos.values():
            alteracoes += _exibir(irmao, False)
        for ancestral in caminho[:-1]:
            alteracoes += _exibir(ancestral, True)
        for parte in partes:
            alteracoes += _exibir(parte, True)
        for corpo in corpos:
            alteracoes += _mostrar_body(corpo)
        for solido in solidos:
            alteracoes += _exibir(solido, True)
        for auxiliar in para_ocultar.values():
            alteracoes += _exibir(auxiliar, False)
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction()
        raise

    App.Console.PrintMessage(
        "[Direct | Mostrar ramo] %s: %d Part, %d Body, %d sólido/Array, "
        "%d irmãos ocultados, %d alterações. Bodies em Through.\n"
        % (selecionado.Label, len(partes), len(corpos), len(solidos),
           len(irmaos), alteracoes)
    )
    return alteracoes


def _status(mensagem, timeout=7500):
    try:
        janela = Gui.getMainWindow()
        janela.statusBar().showMessage(mensagem, timeout)
    except (AttributeError, RuntimeError):
        pass


def _qt():
    from PySide import QtCore, QtWidgets
    return QtCore, QtWidgets


def cancelar_selecao(mensagem=None):
    """Desconecta o observador e o filtro, inclusive ao pressionar Esc."""
    global _selecionador, _filtro_escape, _observador_documento
    if _observador_documento is not None:
        try:
            App.removeDocumentObserver(_observador_documento)
        except (AttributeError, RuntimeError):
            pass
        _observador_documento = None
    if _selecionador is not None:
        try:
            Gui.Selection.removeObserver(_selecionador)
        except (AttributeError, RuntimeError):
            pass
        _selecionador = None
    if _filtro_escape is not None:
        try:
            _, QtWidgets = _qt()
            app = QtWidgets.QApplication.instance()
            if app is not None:
                app.removeEventFilter(_filtro_escape)
        except (AttributeError, RuntimeError, ImportError):
            pass
        _filtro_escape = None
    if mensagem:
        _status(mensagem, 4000)


class _ObservadorDocumento:
    """Cancela a espera de seleção se o documento for fechado ou apagado."""

    def slotClosedDocument(self, documento):
        if _selecionador is not None and documento.Name == _selecionador.doc_name:
            cancelar_selecao("Direct: documento fechado; seleção cancelada.")

    def slotDeletedDocument(self, documento):
        self.slotClosedDocument(documento)

    def slotActivatedDocument(self, documento):
        pass

    def slotChangedDocument(self, *args):
        pass


class _Selecionador:
    def __init__(self, doc_name):
        self.doc_name = doc_name
        self.processando = False

    def addSelection(self, doc_name, obj_name, sub_name, point):
        """Chamado pelo FreeCAD após a seleção (árvore ou vista 3D)."""
        if self.processando:
            return
        if doc_name != self.doc_name:
            cancelar_selecao("Direct: seleção cancelada (documento diferente).")
            return
        try:
            doc = App.getDocument(doc_name)
            obj = doc.getObject(obj_name)
            alvo = _resolver_alvo(obj, doc)
        except (AttributeError, RuntimeError, ValueError):
            alvo = None

        if alvo is None:
            _status("Direct: clique em um Part, Body ou Array da árvore.", 9000)
            return

        self.processando = True
        cancelar_selecao()
        # Não modificar a árvore durante o callback da seleção do FreeCAD.
        try:
            QtCore, _ = _qt()
            QtCore.QTimer.singleShot(
                0, lambda: _executar_escolhido(doc_name, _nome(alvo))
            )
        except (ImportError, AttributeError):
            _executar_escolhido(doc_name, _nome(alvo))


def _executar_escolhido(doc_name, obj_name):
    try:
        doc = App.getDocument(doc_name)
        if doc is None or App.ActiveDocument is not doc:
            raise ValueError("O documento foi alterado durante a seleção.")
        obj = doc.getObject(obj_name)
        if obj is None:
            raise ValueError("O objeto selecionado deixou de existir.")
        mostrar_objeto(obj, doc)
        _status("Direct: ramo exibido. A edição normal continua disponível.", 5500)
    except Exception as erro:
        App.Console.PrintError("[Direct | Mostrar ramo] %s\n" % erro)
        _status("Direct: falha ao mostrar ramo; confira o painel Relatório.", 8000)
    finally:
        try:
            Gui.Selection.clearSelection()
        except (AttributeError, RuntimeError):
            pass


def iniciar_selecao():
    """Ícone/F8 -> próximo clique em objeto -> executar sem diálogo modal."""
    global _selecionador, _filtro_escape, _observador_documento
    if _selecionador is not None:
        cancelar_selecao("Direct: seleção cancelada.")
        return
    doc = App.ActiveDocument
    if doc is None:
        return
    QtCore, QtWidgets = _qt()

    class _EscapeFilter(QtCore.QObject):
        def eventFilter(self, observado, evento):
            if (evento.type() == QtCore.QEvent.KeyPress
                    and evento.key() == QtCore.Qt.Key_Escape):
                cancelar_selecao("Direct: seleção cancelada (Esc).")
                return True
            return False

    _selecionador = _Selecionador(doc.Name)
    try:
        Gui.Selection.clearSelection()
        Gui.Selection.addObserver(_selecionador)
        if hasattr(App, 'addDocumentObserver'):
            _observador_documento = _ObservadorDocumento()
            App.addDocumentObserver(_observador_documento)
        app = QtWidgets.QApplication.instance()
        if app is not None:
            _filtro_escape = _EscapeFilter()
            app.installEventFilter(_filtro_escape)
    except Exception:
        cancelar_selecao()
        raise
    _status("Direct: clique na árvore em um Part, Body ou Array. Esc cancela.", 20000)

