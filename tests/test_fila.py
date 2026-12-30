"""Testes de `src.fila` (seção 3.1)."""

import queue
import sys
import time
import unittest

try:
    import resource
except ImportError:
    resource = None

from src.fila import Cliente, FilaBanco
from tests.apoio import Tarefa, intercalacoes, isolado


def cliente(numero: int) -> Cliente:
    return Cliente(numero, float(numero), 1.0)


def fila_com(capacidade: int, *numeros: int) -> FilaBanco:
    fila = FilaBanco(capacidade)
    for numero in numeros:
        if fila.entrar(cliente(numero)) is not True:
            raise AssertionError(f"o cliente {numero} deveria ter entrado")
    return fila


def esvaziar(fila: FilaBanco) -> list[int]:
    """Retira até receber `None`; a fila precisa estar fechada."""
    numeros = []
    while (proximo := fila.chamar_proximo()) is not None:
        numeros.append(proximo.numero)
    return numeros


class TesteCliente(unittest.TestCase):
    def test_guarda_os_campos_por_posicao_e_por_nome(self):
        for registro in (
            Cliente(3, 1.5, 2.25),
            Cliente(numero=3, chegada=1.5, atendimento=2.25),
        ):
            self.assertEqual(registro.numero, 3)
            self.assertEqual(registro.chegada, 1.5)
            self.assertEqual(registro.atendimento, 2.25)

    def test_e_imutavel(self):
        registro = Cliente(3, 1.5, 2.25)
        for campo in ("numero", "chegada", "atendimento"):
            with self.subTest(campo):
                antes = getattr(registro, campo)
                with self.assertRaises(AttributeError):
                    setattr(registro, campo, 9)
                self.assertEqual(getattr(registro, campo), antes)


class TesteOrdem(unittest.TestCase):
    @isolado()
    def test_sai_na_ordem_de_entrada_e_nao_na_do_numero(self):
        entradas = [
            Cliente(3, 9.0, 5.0),
            Cliente(1, 7.0, 9.0),
            Cliente(2, 8.0, 1.0),
        ]
        fila = FilaBanco(3)
        for entrada in entradas:
            self.assertIs(fila.entrar(entrada), True)
        self.assertEqual([fila.chamar_proximo() for _ in entradas], entradas)

    @isolado()
    def test_mantem_a_ordem_com_entradas_e_saidas_intercaladas(self):
        fila = fila_com(3, 1, 2)
        saidas = [fila.chamar_proximo().numero]
        for numero in range(3, 12):
            self.assertTrue(fila.entrar(cliente(numero)))
            saidas.append(fila.chamar_proximo().numero)
        saidas.append(fila.chamar_proximo().numero)
        self.assertEqual(saidas, list(range(1, 12)))


class TesteCapacidade(unittest.TestCase):
    @isolado()
    def test_aceita_ate_a_capacidade_e_recusa_o_seguinte(self):
        for capacidade in (1, 2, 5):
            with self.subTest(capacidade=capacidade):
                fila = fila_com(capacidade, *range(1, capacidade + 1))
                self.assertIs(fila.entrar(cliente(99)), False)

    @isolado()
    def test_recusa_nao_altera_a_fila(self):
        fila = fila_com(3, 1, 2, 3)
        self.assertFalse(fila.entrar(cliente(4)))
        self.assertFalse(fila.entrar(cliente(5)))
        self.assertEqual(len(fila), 3)
        fila.fechar()
        self.assertEqual(esvaziar(fila), [1, 2, 3])

    @isolado()
    def test_recusa_e_imediata(self):
        fila = fila_com(1, 1)
        duracoes = []
        for _ in range(5):
            inicio = time.perf_counter()
            self.assertFalse(fila.entrar(cliente(2)))
            duracoes.append(time.perf_counter() - inicio)
        # A menor de cinco medidas descarta pausas do sistema; uma recusa sem
        # espera leva microssegundos, bem abaixo de 50 ms.
        self.assertLess(min(duracoes), 0.05)

    @isolado()
    def test_saida_libera_um_unico_lugar(self):
        fila = fila_com(2, 1, 2)
        self.assertFalse(fila.entrar(cliente(3)))
        self.assertEqual(fila.chamar_proximo().numero, 1)
        self.assertTrue(fila.entrar(cliente(4)))
        self.assertFalse(fila.entrar(cliente(5)))
        fila.fechar()
        self.assertEqual(esvaziar(fila), [2, 4])

    @isolado()
    def test_len_conta_quem_aguarda(self):
        fila = FilaBanco(3)
        tamanhos = [len(fila)]
        for numero in (1, 2, 3):
            fila.entrar(cliente(numero))
            tamanhos.append(len(fila))
        for _ in range(3):
            fila.chamar_proximo()
            tamanhos.append(len(fila))
        self.assertEqual(tamanhos, [0, 1, 2, 3, 2, 1, 0])

    @isolado()
    def test_filas_diferentes_nao_compartilham_estado(self):
        primeira, segunda = fila_com(2, 1, 2), FilaBanco(1)
        self.assertEqual(len(segunda), 0)
        primeira.fechar()
        self.assertTrue(segunda.entrar(cliente(7)))
        self.assertEqual(len(primeira), 2)

    @isolado()
    def test_capacidade_invalida_e_rejeitada_citando_o_parametro(self):
        for capacidade in (0, -1, -100):
            with self.subTest(capacidade=capacidade):
                with self.assertRaisesRegex(ValueError, "capacidade"):
                    FilaBanco(capacidade)

    @isolado()
    def test_estado_nao_e_publico(self):
        fila = fila_com(2, 1)
        expostos = [
            nome
            for nome in dir(fila)
            if not nome.startswith("_") and not callable(getattr(fila, nome))
        ]
        self.assertEqual(expostos, [])


class TesteEspera(unittest.TestCase):
    @isolado()
    def test_fila_vazia_bloqueia_ate_alguem_entrar(self):
        fila = FilaBanco(2)
        chamada = Tarefa(fila.chamar_proximo)
        self.assertFalse(chamada.terminou_em(0.3), "devolveu com a fila vazia")
        self.assertTrue(fila.entrar(cliente(1)))
        self.assertEqual(chamada.resultado(), cliente(1))
        self.assertEqual(len(fila), 0)

    @isolado()
    def test_espera_nao_consome_cpu(self):
        fila = FilaBanco(1)

        def esperar():
            inicio = time.thread_time()
            fila.chamar_proximo()
            return time.thread_time() - inicio

        chamada = Tarefa(esperar)
        self.assertFalse(chamada.terminou_em(0.5), "não houve espera")
        fila.entrar(cliente(1))
        # Uma espera ocupada gastaria perto de 0,5 s; 50 ms cobrem com folga o
        # custo de dormir e acordar uma vez.
        self.assertLess(chamada.resultado(), 0.05)

    @unittest.skipUnless(
        hasattr(resource, "RUSAGE_THREAD"), "sem contagem de trocas por thread"
    )
    @isolado()
    def test_espera_nao_acorda_periodicamente(self):
        fila = FilaBanco(1)

        def trocas():
            return resource.getrusage(resource.RUSAGE_THREAD).ru_nvcsw

        def esperar():
            inicio = trocas()
            fila.chamar_proximo()
            return trocas() - inicio

        chamada = Tarefa(esperar)
        self.assertFalse(chamada.terminou_em(0.5), "não houve espera")
        fila.entrar(cliente(1))
        # Cada verificação periódica é ao menos uma troca de contexto: a cada
        # 10 ms seriam 50 em 0,5 s. Dormir uma vez custa poucas.
        self.assertLess(chamada.resultado(), 15)

    @isolado()
    def test_acorda_a_cada_nova_chegada(self):
        fila = FilaBanco(1)
        recebidos = queue.Queue()

        def atender():
            while (proximo := fila.chamar_proximo()) is not None:
                recebidos.put(proximo.numero)

        caixa = Tarefa(atender)
        for numero in range(1, 301):
            self.assertTrue(fila.entrar(cliente(numero)))
            self.assertEqual(recebidos.get(timeout=5), numero)
        fila.fechar()
        caixa.resultado()

    @isolado(limite=20)
    def test_sob_disputa_ninguem_se_perde_nem_troca_de_lugar(self):
        sys.setswitchinterval(1e-5)
        fila = fila_com(3, 1, 2, 3)
        self.assertFalse(fila.entrar(cliente(4)))
        caixa = Tarefa(esvaziar, fila)
        for numero in range(4, 3001):
            while not fila.entrar(cliente(numero)):
                self.assertFalse(caixa.terminou_em(0), "o caixa parou antes")
                time.sleep(0)
            self.assertIn(len(fila), range(4))
        fila.fechar()
        self.assertEqual(caixa.resultado(), list(range(1, 3001)))


class TesteFechamento(unittest.TestCase):
    @isolado()
    def test_fechar_acorda_quem_espera(self):
        fila = FilaBanco(1)
        chamada = Tarefa(fila.chamar_proximo)
        self.assertFalse(chamada.terminou_em(0.3), "devolveu com a fila aberta")
        fila.fechar()
        self.assertIsNone(chamada.resultado())

    @isolado()
    def test_quem_ja_entrou_continua_disponivel(self):
        fila = fila_com(3, 1, 2, 3)
        fila.fechar()
        self.assertEqual(len(fila), 3)
        self.assertEqual([fila.chamar_proximo().numero for _ in range(3)], [1, 2, 3])
        self.assertIsNone(fila.chamar_proximo())

    @isolado()
    def test_fechada_e_vazia_devolve_none_sempre(self):
        fila = FilaBanco(1)
        fila.fechar()
        self.assertEqual([fila.chamar_proximo() for _ in range(4)], [None] * 4)

    @isolado()
    def test_repetir_o_fechamento_nao_tem_efeito(self):
        fila = fila_com(3, 1, 2)
        fila.fechar()
        fila.fechar()
        self.assertEqual(len(fila), 2)
        self.assertEqual(fila.chamar_proximo().numero, 1)
        fila.fechar()
        self.assertEqual(esvaziar(fila), [2])
        fila.fechar()
        self.assertIsNone(fila.chamar_proximo())

    @isolado()
    def test_entrar_depois_de_fechar_levanta_erro_e_nao_insere(self):
        fila = fila_com(3, 1)
        fila.fechar()
        for _ in range(2):
            with self.assertRaises(RuntimeError):
                fila.entrar(cliente(2))
        self.assertEqual(len(fila), 1)
        self.assertEqual(esvaziar(fila), [1])
        with self.assertRaises(RuntimeError):
            fila.entrar(cliente(3))

    @isolado()
    def test_cheia_e_fechada_recusa_ate_haver_lugar(self):
        fila = fila_com(2, 1, 2)
        fila.fechar()
        for _ in range(2):
            self.assertIs(fila.entrar(cliente(3)), False)
        self.assertEqual(len(fila), 2)
        self.assertEqual(fila.chamar_proximo().numero, 1)
        with self.assertRaises(RuntimeError):
            fila.entrar(cliente(4))
        self.assertEqual(esvaziar(fila), [2])


class TesteEntrarEFecharJuntos(unittest.TestCase):
    """Detém uma operação em cada passo dela enquanto a outra executa."""

    def tentar_entrar(self, fila: FilaBanco) -> bool:
        try:
            self.assertIs(fila.entrar(cliente(1)), True, "havia lugar")
        except RuntimeError:
            return False
        return True

    def fechar_e_esvaziar(self, fila: FilaBanco) -> list[int]:
        fila.fechar()
        return esvaziar(fila)

    def conferir(self, resultados: list[tuple[bool, list[int]]]) -> None:
        for passo, (entrou, saidas) in enumerate(resultados):
            with self.subTest(passo=passo, entrou=entrou):
                self.assertEqual(saidas, [1] if entrou else [])

    @isolado(limite=30)
    def test_entrar_detido_enquanto_a_fila_fecha(self):
        def preparar():
            fila = FilaBanco(1)
            return (
                lambda: self.tentar_entrar(fila),
                lambda: self.fechar_e_esvaziar(fila),
            )

        resultados = list(intercalacoes(preparar))
        self.conferir(resultados)
        self.assertEqual({entrou for entrou, _ in resultados}, {True, False})

    @isolado(limite=30)
    def test_fechar_detido_enquanto_alguem_entra(self):
        def preparar():
            fila = FilaBanco(1)
            return (
                lambda: self.fechar_e_esvaziar(fila),
                lambda: self.tentar_entrar(fila),
            )

        resultados = [(entrou, saidas) for saidas, entrou in intercalacoes(preparar)]
        self.conferir(resultados)
        self.assertEqual({entrou for entrou, _ in resultados}, {True, False})

    @isolado(limite=30)
    def test_caixa_detido_enquanto_alguem_entra_e_a_fila_fecha(self):
        def preparar():
            fila = FilaBanco(1)

            def entrar_e_fechar():
                entrou = self.tentar_entrar(fila)
                fila.fechar()
                return entrou

            return lambda: esvaziar(fila), entrar_e_fechar

        resultados = [(entrou, saidas) for saidas, entrou in intercalacoes(preparar)]
        self.conferir(resultados)
        self.assertEqual({entrou for entrou, _ in resultados}, {True})


if __name__ == "__main__":
    unittest.main()
