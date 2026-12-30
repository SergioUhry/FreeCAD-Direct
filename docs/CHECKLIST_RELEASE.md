# Rotina de teste e publicação

Este documento é a lista de verificação usada antes de publicar uma versão.
Ele separa o que roda automaticamente do que precisa ser observado na
interface.

## 1. Verificação automática (obrigatória em cada versão)

```bash
ruff check .
bandit -q -ll -r freecad
python -m unittest discover -s tests -v
```

Os testes com stubs simulam o FreeCAD e a interface; eles verificam contas e
fluxos, não substituem a execução real.

Testes que precisam do FreeCAD real, rodando no console:

```bash
freecadcmd tests/freecad/test_imports_e_fixture.py
freecadcmd tests/freecad/test_recorte_molde.py
freecadcmd tests/freecad/test_move_by_points.py
freecadcmd tests/freecad/test_base_direct_transacao.py
QT_QPA_PLATFORM=offscreen freecadcmd tests/freecad/test_painel_lifecycle.py
```

Cada script sai com código 1 quando algo falha. Rode os quatro em cada versão
do FreeCAD suportada (1.1.x e a versão atual, 26.3).

- `test_imports_e_fixture.py`: importa todo caminho de módulo citado como texto
  no código e abre uma cópia de `tests/fixtures/Base_Direct_pre013.FCStd`,
  salvo pela v0.12.1 (proxy e ViewProvider com o caminho antigo), altera uma
  dimensão, salva e reabre.
- `test_recorte_molde.py`: recusa de Body/Pad/Box, recorte em peça simples,
  peças em Parts deslocados/rotacionados, sem interseção, desfazer/refazer.
- `test_move_by_points.py`: caminho `freecad.uhrydirect.move`, mover, copiar,
  desfazer/refazer.
- `test_base_direct_transacao.py`: mudar dimensão não abre nem encerra a
  transação do usuário e um único desfazer volta base e fonte.
- `test_painel_lifecycle.py` (Qt fora de tela): mostrar/ocultar/mostrar de novo
  e fechar o documento com o painel de Parâmetros aberto.

## 2. Verificação manual da interface (antes do release)

Rode no FreeCAD com interface, em documento de teste (não em projeto real).
Marque o que foi feito:

- [ ] **Mover por Pontos**: mover com o ponto-base e destino; copiar; cancelar
      com Esc no meio da sequência; Desfazer/Refazer; peça dentro de `App::Part`
      deslocado e rotacionado (posição global esperada).
- [ ] **Recorte com Molde**: peça simples (`Part::Feature`) com Part deslocado;
      Body na árvore e Pad selecionado na vista 3D (deve recusar e não alterar
      nada); `Part::Box` (deve recusar); peças que não se cruzam (aviso, nada
      alterado); Desfazer/Refazer.
- [ ] **Parâmetros**: abrir o painel, fechar a aba, reabrir; selecionar objetos
      repetidamente; fechar o documento com o painel aberto e abrir outro.
- [ ] **Mostrar Ramo**: armar com o ícone, cancelar com Esc, clicar na árvore;
      fechar o documento com a espera ativa.
- [ ] **Base_Direct** (documento com base paramétrica): editar uma dimensão
      espelhada, atualizar, desfazer/refazer, salvar e reabrir.
- [ ] **Desenhar na Face**: entrar e sair da edição do esboço; confirmar que o
      restauro de visibilidade acontece ao sair.
- [ ] **Medidor XYZ Pro**, **Matriz Leve**, **Matriz de Furação**, **Mover na
      Árvore**, **Linha Guia**, **Snap Cruzamento de Guias**, **Posicionar
      Peça**, **Isolar ou Restaurar Peça**: uma operação de cada, com Desfazer.

## 3. Publicação

1. Atualizar `CHANGELOG.md`, a versão em `package.xml`, `pyproject.toml` e
   `freecad/uhrydirect/__init__.py` (a mesma nos quatro).
2. Rodar a verificação automática e a manual acima.
3. Commit na branch de trabalho, merge controlado em `main`.
4. Criar a tag `vX.Y.Z`, anexar o ZIP (sem `.git`, `__pycache__` e cachês) e
   publicar a release com as notas.

## 4. O que este repositório ainda não automatiza

- A interface gráfica não é dirigida por script: a verificação manual é feita
  pelo mantenedor. Os itens da seção 2 são a lista mínima.
- Os testes de `tests/freecad` rodam no GitHub Actions no workflow
  `integration`, disparado por release publicada ou na mão
  (`workflow_dispatch`), em FreeCAD 1.1.3 e 26.3. O CI de cada push
  (`ci.yml`) cobre Ruff, Bandit (`freecad/`) e os testes com stubs; ele não
  baixa o FreeCAD.
