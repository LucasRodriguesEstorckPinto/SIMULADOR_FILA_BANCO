# Guia do código

Explica como o simulador funciona, por que foi feito assim e de onde vêm os
conceitos.

**Fontes.** *Sebesta* é Conceitos de Linguagens de Programação, 9ª edição.
*Tanenbaum* é Sistemas Operacionais Modernos. As páginas citadas são as do
arquivo PDF; na numeração impressa, subtraia 2 no Sebesta e 19 no Tanenbaum. O
que não está nesses livros aparece marcado como **conhecimento geral**.

## 1. A ideia em um minuto

O banco tem dois personagens, e cada um é uma thread:

- o **gerador** espera o tempo de cada chegada e tenta pôr o cliente na fila;
- o **caixa** chama o primeiro da fila, atende e repete.

A fila é o único ponto de encontro dos dois. É o problema do
produtor-consumidor [Sebesta, p. 601 do PDF; Tanenbaum, p. 107 do PDF], com uma
diferença: o produtor dos livros espera quando o buffer enche, e o nosso cliente
vai embora.

     GERADOR (produtor)                         CAIXA (consumidor)
     pausa até a próxima chegada                clientes.acquire()   dorme se vazia
     vagas.acquire(blocking=False)              mutex.acquire()
        └─ sem vaga: desistência                   retira do início
     mutex.acquire()          ┌────────┐        mutex.release()
        insere no fim ──────► │  FILA  │ ─────► vagas.release()      abre um lugar
     mutex.release()          └────────┘        pausa do atendimento
     clientes.release() ─── acorda o caixa ───► (volta ao topo)

| Semáforo | Começa em | Conta | Tipo de sincronização |
|---|---|---|---|
| `mutex` | 1 | Se a fila está livre para ser mexida | Competição |
| `vagas` | capacidade | Lugares livres | Cooperação |
| `clientes` | 0 | Clientes esperando | Cooperação |

São os semáforos `access`, `emptyspots` e `fullspots` do Sebesta [p. 608 do PDF]
e `mutex`, `empty` e `full` do Tanenbaum [p. 109 do PDF].

## 2. A fila: `src/fila.py`

### `entrar`

```python
if not self._vagas.acquire(blocking=False):
    return False
with self._mutex:
    if self._fechada:
        self._vagas.release()
        raise RuntimeError("a fila está fechada")
    self._fila.append(cliente)
self._clientes.release()
return True
```

1. Tenta pegar uma vaga sem esperar. Se não há, devolve `False`: desistência.
2. Com o mutex, confere se a fila está aberta e insere o cliente no fim. Se
   estiver fechada, devolve a vaga que tinha pegado.
3. Sinaliza que há mais um cliente. Se o caixa dormia, acorda.

`with` pega o semáforo na entrada do bloco e o solta na saída, mesmo se houver
exceção (conhecimento geral).

### `chamar_proximo`

```python
self._clientes.acquire()
with self._mutex:
    if not self._fila:
        self._clientes.release()
        return None
    cliente = self._fila.popleft()
self._vagas.release()
return cliente
```

1. Espera haver alguém. Com a fila vazia, a thread **dorme**; não fica testando
   em um laço, o que seria espera ocupada [Tanenbaum, p. 107 do PDF].
2. Com o mutex, retira o primeiro. `append` no fim e `popleft` no início fazem a
   ordem de chegada [Tanenbaum, p. 127 do PDF].
3. Libera a vaga **antes** do atendimento, porque quem está no caixa já não ocupa
   lugar na fila.

Acordar e encontrar a fila vazia só acontece depois de `fechar()`.

### `fechar`

Marca a fila como fechada e libera `clientes` uma vez a mais. Esse sinal extra
acorda o caixa que estiver dormindo. Ele acorda, vê a fila vazia, devolve o sinal
e recebe `None`. Como o sinal é devolvido, novas chamadas também recebem `None`,
sem travar.

### Tipo abstrato de dados

Quem usa `FilaBanco` só conhece as operações: `entrar`, `chamar_proximo`,
`fechar` e `len`. O `deque` e os semáforos ficam escondidos. É a definição de
tipo abstrato de dados: representação oculta e acesso só pelas operações
[Sebesta, p. 508–509 do PDF]. O próprio Sebesta trata o buffer compartilhado
dessa forma [p. 605 do PDF].

Em Python, o `_` no início do nome é uma convenção: avisa, mas não impede o
acesso (conhecimento geral).

## 3. A simulação: `src/simulacao.py`

- **`gerar_tempos`** sorteia todos os intervalos e atendimentos antes de as
  threads começarem. Usa um gerador próprio, com a semente informada.
- **`simular`** valida as entradas e põe o banco para funcionar. Recebe as listas
  prontas, e por isso os testes podem usar tempos escolhidos a dedo.
- **`_gerar`** é o trabalho da thread geradora. O `finally` garante que a fila
  seja fechada mesmo se ela falhar.
- **`_atender`** é o trabalho do caixa. O laço termina quando `chamar_proximo`
  devolve `None`, isto é, com a fila fechada **e** vazia. Assim, todos que
  entraram são atendidos.
- **`_registrar`** anota cada evento. O registro também é compartilhado pelas
  duas threads e tem uma trava própria.
- **`funcionar`** inicia as threads e usa `join` para esperar as duas terminarem
  [Sebesta, p. 626 do PDF].

### Falhas

Uma exceção em uma thread não chega sozinha a quem a criou (conhecimento geral).
Por isso `_proteger` a captura e guarda, e `funcionar` a levanta de novo depois do
`join`. É uma propagação feita à mão: o erro nasce em uma unidade e é tratado em
outra [Sebesta, p. 645 do PDF].

- Se o **gerador** falha, a fila é fechada, e o caixa atende quem já entrou.
- Se o **caixa** falha, o gerador percebe depois da pausa em curso e para. Ele
  não corre o risco de dormir na fila cheia, porque `vagas` é consultado sem
  espera.

### Variáveis e escopo

Não há variável global mutável. O estado fica em objetos e só é alcançado por
`self`. Threads compartilham o espaço de endereçamento e as variáveis globais, e
cada uma tem a própria pilha [Tanenbaum, p. 91 do PDF]. Por isso variáveis locais
como `chegada` e `cliente` não precisam de proteção.

## 4. Conceito, fonte e lugar no código

| Conceito | Fonte | Lugar no código |
|---|---|---|
| Tarefas concorrentes | Sebesta, p. 600 | `_gerar` e `_atender` |
| Threads | Tanenbaum, p. 86 e 90–91 | `_Banco.funcionar` |
| Condição de corrida | Tanenbaum, p. 102; Sebesta, p. 601 | `experimentos/condicao_corrida.py` |
| Região crítica | Tanenbaum, p. 102 | Blocos `with self._mutex` |
| Sincronização de competição | Sebesta, p. 600 e 607–608 | `_mutex` |
| Sincronização de cooperação | Sebesta, p. 600 e 605–607 | `_vagas` e `_clientes` |
| Semáforos | Sebesta, p. 604–606; Tanenbaum, p. 108–110 | `FilaBanco.__init__` |
| Produtor-consumidor | Sebesta, p. 608; Tanenbaum, p. 107–110 | `entrar` e `chamar_proximo` |
| Bloquear em vez de espera ocupada | Tanenbaum, p. 107 | `_clientes.acquire()` |
| Deadlock | Tanenbaum, p. 113–114 e 322–323; Sebesta, p. 603–604 | Ordem em `chamar_proximo` |
| Primeiro a chegar, primeiro a ser servido | Tanenbaum, p. 127 | `append` e `popleft` |
| Tipo abstrato de dados | Sebesta, p. 507–509 | Classe `FilaBanco` |
| Escopo e variáveis globais em Python | Sebesta, p. 247 e 253–254 | Estado em `self`, sem `global` |
| Exceções | Sebesta, p. 643 e 645 | `_proteger` e `raise self._falha` |
| `join` e `sleep` | Sebesta, p. 626 | `funcionar` e `_pausar` |
| Barbeiro dorminhoco | Não encontrado nas referências | O caixa que dorme sem clientes é a mesma ideia (conhecimento geral) |
| Recorrência de Lindley | Não encontrado nas referências | `TesteLindley` (conhecimento geral) |
| GIL | Não encontrado nas referências | Seção 6 (conhecimento geral) |

## 5. Por que a ordem dos semáforos evita deadlock

A regra: **esperar por clientes antes de pegar o mutex**. Veja o que acontece com
a ordem trocada no caixa e a fila vazia:

| Passo | Caixa | Gerador | `mutex` | `clientes` |
|---|---|---|---|---|
| 1 | pega o mutex | | 0 | 0 |
| 2 | dorme em `clientes`, com o mutex na mão | | 0 | 0 |
| 3 | dormindo | chega um cliente e precisa do mutex | 0 | 0 |
| 4 | espera um cliente | dorme à espera do mutex | 0 | 0 |

O caixa espera o que só o gerador pode dar, e o gerador espera o que só o caixa
pode dar. É a definição de impasse [Tanenbaum, p. 322 do PDF]. O livro mostra a
mesma troca do lado do produtor, com o buffer cheio [Tanenbaum, p. 113–114 do
PDF].

Na ordem certa, o caixa dorme **sem** o mutex. O gerador entra, insere e o
acorda.

Há outro ponto em que duas travas se encontram: `_registrar` lê o tamanho da fila
com a trava do registro na mão, e essa leitura pega o mutex. A ordem é sempre a
mesma, registro e depois mutex, e a fila nunca pede a trava do registro. Sem
espera circular, esse impasse não se forma [Tanenbaum, p. 323 do PDF].

## 6. O papel do GIL

*Esta seção é conhecimento geral: os livros de referência não tratam do GIL.*

O GIL é uma trava do CPython que deixa só uma thread executar código Python por
vez. Três consequências:

1. **Ele não substitui o mutex.** O GIL protege o interpretador, não a lógica do
   programa. O Python pode trocar de thread entre ler e gravar.
   `experimentos/condicao_corrida.py` foi executado com o GIL ativo e, sem mutex,
   contou 100 de 200.
2. **Ele esconde o problema.** Sem a pausa entre ler e gravar, o mesmo script não
   errou em três execuções de 1 milhão de somas por thread. O defeito continuava
   lá.
3. **Ele não atrapalha este programa.** As threads passam quase todo o tempo em
   `sleep` ou esperando um semáforo, e nesses momentos o GIL fica livre.

Existem versões do CPython sem GIL. Por isso a correção do programa não deve
depender dele.

## 7. Como sabemos que funciona

Os testes foram escritos por um agente de IA separado, o testador, a partir da
especificação e com a instrução de não ler a implementação. Eles vieram antes do
código de cada parte, com exceção de quatro testes da fila: um cobre uma regra
esclarecida depois, e três são o reforço descrito na sabotagem.

**Lindley.** Sem desistências, a espera de cada cliente pode ser calculada sem
threads (conhecimento geral):

    W[0] = 0
    W[n] = max(0, W[n-1] + S[n-1] - A[n])

A espera de um cliente é a do anterior, mais o atendimento do anterior, menos o
tempo entre as duas chegadas. O teste compara o programa com essa conta em um
cenário de dez clientes, com espera média prevista de 3,4 minutos. A tolerância é
de 0,5 minuto: dez pausas com até 2 ms de atraso em cada, na escala de 0,04. O
atraso existe porque `sleep` garante só o tempo mínimo [Sebesta, p. 626 do PDF].

### Sabotagem

Para testar os testes, cada defeito foi aplicado a uma cópia do código.

| Defeito | Antes do reforço (72 testes) | Depois (75 testes) |
|---|---|---|
| Nenhum (controle) | 0 falhas | 0 falhas |
| Retirar o mutex da fila | **0: não detectado** | 1 falha |
| Inverter os semáforos no caixa | 32 falhas, por travamento | 34 falhas |
| LIFO no lugar de FIFO | 16 falhas | 16 falhas |
| Não contar desistências | 4 falhas | 4 falhas |

**A falta do mutex passou despercebida na primeira vez.** No simulador, o gerador
insere e ele mesmo fecha a fila, então as duas operações nunca se cruzam. Nesse
uso, sem o mutex, nenhum erro apareceu em mais de 6 mil rodadas. O erro surge
quando outra thread fecha a fila entre a verificação `if self._fechada` e o
`append`: o cliente é aceito, mas o caixa já foi embora. O teste novo força essa
troca, e reprovou a cópia sem mutex em 5 de 5 repetições.

## 8. Limitações

- **Um caixa só**, como pede o enunciado.
- **Precisão do tempo.** Os atrasos do `sleep` se acumulam. Com uma escala muito
  pequena, eles pesam mais no resultado.
- **Repetição.** A semente repete os sorteios, não os instantes medidos. Um empate
  apertado entre uma chegada e um fim de atendimento pode mudar uma desistência.
- **Ctrl+C.** A simulação vai até o fim antes de parar, porque as threads não são
  daemon.
- **Testes de concorrência.** Eles aumentam a chance de achar erros, mas não provam
  que não existem. Podem escapar erros que exijam duas ou mais trocas de thread em
  pontos exatos, e a disputa entre entrar e fechar só foi testada com a fila vazia.
- **Versão do Python.** Tudo foi executado no Python 3.14. Para o 3.11, só a
  sintaxe foi conferida.

## 9. Dez perguntas prováveis

**1. Por que três semáforos? O mutex não basta?**
O mutex só garante que uma thread mexa na fila por vez. Ele não diz se há clientes
nem se há lugar. `clientes` faz o caixa dormir quando não há ninguém, e `vagas`
impede que a fila passe da capacidade. O mutex é competição; os outros dois são
cooperação [Sebesta, p. 600 do PDF].

**2. O que acontece se o caixa pegar o mutex antes de `clientes`?**
Com a fila vazia, ele dorme com o mutex na mão. O gerador não consegue inserir, e
ninguém mais anda: deadlock [Tanenbaum, p. 113–114 do PDF].

**3. Por que `blocking=False`? O livro não faz assim.**
No livro, o produtor espera por um espaço [Sebesta, p. 608 do PDF]. Aqui, quem
encontra a fila cheia vai embora. Com `blocking=False`, o `acquire` responde na
hora se havia vaga.

**4. Por que a vaga é liberada antes do atendimento?**
Porque quem está no caixa já saiu da fila. Se a vaga fosse liberada só no fim, essa
pessoa ainda contaria como um lugar, e outra desistiria sem necessidade.

**5. O Python tem o GIL. O mutex não é desnecessário?**
Não. O GIL não impede a troca de thread no meio de uma operação de vários passos. A
etapa de verificar se a fila está aberta e inserir precisa ser indivisível, e só o
mutex garante isso (conhecimento geral).

**6. Por que não usar `queue.Queue`, que já vem pronta?**
Em um programa de produção, seria uma boa escolha. Mas ela esconde a sincronização,
e o objetivo do trabalho é mostrá-la (conhecimento geral).

**7. Qual é a diferença entre a sua fila e um monitor?**
Os dois encapsulam o dado e as operações. No monitor, a exclusão mútua é garantida
pela linguagem [Sebesta, p. 609–610 do PDF; Tanenbaum, p. 115 do PDF]. Na
`FilaBanco`, ela é escrita à mão com o mutex, e esquecer uma operação é um erro que
ninguém aponta [Sebesta, p. 609 do PDF].

**8. Como o programa sabe a hora de terminar?**
Depois do último cliente, o gerador chama `fechar()`, que libera `clientes` uma vez
a mais. O caixa atende quem resta, encontra a fila vazia e recebe `None`. O `join`
espera as duas threads. Sem o sinal extra, o caixa dormiria para sempre.

**9. O que acontece se uma thread der erro?**
A exceção é guardada, a outra thread encerra e, depois do `join`, o erro original é
levantado para quem chamou. Se as duas falharem, vale a primeira.

**10. Os testes passam. Isso prova que não há condição de corrida?**
Não. Condições de corrida dependem de quem executa e quando, e a maioria dos testes
não as encontra [Tanenbaum, p. 102 do PDF]. A sabotagem mostrou isso: sem o mutex,
72 testes passaram. A confiança vem do raciocínio sobre as regiões críticas; os
testes ajudam a achar falhas.
