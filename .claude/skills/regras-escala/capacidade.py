#!/usr/bin/env python3
"""Capacidade da escala: o mínimo de cada dia e de cada semana contra a capacidade da equipe.

Uso, a partir da raiz do repositório:
    python .claude/skills/regras-escala/capacidade.py [--loja L004] [--inicio 2027-03-01] [--fim 2027-03-28]
                                                      [--dados dados] [--json]

Segue as definições da skill regras-escala (SKILL.md):
- o gerente conta;
- a folga fixa tira a pessoa daquele dia;
- as semanas parciais usam o teto proporcional;
- os dias indisponíveis contam como folga.

Sobra >= 0 em tudo é condição necessária, não suficiente: quem prova que existe escala é o gerador.
Só biblioteca padrão, compatível com Python 3.9+.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import os
import sys
from typing import Dict, List, Optional, Set

DIAS = ["seg", "ter", "qua", "qui", "sex", "sab", "dom"]
RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def ler_csv(caminho: str, obrigatorio: bool = True) -> List[Dict[str, str]]:
    if not os.path.exists(caminho):
        if obrigatorio:
            raise SystemExit(f"Arquivo obrigatório não encontrado: {caminho}")
        return []
    with open(caminho, encoding="utf-8-sig", newline="") as arquivo:
        return [
            {(k or "").strip(): (v or "").strip() for k, v in linha.items()}
            for linha in csv.DictReader(arquivo)
        ]


def ler_data(texto: str) -> dt.date:
    texto = texto.strip()
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    raise ValueError(f"Data inválida: {texto!r}")


def arredondar(valor: float) -> int:
    """Arredonda meio para cima (round_half_up), sem o arredondamento bancário do round()."""
    return int(math.floor(valor + 0.5))


class Pessoa:
    def __init__(self, linha: Dict[str, str]):
        self.id = linha["colaborador_id"]
        self.nome = linha.get("nome") or self.id
        self.cargo = (linha.get("cargo") or "").lower()
        self.admissao = ler_data(linha["data_admissao"])
        self.desligamento = ler_data(linha["data_desligamento"]) if linha.get("data_desligamento") else None
        self.carga = int(linha.get("carga_semanal") or 5)
        self.ausencias: List[tuple] = []  # (inicio, fim)
        self.folgas_fixas: Set[int] = set()  # 0 = seg ... 6 = dom

    def disponivel(self, dia: dt.date) -> bool:
        if dia < self.admissao:
            return False
        if self.desligamento and dia > self.desligamento:
            return False
        return not any(inicio <= dia <= fim for inicio, fim in self.ausencias)


def carregar(pasta: str, loja: str):
    lojas = {l["loja_id"]: l for l in ler_csv(os.path.join(pasta, "lojas.csv"))}
    if loja not in lojas:
        raise SystemExit(f"Loja {loja} não está em lojas.csv")
    cobertura = next((c for c in ler_csv(os.path.join(pasta, "cobertura_minima.csv")) if c["loja_id"] == loja), None)
    if cobertura is None:
        raise SystemExit(f"Loja {loja} não está em cobertura_minima.csv")
    minimos = [int(cobertura[d]) for d in DIAS]
    if lojas[loja].get("abre_domingo", "sim").lower() == "nao":
        minimos[6] = 0

    pessoas: Dict[str, Pessoa] = {}
    for linha in ler_csv(os.path.join(pasta, "colaboradores.csv")):
        if linha.get("loja_id") == loja and linha["colaborador_id"] not in pessoas:
            pessoas[linha["colaborador_id"]] = Pessoa(linha)
    for nome in ("ferias.csv", "afastamentos.csv"):
        for linha in ler_csv(os.path.join(pasta, nome), obrigatorio=False):
            p = pessoas.get(linha["colaborador_id"])
            if p and linha.get("loja_id", loja) == loja:
                p.ausencias.append((ler_data(linha["inicio"]), ler_data(linha["fim"])))
    for linha in ler_csv(os.path.join(pasta, "folgas_fixas.csv"), obrigatorio=False):
        p = pessoas.get(linha["colaborador_id"])
        if p and linha.get("loja_id", loja) == loja and linha["dia_semana"].lower() in DIAS:
            p.folgas_fixas.add(DIAS.index(linha["dia_semana"].lower()))
    return lojas[loja], minimos, list(pessoas.values())


def analisar(pasta: str, loja: str, inicio: dt.date, fim: dt.date) -> dict:
    info_loja, minimos, pessoas = carregar(pasta, loja)
    periodo = [inicio + dt.timedelta(days=i) for i in range((fim - inicio).days + 1)]
    segunda = inicio - dt.timedelta(days=inicio.weekday())
    semanas = []
    while segunda <= fim:
        dias = [segunda + dt.timedelta(days=i) for i in range(7)]
        no_periodo = [d for d in dias if inicio <= d <= fim]
        linhas_dia = []
        for d in no_periodo:
            disp = [p for p in pessoas if p.disponivel(d) and d.weekday() not in p.folgas_fixas]
            minimo = minimos[d.weekday()]
            linhas_dia.append({
                "data": d.isoformat(), "dia": DIAS[d.weekday()], "minimo": minimo,
                "disponiveis": len(disp), "sobra": len(disp) - minimo,
            })
        capacidade, parciais = 0, []
        for p in pessoas:
            dias_disp = [d for d in no_periodo if p.disponivel(d)]
            if len(no_periodo) == 7 and len(dias_disp) == 7:
                capacidade += p.carga
                continue
            if not dias_disp:
                continue
            sem_fixa = [d for d in dias_disp if d.weekday() not in p.folgas_fixas]
            teto = min(arredondar(p.carga * len(dias_disp) / 7), len(sem_fixa))
            capacidade += teto
            parciais.append({
                "colaborador": p.id, "nome": p.nome, "dias_disponiveis": len(dias_disp),
                "carga": p.carga, "teto": teto,
            })
        exigido = sum(l["minimo"] for l in linhas_dia)
        semanas.append({
            "inicio": dias[0].isoformat(), "fim": dias[-1].isoformat(), "dias": linhas_dia,
            "exigido": exigido, "capacidade": capacidade, "sobra": capacidade - exigido, "parciais": parciais,
        })
        segunda += dt.timedelta(days=7)

    domingos = [d for d in periodo if d.weekday() == 6]
    precisam = [
        p.id for p in pessoas
        if domingos and all(p.disponivel(d) for d in domingos) and 6 not in p.folgas_fixas
    ]
    vagas = sum(
        max(0, sum(1 for p in pessoas if p.disponivel(d) and 6 not in p.folgas_fixas) - minimos[6])
        for d in domingos
    )
    return {
        "loja": loja, "nome_loja": info_loja.get("nome", ""), "inicio": inicio.isoformat(), "fim": fim.isoformat(),
        "semanas": semanas,
        "domingos": {"precisam_folgar": precisam, "vagas_de_folga": vagas, "sobra": vagas - len(precisam)},
    }


def situacao(sobra: int) -> str:
    if sobra < 0:
        return "IMPOSSÍVEL"
    if sobra == 0:
        return "NO LIMITE"
    return ""


def imprimir(r: dict) -> None:
    print(f"Capacidade da loja {r['loja']} ({r['nome_loja']}) de {r['inicio']} a {r['fim']}")
    print("Gerente conta; folga fixa tira a pessoa do dia; teto proporcional nas semanas parciais.\n")
    limite_dias, limite_semanas = [], []
    for n, s in enumerate(r["semanas"], 1):
        print(f"Semana {n} ({s['inicio']} a {s['fim']})")
        print("  dia             mín  disp  sobra")
        for l in s["dias"]:
            marca = situacao(l["sobra"])
            if marca:
                limite_dias.append(f"{l['data']} {marca}")
            print(f"  {l['data']} {l['dia']}  {l['minimo']:>3}  {l['disponiveis']:>4}  {l['sobra']:>5}  {marca}")
        marca = situacao(s["sobra"])
        if marca:
            limite_semanas.append(f"semana {n} {marca}")
        print(f"  exigido {s['exigido']} | capacidade {s['capacidade']} | sobra {s['sobra']}  {marca}")
        for p in s["parciais"]:
            print(f"  parcial: {p['colaborador']} {p['nome']}: {p['dias_disponiveis']} dia(s) disponível(is), "
                  f"carga {p['carga']} -> teto {p['teto']}")
        print()
    d = r["domingos"]
    print(f"Domingos: {len(d['precisam_folgar'])} pessoa(s) precisam folgar em algum domingo; "
          f"{d['vagas_de_folga']} vaga(s) de folga nos domingos; sobra {d['sobra']}  {situacao(d['sobra'])}")
    print("\nResumo:")
    print("  dias no limite ou impossíveis: " + (", ".join(limite_dias) or "nenhum"))
    print("  semanas no limite ou impossíveis: " + (", ".join(limite_semanas) or "nenhuma"))


def main(argv: Optional[List[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Capacidade da escala contra a cobertura mínima.")
    parser.add_argument("--dados", default=os.environ.get("DADOS_DIR") or os.path.join(RAIZ, "dados"))
    parser.add_argument("--loja", default="L004")
    parser.add_argument("--inicio", default="2027-03-01")
    parser.add_argument("--fim", default="2027-03-28")
    parser.add_argument("--json", action="store_true", help="imprime o resultado em JSON")
    args = parser.parse_args(argv)
    resultado = analisar(args.dados, args.loja, ler_data(args.inicio), ler_data(args.fim))
    if args.json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
    else:
        imprimir(resultado)
    return 0


if __name__ == "__main__":
    sys.exit(main())
