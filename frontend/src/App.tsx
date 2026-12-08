import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Candidato, Cobertura, Colaborador, Escala, Estado, Ponto, Simulacao } from "./api";
import { DIAS_SEMANA, api, curta, diaDaSemana } from "./api";
import { Colaboradores } from "./Colaboradores";
import { Grade } from "./Grade";

const NOMES_TIPO: Record<string, string> = {
  cobertura_minima: "Abaixo do mínimo",
  indisponivel: "Escalado sem poder trabalhar",
  folga_fixa: "Escalado na folga fixa",
  dias_seguidos: "Mais de 5 dias seguidos",
  folgas_semana: "Dias de trabalho na semana",
  domingo_no_mes: "Sem domingo de folga",
  colaborador_desconhecido: "Colaborador fora do cadastro",
};

type Aba = "escala" | "colaboradores";
type Aviso = { tipo: "ok" | "erro"; texto: string } | null;

function copiar(escala: Escala): Escala {
  const trabalham: Record<string, string[]> = {};
  for (const [dia, ids] of Object.entries(escala.trabalham)) trabalham[dia] = [...ids];
  return { ...escala, trabalham };
}

export default function App() {
  const [estado, setEstado] = useState<Estado | null>(null);
  const [escala, setEscala] = useState<Escala | null>(null);
  const [salva, setSalva] = useState<Escala | null>(null); // a escala de saida/escala.json, para destacar o que mudou
  const [simulacao, setSimulacao] = useState<Simulacao | null>(null); // escala de uma ocorrência só simulada
  const [pontos, setPontos] = useState<Ponto[]>([]);
  const [cobertura, setCobertura] = useState<Record<string, Cobertura>>({});
  const [sujo, setSujo] = useState(false);
  const [ocupado, setOcupado] = useState<string | null>(null);
  const [aviso, setAviso] = useState<Aviso>(null);
  const [aba, setAba] = useState<Aba>("escala");
  const [diaSelecionado, setDiaSelecionado] = useState<string | null>(null);
  const [candidatos, setCandidatos] = useState<Candidato[] | null>(null);
  const pedidoVerificacao = useRef(0);

  const verificar = useCallback(async (atual: Escala) => {
    const numero = ++pedidoVerificacao.current;
    try {
      const resultado = await api.verificar(atual);
      if (numero === pedidoVerificacao.current) {
        setPontos(resultado.pontos);
        setCobertura(resultado.cobertura);
      }
    } catch (e) {
      setAviso({ tipo: "erro", texto: `Não foi possível verificar a escala: ${(e as Error).message}` });
    }
  }, []);

  const carregar = useCallback(async () => {
    try {
      const novo = await api.estado();
      setEstado(novo);
      setEscala(novo.escala);
      setSalva(novo.escala);
      setPontos(novo.pontos);
      setSujo(false);
      setDiaSelecionado(null);
      setCandidatos(null);
      await verificar(novo.escala);
    } catch (e) {
      setAviso({
        tipo: "erro",
        texto: `Não foi possível falar com a API (${(e as Error).message}). Ela está rodando na porta 8000?`,
      });
    }
  }, [verificar]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const pontosPorPessoa = useMemo(() => {
    const contagem: Record<string, number> = {};
    for (const p of pontos) if (p.colaborador) contagem[p.colaborador] = (contagem[p.colaborador] ?? 0) + 1;
    return contagem;
  }, [pontos]);

  const nomes = useMemo(() => {
    const mapa: Record<string, string> = {};
    for (const p of estado?.colaboradores ?? []) mapa[p.id] = p.nome;
    return mapa;
  }, [estado]);

  const pedidoCobertura = useRef(0);

  // `base` existe porque, logo depois de alternar uma célula, o estado `escala` ainda é o antigo
  async function escolherDia(dia: string, base: Escala | null = escala) {
    if (!base) return;
    const numero = ++pedidoCobertura.current;
    setDiaSelecionado(dia);
    setCandidatos(null);
    try {
      const resposta = await api.cobertura(base, dia);
      if (numero === pedidoCobertura.current) setCandidatos(resposta.candidatos); // ignora respostas atrasadas
    } catch (e) {
      setAviso({ tipo: "erro", texto: `Não foi possível buscar quem pode cobrir: ${(e as Error).message}` });
    }
  }

  function alternar(colaborador: Colaborador, dia: string) {
    if (!escala) return;
    const nova = copiar(escala);
    const ids = nova.trabalham[dia] ?? [];
    nova.trabalham[dia] = ids.includes(colaborador.id) ? ids.filter((id) => id !== colaborador.id) : [...ids, colaborador.id];
    setEscala(nova);
    setSujo(true);
    setAviso(null);
    void verificar(nova);
    if (diaSelecionado) void escolherDia(diaSelecionado, nova); // atualiza "quem pode cobrir" com a grade nova
  }

  async function gerar(comBase: boolean) {
    if (!escala) return;
    setOcupado(comBase ? "Ajustando a escala…" : "Gerando a escala…");
    setAviso(null);
    try {
      const resultado = await api.gerar(comBase ? escala : null);
      setEscala(resultado.escala);
      setSujo(true);
      setDiaSelecionado(null);
      setCandidatos(null);
      await verificar(resultado.escala);
      setAviso({
        tipo: resultado.completa ? "ok" : "erro",
        texto: `Sugestão pronta: ${resultado.resumo}. Confira e clique em Salvar para gravar.`,
      });
    } catch (e) {
      setAviso({ tipo: "erro", texto: `O gerador falhou: ${(e as Error).message}` });
    } finally {
      setOcupado(null);
    }
  }

  async function salvar() {
    if (!escala) return;
    setOcupado("Salvando…");
    try {
      const resultado = await api.salvar(escala);
      setPontos(resultado.pontos);
      setSalva(copiar(escala));
      setSujo(false);
      setAviso({
        tipo: "ok",
        texto: `Escala salva em saida/escala.json com ${resultado.pontos.length} ponto(s) de atenção.`,
      });
    } catch (e) {
      setAviso({ tipo: "erro", texto: `Não foi possível salvar: ${(e as Error).message}` });
    } finally {
      setOcupado(null);
    }
  }

  if (!estado || !escala) {
    return (
      <main className="pagina">
        <h1 className="titulo">Escala Aurora</h1>
        {aviso ? <p className={`aviso ${aviso.tipo}`} role="alert">{aviso.texto}</p> : <p>Carregando…</p>}
      </main>
    );
  }

  const dias = estado.periodo.dias;

  return (
    <main className="pagina">
      <header className="cabecalho">
        <div>
          <h1 className="titulo">{estado.loja.nome}</h1>
          <p className="subtitulo">
            Loja {estado.loja.id}, escala de {curta(estado.periodo.inicio)} a {curta(estado.periodo.fim)}/
            {estado.periodo.fim.slice(0, 4)}
          </p>
        </div>
        <nav className="abas" aria-label="Seções">
          <button type="button" className="aba" aria-current={aba === "escala" ? "page" : undefined} onClick={() => setAba("escala")}>
            Escala
          </button>
          <button
            type="button"
            className="aba"
            aria-current={aba === "colaboradores" ? "page" : undefined}
            onClick={() => setAba("colaboradores")}
          >
            Colaboradores e ocorrências
          </button>
        </nav>
      </header>

      {aviso && (
        <p className={`aviso ${aviso.tipo}`} role={aviso.tipo === "erro" ? "alert" : "status"}>
          {aviso.texto}
        </p>
      )}

      {aba === "escala" && simulacao ? (
        <>
          <div className="aviso ok" role="status">
            <strong>Simulação: nada foi gravado.</strong> Em lilás, o que mudaria em relação à escala da tela.{" "}
            {simulacao.pontos.length === 0
              ? "A escala simulada não tem pontos de atenção."
              : `A escala simulada tem ${simulacao.pontos.length} ponto(s) de atenção.`}{" "}
            <button type="button" className="botao" onClick={() => setSimulacao(null)}>
              Voltar à escala atual
            </button>
          </div>
          <ul className="legenda" aria-label="Legenda">
            <li><span className="amostra trabalha" /> Trabalha</li>
            <li><span className="amostra folga" /> Folga</li>
            <li><span className="amostra indisp" /> Não pode trabalhar</li>
            <li><span className="amostra trabalha alterada" /> Passaria a trabalhar</li>
            <li><span className="amostra folga alterada" /> Passaria a folgar</li>
          </ul>
          <Grade
            dias={dias}
            colaboradores={simulacao.colaboradores}
            escala={simulacao.escala}
            salva={escala}
            cobertura={simulacao.cobertura}
            pontosPorPessoa={{}}
            diaSelecionado={null}
            onAlternar={() => undefined}
            onEscolherDia={() => undefined}
          />
          {simulacao.pontos.length > 0 && (
            <ul>
              {simulacao.pontos.map((p, i) => (
                <li key={i}>{p.mensagem}</li>
              ))}
            </ul>
          )}
        </>
      ) : aba === "escala" ? (
        <>
          <div className="barra">
            <div className="acoes">
              <button type="button" className="botao" disabled={Boolean(ocupado)} onClick={() => void gerar(false)}>
                Gerar do zero
              </button>
              <button type="button" className="botao" disabled={Boolean(ocupado)} onClick={() => void gerar(true)}>
                Ajustar com mínimo de mudanças
              </button>
              <button type="button" className="botao primario" disabled={Boolean(ocupado) || !sujo} onClick={() => void salvar()}>
                Salvar
              </button>
              <button type="button" className="botao" disabled={Boolean(ocupado) || !sujo} onClick={() => void carregar()}>
                Descartar mudanças
              </button>
            </div>
            <p className="situacao" role="status">
              {ocupado ?? (sujo ? "Alterações não salvas" : "Igual à escala salva")}
            </p>
          </div>

          <ul className="legenda" aria-label="Legenda">
            <li><span className="amostra trabalha" /> Trabalha</li>
            <li><span className="amostra folga" /> Folga</li>
            <li><span className="amostra fixa">F</span> Folga fixa</li>
            <li><span className="amostra indisp" /> Não pode trabalhar (férias, atestado, fora do contrato)</li>
            <li><span className="amostra fixa-escalado" /> Escalado na folga fixa</li>
            <li><span className="amostra indisp-escalado" /> Escalado sem poder trabalhar</li>
            <li><span className="amostra trabalha alterada" /> Trabalho novo, ainda não salvo</li>
            <li><span className="amostra folga alterada" /> Folga nova, ainda não salva</li>
          </ul>

          <Grade
            dias={dias}
            colaboradores={estado.colaboradores}
            escala={escala}
            salva={salva}
            cobertura={cobertura}
            pontosPorPessoa={pontosPorPessoa}
            diaSelecionado={diaSelecionado}
            onAlternar={alternar}
            onEscolherDia={(dia) => void escolherDia(dia)}
          />

          <div className="paineis">
            <section className="painel" aria-labelledby="titulo-pontos">
              <h2 id="titulo-pontos">Pontos de atenção</h2>
              {pontos.length === 0 ? (
                <p className="aviso ok">Nenhum ponto de atenção. A escala cumpre todas as regras.</p>
              ) : (
                <ul className="pontos">
                  {pontos.map((p, i) => (
                    <li key={`${p.tipo}-${p.data}-${p.colaborador}-${i}`}>
                      <span className={`tipo tipo-${p.tipo}`}>{NOMES_TIPO[p.tipo] ?? p.tipo}</span>
                      <span>{p.mensagem}</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="painel" aria-labelledby="titulo-cobrir">
              <h2 id="titulo-cobrir">Quem pode cobrir</h2>
              {!diaSelecionado ? (
                <p className="ajuda">Clique num dia da linha "Na loja / mínimo" para ver quem pode trabalhar nele.</p>
              ) : (
                <>
                  <p className="ajuda">
                    {curta(diaSelecionado)} ({DIAS_SEMANA[diaDaSemana(diaSelecionado)]}):{" "}
                    {cobertura[diaSelecionado]
                      ? `${cobertura[diaSelecionado].presentes} na loja, mínimo ${cobertura[diaSelecionado].minimo}.`
                      : ""}
                  </p>
                  {candidatos === null ? (
                    <p>Buscando…</p>
                  ) : candidatos.length === 0 ? (
                    <p className="aviso erro">Ninguém pode cobrir este dia sem quebrar outra regra.</p>
                  ) : (
                    <ul className="candidatos">
                      {candidatos.map((c) => (
                        <li key={c.colaborador}>
                          <strong>{nomes[c.colaborador] ?? c.nome}</strong>
                          <span>{c.mensagem}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </>
              )}
            </section>
          </div>
        </>
      ) : (
        <Colaboradores
          colaboradores={estado.colaboradores}
          inicio={estado.periodo.inicio}
          temAlteracoesNaoSalvas={sujo}
          onRegistrado={() => void carregar()}
          onSimulado={(s) => {
            setSimulacao(s);
            setAba("escala");
          }}
        />
      )}
    </main>
  );
}
