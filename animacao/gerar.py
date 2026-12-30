"""Executa a simulação e cria uma animação em HTML com os eventos registrados."""

import json
from dataclasses import asdict
from pathlib import Path

from src.__main__ import ler_opcoes
from src.simulacao import gerar_tempos, simular

PASTA = Path(__file__).resolve().parent


def main() -> None:
    opcoes = ler_opcoes()
    intervalos, atendimentos = gerar_tempos(
        opcoes.clientes, opcoes.taxa_chegada, opcoes.taxa_atendimento, opcoes.semente
    )
    print("Executando a simulação...", flush=True)
    resultado = simular(intervalos, atendimentos, opcoes.capacidade, opcoes.escala)

    resumo = asdict(resultado)
    del resumo["eventos"]
    dados = {
        "parametros": vars(opcoes),
        "eventos": [
            [e.instante, e.tipo.name, e.cliente, e.tamanho_fila]
            for e in resultado.eventos
        ],
        "resumo": resumo,
    }
    modelo = (PASTA / "modelo.html").read_text(encoding="utf-8")
    destino = PASTA / "animacao.html"
    destino.write_text(
        modelo.replace("__DADOS__", json.dumps(dados)), encoding="utf-8"
    )
    print(f"Animação criada. Abra no navegador: {destino}")


if __name__ == "__main__":
    main()
