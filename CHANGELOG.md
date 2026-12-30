# Histórico de versões

As alterações são apresentadas por versão, da mais recente para a mais antiga.

## 0.17.0 — 30/12/2026

### Segunda revisão do catálogo — A, B, C, D e E

- **A**: Move by Points volta a chamar o módulo existente
  (`freecad.uhrydirect.move`) nos dois pontos; o módulo importa em console, sem
  depender da parte gráfica do Draft.
- **B**: Recorte com Molde aceita apenas `Part::Feature` como peça 1; Body, Pad,
  `Part::Box` e outros paramétricos são recusados com aviso, sem alterar o
  documento. Formas são lidas no referencial global (contêineres deslocados e
  rotacionados) e o resultado volta ao referencial local; ausência de
  interseção não altera nada; qualquer falha cancela a transação. O manual
  descreve as limitações.
- **C**: Bandit passa a analisar `freecad/`; testes reais em `FreeCADCmd` para
  caminhos de importação, fixture salvo pela 0.12.1, Recorte com Molde, Move by
  Points e transação da Base_Direct; checklist manual e rotina de release em
  `docs/CHECKLIST_RELEASE.md`.
- **D**: o observador de documento do Mostrar Ramo está no `global` e é
  removido ao cancelar; o painel de Parâmetros reinstala o observador de seleção
  ao reabrir e solta o painel quando o documento fecha.
- **E**: a Base_Direct não abre mais transação em `onChanged`; a transação
  pertence ao comando ou ao editor que alterou a propriedade.

## 0.16.1 — 28/12/2026

### Ajustes finais do M4 e M5

- **M5**: a espera de seleção do Mostrar Ramo é cancelada por observador de documento
  quando o documento é fechado/apagado; antes só saía pelo clique ou pelo Esc.
- **M4** (parcial): a atualização do botão do Snap de Guias deixou de repetir em
  0/150/500 ms; o estado vem de `IsChecked()` e sobra uma passada no laço de eventos.

## 0.16.0 — 28/12/2026

### Revisão do catálogo — L4 e L5

- **L4 — estilo**: 253 achados de E701/E702 (mais de um comando na mesma linha)
  quebrados com validação de AST; `except:` pelado trocado por `except Exception:`;
  `raise ... from ...`; `zip(..., strict=False)`; variáveis não usadas e nome ambíguo (`l`)
  corrigidos; imports sobrando removidos. O ruff passa limpo com E, F e B (E501 ignorado).
- **L5 — testes**: `tests/test_geometria.py` cobrindo `measure`, `fmt`,
  `medidas_da_matriz` e `internal_name` (9 novos testes, total 21).
- **Qualidade**: `pyproject.toml` passa a rodar E, F e B no ruff; CI com ruff, bandit e testes.

## 0.15.0 — 28/12/2026

### Revisão do catálogo — M3: Base_Direct conforme a semântica PartDesign

- **ViewProvider separado**: `ViewProviderParametricBase` passa a viver em
  `parametric_body_vp.py`; o módulo de dados fica seguro para console.
  O nome antigo continua acessível por `__getattr__` e pelo alias `uhrydirect/`.
- **SchemaVersion**: propriedade de versão do esquema criada na Base_Direct e
  complementada em `onDocumentRestored` para documentos antigos.
- **Transação**: alterações de dimensão em `onChanged` abrem transação própria
  quando o documento não está transacionando (`Document.Transacting`).
- **`create_base`**: deixa de chamar `execute()` à mão e usa `Document.recompute()`;
  a visibilidade da fonte e a cópia de aparência ficam protegidas.

Validado com documento salvo e reaberto: Base_Direct restaurada, dimensão propagada para a
fonte, Shape recalculado, `SchemaVersion` = 1.

## 0.14.3 — 28/12/2026

### Revisão do catálogo — L6 e fechamento do M8 (diálogos)

- **L6**: a aba do painel de parâmetros é identificada pelo `objectName` dos docks
  (`task`, `combo`, `model`), sem depender do título traduzido.
- **M8**: os textos de diálogo estão traduzíveis; as mensagens de log (`PrintMessage`/
  `PrintWarning`) e os textos dinâmicos seguem literais — log e dados de exceção não
  costumam ser traduzidos.

## 0.14.2 — 28/12/2026

### Revisão do catálogo — M8 (mensagens, segunda leva)

- Títulos e textos de `QMessageBox` passam pelo tradutor em `guide_line` e `matriz_leve`.
- Mensagens restantes com texto dinâmico (`str(exc)`, `%s`) não são traduzíveis por
  natureza — contêm dados da exceção.

## 0.14.1 — 28/12/2026

### Revisão do catálogo — M8 (diálogos, primeira leva)

- Textos de diálogo passam pelo tradutor em: `matriz_leve`, `matriz_furacao`,
  `medidor_xyz`, `parameters_panel`, `guide_line` e `recorte_molde` — títulos, rótulos,
  botões, caixas de seleção e itens de lista.
- Os demais módulos e as mensagens de log/status seguem com texto literal.

## 0.14.0 — 28/12/2026

### Revisão do catálogo — M8 (início) e empacotamento

- **Tradução**: módulo `i18n.py` com `tr()` usando `FreeCAD.Qt.translate`; `MenuText` e
  `ToolTip` dos comandos e o nome/dica da bancada passam pelo tradutor. Textos de diálogos
  ainda são literais (próxima etapa).
- **Licenças separadas**: `LICENSE-Code` e `LICENSE-Assets` (mesma licença
  LGPL-2.1-or-later), com o manifesto apontando para cada arquivo.
- **SPDX**: cabeçalho `SPDX-License-Identifier: LGPL-2.1-or-later` em todos os `.py`.
- **CI**: job de testes unitários (API FreeCAD/Qt simulada).

## 0.13.1 — 28/12/2026

### Revisão do catálogo — M7: exceções absorvidas deixam rastro

- Novo módulo `diagnostics.py` com `registrar_falha(local, exc)`: grava no log do
  FreeCAD (Report view) a origem e o tipo da exceção, sem interromper o fluxo.
- 148 blocos `except Exception: pass` (e `except: pass`) convertidos para registro.
- Restam 6 capturas estreitas de propósito em `mostrar_ramo.py`
  (`AttributeError, TypeError, RuntimeError`), usadas como queda segura de UI.

## 0.13.0 — 28/12/2026

### Revisão do catálogo — onda 3 / H1: layout moderno

- **Layout moderno**: o pacote passou para `freecad/uhrydirect/`, com `__init__.py`
  seguro para console (sem Qt) e `init_gui.py` como ponto de entrada da interface.
  `Init.py` e `InitGui.py` deixam de existir na raiz.
- **Ícones** movidos para `freecad/uhrydirect/Resources/icons/`; caminhos do manifesto,
  do `InitGui` e do painel atualizados.
- **Alias de compatibilidade**: a pasta `uhrydirect/` na raiz reexporta o pacote novo,
  mantendo importável o caminho gravado em `.FCStd` antigos
  (`uhrydirect.parametric_body_base.ParametricBase`). É seguro apagar essa pasta apenas
  se não houver documentos anteriores à 0.13.0.
- **Teste unitário** atualizado para o caminho novo e para o import via `PySide`.
- **README** com a nova estrutura e os roteiros de instalação/atualização.

## 0.12.1 — 28/12/2026

### Revisão do catálogo — onda 2

- **H2 — efeitos globais removidos no arranque**: `parameters_panel.install()` deixou de ser
  chamado no import do `InitGui`; não há mais filtro de eventos do aplicativo inteiro, timer
  de 700 ms nem heurística que injetava botão por texto em barra de ferramentas. O comando
  `UhryDirect_Parameters` passou a ser registrado com os demais e entrou na barra e no menu.
- **H2/M5** — o observador de seleção do painel é removido quando a janela é escondida.
- **H3** — o Snap de Guias não faz mais patch em `Gui.Snapper` (código morto removido do
  fluxo); o estado nativo é restaurado ao fechar o documento (observador de documento) e ao
  sair da bancada (`Deactivated`).
- **M1** — `medidor_xyz`, `matriz_leve`, `matriz_furacao` e `mover_arvore` não executam mais
  no import: cada um expõe `run()`, chamada pelo comando, sem `importlib.reload()`.

## 0.12.0 — 28/12/2026

### Revisão do catálogo — onda 1

- **Manifesto**: URL do README em `raw.githubusercontent.com`; `<freecadmin>1.1.0</freecadmin>`;
  dependências internas Draft, Sketcher e PartDesign; removida a dependência `python3`;
  versão sincronizada com o pacote (0.9.0 → 0.12.0).
- **Prefixos de comando**: os quatro comandos `Direct_*` passaram a usar o prefixo único
  `UhryDirect_*`.
- **`CmdType`**: comandos que modificam o documento declaram `AlterDoc`.
- **Qt**: imports normalizados para `from PySide import ...` (sem PySide2/PySide6).
- **InitGui**: ícone calculado da pasta do addon; removidos `Activated`/`Deactivated` vazios;
  falha de `updateCommands` deixa de ser silenciosa.
- **InitGui**: faltava `import FreeCAD as App` no tratamento de erro do painel de parâmetros,
  o que gerava `NameError` se a instalação falhasse.
- **Módulos mortos removidos**: `session.py`, `inference.py`, `frames.py`, `snap.py`,
  `selection.py`.
- **Qualidade**: `pyproject.toml` com configuração do ruff e do bandit; CI no GitHub Actions
  rodando ruff (erros críticos) e bandit (médio/alto).

## 0.11.0 — 13/12/2026

### Melhorias

- **Matriz de Furação Leve:** passou a ter os mesmos modos de preenchimento da Matriz Leve —
  por **intervalo**, por **vão** e por **total** —, além de inversão de sentido por eixo.
- O diálogo mostra, para cada eixo, o intervalo, o vão e o total resultantes enquanto os
  valores são digitados.
- O modo escolhido fica gravado na matriz (`UhryModoEntrada`) e é restaurado ao editar.
- A troca de modo converte o valor exibido, sem perder o passo já configurado.

## 0.10.0 — 12/12/2026

### Novas ferramentas

- **Recorte com Molde:** subtrai da peça 1 o espaço ocupado pela peça 2 sem consumir o molde.
  A peça 1 continua sendo a mesma peça, apenas com o material removido, e a peça 2 permanece
  inteira e independente. Não é criado objeto de resultado nem contêiner: a árvore continua
  com as duas peças, ao contrário do boleano Corte do Part.
- Peças `Part::Feature` são alteradas no próprio objeto; primitivas paramétricas são
  substituídas por um sólido com o mesmo rótulo e a mesma posição.
- Operação registrada no histórico de desfazer do FreeCAD.

### Ajustes

- Atualização de `DrawOnFace` e `PieceFromGuides` conforme a versão em uso na bancada.

## 0.9.13 — 26/10/2026

### Novas ferramentas

- **Mostrar Ramo:** ativa a escolha de um objeto na árvore do FreeCAD e exibe o resultado final do Part, Body ou Array escolhido, inclusive quando está dentro de outros contêineres. As etapas intermediárias e os elementos auxiliares de construção permanecem ocultos.
- **Atalho F8:** inicia ou cancela a espera pela escolha do ramo. A tecla `Esc` também cancela a operação.
- **Isolar / Restaurar Peça:** permite inspecionar temporariamente um componente e, no acionamento seguinte, restaurar os estados de visibilidade registrados antes do isolamento.

### Integração

- Inclusão dos comandos na barra de ferramentas, no menu e no menu de contexto da bancada Direct.
- Inclusão dos ícones próprios e da documentação de uso, atalhos e limitações.
- Manutenção das ferramentas existentes de modelagem, posicionamento, guias, medição e matrizes.

### Observações

- **Mostrar Ramo** modifica propriedades de visibilidade do documento. A operação não altera a geometria, mas a visibilidade resultante pode ser gravada ao salvar o projeto.
- **Isolar / Restaurar Peça** mantém o estado de restauração apenas durante a sessão ativa. É recomendável restaurar a visibilidade antes de fechar o documento.
- O atalho `F8` pode precisar de ajuste se já estiver atribuído a outra ferramenta na instalação do usuário.

## 0.9.12 — 20/10/2026

- Painel de parâmetros integrado à bancada, com valores associados a projeto, conjunto e peça.
- Criação e aplicação de parâmetros de comprimento, ângulo e número, incluindo expressões e vínculos a Sketches.
- Aperfeiçoamentos na conversão de sólidos para Body e na manutenção de referências à geometria de origem.
- Evolução das opções de Matriz Leve, incluindo distribuição por intervalo e duplicação oposta.
- Consolidação do manual de instalação e operação das ferramentas Direct.

Para procedimentos detalhados, consulte o [manual da Direct](README.md).
