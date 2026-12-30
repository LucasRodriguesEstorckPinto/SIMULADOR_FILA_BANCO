from collections import deque
from dataclasses import dataclass
from threading import Semaphore


@dataclass(frozen=True)
class Cliente:
    numero: int
    chegada: float
    atendimento: float


class FilaBanco:
    def __init__(self, capacidade: int) -> None:
        if capacidade < 1:
            raise ValueError(f"capacidade deve ser no mínimo 1, mas é {capacidade}")
        self._fila: deque[Cliente] = deque()
        self._fechada = False
        self._mutex = Semaphore(1)
        self._vagas = Semaphore(capacidade)
        self._clientes = Semaphore(0)

    def entrar(self, cliente: Cliente) -> bool:
        if not self._vagas.acquire(blocking=False):
            return False
        with self._mutex:
            if self._fechada:
                self._vagas.release()
                raise RuntimeError("a fila está fechada")
            self._fila.append(cliente)
        self._clientes.release()
        return True

    def chamar_proximo(self) -> Cliente | None:
        self._clientes.acquire()
        with self._mutex:
            if not self._fila:
                self._clientes.release()
                return None
            cliente = self._fila.popleft()
        self._vagas.release()
        return cliente

    def fechar(self) -> None:
        with self._mutex:
            if self._fechada:
                return
            self._fechada = True
        self._clientes.release()

    def __len__(self) -> int:
        with self._mutex:
            return len(self._fila)
