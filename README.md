# Simulador de fila de banco

Simula a fila de um banco com um único caixa. Uma thread gera os clientes e
outra os atende, na ordem de chegada. A fila tem lugares limitados: quem a
encontra cheia vai embora.

Trabalho da disciplina Conceitos de Linguagens de Programação. O tema é
concorrência: as duas threads compartilham a fila, sincronizadas por três
semáforos. A explicação completa está em [GUIA.md](GUIA.md).

## Como executar

É preciso ter Python 3.11 ou mais novo. Não há nada a instalar. Na raiz do
projeto:

    python3 -m src

No Windows, use `python` no lugar de `python3`. Com os valores padrão, a
simulação leva cerca de 4 segundos.

## Parâmetros

| Opção | Padrão | Significado |
|---|---|---|
| `--clientes` | 20 | Clientes gerados |
| `--capacidade` | 5 | Lugares na fila, sem contar quem está no caixa |
| `--taxa-chegada` | 0.5 | Chegadas por minuto simulado, em média |
| `--taxa-atendimento` | 0.4 | Atendimentos por minuto simulado, em média |
| `--semente` | 42 | Semente dos sorteios: a mesma semente repete os mesmos tempos |
| `--escala` | 0.1 | Segundos reais por minuto simulado |

`python3 -m src --help` mostra a mesma lista.

## Exemplo

    python3 -m src --clientes 8 --capacidade 2 --taxa-chegada 0.8

Saída de uma execução real:

    [   1.28 min] chegada      cliente 1   fila: 0
    [   1.29 min] início       cliente 1   fila: 0
    [   1.32 min] chegada      cliente 2   fila: 0
    [   1.73 min] chegada      cliente 3   fila: 1
    [   2.05 min] chegada      cliente 4   fila: 2
    [   2.06 min] desistência  cliente 4   fila: 2
    [   2.66 min] fim          cliente 1   fila: 2
    [   2.66 min] início       cliente 2   fila: 1
    [   2.74 min] fim          cliente 2   fila: 1
    [   2.75 min] início       cliente 3   fila: 0
    [   3.37 min] fim          cliente 3   fila: 0
    [   3.73 min] chegada      cliente 5   fila: 0
    [   3.73 min] início       cliente 5   fila: 0
    [   3.80 min] fim          cliente 5   fila: 0
    [   5.14 min] chegada      cliente 6   fila: 0
    [   5.15 min] início       cliente 6   fila: 0
    [   5.71 min] fim          cliente 6   fila: 0
    [   7.93 min] chegada      cliente 7   fila: 0
    [   7.94 min] início       cliente 7   fila: 0
    [   8.05 min] chegada      cliente 8   fila: 0
    [  10.56 min] fim          cliente 7   fila: 1
    [  10.57 min] início       cliente 8   fila: 0
    [  12.54 min] fim          cliente 8   fila: 0

    Clientes atendidos: 7
    Desistências: 1
    Espera média: 0.70 min
    Espera máxima: 2.52 min
    Tempo médio no banco: 1.74 min
    Ocupação do caixa: 58.3%

O número em `fila` é quantos clientes aguardam naquele momento. Na chegada, é
quantos o cliente encontrou, sem contar ele próprio. O cliente 4 encontrou os 2
lugares ocupados e desistiu.

Os instantes são medidos no relógio, por isso variam alguns centésimos de uma
execução para outra.

## Animação

`animacao/animacao.html` mostra uma execução real, evento por evento. Abra o
arquivo no navegador; não precisa de internet. Dá para pausar, avançar passo a
passo, clicar na linha do tempo e ver cada operação dos semáforos.

Para criar a animação de outra simulação, use os mesmos parâmetros do programa:

    python3 -m animacao.gerar --clientes 8 --capacidade 2 --taxa-chegada 0.8

O arquivo anterior é substituído.

`animacao/animacao.mp4` é um vídeo narrado de 4 min 15 s, com legendas, da simulação
do comando acima (8 clientes, 2 lugares). Ele mostra uma execução já gravada: o
comando não refaz o vídeo.

## Testes

    python3 -m unittest discover -s tests -t . -v

São 80 testes e levam cerca de 40 segundos, porque muitos esperam o tempo real
passar.

## Arquivos

| Caminho | Conteúdo |
|---|---|
| `src/fila.py` | A fila compartilhada e os semáforos |
| `src/simulacao.py` | As duas threads, o registro de eventos e as métricas |
| `src/__main__.py` | A linha de comando |
| `tests/` | Os testes |
| `animacao/` | A animação, o programa que a cria e o vídeo narrado |
| `experimentos/condicao_corrida.py` | Demonstração de uma condição de corrida |
| `ESPECIFICACAO.md` | O comportamento esperado |
| `GUIA.md` | A explicação do código e dos conceitos |
