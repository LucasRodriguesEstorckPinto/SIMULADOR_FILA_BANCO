"""Apoio aos testes: tempo limite, isolamento em processo e threads auxiliares."""

import faulthandler
import functools
import itertools
import os
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
VARIAVEL = "TESTE_ISOLADO"


def isolado(limite: float = 10) -> Callable:
    """Executa o teste em um processo próprio, encerrado à força após o limite.

    As threads do simulador não são daemon: presas, impediriam o processo dos
    testes de terminar. No limite, o filho mostra onde cada thread parou.
    """

    def decorar(metodo: Callable) -> Callable:
        @functools.wraps(metodo)
        def executar(teste: Any) -> None:
            if os.environ.get(VARIAVEL) == teste.id():
                faulthandler.dump_traceback_later(limite, exit=True)
                metodo(teste)
                return
            ambiente = {
                **os.environ,
                VARIAVEL: teste.id(),
                "PYTHONIOENCODING": "utf-8",
            }
            try:
                filho = subprocess.run(
                    [sys.executable, "-m", "unittest", teste.id()],
                    cwd=RAIZ,
                    env=ambiente,
                    capture_output=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=limite + 10,
                )
            except subprocess.TimeoutExpired:
                teste.fail("o processo do teste não terminou no tempo limite")
            if filho.returncode != 0:
                teste.fail(f"falha no processo isolado:\n{filho.stderr}")

        return executar

    return decorar


class Tarefa:
    """Função em uma thread daemon, com resultado ou exceção recuperáveis."""

    def __init__(self, funcao: Callable, *argumentos: Any) -> None:
        self._funcao = funcao
        self._argumentos = argumentos
        self._resultado: Any = None
        self._erro: BaseException | None = None
        self._thread = threading.Thread(target=self._executar, daemon=True)
        self._thread.start()

    def _executar(self) -> None:
        try:
            self._resultado = self._funcao(*self._argumentos)
        except BaseException as erro:
            self._erro = erro

    def terminou_em(self, segundos: float) -> bool:
        self._thread.join(segundos)
        return not self._thread.is_alive()

    def resultado(self, limite: float = 5) -> Any:
        if not self.terminou_em(limite):
            raise AssertionError("a thread auxiliar não terminou no tempo limite")
        if self._erro is not None:
            raise self._erro
        return self._resultado


def intercalacoes(
    preparar: Callable[[], tuple[Callable, Callable]], pausa: float = 0.002
) -> Iterator[tuple[Any, Any]]:
    """Encaixa uma operação em cada passo de outra e devolve os dois resultados.

    `preparar` cria um cenário novo e devolve `(parada, encaixada)`. A primeira
    é detida em um passo do interpretador, um adiante a cada volta, enquanto a
    segunda executa. Se a segunda depender de um bloqueio da primeira, a pausa
    expira e as duas seguem.
    """
    for passo in itertools.count():
        parada, encaixada = preparar()
        parou, seguir = threading.Event(), threading.Event()
        contagem = itertools.count()

        def rastrear(quadro: Any, _tipo: str, _valor: Any) -> Callable:
            quadro.f_trace_opcodes = True
            if next(contagem) == passo:
                parou.set()
                seguir.wait()
            return rastrear

        def executar() -> Any:
            sys.settrace(rastrear)
            try:
                return parada()
            finally:
                sys.settrace(None)

        primeira = Tarefa(executar)
        # Sem parar, ou a operação já terminou ou dorme à espera da segunda.
        parou.wait(pausa)
        segunda = Tarefa(encaixada)
        segunda.terminou_em(pausa)
        seguir.set()
        yield primeira.resultado(), segunda.resultado()
        if not parou.is_set():
            return
