import { useState } from "react";
import type { FormEvent } from "react";
import type { Colaborador, Ocorrencia, Simulacao, TipoOcorrencia } from "./api";
import { DIAS_SEMANA, api, curta } from "./api";

interface Props {
  colaboradores: Colaborador[];
  inicio: string;
  temAlteracoesNaoSalvas: boolean;
  onRegistrado: () => void;
  onSimulado?: (simulacao: Simulacao) => void;
}

const TIPOS: { valor: TipoOcorrencia; rotulo: string }[] = [
  { valor: "afastamento", rotulo: "Atestado ou afastamento" },
  { valor: "ferias", rotulo: "Férias" },
  { valor: "folga-fixa", rotulo: "Folga fixa" },
  { valor: "desligamento", rotulo: "Desligamento" },
  { valor: "carga", rotulo: "Mudança de escala (5x2 ou 4x3)" },
  { valor: "admissao", rotulo: "Admissão (cadastrar colaborador novo)" },
];

const PODE_REMOVER: TipoOcorrencia[] = ["afastamento", "ferias", "folga-fixa", "desligamento"];
const SIGLAS_DIA = ["seg", "ter", "qua", "qui", "sex", "sab", "dom"];

function dataBr(iso: string | null): string {
  if (!iso) return "";
  const [a, m, d] = iso.split("-");
  return `${d}/${m}/${a}`;
}

export function Colaboradores({ colaboradores, inicio, temAlteracoesNaoSalvas, onRegistrado, onSimulado }: Props) {
  const [tipo, setTipo] = useState<TipoOcorrencia>("afastamento");
  const [colaborador, setColaborador] = useState(colaboradores[0]?.id ?? "");
  const [dataInicio, setDataInicio] = useState(inicio);
  const [dataFim, setDataFim] = useState(inicio);
  const [motivo, setMotivo] = useState("atestado médico");
  const [dia, setDia] = useState("seg");
  const [data, setData] = useState(inicio);
  const [valor, setValor] = useState(5);
  const [nome, setNome] = useState("");
  const [cargo, setCargo] = useState("vendedor");
  const [remover, setRemover] = useState(false);
  const [simular, setSimular] = useState(true);
  const [enviando, setEnviando] = useState(false);
  const [relatorio, setRelatorio] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  const precisaColaborador = tipo !== "admissao";
  const usaPeriodo = tipo === "afastamento" || tipo === "ferias";
  const usaData = tipo === "desligamento" || tipo === "admissao";

  async function registrar(evento: FormEvent) {
    evento.preventDefault();
    if (!simular && temAlteracoesNaoSalvas &&
        !window.confirm("A escala tem alterações não salvas, que serão descartadas ao registrar. Continuar?")) {
      return;
    }
    const pedido: Ocorrencia = { tipo, simular };
    if (precisaColaborador) pedido.colaborador = colaborador;
    if (usaPeriodo) {
      pedido.inicio = dataInicio;
      pedido.fim = dataFim;
    }
    if (tipo === "afastamento") pedido.motivo = motivo;
    if (tipo === "folga-fixa") pedido.dia = dia;
    if (usaData && !(tipo === "desligamento" && remover)) pedido.data = data;
    if (tipo === "carga" || tipo === "admissao") pedido.valor = valor;
    if (tipo === "admissao") {
      pedido.nome = nome;
      pedido.cargo = cargo;
    }
    if (PODE_REMOVER.includes(tipo)) pedido.remover = remover;

    setEnviando(true);
    setErro(null);
    setRelatorio(null);
    try {
      const resposta = await api.ocorrencia(pedido);
      setRelatorio(resposta.relatorio);
      if (!simular) onRegistrado();
      else if (resposta.simulacao && onSimulado) onSimulado(resposta.simulacao); // mostra a escala simulada na grade
    } catch (e) {
      setErro(e instanceof Error ? e.message : String(e));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="colaboradores">
      <section aria-labelledby="titulo-equipe">
        <h2 id="titulo-equipe">Equipe da loja</h2>
        <div className="tabela-rolagem">
          <table className="tabela">
            <thead>
              <tr>
                <th scope="col">ID</th>
                <th scope="col">Nome</th>
                <th scope="col">Cargo</th>
                <th scope="col">Escala</th>
                <th scope="col">Admissão</th>
                <th scope="col">Desligamento</th>
                <th scope="col">Folga fixa</th>
                <th scope="col">Ausências no período</th>
                <th scope="col">Anotação do gerente</th>
              </tr>
            </thead>
            <tbody>
              {colaboradores.map((p) => {
                const ausencias = Object.entries(p.indisponivel);
                return (
                  <tr key={p.id}>
                    <td>{p.id}</td>
                    <td>{p.nome}</td>
                    <td>{p.cargo}</td>
                    <td>{p.escala_nome}</td>
                    <td>{dataBr(p.admissao)}</td>
                    <td>{dataBr(p.desligamento)}</td>
                    <td>{p.folgas_fixas.map((d) => DIAS_SEMANA[d]).join(", ")}</td>
                    <td>
                      {ausencias.length
                        ? `${ausencias.length} dia(s): ${curta(ausencias[0][0])} a ${curta(ausencias[ausencias.length - 1][0])}`
                        : ""}
                    </td>
                    <td className="anotacao">{p.anotacao}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section aria-labelledby="titulo-ocorrencia" className="ocorrencia">
        <h2 id="titulo-ocorrencia">Cadastrar colaborador ou registrar ocorrência</h2>
        <p className="ajuda">
          Grava nos dados da loja e ajusta a escala com o mínimo de mudanças. Com "Só simular", mostra o impacto sem
          gravar nada.
        </p>
        <form onSubmit={registrar} className="formulario">
          <label>
            Ocorrência
            <select value={tipo} onChange={(e) => setTipo(e.target.value as TipoOcorrencia)}>
              {TIPOS.map((t) => (
                <option key={t.valor} value={t.valor}>{t.rotulo}</option>
              ))}
            </select>
          </label>

          {precisaColaborador && (
            <label>
              Colaborador
              <select value={colaborador} onChange={(e) => setColaborador(e.target.value)}>
                {colaboradores.map((p) => (
                  <option key={p.id} value={p.id}>{p.nome} ({p.id})</option>
                ))}
              </select>
            </label>
          )}

          {tipo === "admissao" && (
            <>
              <label>
                Nome
                <input value={nome} onChange={(e) => setNome(e.target.value)} required />
              </label>
              <label>
                Cargo
                <input value={cargo} onChange={(e) => setCargo(e.target.value)} />
              </label>
            </>
          )}

          {usaPeriodo && (
            <>
              <label>
                Início
                <input type="date" value={dataInicio} onChange={(e) => setDataInicio(e.target.value)} required />
              </label>
              <label>
                Fim
                <input type="date" value={dataFim} onChange={(e) => setDataFim(e.target.value)} required />
              </label>
            </>
          )}

          {tipo === "afastamento" && (
            <label>
              Motivo
              <input value={motivo} onChange={(e) => setMotivo(e.target.value)} />
            </label>
          )}

          {tipo === "folga-fixa" && (
            <label>
              Dia da semana
              <select value={dia} onChange={(e) => setDia(e.target.value)}>
                {SIGLAS_DIA.map((s, i) => (
                  <option key={s} value={s}>{DIAS_SEMANA[i]}</option>
                ))}
              </select>
            </label>
          )}

          {usaData && !(tipo === "desligamento" && remover) && (
            <label>
              {tipo === "desligamento" ? "Último dia de trabalho" : "Data de admissão"}
              <input type="date" value={data} onChange={(e) => setData(e.target.value)} required />
            </label>
          )}

          {(tipo === "carga" || tipo === "admissao") && (
            <label>
              Escala
              <select value={valor} onChange={(e) => setValor(Number(e.target.value))}>
                <option value={5}>5x2 (5 dias por semana)</option>
                <option value={4}>4x3 (4 dias por semana)</option>
              </select>
            </label>
          )}

          <div className="opcoes">
            {PODE_REMOVER.includes(tipo) && (
              <label className="caixa">
                <input type="checkbox" checked={remover} onChange={(e) => setRemover(e.target.checked)} />
                Remover um registro existente
              </label>
            )}
            <label className="caixa">
              <input type="checkbox" checked={simular} onChange={(e) => setSimular(e.target.checked)} />
              Só simular (não grava nada)
            </label>
          </div>

          <button type="submit" className="botao primario" disabled={enviando}>
            {enviando ? "Registrando…" : simular ? "Simular ocorrência" : "Registrar ocorrência"}
          </button>
        </form>

        {erro && <p className="aviso erro" role="alert">Não registrado: {erro}</p>}
        {relatorio && (
          <div className="relatorio">
            <h3>{simular ? "Resultado da simulação" : "Ocorrência registrada"}</h3>
            <pre>{relatorio}</pre>
          </div>
        )}
      </section>
    </div>
  );
}
