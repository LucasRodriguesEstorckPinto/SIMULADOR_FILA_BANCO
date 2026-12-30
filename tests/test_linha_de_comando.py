"""Testes de `python3 -m src` (seção 3.3)."""

import os
import re
import subprocess
import sys
import threading
import time
import unittest
from itertools import accumulate
from typing import NamedTuple

from src.simulacao import gerar_tempos
from tests.apoio import RAIZ

LINHA_DE_EVENTO = re.compile(
    r"\s*\[\s*(\d+\.\d+)\s*min\]\s+(chegada|início|fim|desistência)"
    r"\s+cliente\s+(\d+)\s+fila:\s*(\d+)\s*"
)
RESUMO = (
    ("Clientes atendidos", r"(\d+)"),
    ("Desistências", r"(\d+)"),
    ("Espera média", r"(\d+\.\d+)\s*min"),
    ("Espera máxima", r"(\d+\.\d+)\s*min"),
    ("Tempo médio no banco", r"(\d+\.\d+)\s*min"),
    ("Ocupação do caixa", r"(\d+\.\d+)\s*%"),
)
# Cada instante impresso com duas casas erra até 0,005 min.
ERRO_DE_IMPRESSAO = 0.005


class Linha(NamedTuple):
    recebida: float
    instante: float
    tipo: str
    cliente: int
    fila: int


class Execucao(NamedTuple):
    codigo: int
    linhas: list[tuple[float, str]]
    erro: str
    duracao: float

    def eventos(self) -> list[Linha]:
        achados = []
        for recebida, texto in self.linhas:
            if partes := LINHA_DE_EVENTO.fullmatch(texto):
                instante, tipo, cliente, fila = partes.groups()
                achados.append(
                    Linha(recebida, float(instante), tipo, int(cliente), int(fila))
                )
        return achados

    def instantes(self, tipo: str) -> dict[int, float]:
        return {e.cliente: e.instante for e in self.eventos() if e.tipo == tipo}


def executar(*opcoes: str, limite: float = 20) -> Execucao:
    """Executa o programa anotando quando cada linha chega; mata no limite."""
    ambiente = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    ambiente.pop("PYTHONUNBUFFERED", None)
    partida = time.monotonic()
    with subprocess.Popen(
        [sys.executable, "-m", "src", *opcoes],
        cwd=RAIZ,
        env=ambiente,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
    ) as processo:
        guarda = threading.Timer(limite, processo.kill)
        guarda.daemon = True
        guarda.start()
        try:
            linhas = [
                (time.monotonic(), linha.rstrip("\n")) for linha in processo.stdout
            ]
            erro = processo.stderr.read()
            codigo = processo.wait()
        finally:
            guarda.cancel()
    return Execucao(codigo, linhas, erro, time.monotonic() - partida)


class CasoLinhaDeComando(unittest.TestCase):
    def executar_com_sucesso(self, *opcoes: str) -> Execucao:
        execucao = executar(*opcoes)
        self.assertEqual(execucao.codigo, 0, execucao.erro)
        return execucao

    def ler_resumo(self, execucao) -> list[float]:
        """Confere rótulos, ordem e posição do resumo e devolve os valores."""
        textos = [texto for _, texto in execucao.linhas if texto.strip()]
        resumo = textos[-len(RESUMO) :]
        self.assertEqual(len(resumo), len(RESUMO), "resumo incompleto")
        valores = []
        for texto, (rotulo, valor) in zip(resumo, RESUMO):
            partes = re.fullmatch(rf"\s*{rotulo}:\s*{valor}\s*", texto)
            self.assertIsNotNone(partes, f"esperava {rotulo!r}, veio {texto!r}")
            valores.append(float(partes[1]))
        return valores

    def conferir_sorteios(self, execucao, tempos, atraso) -> None:
        """Os instantes nunca se adiantam aos sorteios e atrasam pouco."""
        intervalos, atendimentos = tempos
        chegada = execucao.instantes("chegada")
        inicio, fim = execucao.instantes("início"), execucao.instantes("fim")
        self.assertEqual(sorted(chegada), list(range(1, len(intervalos) + 1)))
        self.assertTrue(fim, "ninguém foi atendido")
        medidos = [
            (f"chegada {n}", chegada[n], previsto)
            for n, previsto in enumerate(accumulate(intervalos), start=1)
        ]
        medidos += [
            (f"atendimento {n}", fim[n] - inicio[n], atendimentos[n - 1]) for n in fim
        ]
        for nome, medido, previsto in medidos:
            with self.subTest(nome):
                self.assertGreater(medido, previsto - 3 * ERRO_DE_IMPRESSAO)
                self.assertLess(medido, previsto + atraso)

    def conferir_impressao_imediata(self, execucao, escala) -> None:
        eventos = execucao.eventos()
        primeiro, ultimo = eventos[0], eventos[-1]
        self.assertGreater(
            (ultimo.instante - primeiro.instante) * escala, 0.5, "cenário curto demais"
        )
        for evento in eventos:
            with self.subTest(evento=evento):
                # 0,2 s cobre o trajeto pelo pipe e é bem menor que a duração
                # exigida acima; saída retida chegaria toda no fim.
                self.assertAlmostEqual(
                    evento.recebida - primeiro.recebida,
                    (evento.instante - primeiro.instante) * escala,
                    delta=0.2,
                )


class TesteExecucaoPadrao(CasoLinhaDeComando):
    @classmethod
    def setUpClass(cls):
        cls.execucao = executar()

    def setUp(self):
        self.assertEqual(self.execucao.codigo, 0, self.execucao.erro)

    def test_termina_em_menos_de_15_segundos(self):
        self.assertLess(self.execucao.duracao, 15)

    def test_padroes_de_clientes_taxas_e_semente(self):
        # 0,5 min são 50 ms reais, acima do atraso acumulado em 20 chegadas.
        self.conferir_sorteios(self.execucao, gerar_tempos(20, 0.5, 0.4, 42), 0.5)

    def test_eventos_sao_impressos_quando_ocorrem_na_escala_padrao(self):
        self.conferir_impressao_imediata(self.execucao, 0.1)

    def test_uma_linha_por_evento_na_sequencia_de_cada_cliente(self):
        por_cliente = {}
        for evento in self.execucao.eventos():
            por_cliente.setdefault(evento.cliente, []).append(evento.tipo)
        self.assertEqual(sorted(por_cliente), list(range(1, 21)))
        for cliente, tipos in por_cliente.items():
            with self.subTest(cliente=cliente):
                self.assertIn(
                    tipos, (["chegada", "início", "fim"], ["chegada", "desistência"])
                )

    def test_resumo_confere_com_os_eventos(self):
        chegada = self.execucao.instantes("chegada")
        inicio = self.execucao.instantes("início")
        fim = self.execucao.instantes("fim")
        desistencias = self.execucao.instantes("desistência")
        atendidos, recusados, media, maxima, no_banco, ocupacao = self.ler_resumo(
            self.execucao
        )
        self.assertEqual(atendidos, len(fim))
        self.assertEqual(recusados, len(desistencias))
        self.assertEqual(atendidos + recusados, 20)

        esperas = [inicio[n] - chegada[n] for n in fim]
        permanencias = [fim[n] - chegada[n] for n in fim]
        # Dois instantes arredondados mais o próprio valor arredondado.
        folga = 3 * ERRO_DE_IMPRESSAO + 1e-9
        self.assertAlmostEqual(media, sum(esperas) / len(fim), delta=folga)
        self.assertAlmostEqual(maxima, max(esperas), delta=folga)
        self.assertAlmostEqual(no_banco, sum(permanencias) / len(fim), delta=folga)

        ultimo = self.execucao.eventos()[-1].instante
        ocupado = sum(fim[n] - inicio[n] for n in fim)
        # Erro de impressão em dois instantes por atendimento e no último
        # evento, em porcentagem, mais 0,05 do arredondamento a uma casa.
        folga = 100 * (2 * len(fim) + 1) * ERRO_DE_IMPRESSAO / ultimo + 0.051
        self.assertAlmostEqual(ocupacao, 100 * ocupado / ultimo, delta=folga)


class TesteOpcoes(CasoLinhaDeComando):
    def test_clientes_taxas_semente_e_escala_sao_usados(self):
        escala = 0.25
        execucao = self.executar_com_sucesso(
            "--clientes", "5",
            "--capacidade", "5",
            "--taxa-chegada", "1",
            "--taxa-atendimento", "0.5",
            "--semente", "7",
            "--escala", str(escala),
        )  # fmt: skip
        # 0,2 min são 50 ms reais nesta escala.
        self.conferir_sorteios(execucao, gerar_tempos(5, 1.0, 0.5, 7), 0.2)
        self.conferir_impressao_imediata(execucao, escala)
        self.assertEqual(self.ler_resumo(execucao)[:2], [5, 0])

    def test_capacidade_padrao_e_informada(self):
        # Vinte clientes chegam em poucos milissegundos, muito antes de haver
        # atendimentos bastantes para receber todos.
        rajada = (
            "--clientes", "20",
            "--taxa-chegada", "1000",
            "--taxa-atendimento", "0.5",
            "--escala", "0.02",
        )  # fmt: skip
        for opcoes, capacidade in (((), 5), (("--capacidade", "2"), 2)):
            with self.subTest(capacidade=capacidade):
                execucao = self.executar_com_sucesso(*rajada, *opcoes)
                recusados = execucao.instantes("desistência")
                self.assertTrue(recusados, "ninguém desistiu")
                encontrados = {
                    e.fila
                    for e in execucao.eventos()
                    if e.tipo == "chegada" and e.cliente in recusados
                }
                self.assertEqual(encontrados, {capacidade})

    def test_zero_clientes(self):
        execucao = self.executar_com_sucesso("--clientes", "0")
        self.assertEqual(execucao.eventos(), [])
        self.assertEqual(self.ler_resumo(execucao), [0] * 6)


class TesteOpcoesInvalidas(CasoLinhaDeComando):
    def conferir_rejeicao(self, opcao: str, valores: tuple[str, ...]) -> None:
        for valor in valores:
            with self.subTest(f"{opcao}={valor}"):
                execucao = executar(f"{opcao}={valor}")
                self.assertEqual(execucao.codigo, 2, execucao.erro)
                self.assertEqual(execucao.eventos(), [])
                self.assertNotIn("Traceback", execucao.erro)
                # O texto de uso lista todas as opções e não serve de prova.
                mensagem = re.sub(
                    r"^(usage|uso):.*\n(?:[ \t]+.*\n)*", "", execucao.erro, flags=re.M
                )
                self.assertIn(opcao, mensagem)

    def test_clientes(self):
        self.conferir_rejeicao("--clientes", ("-1", "2.5", "abc"))

    def test_capacidade(self):
        self.conferir_rejeicao("--capacidade", ("0", "-1", "2.5", "abc"))

    def test_taxa_chegada(self):
        self.conferir_rejeicao("--taxa-chegada", ("0", "-1", "nan", "inf", "abc"))

    def test_taxa_atendimento(self):
        self.conferir_rejeicao("--taxa-atendimento", ("0", "-1", "nan", "inf", "abc"))

    def test_semente(self):
        self.conferir_rejeicao("--semente", ("1.5", "abc"))

    def test_escala(self):
        self.conferir_rejeicao("--escala", ("0", "-1", "nan", "inf", "abc"))


if __name__ == "__main__":
    unittest.main()
