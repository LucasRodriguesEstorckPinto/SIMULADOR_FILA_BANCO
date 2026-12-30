"""Confere que o apoio transforma travamentos e erros em falhas."""

import threading
import unittest

from tests.apoio import Tarefa, intercalacoes, isolado


class CasosDefeituosos(unittest.TestCase):
    """Sem o prefixo `test`, só são executados pelos testes abaixo."""

    @isolado(limite=0.5)
    def trava_no_corpo(self):
        threading.Event().wait()

    @isolado(limite=0.5)
    def deixa_thread_presa(self):
        threading.Thread(target=threading.Event().wait, daemon=False).start()

    @isolado()
    def erra_em_thread_auxiliar(self):
        Tarefa(int, "texto").resultado()

    @isolado()
    def passa(self):
        self.assertEqual(Tarefa(int, "7").resultado(), 7)


class TesteApoio(unittest.TestCase):
    def test_travamento_vira_falha_e_mostra_onde_parou(self):
        for nome in ("trava_no_corpo", "deixa_thread_presa"):
            with self.subTest(nome):
                with self.assertRaisesRegex(AssertionError, "Timeout"):
                    getattr(CasosDefeituosos(nome), nome)()

    def test_erro_em_thread_auxiliar_vira_falha(self):
        with self.assertRaisesRegex(AssertionError, "ValueError"):
            CasosDefeituosos("erra_em_thread_auxiliar").erra_em_thread_auxiliar()

    def test_caso_correto_passa(self):
        CasosDefeituosos("passa").passa()

    def test_tarefa_presa_vira_falha(self):
        tarefa = Tarefa(threading.Event().wait)
        with self.assertRaisesRegex(AssertionError, "tempo limite"):
            tarefa.resultado(limite=0.1)

    @isolado()
    def test_intercalacoes_encontram_corrida_dentro_de_uma_linha(self):
        def preparar():
            itens, fechada = [], []

            def entrar():
                return False if fechada else itens.append(1) or True

            def fechar_e_esvaziar():
                fechada.append(True)
                return list(itens)

            return entrar, fechar_e_esvaziar

        resultados = list(intercalacoes(preparar, pausa=0.5))
        self.assertIn((True, []), resultados, "a perda não foi encontrada")
        self.assertIn((True, [1]), resultados)
        self.assertIn((False, []), resultados)


if __name__ == "__main__":
    unittest.main()
