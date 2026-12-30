# Especificação: simulador de fila de banco

Fonte da verdade para o código e para os testes. Descreve o que o programa faz,
não como faz.

## 1. Visão geral

Clientes chegam a um banco com **um caixa**. Quem chega entra no fim de uma fila
de capacidade limitada; se ela estiver cheia, desiste e vai embora. O caixa
atende um cliente por vez, na ordem de chegada. Uma thread gera os clientes e
outra é o caixa.

**Tempo.** A unidade é o *minuto simulado*. A `escala` diz quantos segundos
reais dura um minuto simulado. O instante 0 é o início da simulação. Os
instantes e as durações do resultado são **medidos** no relógio real e
convertidos para minutos simulados.

## 2. Regras de comportamento

- **R1. Ordem.** O atendimento segue a ordem de chegada (FIFO).
- **R2. Capacidade.** A fila nunca tem mais clientes que a capacidade. Quem está
  em atendimento não ocupa lugar na fila.
- **R3. Desistência.** Quem encontra a fila cheia desiste na hora, sem esperar,
  e é contabilizado. O que vale é o momento de entrar: se um lugar vagar logo
  depois do registro da chegada, o cliente entra.
- **R4. Conservação.** atendidos + desistências = clientes gerados.
- **R5. Caixa ocioso.** Com a fila vazia, o caixa dorme sem consumir CPU e
  acorda quando chega alguém.
- **R6. Encerramento.** Depois do último cliente gerado, o caixa atende todos
  que já entraram e termina. Vale também para zero clientes. Quando a simulação
  retorna, nenhuma thread criada por ela continua viva.
- **R7. Falhas.** Se uma das threads falhar, a simulação termina e a exceção
  original chega a quem a chamou. Se as duas falharem, vale a primeira.
  - Falha nas chegadas: ninguém mais chega, e o caixa atende quem já entrou na
    fila.
  - Falha no caixa: ninguém mais é atendido. A espera pela próxima chegada, se
    já estava em curso, termina, mas esse cliente não chega.
- **R8. Threads.** Chegadas e desistências ocorrem em uma thread; inícios e fins
  de atendimento, em outra. As duas são criadas pela simulação, e quem a chamou
  só espera. Nenhuma delas é daemon.

## 3. Interface pública

### 3.1 `src.fila`

`Cliente(numero: int, chegada: float, atendimento: float)`: registro imutável.
`chegada` é o instante de chegada e `atendimento`, a duração prevista, ambos em
minutos simulados.

`FilaBanco(capacidade: int)`: fila que pode ser usada por duas threads, uma que
insere e uma que retira.

| Operação | Comportamento |
|---|---|
| `entrar(cliente) -> bool` | Insere no fim e devolve `True`. Se estiver cheia, aberta ou fechada, devolve `False` imediatamente e nada muda. Se houver lugar, mas a fila estiver fechada, levanta `RuntimeError`. |
| `chamar_proximo() -> Cliente \| None` | Retira e devolve o primeiro. Se estiver vazia e aberta, bloqueia até alguém entrar ou a fila ser fechada. Se estiver fechada e vazia, devolve `None`, em quantas chamadas forem feitas. |
| `fechar() -> None` | Avisa que ninguém mais entra. Quem já está na fila continua disponível. Repetir a chamada não tem efeito. |
| `len(fila) -> int` | Quantos clientes aguardam agora. |

Nenhuma outra parte do estado é pública.

### 3.2 `src.simulacao`

`gerar_tempos(clientes: int, taxa_chegada: float, taxa_atendimento: float, semente: int) -> tuple[list[float], list[float]]`

Devolve `(intervalos, atendimentos)`, cada lista com `clientes` valores em
minutos simulados, de distribuição exponencial com médias `1/taxa_chegada` e
`1/taxa_atendimento`. As duas listas são sorteadas de forma independente. A mesma
semente produz as mesmas listas. Não altera o gerador global do módulo `random`.

`simular(intervalos: Sequence[float], atendimentos: Sequence[float], capacidade: int, escala: float, ao_registrar: Callable[[Evento], None] | None = None) -> Resultado`

- Os clientes são numerados a partir de 1. `intervalos[0]` separa o instante 0
  da chegada do cliente 1; `intervalos[i]` separa as chegadas dos clientes `i` e
  `i + 1`.
- `atendimentos[i]` é a duração do atendimento do cliente `i + 1`.
- `ao_registrar`, se informada, é chamada a cada evento, no momento em que ele
  ocorre e na thread que o produziu. As chamadas nunca se sobrepõem. Uma exceção
  levantada por ela é uma falha daquela thread (R7).

`TipoEvento`: enumeração com `CHEGADA`, `INICIO`, `FIM` e `DESISTENCIA`.

`Evento`: registro imutável.

| Campo | Significado |
|---|---|
| `instante: float` | Minuto simulado do evento |
| `tipo: TipoEvento` | O que ocorreu |
| `cliente: int` | Número do cliente |
| `tamanho_fila: int` | Clientes aguardando no momento do registro. Na chegada, quantos o cliente encontrou, sem contar ele próprio. No início, quantos restaram. |

`Resultado`: registro imutável.

| Campo | Definição |
|---|---|
| `eventos: tuple[Evento, ...]` | Todos os eventos, em ordem crescente de instante |
| `atendidos: int` | Clientes com atendimento concluído |
| `desistencias: int` | Clientes que encontraram a fila cheia |
| `espera_media: float` | Média de (início − chegada) entre os atendidos |
| `espera_maxima: float` | Maior (início − chegada) entre os atendidos |
| `tempo_medio_banco: float` | Média de (fim − chegada) entre os atendidos |
| `ocupacao_caixa: float` | Soma de (fim − início) dividida pelo instante do último evento; entre 0 e 1 |

Sem atendidos, os quatro últimos valem `0.0`.

**Sequência dos eventos.** Cliente atendido: `CHEGADA`, `INICIO`, `FIM`. Cliente
que desiste: `CHEGADA`, `DESISTENCIA`.

### 3.3 Linha de comando: `python3 -m src`

| Opção | Padrão | Significado |
|---|---|---|
| `--clientes` | 20 | Clientes gerados |
| `--capacidade` | 5 | Lugares na fila |
| `--taxa-chegada` | 0.5 | Chegadas por minuto simulado |
| `--taxa-atendimento` | 0.4 | Atendimentos por minuto simulado |
| `--semente` | 42 | Semente dos sorteios |
| `--escala` | 0.1 | Segundos reais por minuto simulado |

Com os padrões, termina em menos de 15 segundos. A saída padrão traz uma linha
por evento, impressa quando ele ocorre, e depois o resumo. Valores
ilustrativos:

    [  1.27 min] chegada      cliente 1   fila: 0
    [  1.27 min] início       cliente 1   fila: 0
    [  4.90 min] fim          cliente 1   fila: 2
    [  9.31 min] desistência  cliente 8   fila: 5

    Clientes atendidos: 15
    Desistências: 5
    Espera média: 7.67 min
    Espera máxima: 12.10 min
    Tempo médio no banco: 9.80 min
    Ocupação do caixa: 93.1%

As palavras dos eventos, os seis rótulos e a ordem deles são fixos; o
alinhamento das colunas não é. Código de saída 0 em caso de sucesso.

## 4. Entradas inválidas

Nas funções e em `FilaBanco`, valor inválido levanta `ValueError` antes de
iniciar qualquer thread, com mensagem que cita o nome do parâmetro. Na linha de
comando, a mensagem vai para a saída de erro citando a opção, sem traceback, e o
código de saída é 2.

| Parâmetro | Válido |
|---|---|
| `clientes` | inteiro ≥ 0 |
| `capacidade` | inteiro ≥ 1 |
| `taxa_chegada`, `taxa_atendimento` | número finito > 0 |
| `escala` | número finito > 0 |
| `semente` | inteiro |
| `intervalos`, `atendimentos` | mesmo tamanho (a mensagem cita os dois); cada valor finito e ≥ 0 |

Passar um valor de outro tipo (por exemplo, texto no lugar de número) nas
funções está fora do escopo.

## 5. Precisão do tempo

- Uma pausa pode durar **mais** que o pedido, nunca menos. Cada chegada e cada
  atendimento pode atrasar um pouco em tempo real, e atrasos podem se acumular.
- Um atraso real de `d` segundos equivale a `d / escala` minutos simulados:
  quanto menor a escala, maior o erro.
- Eventos de threads diferentes separados por poucos milissegundos reais podem
  ocorrer em qualquer ordem. Um cenário determinado precisa de folga entre eles.
- Com a mesma semente, os sorteios se repetem; os instantes medidos variam um
  pouco, e um empate apertado pode mudar uma desistência.

## 6. Critérios de aceite

1. O atendimento segue a ordem de chegada.
2. atendidos + desistências = clientes gerados.
3. A fila nunca ultrapassa a capacidade; quem está em atendimento não conta.
4. O caixa bloqueia com a fila vazia, sem gastar CPU, e acorda com uma chegada.
5. O encerramento é limpo, inclusive com zero clientes, e atende quem já entrou.
6. Entradas inválidas são rejeitadas com mensagem clara.
7. Uma falha em qualquer das threads chega a quem chamou, sem travar.
8. Sem desistências, a espera média fica próxima da recorrência de Lindley:
   `W[0] = 0; W[n] = max(0, W[n-1] + S[n-1] - A[n])`, em que `S` é o atendimento
   e `A[n]` é o intervalo entre as chegadas `n-1` e `n`. A tolerância considera a
   seção 5 e é justificada no teste.
9. As métricas do resumo conferem com os eventos registrados.
10. Todos os testes passam em cinco execuções seguidas.
