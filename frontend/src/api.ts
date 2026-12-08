// Tipos e chamadas da API (backend/api/main.py). Todas as datas são "AAAA-MM-DD".

export type Trabalham = Record<string, string[]>;

export interface Escala {
  loja: string;
  inicio: string;
  fim: string;
  trabalham: Trabalham;
}

export interface Ponto {
  tipo: string;
  data: string | null;
  colaborador: string | null;
  mensagem: string;
}

export interface Colaborador {
  id: string;
  nome: string;
  cargo: string;
  carga: 4 | 5;
  escala_nome: "5x2" | "4x3";
  admissao: string;
  desligamento: string | null;
  anotacao: string;
  folgas_fixas: number[]; // 0 = seg ... 6 = dom
  indisponivel: Record<string, string>; // data -> motivo
}

export interface Loja {
  id: string;
  nome: string;
  cobertura: number[]; // seg..dom
  abre_domingo: boolean;
}

export interface Estado {
  loja: Loja;
  periodo: { inicio: string; fim: string; dias: string[] };
  colaboradores: Colaborador[];
  escala: Escala;
  pontos: Ponto[];
}

export interface Cobertura {
  presentes: number;
  minimo: number;
}

export interface Verificacao {
  pontos: Ponto[];
  cobertura: Record<string, Cobertura>;
}

export interface Geracao {
  escala: Escala;
  resumo: string;
  completa: boolean;
  alteracoes: number | null;
  pontos: Ponto[];
}

export interface Candidato {
  colaborador: string;
  nome: string;
  efeito: "troca" | "semana_parcial" | "dia_a_mais";
  trocas: string[];
  mensagem: string;
}

export type TipoOcorrencia = "afastamento" | "ferias" | "folga-fixa" | "desligamento" | "carga" | "admissao";

export interface Ocorrencia {
  tipo: TipoOcorrencia;
  colaborador?: string;
  inicio?: string;
  fim?: string;
  motivo?: string;
  dia?: string;
  data?: string;
  valor?: number;
  nome?: string;
  cargo?: string;
  remover?: boolean;
  simular?: boolean;
}

export interface Simulacao {
  colaboradores: Colaborador[];
  escala: Escala;
  pontos: Ponto[];
  cobertura: Record<string, Cobertura>;
}

export interface Relatorio {
  relatorio: string;
  codigo: number;
  simulacao?: Simulacao | null;
}

async function chamar<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  const resposta = await fetch(caminho, {
    method: metodo,
    headers: corpo === undefined ? undefined : { "Content-Type": "application/json" },
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
  });
  if (!resposta.ok) {
    let detalhe = `${resposta.status} ${resposta.statusText}`;
    try {
      const erro = await resposta.json();
      if (erro && erro.detail) {
        detalhe = typeof erro.detail === "string" ? erro.detail : JSON.stringify(erro.detail);
      }
    } catch {
      // resposta sem JSON: fica o status
    }
    throw new Error(detalhe);
  }
  return (await resposta.json()) as T;
}

export const api = {
  estado: () => chamar<Estado>("GET", "/api/estado"),
  verificar: (escala: Escala) => chamar<Verificacao>("POST", "/api/escala/verificar", escala),
  salvar: (escala: Escala) => chamar<{ pontos: Ponto[] }>("PUT", "/api/escala", escala),
  gerar: (base: Escala | null) => chamar<Geracao>("POST", "/api/escala/gerar", { base }),
  cobertura: (escala: Escala, data: string) =>
    chamar<{ candidatos: Candidato[] }>("POST", "/api/escala/cobertura", { escala, data }),
  ocorrencia: (ocorrencia: Ocorrencia) => chamar<Relatorio>("POST", "/api/ocorrencias", ocorrencia),
};

export const DIAS_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"];

/** Dia da semana de uma data ISO, com 0 = segunda ... 6 = domingo. */
export function diaDaSemana(iso: string): number {
  const [a, m, d] = iso.split("-").map(Number);
  return (new Date(Date.UTC(a, m - 1, d)).getUTCDay() + 6) % 7;
}

export function curta(iso: string): string {
  const [, m, d] = iso.split("-");
  return `${d}/${m}`;
}
