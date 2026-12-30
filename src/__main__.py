import argparse
import math
from collections.abc import Callable

from src.simulacao import Evento, Resultado, gerar_tempos, simular


def inteiro(minimo: int | None = None) -> Callable[[str], int]:
    def converter(texto: str) -> int:
        try:
            valor = int(texto)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{texto!r} não é um inteiro") from None
        if minimo is not None and valor < minimo:
            raise argparse.ArgumentTypeError(f"deve ser no mínimo {minimo}")
        return valor

    return converter


def positivo(texto: str) -> float:
    try:
        valor = float(texto)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{texto!r} não é um número") from None
    if not (math.isfinite(valor) and valor > 0):
        raise argparse.ArgumentTypeError("deve ser finito e maior que 0")
    return valor


def ler_opcoes() -> argparse.Namespace:
    leitor = argparse.ArgumentParser(
        prog="python3 -m src",
        description="Simula a fila de um banco com um único caixa.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    for opcao, tipo, padrao, ajuda in (
        ("--clientes", inteiro(0), 20, "clientes gerados"),
        ("--capacidade", inteiro(1), 5, "lugares na fila"),
        ("--taxa-chegada", positivo, 0.5, "chegadas por minuto simulado"),
        ("--taxa-atendimento", positivo, 0.4, "atendimentos por minuto simulado"),
        ("--semente", inteiro(), 42, "semente dos sorteios"),
        ("--escala", positivo, 0.1, "segundos reais por minuto simulado"),
    ):
        leitor.add_argument(opcao, type=tipo, default=padrao, help=ajuda, metavar="N")
    return leitor.parse_args()


def mostrar_evento(evento: Evento) -> None:
    print(
        f"[{evento.instante:7.2f} min] {evento.tipo.value:<11}  "
        f"cliente {evento.cliente:<3} fila: {evento.tamanho_fila}",
        flush=True,
    )


def mostrar_resumo(resultado: Resultado) -> None:
    print()
    print(f"Clientes atendidos: {resultado.atendidos}")
    print(f"Desistências: {resultado.desistencias}")
    print(f"Espera média: {resultado.espera_media:.2f} min")
    print(f"Espera máxima: {resultado.espera_maxima:.2f} min")
    print(f"Tempo médio no banco: {resultado.tempo_medio_banco:.2f} min")
    print(f"Ocupação do caixa: {resultado.ocupacao_caixa:.1%}")


def main() -> None:
    opcoes = ler_opcoes()
    intervalos, atendimentos = gerar_tempos(
        opcoes.clientes, opcoes.taxa_chegada, opcoes.taxa_atendimento, opcoes.semente
    )
    resultado = simular(
        intervalos, atendimentos, opcoes.capacidade, opcoes.escala, mostrar_evento
    )
    mostrar_resumo(resultado)


if __name__ == "__main__":
    main()
