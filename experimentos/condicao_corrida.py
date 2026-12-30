"""Duas threads somam no mesmo contador, sem e com mutex."""

import threading
import time
from collections.abc import Callable

CLIENTES_POR_THREAD = 100
PAUSA = 0.0005


class Contador:
    def __init__(self) -> None:
        self.total = 0
        self._mutex = threading.Semaphore(1)

    def somar_sem_mutex(self) -> None:
        lido = self.total
        time.sleep(PAUSA)
        self.total = lido + 1

    def somar_com_mutex(self) -> None:
        with self._mutex:
            self.somar_sem_mutex()


def repetir(somar: Callable[[], None]) -> None:
    for _ in range(CLIENTES_POR_THREAD):
        somar()


def executar(contador: Contador, somar: Callable[[], None]) -> int:
    threads = [threading.Thread(target=repetir, args=(somar,)) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return contador.total


def main() -> None:
    sem, com = Contador(), Contador()
    print(f"Esperado:  {2 * CLIENTES_POR_THREAD}")
    print(f"Sem mutex: {executar(sem, sem.somar_sem_mutex)}")
    print(f"Com mutex: {executar(com, com.somar_com_mutex)}")


if __name__ == "__main__":
    main()
