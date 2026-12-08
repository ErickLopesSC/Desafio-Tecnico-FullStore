import type { Cobertura, Colaborador, Escala } from "./api";
import { DIAS_SEMANA, curta, diaDaSemana } from "./api";

interface Props {
  dias: string[];
  colaboradores: Colaborador[];
  escala: Escala;
  salva: Escala | null; // escala salva: as células diferentes dela aparecem destacadas
  cobertura: Record<string, Cobertura>;
  pontosPorPessoa: Record<string, number>;
  diaSelecionado: string | null;
  onAlternar: (colaborador: Colaborador, dia: string) => void;
  onEscolherDia: (dia: string) => void;
}

function trabalha(escala: Escala, id: string, dia: string): boolean {
  return (escala.trabalham[dia] ?? []).includes(id);
}

export function Grade(props: Props) {
  const { dias, colaboradores, escala, cobertura, pontosPorPessoa, diaSelecionado } = props;

  return (
    <div className="grade-rolagem">
      <table className="grade">
        <caption className="sr-only">
          Escala: uma linha por colaborador, uma coluna por dia. Clique numa célula para alternar entre trabalho e folga.
        </caption>
        <thead>
          <tr>
            <th scope="col" className="col-nome">Colaborador</th>
            {dias.map((dia) => {
              const semana = diaDaSemana(dia);
              return (
                <th
                  key={dia}
                  scope="col"
                  className={`col-dia${semana === 6 ? " domingo" : ""}${semana === 0 ? " inicio-semana" : ""}`}
                >
                  <span className="dia-num">{dia.slice(8)}</span>
                  <span className="dia-sigla">{DIAS_SEMANA[semana]}</span>
                </th>
              );
            })}
            <th scope="col" className="col-total">Dias</th>
          </tr>
        </thead>
        <tbody>
          {colaboradores.map((p) => {
            let total = 0;
            return (
              <tr key={p.id}>
                <th scope="row" className="col-nome">
                  <span className="nome">{p.nome}</span>
                  <span className="meta">
                    {p.id}, {p.escala_nome}
                    {pontosPorPessoa[p.id] ? (
                      <span className="selo-alerta" title="Pontos de atenção desta pessoa">
                        {pontosPorPessoa[p.id]}
                      </span>
                    ) : null}
                  </span>
                </th>
                {dias.map((dia) => {
                  const semana = diaDaSemana(dia);
                  const escalado = trabalha(escala, p.id, dia);
                  const motivo = p.indisponivel[dia];
                  const fixa = p.folgas_fixas.includes(semana);
                  if (escalado && !motivo) total += 1;
                  let estado = "folga";
                  let descricao = "folga";
                  if (motivo && escalado) {
                    estado = "indisp-escalado";
                    descricao = `escalado, mas indisponível (${motivo})`;
                  } else if (motivo) {
                    estado = "indisp";
                    descricao = `indisponível (${motivo})`;
                  } else if (fixa && escalado) {
                    estado = "fixa-escalado";
                    descricao = "escalado na folga fixa";
                  } else if (escalado) {
                    estado = "trabalha";
                    descricao = "trabalha";
                  } else if (fixa) {
                    estado = "fixa";
                    descricao = "folga fixa";
                  }
                  const alterada = props.salva !== null && trabalha(props.salva, p.id, dia) !== escalado;
                  if (alterada) descricao += escalado ? " (trabalho novo, não salvo)" : " (folga nova, não salva)";
                  const bloqueado = Boolean(motivo) && !escalado;
                  return (
                    <td
                      key={dia}
                      className={`${semana === 6 ? "domingo" : ""}${semana === 0 ? " inicio-semana" : ""}`}
                    >
                      <button
                        type="button"
                        className={`celula ${estado}${alterada ? " alterada" : ""}`}
                        aria-pressed={escalado}
                        aria-label={`${p.nome}, ${curta(dia)} (${DIAS_SEMANA[semana]}): ${descricao}`}
                        title={`${curta(dia)}: ${descricao}`}
                        disabled={bloqueado}
                        onClick={() => props.onAlternar(p, dia)}
                      >
                        {fixa && !motivo ? <span aria-hidden="true">F</span> : null}
                      </button>
                    </td>
                  );
                })}
                <td className="col-total">{total}</td>
              </tr>
            );
          })}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row" className="col-nome">
              <span className="nome">Na loja / mínimo</span>
              <span className="meta">clique num dia para ver quem pode cobrir</span>
            </th>
            {dias.map((dia) => {
              const c = cobertura[dia];
              const semana = diaDaSemana(dia);
              const abaixo = c ? c.presentes < c.minimo : false;
              return (
                <td key={dia} className={`${semana === 6 ? "domingo" : ""}${semana === 0 ? " inicio-semana" : ""}`}>
                  <button
                    type="button"
                    className={`cobertura${abaixo ? " abaixo" : ""}${diaSelecionado === dia ? " selecionado" : ""}`}
                    onClick={() => props.onEscolherDia(dia)}
                    aria-label={
                      c
                        ? `${curta(dia)}: ${c.presentes} na loja, mínimo ${c.minimo}${abaixo ? ", abaixo do mínimo" : ""}. Ver quem pode cobrir`
                        : `${curta(dia)}: ver quem pode cobrir`
                    }
                  >
                    {c ? (
                      <>
                        <span className="presentes">{c.presentes}</span>
                        <span className="minimo">{c.minimo}</span>
                      </>
                    ) : (
                      "…"
                    )}
                  </button>
                </td>
              );
            })}
            <td className="col-total" />
          </tr>
        </tfoot>
      </table>
    </div>
  );
}
