import math
import random
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum
from statistics import fmean
from threading import Lock, Thread

from src.fila import Cliente, FilaBanco


class TipoEvento(Enum):
    CHEGADA = "chegada"
    INICIO = "início"
    FIM = "fim"
    DESISTENCIA = "desistência"


@dataclass(frozen=True)
class Evento:
    instante: float
    tipo: TipoEvento
    cliente: int
    tamanho_fila: int


@dataclass(frozen=True)
class Resultado:
    eventos: tuple[Evento, ...]
    atendidos: int
    desistencias: int
    espera_media: float
    espera_maxima: float
    tempo_medio_banco: float
    ocupacao_caixa: float


def gerar_tempos(
    clientes: int, taxa_chegada: float, taxa_atendimento: float, semente: int
) -> tuple[list[float], list[float]]:
    if clientes < 0:
        raise ValueError(f"clientes deve ser no mínimo 0, mas é {clientes}")
    _exigir_positivo("taxa_chegada", taxa_chegada)
    _exigir_positivo("taxa_atendimento", taxa_atendimento)
    sorteio = random.Random(semente)
    intervalos = [sorteio.expovariate(taxa_chegada) for _ in range(clientes)]
    atendimentos = [sorteio.expovariate(taxa_atendimento) for _ in range(clientes)]
    return intervalos, atendimentos


def simular(
    intervalos: Sequence[float],
    atendimentos: Sequence[float],
    capacidade: int,
    escala: float,
    ao_registrar: Callable[[Evento], None] | None = None,
) -> Resultado:
    if len(intervalos) != len(atendimentos):
        raise ValueError(
            "intervalos e atendimentos devem ter o mesmo tamanho, "
            f"mas têm {len(intervalos)} e {len(atendimentos)}"
        )
    _exigir_duracoes("intervalos", intervalos)
    _exigir_duracoes("atendimentos", atendimentos)
    _exigir_positivo("escala", escala)
    banco = _Banco(intervalos, atendimentos, capacidade, escala, ao_registrar)
    return banco.funcionar()


def _exigir_positivo(nome: str, valor: float) -> None:
    if not (math.isfinite(valor) and valor > 0):
        raise ValueError(f"{nome} deve ser finito e maior que 0, mas é {valor}")


def _exigir_duracoes(nome: str, valores: Sequence[float]) -> None:
    for valor in valores:
        if not (math.isfinite(valor) and valor >= 0):
            raise ValueError(f"{nome} só aceita valores finitos e ≥ 0, mas há {valor}")


class _Banco:
    def __init__(
        self,
        intervalos: Sequence[float],
        atendimentos: Sequence[float],
        capacidade: int,
        escala: float,
        ao_registrar: Callable[[Evento], None] | None,
    ) -> None:
        self._intervalos = intervalos
        self._atendimentos = atendimentos
        self._escala = escala
        self._ao_registrar = ao_registrar
        self._fila = FilaBanco(capacidade)
        self._trava_registro = Lock()
        self._eventos: list[Evento] = []
        self._falha: BaseException | None = None
        self._esperas: list[float] = []
        self._servicos: list[float] = []
        self._partida = 0.0

    def funcionar(self) -> Resultado:
        gerador = Thread(target=self._proteger, args=(self._gerar,), daemon=False)
        caixa = Thread(target=self._proteger, args=(self._atender,), daemon=False)
        self._partida = time.perf_counter()
        gerador.start()
        caixa.start()
        gerador.join()
        caixa.join()
        if self._falha is not None:
            raise self._falha
        return self._resumir()

    def _gerar(self) -> None:
        try:
            tempos = zip(self._intervalos, self._atendimentos)
            for numero, (intervalo, atendimento) in enumerate(tempos, start=1):
                self._pausar(intervalo)
                if self._falha is not None:
                    return
                chegada = self._registrar(TipoEvento.CHEGADA, numero)
                if not self._fila.entrar(Cliente(numero, chegada, atendimento)):
                    self._registrar(TipoEvento.DESISTENCIA, numero)
        finally:
            self._fila.fechar()

    def _atender(self) -> None:
        while (cliente := self._fila.chamar_proximo()) is not None:
            inicio = self._registrar(TipoEvento.INICIO, cliente.numero)
            self._pausar(cliente.atendimento)
            fim = self._registrar(TipoEvento.FIM, cliente.numero)
            self._esperas.append(inicio - cliente.chegada)
            self._servicos.append(fim - inicio)

    def _pausar(self, minutos: float) -> None:
        time.sleep(minutos * self._escala)

    def _registrar(self, tipo: TipoEvento, numero: int) -> float:
        with self._trava_registro:
            instante = (time.perf_counter() - self._partida) / self._escala
            evento = Evento(instante, tipo, numero, len(self._fila))
            self._eventos.append(evento)
            if self._ao_registrar is not None:
                try:
                    self._ao_registrar(evento)
                except BaseException as erro:
                    self._guardar_falha(erro)
                    raise
        return instante

    def _proteger(self, trabalho: Callable[[], None]) -> None:
        try:
            trabalho()
        except BaseException as erro:
            with self._trava_registro:
                self._guardar_falha(erro)

    def _guardar_falha(self, erro: BaseException) -> None:
        if self._falha is None:
            self._falha = erro

    def _resumir(self) -> Resultado:
        desistencias = sum(e.tipo is TipoEvento.DESISTENCIA for e in self._eventos)
        eventos = tuple(self._eventos)
        if not self._esperas:
            return Resultado(eventos, 0, desistencias, 0.0, 0.0, 0.0, 0.0)
        espera_media = fmean(self._esperas)
        return Resultado(
            eventos=eventos,
            atendidos=len(self._esperas),
            desistencias=desistencias,
            espera_media=espera_media,
            espera_maxima=max(self._esperas),
            tempo_medio_banco=espera_media + fmean(self._servicos),
            ocupacao_caixa=sum(self._servicos) / eventos[-1].instante,
        )
