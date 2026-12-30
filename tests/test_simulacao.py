"""Testes de `src.simulacao` (seção 3.2)."""

import enum
import math
import random
import statistics
import sys
import threading
import time
import unittest
from unittest import mock

from src.simulacao import (
    Evento,
    Resultado,
    TipoEvento,
    gerar_tempos,
    simular,
)
from tests.apoio import Tarefa, isolado

CHEGADA = TipoEvento.CHEGADA
INICIO = TipoEvento.INICIO
FIM = TipoEvento.FIM
DESISTENCIA = TipoEvento.DESISTENCIA

# A pausa é pedida em segundos e medida em minutos; 0,001 min cobre só o
# arredondamento dessas conversões.
ARREDONDAMENTO = 0.001


class FalhaProposital(Exception):
    pass


class FalhaForaDeException(BaseException):
    pass


def instantes(eventos, tipo) -> dict[int, float]:
    return {e.cliente: e.instante for e in eventos if e.tipo is tipo}


class CasoSimulacao(unittest.TestCase):
    def simular_sem_restos(self, *argumentos, **opcoes) -> Resultado:
        """Simula e confere que nenhuma thread sobrou, com sucesso ou falha."""
        antes = set(threading.enumerate())
        try:
            return simular(*argumentos, **opcoes)
        finally:
            sobras = set(threading.enumerate()) - antes
            self.assertEqual(sobras, set(), "sobraram threads vivas")

    def conferir_coerencia(self, resultado, clientes, capacidade) -> None:
        eventos = resultado.eventos
        self.assertIsInstance(eventos, tuple)
        momentos = [e.instante for e in eventos]
        self.assertEqual(momentos, sorted(momentos))

        chegadas = [e.cliente for e in eventos if e.tipo is CHEGADA]
        self.assertEqual(chegadas, list(range(1, clientes + 1)))

        por_cliente = {numero: [] for numero in chegadas}
        for evento in eventos:
            por_cliente[evento.cliente].append(evento)
        atendidos, desistentes = [], []
        for numero, seus in por_cliente.items():
            tipos = [e.tipo for e in seus]
            if DESISTENCIA in tipos:
                self.assertEqual(tipos, [CHEGADA, DESISTENCIA])
                self.assertEqual(seus[0].tamanho_fila, capacidade)
                desistentes.append(numero)
            else:
                self.assertEqual(tipos, [CHEGADA, INICIO, FIM])
                atendidos.append(numero)

        do_caixa = [
            (e.tipo, e.cliente) for e in eventos if e.tipo in (INICIO, FIM)
        ]
        esperado = [(tipo, n) for n in atendidos for tipo in (INICIO, FIM)]
        self.assertEqual(do_caixa, esperado)

        for evento in eventos:
            self.assertIn(evento.tamanho_fila, range(capacidade + 1))
        self.assertEqual(resultado.atendidos, len(atendidos))
        self.assertEqual(resultado.desistencias, len(desistentes))
        self.assertEqual(resultado.atendidos + resultado.desistencias, clientes)

    def conferir_metricas(self, resultado) -> None:
        eventos = resultado.eventos
        chegada = instantes(eventos, CHEGADA)
        inicio = instantes(eventos, INICIO)
        fim = instantes(eventos, FIM)
        esperas = [inicio[n] - chegada[n] for n in fim]
        no_banco = [fim[n] - chegada[n] for n in fim]
        ocupado = sum(fim[n] - inicio[n] for n in fim)
        # Mesmas contas sobre os mesmos números: só a ordem das somas em ponto
        # flutuante pode diferir, muito abaixo de 1e-7.
        for obtido, esperado in (
            (resultado.espera_media, statistics.fmean(esperas)),
            (resultado.espera_maxima, max(esperas)),
            (resultado.tempo_medio_banco, statistics.fmean(no_banco)),
            (resultado.ocupacao_caixa, ocupado / eventos[-1].instante),
        ):
            self.assertAlmostEqual(obtido, esperado, places=7)
        self.assertGreaterEqual(resultado.ocupacao_caixa, 0)
        self.assertLessEqual(resultado.ocupacao_caixa, 1)


class TesteFilaCheia(CasoSimulacao):
    """Roteiro determinado, com 50 ms reais entre eventos de threads diferentes."""

    ESCALA = 0.05
    CAPACIDADE = 2
    INTERVALOS = (1.0, 1.0, 1.0, 1.0, 1.0, 3.0)
    ATENDIMENTOS = (6.0, 2.0, 2.0, 9.0, 9.0, 2.0)
    ROTEIRO = (
        (1, CHEGADA, 1, 0),
        (1, INICIO, 1, 0),
        (2, CHEGADA, 2, 0),
        (3, CHEGADA, 3, 1),
        (4, CHEGADA, 4, 2),
        (4, DESISTENCIA, 4, 2),
        (5, CHEGADA, 5, 2),
        (5, DESISTENCIA, 5, 2),
        (7, FIM, 1, 2),
        (7, INICIO, 2, 1),
        (8, CHEGADA, 6, 1),
        (9, FIM, 2, 2),
        (9, INICIO, 3, 1),
        (11, FIM, 3, 1),
        (11, INICIO, 6, 0),
        (13, FIM, 6, 0),
    )
    # 40 ms reais: menos que a folga do roteiro e muito mais que o atraso
    # acumulado esperado, de poucos milissegundos.
    ATRASO = 0.04 / ESCALA

    def executar(self, ao_registrar=None) -> Resultado:
        return self.simular_sem_restos(
            self.INTERVALOS,
            self.ATENDIMENTOS,
            self.CAPACIDADE,
            self.ESCALA,
            ao_registrar,
        )

    @isolado()
    def test_eventos_seguem_o_roteiro(self):
        eventos = self.executar().eventos
        self.assertEqual(
            [(e.tipo, e.cliente, e.tamanho_fila) for e in eventos],
            [passo[1:] for passo in self.ROTEIRO],
        )
        for evento, (previsto, *_) in zip(eventos, self.ROTEIRO):
            with self.subTest(evento=evento):
                self.assertGreaterEqual(evento.instante, previsto - ARREDONDAMENTO)
                self.assertLessEqual(evento.instante, previsto + self.ATRASO)

    @isolado()
    def test_metricas_conferem_com_o_roteiro_e_com_os_eventos(self):
        resultado = self.executar()
        self.conferir_coerencia(resultado, 6, self.CAPACIDADE)
        self.conferir_metricas(resultado)
        self.assertEqual((resultado.atendidos, resultado.desistencias), (4, 2))
        # Esperas 0, 5, 6 e 3; permanências 6, 7, 8 e 5. Cada diferença herda
        # no máximo o atraso admitido em um instante.
        self.assertAlmostEqual(resultado.espera_media, 3.5, delta=self.ATRASO)
        self.assertAlmostEqual(resultado.espera_maxima, 6.0, delta=self.ATRASO)
        self.assertAlmostEqual(resultado.tempo_medio_banco, 6.5, delta=self.ATRASO)
        self.assertAlmostEqual(
            resultado.ocupacao_caixa, 12 / 13, delta=self.ATRASO / 13
        )

    @isolado()
    def test_registro_ocorre_no_momento_do_evento(self):
        registros = []
        partida = time.monotonic()
        resultado = self.executar(
            lambda evento: registros.append((time.monotonic() - partida, evento))
        )
        self.assertEqual(tuple(e for _, e in registros), resultado.eventos)
        self.assertEqual(len(registros), len(self.ROTEIRO))
        for decorrido, evento in registros:
            with self.subTest(evento=evento):
                atraso = decorrido - evento.instante * self.ESCALA
                # 1 ms cobre arredondamento entre relógios; 40 ms, iniciar as
                # threads e chamar a função.
                self.assertGreaterEqual(atraso, -0.001)
                self.assertLessEqual(atraso, 0.04)

    @isolado()
    def test_cada_tipo_de_evento_vem_da_sua_thread(self):
        origem = {tipo: set() for tipo in TipoEvento}

        def anotar(evento):
            origem[evento.tipo].add(threading.current_thread())

        self.executar(anotar)
        gerador = origem[CHEGADA] | origem[DESISTENCIA]
        caixa = origem[INICIO] | origem[FIM]
        self.assertTrue(all(origem.values()), "faltou algum tipo de evento")
        self.assertEqual((len(gerador), len(caixa)), (1, 1))
        self.assertTrue(gerador.isdisjoint(caixa))
        self.assertNotIn(threading.current_thread(), gerador | caixa)
        self.assertFalse(any(t.daemon for t in gerador | caixa))

    @isolado()
    def test_threads_nao_sao_daemon_mesmo_se_quem_chama_for(self):
        origem = set()
        Tarefa(
            self.executar, lambda _: origem.add(threading.current_thread())
        ).resultado()
        self.assertEqual(len(origem), 2)
        self.assertFalse(any(thread.daemon for thread in origem))


class TesteRegras(CasoSimulacao):
    @isolado()
    def test_quem_esta_em_atendimento_nao_ocupa_lugar(self):
        # Chegadas em 1, 2 e 3; o primeiro atendimento vai até 6.
        resultado = self.simular_sem_restos([1.0] * 3, [5.0, 1.0, 1.0], 1, 0.05)
        self.conferir_coerencia(resultado, 3, 1)
        self.assertEqual(list(instantes(resultado.eventos, FIM)), [1, 2])
        self.assertEqual(list(instantes(resultado.eventos, DESISTENCIA)), [3])

    @isolado()
    def test_entra_se_um_lugar_vagar_depois_do_registro_da_chegada(self):
        sys.setswitchinterval(1e-6)

        def registrar(evento):
            if (evento.tipo, evento.cliente) == (FIM, 1):
                time.sleep(0.06)
            elif (evento.tipo, evento.cliente) == (CHEGADA, 3):
                time.sleep(0.03)

        # O registro do fim do cliente 1 vai de 30 a 90 ms, e o cliente 3 chega
        # aos 60 com o 2 na fila. Enquanto a chegada dele é registrada, por
        # 30 ms, o caixa chama o 2: na hora de entrar, há lugar.
        for tentativa in range(10):
            with self.subTest(tentativa=tentativa):
                resultado = self.simular_sem_restos(
                    [0.0, 1.0, 5.0], [3.0, 0.0, 0.0], 1, 0.01, registrar
                )
                self.conferir_coerencia(resultado, 3, 1)
                self.assertEqual(resultado.desistencias, 0)

    @isolado()
    def test_conservacao_ordem_e_metricas_com_tempos_sorteados(self):
        for semente in (1, 2, 3):
            for capacidade in (1, 3):
                with self.subTest(semente=semente, capacidade=capacidade):
                    sorteio = random.Random(semente)
                    intervalos = [sorteio.expovariate(2) for _ in range(60)]
                    atendimentos = [sorteio.expovariate(1) for _ in range(60)]
                    resultado = self.simular_sem_restos(
                        intervalos, atendimentos, capacidade, 0.01
                    )
                    self.conferir_coerencia(resultado, 60, capacidade)
                    self.conferir_metricas(resultado)
                    self.assertGreater(resultado.desistencias, 0)
                    self.assertGreater(resultado.atendidos, capacidade + 1)

    @isolado()
    def test_chegada_e_registrada_antes_do_inicio_sob_disputa(self):
        sys.setswitchinterval(1e-6)
        for intervalo in (0.0, 1.0):
            with self.subTest(intervalo=intervalo):
                resultado = self.simular_sem_restos(
                    [intervalo] * 300, [0.0] * 300, 300, 0.001
                )
                self.conferir_coerencia(resultado, 300, 300)
                self.conferir_metricas(resultado)
                self.assertEqual(resultado.atendidos, 300)

    @isolado()
    def test_caixa_ocioso_nao_gasta_cpu_e_acorda_com_a_chegada(self):
        inicio = time.process_time()
        resultado = self.simular_sem_restos([6.0, 8.0], [1.0, 1.0], 2, 0.05)
        cpu = time.process_time() - inicio
        # São cerca de 0,65 s de ociosidade: uma espera ocupada gastaria quase
        # tudo; criar threads e tratar seis eventos, poucos milissegundos.
        self.assertLess(cpu, 0.15)
        self.conferir_coerencia(resultado, 2, 2)
        chegada = instantes(resultado.eventos, CHEGADA)
        comeco = instantes(resultado.eventos, INICIO)
        self.assertGreater(chegada[2] - instantes(resultado.eventos, FIM)[1], 4)
        for numero in (1, 2):
            # 25 ms reais (0,5 min): acordar uma thread leva bem menos de 1 ms.
            self.assertLess(comeco[numero] - chegada[numero], 0.5)

    @isolado()
    def test_atende_todos_que_entraram_depois_da_ultima_chegada(self):
        resultado = self.simular_sem_restos([0.0] * 5, [2.0] * 5, 5, 0.03)
        self.conferir_coerencia(resultado, 5, 5)
        eventos = resultado.eventos
        ultima_chegada = instantes(eventos, CHEGADA)[5]
        depois = [n for n, t in instantes(eventos, FIM).items() if t > ultima_chegada]
        self.assertEqual(depois, [1, 2, 3, 4, 5])

    @isolado()
    def test_zero_clientes(self):
        registros = []
        resultado = self.simular_sem_restos(
            [], [], 3, 0.1, ao_registrar=registros.append
        )
        self.assertEqual(registros, [])
        self.assertEqual(resultado.eventos, ())
        self.assertEqual((resultado.atendidos, resultado.desistencias), (0, 0))
        self.assertEqual(
            (
                resultado.espera_media,
                resultado.espera_maxima,
                resultado.tempo_medio_banco,
                resultado.ocupacao_caixa,
            ),
            (0.0, 0.0, 0.0, 0.0),
        )

    @isolado()
    def test_nao_altera_as_listas_recebidas(self):
        intervalos, atendimentos = [0.0, 1.0, 1.0], [1.0, 2.0, 0.0]
        self.simular_sem_restos(intervalos, atendimentos, 1, 0.005)
        self.assertEqual(intervalos, [0.0, 1.0, 1.0])
        self.assertEqual(atendimentos, [1.0, 2.0, 0.0])

    @isolado()
    def test_instante_e_medido_e_inclui_atrasos_reais(self):
        def atrasar(evento):
            if evento.tipo is CHEGADA and evento.cliente == 1:
                time.sleep(0.2)

        resultado = self.simular_sem_restos([0.0, 0.0], [0.0, 0.0], 2, 0.1, atrasar)
        chegada = instantes(resultado.eventos, CHEGADA)
        # Os 0,2 s de atraso equivalem a 2 min nesta escala.
        self.assertGreaterEqual(chegada[2] - chegada[1], 2 - ARREDONDAMENTO)

    @isolado()
    def test_chamadas_de_registro_nao_se_sobrepoem(self):
        em_uso = threading.Lock()
        ordem, sobrepostos = [], []

        def registrar(evento):
            livre = em_uso.acquire(blocking=False)
            if not livre:
                sobrepostos.append(evento)
            ordem.append(evento.tipo)
            time.sleep(0.002)
            if livre:
                em_uso.release()

        # Pausas de 1 a 3 ms com registros de 2 ms: as threads disputam a vez.
        self.simular_sem_restos([3.0] * 30, [1.0] * 30, 30, 0.001, registrar)
        self.assertEqual(sobrepostos, [])
        self.assertEqual(len(ordem), 90)
        ultima_chegada = len(ordem) - 1 - ordem[::-1].index(CHEGADA)
        self.assertIn(INICIO, ordem[:ultima_chegada], "não houve disputa")

    @isolado()
    def test_registros_sao_imutaveis(self):
        resultado = self.simular_sem_restos([0.0], [0.0], 1, 0.01)
        evento = resultado.eventos[0]
        self.assertIsInstance(evento, Evento)
        self.assertIsInstance(resultado, Resultado)
        campos_do_evento = "instante tipo cliente tamanho_fila"
        campos_do_resultado = (
            "eventos atendidos desistencias espera_media espera_maxima "
            "tempo_medio_banco ocupacao_caixa"
        )
        for registro, nomes in (
            (evento, campos_do_evento),
            (resultado, campos_do_resultado),
        ):
            for nome in nomes.split():
                with self.subTest(nome):
                    getattr(registro, nome)
                    with self.assertRaises(AttributeError):
                        setattr(registro, nome, None)

    def test_tipos_de_evento(self):
        self.assertTrue(issubclass(TipoEvento, enum.Enum))
        self.assertEqual(
            {tipo.name for tipo in TipoEvento},
            {"CHEGADA", "INICIO", "FIM", "DESISTENCIA"},
        )


class TesteLindley(CasoSimulacao):
    @isolado()
    def test_espera_segue_a_recorrencia(self):
        intervalos = [0.5, 1.0, 1.0, 1.0, 1.0, 12.0, 1.0, 1.0, 1.0, 1.0]
        atendimentos = [3.0, 2.0, 3.0, 1.0, 2.0, 4.0, 3.0, 1.0, 2.0, 1.0]
        previstas = [0.0]
        for n in range(1, len(intervalos)):
            previstas.append(
                max(0.0, previstas[-1] + atendimentos[n - 1] - intervalos[n])
            )
        self.assertEqual(previstas, [0, 2, 3, 5, 5, 0, 3, 5, 5, 6])

        escala = 0.04
        resultado = self.simular_sem_restos(
            intervalos, atendimentos, len(intervalos), escala
        )
        self.assertEqual(resultado.desistencias, 0)
        # Até dez pausas acumulam atraso; admitindo 2 ms em cada, são 20 ms
        # reais, ou 0,5 min nesta escala, contra uma espera média de 3,4 min.
        tolerancia = 10 * 0.002 / escala
        self.assertAlmostEqual(
            resultado.espera_media, statistics.fmean(previstas), delta=tolerancia
        )
        chegada = instantes(resultado.eventos, CHEGADA)
        inicio = instantes(resultado.eventos, INICIO)
        for numero, prevista in enumerate(previstas, start=1):
            with self.subTest(cliente=numero):
                self.assertAlmostEqual(
                    inicio[numero] - chegada[numero], prevista, delta=tolerancia
                )


class TesteFalhas(CasoSimulacao):
    """Chegadas em 1, 2, 3...; o caixa atende o 1 até 5,5 e o 2 até 6,5.

    O cliente 3 desiste. O meio minuto de diferença, 25 ms reais, separa os
    eventos do caixa das chegadas.
    """

    ESCALA = 0.05
    INTERVALOS = [1.0] * 60
    ATENDIMENTOS = [4.5] + [1.0] * 59

    def simular_com_falha(self, falha, tipo, numero):
        """Falha no evento indicado e devolve o que foi registrado depois."""
        depois = []
        falhou = False

        def registrar(evento):
            nonlocal falhou
            if falhou:
                depois.append((evento.tipo, evento.cliente))
            elif (evento.tipo, evento.cliente) == (tipo, numero):
                falhou = True
                raise falha

        partida = time.monotonic()
        with self.assertRaises(type(falha)) as contexto:
            self.simular_sem_restos(
                self.INTERVALOS, self.ATENDIMENTOS, 1, self.ESCALA, registrar
            )
        self.assertIs(contexto.exception, falha)
        # As 60 chegadas levariam 3 s; toda falha e o que ainda pode vir depois
        # dela cabem em 0,4 s, e o limite de 1,5 s fica longe dos dois.
        self.assertLess(time.monotonic() - partida, 1.5)
        return depois

    @isolado()
    def test_falha_nas_chegadas_encerra_depois_de_atender_quem_entrou(self):
        restantes = [(FIM, 1), (INICIO, 2), (FIM, 2)]
        for tipo, numero, esperados in (
            (CHEGADA, 1, []),
            (CHEGADA, 3, restantes),
            (DESISTENCIA, 3, restantes),
        ):
            with self.subTest(tipo=tipo, cliente=numero):
                depois = self.simular_com_falha(FalhaProposital(), tipo, numero)
                self.assertEqual(depois, esperados)

    @isolado()
    def test_falha_no_caixa_encerra_sem_novas_chegadas_nem_atendimentos(self):
        for tipo, numero in ((INICIO, 1), (FIM, 1), (INICIO, 2), (FIM, 2)):
            with self.subTest(tipo=tipo, cliente=numero):
                depois = self.simular_com_falha(FalhaProposital(), tipo, numero)
                self.assertEqual(depois, [])

    @isolado()
    def test_falha_no_caixa_depois_da_ultima_chegada_abandona_a_fila(self):
        falha = FalhaProposital()
        registrados = []

        def registrar(evento):
            registrados.append((evento.tipo, evento.cliente))
            if evento.tipo is FIM:
                raise falha

        # As três chegadas ocorrem juntas, 100 ms antes do primeiro fim.
        with self.assertRaises(FalhaProposital) as contexto:
            self.simular_sem_restos([0.0] * 3, [2.0] * 3, 3, 0.05, registrar)
        self.assertIs(contexto.exception, falha)
        self.assertEqual(registrados[-1], (FIM, 1))
        self.assertCountEqual(
            registrados[:-1],
            [(CHEGADA, 1), (CHEGADA, 2), (CHEGADA, 3), (INICIO, 1)],
        )

    @isolado()
    def test_excecao_que_nao_deriva_de_exception_tambem_chega(self):
        for tipo in (CHEGADA, INICIO):
            with self.subTest(tipo=tipo):
                self.simular_com_falha(FalhaForaDeException(), tipo, 1)

    @isolado()
    def test_falha_nas_chegadas_com_caixa_ocioso_nao_trava(self):
        falha = FalhaProposital()
        registrados = []

        def registrar(evento):
            registrados.append((evento.tipo, evento.cliente))
            if registrados[-1] == (CHEGADA, 2):
                raise falha

        # O caixa termina o cliente 1 em 1 e dorme até a falha, em 4.
        with self.assertRaises(FalhaProposital) as contexto:
            self.simular_sem_restos([0.0, 4.0], [1.0, 1.0], 2, 0.03, registrar)
        self.assertIs(contexto.exception, falha)
        self.assertEqual(
            registrados,
            [(CHEGADA, 1), (INICIO, 1), (FIM, 1), (CHEGADA, 2)],
        )

    @isolado()
    def test_falha_no_ultimo_evento_chega_a_quem_chamou(self):
        falha = FalhaProposital()

        def registrar(evento):
            if evento.tipo is FIM:
                raise falha

        # A thread de chegadas já terminou há 60 ms quando o caixa falha.
        with self.assertRaises(FalhaProposital) as contexto:
            self.simular_sem_restos([0.0], [2.0], 1, 0.03, registrar)
        self.assertIs(contexto.exception, falha)

    @isolado()
    def test_se_as_duas_falham_vale_a_primeira(self):
        for tipo, numero in ((INICIO, 1), (CHEGADA, 2)):
            with self.subTest(primeira=tipo):
                falhas = []

                def registrar(evento):
                    if falhas or (evento.tipo, evento.cliente) == (tipo, numero):
                        # 45 ms cobrem a chegada seguinte, que fica à espera
                        # para registrar enquanto o caixa falha.
                        if evento.tipo is INICIO:
                            time.sleep(0.045)
                        falhas.append(FalhaProposital(evento))
                        raise falhas[-1]

                with self.assertRaises(FalhaProposital) as contexto:
                    self.simular_sem_restos([1.0] * 5, [3.0] * 5, 5, 0.03, registrar)
                self.assertIs(contexto.exception, falhas[0])
                if tipo is CHEGADA:
                    # O cliente 1 termina de ser atendido, então o caixa também
                    # falha. No caso inverso, a segunda falha não é obrigatória.
                    self.assertEqual(len(falhas), 2)

    @isolado()
    def test_nova_simulacao_funciona_depois_de_uma_falha(self):
        self.simular_com_falha(FalhaProposital(), INICIO, 1)
        resultado = self.simular_sem_restos([0.0] * 3, [1.0] * 3, 3, 0.01)
        self.conferir_coerencia(resultado, 3, 3)


class TesteEntradasInvalidas(unittest.TestCase):
    @isolado()
    def test_simular_rejeita_antes_de_iniciar_threads(self):
        nan, inf = math.nan, math.inf
        validos = {
            "intervalos": [0.0, 1.0],
            "atendimentos": [1.0, 1.0],
            "capacidade": 1,
            "escala": 0.01,
        }
        casos = [("capacidade", valor) for valor in (0, -1)]
        casos += [("escala", valor) for valor in (0, -0.1, nan, inf, -inf)]
        for nome in ("intervalos", "atendimentos"):
            casos += [(nome, [0.0, valor]) for valor in (-0.1, nan, inf)]
            casos.append((nome, [-1.0, 0.0]))
        for nome, valor in casos:
            with self.subTest(parametro=nome, valor=valor):
                self.conferir_rejeicao(nome, **{**validos, nome: valor})

    @isolado()
    def test_simular_rejeita_tamanhos_diferentes_citando_os_dois(self):
        for intervalos, atendimentos in (([0.0], []), ([], [0.0]), ([0.0] * 2, [0.0])):
            with self.subTest(intervalos=intervalos, atendimentos=atendimentos):
                self.conferir_rejeicao(
                    r"(?s)(?=.*intervalos)(?=.*atendimentos)",
                    intervalos=intervalos,
                    atendimentos=atendimentos,
                    capacidade=1,
                    escala=0.01,
                )

    @isolado()
    def test_simular_rejeita_mesmo_sem_clientes(self):
        for nome, capacidade, escala in (("capacidade", 0, 0.01), ("escala", 1, 0)):
            with self.subTest(parametro=nome):
                self.conferir_rejeicao(
                    nome,
                    intervalos=[],
                    atendimentos=[],
                    capacidade=capacidade,
                    escala=escala,
                )

    def conferir_rejeicao(self, padrao, **argumentos) -> None:
        with mock.patch.object(threading.Thread, "start") as iniciar:
            with self.assertRaisesRegex(ValueError, padrao):
                simular(**argumentos)
        iniciar.assert_not_called()

    def test_gerar_tempos_rejeita_citando_o_parametro(self):
        validos = {
            "clientes": 3,
            "taxa_chegada": 1.0,
            "taxa_atendimento": 1.0,
            "semente": 1,
        }
        casos = [("clientes", -1)]
        for nome in ("taxa_chegada", "taxa_atendimento"):
            casos += [(nome, v) for v in (0, -1.0, math.nan, math.inf, -math.inf)]
        for nome, valor in casos:
            for clientes in (3, 0):
                argumentos = {**validos, "clientes": clientes, nome: valor}
                with self.subTest(**argumentos):
                    with self.assertRaisesRegex(ValueError, nome):
                        gerar_tempos(**argumentos)


class TesteGerarTempos(unittest.TestCase):
    def test_devolve_duas_listas_do_tamanho_pedido(self):
        for clientes in (0, 1, 7):
            with self.subTest(clientes=clientes):
                tempos = gerar_tempos(clientes, 0.5, 0.4, 42)
                self.assertIsInstance(tempos, tuple)
                self.assertEqual([type(lista) for lista in tempos], [list, list])
                self.assertEqual([len(lista) for lista in tempos], [clientes] * 2)

    def test_semente_determina_os_valores(self):
        random.seed(1)
        primeira = gerar_tempos(20, 0.5, 0.4, 42)
        random.seed(2)
        self.assertEqual(gerar_tempos(20, 0.5, 0.4, 42), primeira)
        outra = gerar_tempos(20, 0.5, 0.4, 43)
        self.assertNotEqual(outra[0], primeira[0])
        self.assertNotEqual(outra[1], primeira[1])

    def test_listas_sao_independentes(self):
        quantidade = 20_000
        for semente in (0, 7, 42):
            with self.subTest(semente=semente):
                listas = gerar_tempos(quantidade, 0.5, 0.4, semente)
                # Cinco erros-padrão da correlação entre listas independentes;
                # a mesma sequência usada nas duas daria 1.
                self.assertLess(
                    abs(statistics.correlation(*listas)), 5 / math.sqrt(quantidade)
                )

    def test_nao_altera_o_gerador_global(self):
        antes = random.getstate()
        gerar_tempos(20, 0.5, 0.4, 42)
        self.assertEqual(random.getstate(), antes)

    def test_distribuicao_exponencial_com_as_medias_pedidas(self):
        quantidade = 20_000
        listas = gerar_tempos(quantidade, 0.5, 4.0, 42)
        for nome, valores, media in zip(
            ("intervalos", "atendimentos"), listas, (2.0, 0.25)
        ):
            with self.subTest(nome):
                self.assertTrue(all(math.isfinite(v) and v >= 0 for v in valores))
                # Cinco erros-padrão: 1/raiz(n) para a média, raiz(2/n) para o
                # desvio e raiz(p(1-p)/n) para a proporção.
                self.assertAlmostEqual(
                    statistics.fmean(valores) / media,
                    1,
                    delta=5 / math.sqrt(quantidade),
                )
                self.assertAlmostEqual(
                    statistics.pstdev(valores) / media,
                    1,
                    delta=5 * math.sqrt(2 / quantidade),
                )
                p = math.exp(-1)
                acima = sum(v > media for v in valores) / quantidade
                self.assertAlmostEqual(
                    acima, p, delta=5 * math.sqrt(p * (1 - p) / quantidade)
                )


if __name__ == "__main__":
    unittest.main()
