import { useCallback, useEffect, useState } from "react";
import { Cpu, Pause, Play, Square } from "lucide-react";
import { api, formatarTamanho } from "../api";
import { useEpisteme } from "../contexto";
import type { Agrupador } from "../tipos";
import { useDocumentosResumo } from "./SeletorFonte";

interface Perfil { rotulo: string; threads: number; lote: number; pausa_lote_s: number; descricao: string }
interface EstadoSemantica {
  configuracao: { ativa: boolean; modelo: string | null; perfil: string; descarregar_minutos: number; permitir_simultaneo: boolean };
  dependencias: boolean; motivo_dependencias: string | null; disponivel: boolean; motivo: string | null;
  modelo: { id: string; nome: string; repositorio: string; revisao: string; licenca: string; dimensao: number; max_tokens: number } | null;
  modelos_instalados: { id: string; nome: string }[]; perfis: Record<string, Perfil>; modelo_carregado: boolean;
  atual: { documento_id: string; segmentos_total: number; segmentos_gravados: number } | null; aguardando: string | null; pausado: boolean;
  indice: { documentos: Record<string, number>; segmentos_ativos: number; segmentos_inativos: number; fila: number; bytes_vetores: number;
    bytes_metadados: number; bytes_por_segmento: number | null; compativel: boolean } | null;
  erros?: { documento_id: string; erro: string }[]; erro_indice?: string; documentos_biblioteca: number; requisitos: Record<string, string>;
  falha_modelo?: string | null; processo_modelo?: number | null;
  autoverificacao?: { executada: boolean; motivo?: string; cosseno_minimo?: number; limiar?: number; aprovada?: boolean } | null;
  selecao_modelo: {
    situacao: "sem_dependencias" | "nenhum_instalado" | "instalacao_incompleta" | "nao_selecionado" | "selecionado_ausente" | "pronto";
    mensagem: string | null; selecionado: string | null; a_usar: string | null; por_variavel_de_ambiente: boolean;
    instalados: { id: string; nome: string; completo: boolean; problemas: string[] }[];
  };
}

const ESPERA: Record<string, string> = { inativa: "busca semântica desativada", pausada: "pausada pelo pesquisador" };

/** Configurações → Desempenho e busca semântica (006-C, §12). Nada aqui baixa modelos. */
export function DesempenhoSemantica() {
  const { avisar, avisarErro, confirmar, projetos, projetoAtivoId } = useEpisteme();
  const [e, setE] = useState<EstadoSemantica | null>(null);
  const [tipo, setTipo] = useState<"biblioteca" | "projeto" | "colecao" | "documentos">("projeto");
  const [alvo, setAlvo] = useState<string[]>([]);
  const [colecoes, setColecoes] = useState<Agrupador[]>([]);
  const [filtro, setFiltro] = useState("");
  const docs = useDocumentosResumo();
  const carregar = useCallback(() => api.get<EstadoSemantica>("/api/semantica").then(setE).catch(avisarErro), [avisarErro]);
  useEffect(() => { void carregar(); api.get<Agrupador[]>("/api/colecoes").then(setColecoes).catch(() => undefined); }, [carregar]);
  const trabalhando = !!(e && (e.atual || (e.indice?.fila ?? 0) > 0));
  useEffect(() => {
    if (!trabalhando) return;
    const t = setInterval(() => { void carregar(); }, 2000);
    return () => clearInterval(t);
  }, [trabalhando, carregar]);
  useEffect(() => { setAlvo(tipo === "projeto" && projetoAtivoId ? [projetoAtivoId] : []); }, [tipo, projetoAtivoId]);

  const mudar = async (dados: Partial<EstadoSemantica["configuracao"]>) => {
    try { setE(await api.put<EstadoSemantica>("/api/semantica/configuracao", dados)); } catch (err) { avisarErro(err); }
  };
  const acao = async (caminho: string, msg?: string) => {
    try { setE(await api.post<EstadoSemantica>(`/api/semantica/${caminho}`)); if (msg) avisar(msg); } catch (err) { avisarErro(err); }
  };
  const indexar = async () => {
    try {
      const r = await api.post<EstadoSemantica & { enfileirados: number }>("/api/semantica/indexar", { tipo, ids: alvo });
      setE(r);
      avisar(`${r.enfileirados} documento(s) pedidos. Os que já estavam indexados com o mesmo texto não são reprocessados.`);
    } catch (err) { avisarErro(err); }
  };
  const reconstruir = async () => {
    if (!await confirmar({ titulo: "Apagar o índice semântico?", mensagem: "Apaga só os vetores (camada de recuperação). Documentos, textos, fichamentos, matrizes, investigações e execuções históricas não são tocados. Depois será preciso indexar de novo.", rotuloConfirmar: "Apagar índice" })) return;
    await acao("reconstruir", "Índice semântico apagado.");
  };
  if (!e) return null;
  const c = e.configuracao;
  const ix = e.indice;
  const concl = ix?.documentos.concluido ?? 0;
  const sel = e.selecao_modelo;
  const completos = sel.instalados.filter((m) => m.completo);
  const aUsar = sel.a_usar ? sel.instalados.find((m) => m.id === sel.a_usar) : undefined;
  const docsFiltrados = docs.filter((d) => alvo.includes(d.id) || (filtro.trim() && d.nome.toLowerCase().includes(filtro.toLowerCase()))).slice(0, 30);
  const alternar = (id: string) => setAlvo((a) => a.includes(id) ? a.filter((x) => x !== id) : [...a, id]);

  return (
    <section className="cartao secao" aria-label="Desempenho e busca semântica">
      <h2><Cpu aria-hidden size={18} /> Desempenho e busca semântica</h2>
      <p className="subtitulo">
        Recurso opcional e local: um modelo de embeddings roda na CPU deste computador, sem internet e sem GPU, e encontra trechos
        próximos da consulta mesmo com outras palavras ou em outro idioma. Complementa a busca lexical, que continua igual e sempre
        disponível. Proximidade não é prova, causalidade, qualidade metodológica nem grau de confiança.
      </p>
      <dl className="propriedades grade-propriedades">
        <dt>Situação</dt><dd>{e.disponivel ? "disponível na Busca no conteúdo e nas estratégias de investigação" : `indisponível (${e.motivo})`}</dd>
        <dt>Dependências opcionais</dt><dd>{e.dependencias ? "instaladas" : `não instaladas (${e.motivo_dependencias})`}</dd>
        <dt>Modelos instalados</dt><dd>{completos.length === 0 ? (sel.instalados.length ? "nenhum completo" : "nenhum") : completos.map((m) => m.nome).join("; ")}</dd>
        <dt>Modelo em uso</dt><dd>{e.modelo
          ? <>{e.modelo.nome} — <span className="mono">{e.modelo.repositorio}</span>, revisão <span className="mono">{e.modelo.revisao.slice(0, 12)}</span>, licença {e.modelo.licenca}, {e.modelo.dimensao} dimensões{sel.por_variavel_de_ambiente ? " (indicado pela variável EPISTEME_MODELO_SEMANTICO)" : ""}</>
          : aUsar ? `${aUsar.nome} (será usado ao ativar)` : "nenhum selecionado"}</dd>
        <dt>Modelo na memória</dt><dd>{e.modelo_carregado ? `carregado em processo auxiliar${e.processo_modelo ? ` (nº ${e.processo_modelo})` : ""}; ao liberar, a memória volta ao sistema` : "não carregado (é carregado no primeiro uso)"}</dd>
        {e.autoverificacao && <><dt>Verificação neste processador</dt><dd>{e.autoverificacao.executada
          ? `${e.autoverificacao.aprovada ? "aprovada" : "reprovada"}: vetores de frases de teste comparados com a referência de precisão completa (cosseno mínimo ${e.autoverificacao.cosseno_minimo}, limiar ${e.autoverificacao.limiar}). Verificação técnica do funcionamento, não de qualidade científica.`
          : `não executada (${e.autoverificacao.motivo})`}</dd></>}
      </dl>
      {(sel.situacao === "nenhum_instalado" || sel.situacao === "sem_dependencias") && (
        <div className="aviso informacao secao-compacta" role="note">
          O Episteme não baixa modelos sozinho. Para ativar, siga o procedimento “Busca semântica local (opcional)” do README
          (<span className="mono">scripts\ativar-semantica.cmd</span>): ele mostra procedência, licença, revisão e tamanho e confere o SHA-256 de cada arquivo.
        </div>
      )}
      {(sel.situacao === "instalacao_incompleta" || sel.situacao === "selecionado_ausente" || sel.situacao === "nao_selecionado") && (
        <div className={`aviso ${sel.situacao === "nao_selecionado" ? "informacao" : "atencao"} secao-compacta`} role="note">
          {sel.situacao === "instalacao_incompleta" && <>Instalação do modelo incompleta: {sel.mensagem}. Nada foi apagado; execute de novo <span className="mono">scripts\ativar-semantica.cmd</span>.</>}
          {sel.situacao === "selecionado_ausente" && <>O modelo escolhido antes não está mais instalado. Escolha um dos modelos instalados abaixo.</>}
          {sel.situacao === "nao_selecionado" && <>Há mais de um modelo instalado. Escolha qual usar antes de ativar.</>}
        </div>
      )}
      {e.falha_modelo && (
        <div className="aviso erro secao-compacta" role="alert">
          Falha do modelo semântico (compatibilidade ou execução): {e.falha_modelo}. Nenhum documento foi marcado com erro; a fila foi mantida. A busca lexical e o restante do Episteme continuam funcionando.
          {" "}<button className="botao pequeno" onClick={() => void acao("retomar", "Nova tentativa solicitada.")}>Tentar novamente</button>
        </div>
      )}
      {completos.length > 1 && !sel.por_variavel_de_ambiente && (
        <label className="campo secao-compacta campo-limitado"><span>Modelo em uso (variantes instaladas)</span>
          <select className="entrada" aria-label="Modelo em uso" value={c.modelo ?? ""} onChange={(ev) => ev.target.value && void mudar({ modelo: ev.target.value })}>
            {!c.modelo && <option value="">Escolha o modelo</option>}
            {completos.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}
          </select>
          <span className="subtitulo">Cada modelo tem índice próprio: trocar de modelo exige indexar de novo; o índice do outro modelo é mantido.</span>
        </label>
      )}
      <div className="grupo-botoes secao-compacta">
        <label className="caixa"><input type="checkbox" checked={c.ativa} disabled={!c.ativa && sel.situacao !== "pronto"} onChange={(ev) => void mudar({ ativa: ev.target.checked })} /> Busca semântica ativada</label>
        {e.modelo_carregado && <button className="botao pequeno" onClick={() => void acao("descarregar", "Modelo retirado da memória.")}>Liberar memória agora</button>}
      </div>
      {c.ativa && e.modelo && concl === 0 && !trabalhando && (
        <p className="aviso informacao" role="note">Busca semântica ativada, mas o índice ainda está vazio: escolha um escopo abaixo e peça a indexação. Comece com poucos documentos.</p>
      )}

      <h3 className="secao-compacta">Perfil de desempenho</h3>
      <div className="opcoes-perfil" role="radiogroup" aria-label="Perfil de desempenho">
        {Object.entries(e.perfis).map(([k, p]) => (
          <label key={k} className={`opcao-perfil${c.perfil === k ? " marcada" : ""}`}>
            <input type="radio" name="perfil-desempenho" checked={c.perfil === k} onChange={() => void mudar({ perfil: k })} />
            <span><strong>{p.rotulo}</strong><span className="subtitulo">{p.descricao}</span></span>
          </label>
        ))}
      </div>
      <details className="secao-compacta">
        <summary>Opções avançadas</summary>
        <label className="campo-em-linha"><span>Liberar o modelo da memória após</span>
          <input className="entrada numero-curto" inputMode="numeric" aria-label="Minutos sem uso para liberar o modelo" value={c.descarregar_minutos}
            onChange={(ev) => void mudar({ descarregar_minutos: Number(ev.target.value.replace(/\D/g, "") || 0) })} />
          <span>minutos sem uso (0 = nunca)</span></label>
        <label className="caixa"><input type="checkbox" checked={c.permitir_simultaneo} onChange={(ev) => void mudar({ permitir_simultaneo: ev.target.checked })} /> Permitir indexação semântica junto com OCR ou indexação de texto (não recomendado)</label>
        <p className="subtitulo">Requisitos: {Object.values(e.requisitos).join("; ")}.</p>
      </details>

      {c.ativa && e.modelo && (
        <>
          <h3 className="secao-compacta">Indexação semântica</h3>
          <div className="indicadores" role="group" aria-label="Estado do índice semântico">
            <div><span className="valor">{concl} / {e.documentos_biblioteca}</span><span className="rotulo">documentos indexados (cobertura da biblioteca)</span></div>
            <div><span className="valor">{ix?.segmentos_ativos ?? 0}</span><span className="rotulo">trechos no índice</span></div>
            <div><span className="valor">{ix ? formatarTamanho(ix.bytes_vetores + ix.bytes_metadados) : "—"}</span><span className="rotulo">em disco{ix?.bytes_por_segmento ? ` (${ix.bytes_por_segmento} bytes/trecho)` : ""}</span></div>
            <div><span className="valor">{ix?.fila ?? 0}</span><span className="rotulo">na fila{e.pausado ? " (pausada)" : ""}</span></div>
          </div>
          <p className="subtitulo">A indexação não começa sozinha: escolha o escopo e peça. Ela cede a vez às suas ações e, por padrão, espera o OCR e a indexação de texto.</p>
          {ix && !ix.compativel && <div className="aviso atencao" role="alert">A segmentação do índice é de outra versão. Apague e reconstrua o índice.</div>}
          <div className="grupo-radio quebra-linha" role="radiogroup" aria-label="Escopo da indexação semântica">
            <label className="caixa"><input type="radio" checked={tipo === "projeto"} onChange={() => setTipo("projeto")} /> Projeto</label>
            <label className="caixa"><input type="radio" checked={tipo === "colecao"} onChange={() => setTipo("colecao")} /> Coleções</label>
            <label className="caixa"><input type="radio" checked={tipo === "documentos"} onChange={() => setTipo("documentos")} /> Documentos selecionados</label>
            <label className="caixa"><input type="radio" checked={tipo === "biblioteca"} onChange={() => setTipo("biblioteca")} /> Biblioteca inteira</label>
          </div>
          {tipo === "projeto" && <select className="entrada campo-limitado" aria-label="Projeto a indexar" value={alvo[0] ?? ""} onChange={(ev) => setAlvo(ev.target.value ? [ev.target.value] : [])}>
            <option value="">Escolha o projeto</option>
            {projetos.map((p) => <option key={p.id} value={p.id}>{p.titulo}</option>)}
          </select>}
          {tipo === "colecao" && <div className="linha-chips">{colecoes.map((k) => <button key={k.id} type="button" className={`chip alternavel${alvo.includes(k.id) ? " marcado" : ""}`} aria-pressed={alvo.includes(k.id)} onClick={() => alternar(k.id)}>{k.nome}</button>)}</div>}
          {tipo === "documentos" && <div>
            <input aria-label="Procurar documento para indexar" placeholder="Procurar documento pelo título" value={filtro} onChange={(ev) => setFiltro(ev.target.value)} />
            <ul className="lista-compacta" style={{ listStyle: "none", paddingLeft: 0 }}>
              {docsFiltrados.map((d) => <li key={d.id}><label className="caixa"><input type="checkbox" checked={alvo.includes(d.id)} onChange={() => alternar(d.id)} /> {d.nome}</label></li>)}
            </ul>
          </div>}
          <div className="grupo-botoes secao-compacta">
            <button className="botao primario" disabled={tipo !== "biblioteca" && alvo.length === 0} onClick={() => void indexar()}>Indexar escopo escolhido</button>
            {e.pausado
              ? <button className="botao" onClick={() => void acao("retomar")}><Play aria-hidden size={14} /> Retomar</button>
              : <button className="botao" disabled={!trabalhando} onClick={() => void acao("pausar")}><Pause aria-hidden size={14} /> Pausar</button>}
            <button className="botao" disabled={!ix?.fila} onClick={() => void acao("cancelar", "Fila esvaziada. O que já foi indexado permanece.")}><Square aria-hidden size={14} /> Cancelar fila</button>
            <button className="botao discreto" onClick={() => void reconstruir()}>Apagar e reconstruir índice</button>
          </div>
          {(trabalhando || e.pausado) && (
            <div className="resumo-destino" role="status">
              {ix?.fila ?? 0} documento(s) na fila.
              {e.atual && ` Em andamento: ${e.atual.segmentos_gravados} de ${e.atual.segmentos_total} trecho(s) do documento atual.`}
              {e.aguardando && ` Aguardando: ${ESPERA[e.aguardando] ?? e.aguardando}.`}
              {e.atual && e.atual.segmentos_total > 0 && <progress max={e.atual.segmentos_total} value={e.atual.segmentos_gravados} style={{ width: "100%" }} />}
            </div>
          )}
          {ix && Object.keys(ix.documentos).length > 0 && <p className="subtitulo">Por estado: {Object.entries(ix.documentos).map(([k, n]) => `${k}: ${n}`).join(" · ")}.</p>}
          {e.erros && e.erros.length > 0 && <div className="aviso erro" role="alert">{e.erros.length} documento(s) com erro na indexação semântica (os demais seguem): {e.erros.slice(0, 5).map((x) => x.erro).join("; ")}</div>}
        </>
      )}
    </section>
  );
}
