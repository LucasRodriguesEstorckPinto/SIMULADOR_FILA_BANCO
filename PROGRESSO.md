# Progresso

O subagente testador não deve ler este arquivo.

## Etapa atual

**Todas as etapas concluídas** (30/12/2026). As oito perguntas do fim deste arquivo
foram respondidas e explicadas ao aluno, a pedido dele.

- [x] 0. Referências, índice, contexto e especificação (aprovada pelo aluno)
- [x] 1. Condição de corrida (`experimentos/condicao_corrida.py`)
- [x] 2. Testador e testes (`tests/`, 75 testes do simulador e 5 do apoio)
- [x] 3. Fila sincronizada (`src/fila.py`, 26 testes)
- [x] 4. Threads, encerramento, métricas, log e CLI (76 testes, cinco rodadas)
- [x] 5. Sabotagem (quatro defeitos detectados; o mutex só após reforço)
- [x] 6. README, GUIA e verificação final (80 testes, cinco rodadas seguidas)

Extra pedido pelo aluno: animação em `animacao/`, feita a partir dos eventos de uma
execução real. `src/` não mudou. As operações dos semáforos são reconstituídas do
código, e a página avisa isso. Não há testes automáticos dela; foi conferida no
Firefox, comparando a reconstituição com os eventos e com o resumo do programa.

Também a pedido: `animacao/animacao.mp4`, vídeo narrado (voz sintética, gerada na
própria máquina) de uma execução com 8 clientes, 2 lugares, chegada 0,8/min e semente
42. Os scripts de gravação não ficam no projeto, porque dependem de programas externos.

## Desenho previsto

    thread GERADOR (produtor)              thread CAIXA (consumidor)
    -------------------------              -------------------------
    pausa até a próxima chegada            clientes.acquire()  dorme se vazia
    vagas.acquire(blocking=False)          mutex.acquire()
      falhou -> desistência                  retira do início
    mutex.acquire()                        mutex.release()
      insere no fim                        vagas.release()
    mutex.release()                        pausa do atendimento
    clientes.release()  acorda o caixa

    Valores iniciais: mutex = 1, vagas = capacidade, clientes = 0

## Decisões

| Decisão | Motivo |
|---|---|
| Commits só do aluno | Pedido do aluno: não quer o Claude como coautor |
| `vagas.acquire(blocking=False)` | O produtor dos livros dorme com o buffer cheio; o nosso cliente desiste |
| `vagas.release()` logo após retirar, antes de atender | Quem está em atendimento não ocupa lugar na fila |
| `fechar()` libera `clientes` uma vez a mais | Acorda o caixa que dorme com a fila vazia para que ele termine |
| O registro de eventos tem uma trava própria | É outro dado compartilhado pelas duas threads |
| O tamanho da fila é lido com a trava do registro na mão | Mudou em relação à etapa 0, que previa nunca juntar as duas: ler dentro dá o tamanho no momento do evento. É seguro porque a ordem é sempre trava do registro → mutex; a fila nunca pede a trava do registro, então não há espera circular |
| A falha é guardada antes de soltar a trava do registro | Se a trava fosse solta antes, a outra thread poderia falhar e ser guardada em primeiro lugar |
| Pausas relativas com `time.sleep` | O `sleep` nunca dura menos que o pedido, então nenhum intervalo encolhe; em troca, os atrasos se acumulam |
| O gerador fecha a fila em um `finally` | O caixa é acordado mesmo se o gerador falhar |
| A chegada é registrada antes de entrar na fila | Garante "chegada" antes de "início" no log; por isso `tamanho_fila` é o que o cliente encontrou |
| `ao_registrar` em `simular` | Serve ao log ao vivo e permite testar falhas em threads pela interface pública |
| Fechada, a fila mantém `clientes` = clientes na fila + 1 | O sinal extra é devolvido a cada `None`; assim, chamadas repetidas não travam |
| Capacidade mínima 1 | Com 0, ninguém entraria nem com o caixa livre |
| Chegada 0,5/min e atendimento 0,4/min | Chega mais gente do que o caixa atende: a fila enche e há desistências |
| Escala 0,1 | Cálculo sem threads: cerca de 4 s com a semente 42 e 9 s no pior caso de 2000 sementes |
| `src` é um pacote, com `python3 -m src` | Roda sem configurar PYTHONPATH, inclusive no Windows |
| PDFs extraídos com PyMuPDF em ambiente temporário | Não havia `pdftotext`; o projeto segue só com a biblioteca padrão |

Atraso do `sleep` nesta máquina, em 200 pausas de 10 ms: mediana 0,19 ms e
máximo 0,38 ms. Serve de base para a tolerância de Lindley.

## Etapa 1: medições

- Com pausa de 0,5 ms entre ler e gravar: 100 de 200 sem mutex e 200 de 200 com
  mutex, em cinco execuções seguidas.
- Sem a pausa, com 1 milhão de somas por thread: nenhum erro em três execuções
  (Python 3.14, GIL ativo). A falha continua no código, só não apareceu.
- Consequência para a sabotagem (etapa 5): retirar o mutex da fila pode não ser
  detectado por um teste comum. Relatar o resultado como for.

## Etapa 2: ambiguidades apontadas pelo testador

As sete foram decididas pelo aluno em 30/12/2026 e estão em `ESPECIFICACAO.md`
(R3, R7, R8, `entrar`, `gerar_tempos` e seção 4).

Lidas ao pé da letra pelo testador, valem para a etapa 4: `daemon=False`
explícito, repasse de `BaseException` e `flush` a cada linha impressa.

## Etapa 5: sabotagem

Cada defeito em uma cópia temporária, com todos os testes do simulador.

| Defeito | Antes do reforço (72 testes) | Depois (75 testes) |
|---|---|---|
| Nenhum (controle) | 0 falhas | 0 falhas |
| Retirar o mutex da fila | **0 falhas: não detectado** | 1 falha, repetida em 5 de 5 |
| Inverter os semáforos no caixa | 32 falhas, todas por travamento | 34 falhas |
| LIFO no lugar de FIFO | 16 falhas | 16 falhas |
| Não contar desistências | 4 falhas | 4 falhas |

- O teste que pega a falta do mutex é
  `test_entrar_detido_enquanto_a_fila_fecha`: um cliente aceito se perde se a
  fila fecha entre a verificação e a inserção.
- Sonda sem mutex, 20 s por cenário: com uma thread inserindo (e fechando no
  fim) e outra retirando, 0 erros em 5584 rodadas e em 855 com trocas forçadas.
  Com uma terceira thread fechando, 0 em 9960 rodadas e 36 em 8819 com trocas
  forçadas. Na versão correta, 0 em todos os cenários.
- Conclusão para o GUIA: no simulador atual, em que o próprio gerador fecha a
  fila, não foi observado erro sem o mutex. Ele garante a correção da fila sem
  depender de quem a usa nem de detalhes do CPython.
- Lacunas declaradas pelo testador: erros que exijam duas ou mais trocas em
  pontos específicos; interior de operações em C; disputa com a fila
  parcialmente ocupada.

## Pendências

- Barbeiro dorminhoco e GIL não estão nas referências: no GUIA, identificar
  como conhecimento geral.
- Ctrl+C: a simulação segue até o fim e só então mostra a interrupção, porque as
  threads não são daemon. Declarar como limitação no GUIA.
- Só há Python 3.14 nesta máquina: a compatibilidade com o 3.11 foi conferida
  apenas na sintaxe.
- R3, caso mais apertado: não dá para forçar em teste. Conferido na revisão: a
  desistência usa o retorno de `entrar`.

## Dúvidas do aluno

- **Vagas não são caixas.** Na etapa 0, o aluno respondeu que com 7 vagas e 8
  clientes "7 serão atendidos e 1 estará em fila". Corrigido: há um só caixa, e
  vagas são lugares de espera. Retomar na etapa 3.
- **Liberar a vaga antes de atender.** O aluno viu o papel de aviso, mas faltou o
  motivo: quem está em atendimento não ocupa lugar. Retomar na etapa 3.
- **Etapa 1:** o aluno não sabia responder às duas perguntas (mutex só na
  gravação; qual é o dado compartilhado). Foram explicadas duas vezes, na etapa 1
  e no fim.

## Perguntas guardadas para o fim

O aluno pediu as respostas explicadas uma a uma. Respondidas em 30/12/2026.

1. (Etapa 1) O mutex só na linha que grava resolve? Por quê?
2. (Etapa 1) Qual é o dado compartilhado do simulador e quem o disputa?
3. (Etapa 3) Capacidade 3, caixa livre, 5 clientes quase juntos e o primeiro já
   chamado: quantos em atendimento, esperando e desistindo?
4. (Etapa 3) Para que serve o `clientes.release()` de `fechar()`? E sem ele?
5. (Etapa 4) O registro de eventos já tem uma trava. Por que não usar o mutex da
   fila para as duas coisas?
6. (Etapa 4) Se o caixa falhar no meio, por que o programa não trava? Quem avisa o
   gerador e quem mostra o erro?
7. (Etapa 5) Sem o mutex, o simulador rodou sem erro visível. Então por que
   mantê-lo?
8. (Etapa 5) Por que inverter os semáforos do caixa trava quase tudo, e não só um
   teste?
