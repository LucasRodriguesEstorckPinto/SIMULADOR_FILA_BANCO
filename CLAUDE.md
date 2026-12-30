# Simulador de fila de banco

Trabalho da disciplina Conceitos de Linguagens de Programação: simular a fila
de um banco com um único caixa. O aluno precisa saber defender cada linha.

## Regras de trabalho

- `ESPECIFICACAO.md` é a fonte da verdade para código e testes.
- Uma etapa por vez; só avançar quando o aluno escrever "próxima".
- **Não fazer commits.** Todos são do aluno.
- `tests/` só é alterado pelo subagente testador.
- Teste falhou: encontrar a causa, nunca afrouxar o teste.
- Em caso de ambiguidade, perguntar.
- Conceitos: consultar `referencias/INDICE.md`, ler a página e citar assim:
  [Sebesta, p. 607 do PDF]. Nunca inventar página.

## Comandos (na raiz do projeto)

    python3 -m src                        # executa a simulação
    python3 -m src --help                 # parâmetros
    python3 -m animacao.gerar             # recria animacao/animacao.html
    python3 -m unittest discover -s tests -t . -v

## Convenções

- Python 3.11+, somente biblioteca padrão, `unittest`.
- Nomes em português, type hints, o mínimo de comentários.
- Código em `src/`, testes em `tests/`.
