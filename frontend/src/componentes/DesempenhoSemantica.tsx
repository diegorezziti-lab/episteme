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
      <dl className="propriedades">
        <dt>Situação</dt><dd>{e.disponivel ? "disponível na Busca no conteúdo e nas estratégias de investigação" : `indisponível (${e.motivo})`}</dd>
        <dt>Dependências opcionais</dt><dd>{e.dependencias ? "instaladas" : `não instaladas (${e.motivo_dependencias})`}</dd>
        <dt>Modelo</dt><dd>{e.modelo ? <>{e.modelo.nome} — <span className="mono">{e.modelo.repositorio}</span>, revisão <span className="mono">{e.modelo.revisao.slice(0, 12)}</span>, licença {e.modelo.licenca}, {e.modelo.dimensao} dimensões</> : "nenhum instalado"}</dd>
        <dt>Modelo na memória</dt><dd>{e.modelo_carregado ? `carregado em processo auxiliar${e.processo_modelo ? ` (nº ${e.processo_modelo})` : ""}; ao liberar, a memória volta ao sistema` : "não carregado"}</dd>
        {e.autoverificacao && <><dt>Verificação neste processador</dt><dd>{e.autoverificacao.executada
          ? `${e.autoverificacao.aprovada ? "aprovada" : "reprovada"}: vetores de frases de teste comparados com a referência de precisão completa (cosseno mínimo ${e.autoverificacao.cosseno_minimo}, limiar ${e.autoverificacao.limiar}). Verificação técnica do funcionamento, não de qualidade científica.`
          : `não executada (${e.autoverificacao.motivo})`}</dd></>}
        <dt>Requisitos</dt><dd>{Object.values(e.requisitos).join("; ")}.</dd>
      </dl>
      {!e.modelo && (
        <div className="aviso informacao secao-compacta" role="note">
          O Episteme não baixa modelos sozinho. Para ativar, siga o procedimento “Busca semântica local (opcional)” do README:
          instalar as dependências opcionais e o modelo com o comando indicado, que mostra procedência, licença, revisão e tamanho e confere o SHA-256 de cada arquivo.
        </div>
      )}
      {e.falha_modelo && (
        <div className="aviso erro secao-compacta" role="alert">
          Falha do modelo semântico: {e.falha_modelo}. Nenhum documento foi marcado com erro; a fila foi mantida. A busca lexical e o restante do Episteme continuam funcionando.
          {" "}<button className="botao pequeno" onClick={() => void acao("retomar", "Nova tentativa solicitada.")}>Tentar novamente</button>
        </div>
      )}
      {e.modelos_instalados.length > 1 && (
        <label className="campo secao-compacta"><span>Modelo em uso (variantes instaladas)</span>
          <select className="entrada" aria-label="Modelo em uso" value={c.modelo ?? ""} onChange={(ev) => void mudar({ modelo: ev.target.value })}>
            {e.modelos_instalados.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}
          </select>
          <span className="subtitulo">Cada modelo tem índice próprio: trocar de modelo exige indexar de novo; o índice do outro modelo é mantido.</span>
        </label>
      )}
      <div className="grupo-botoes secao-compacta">
        <label className="caixa"><input type="checkbox" checked={c.ativa} disabled={!e.modelo && !c.ativa} onChange={(ev) => void mudar({ ativa: ev.target.checked })} /> Busca semântica ativada</label>
        {e.modelo_carregado && <button className="botao pequeno" onClick={() => void acao("descarregar", "Modelo retirado da memória.")}>Liberar memória agora</button>}
      </div>

      <h3 className="secao-compacta">Perfil de desempenho</h3>
      <div className="grupo-radio" role="radiogroup" aria-label="Perfil de desempenho">
        {Object.entries(e.perfis).map(([k, p]) => (
          <label key={k} className="caixa"><input type="radio" checked={c.perfil === k} onChange={() => void mudar({ perfil: k })} /> <strong>{p.rotulo}</strong> — {p.descricao}</label>
        ))}
      </div>
      <div className="linha-campos secao-compacta">
        <label className="campo estreito"><span>Liberar o modelo da memória após (minutos sem uso; 0 = nunca)</span>
          <input inputMode="numeric" value={c.descarregar_minutos} onChange={(ev) => void mudar({ descarregar_minutos: Number(ev.target.value.replace(/\D/g, "") || 0) })} /></label>
        <label className="caixa"><input type="checkbox" checked={c.permitir_simultaneo} onChange={(ev) => void mudar({ permitir_simultaneo: ev.target.checked })} /> Permitir indexação semântica junto com OCR ou indexação de texto (não recomendado)</label>
      </div>

      {c.ativa && e.modelo && (
        <>
          <h3 className="secao-compacta">Indexação semântica</h3>
          <p className="subtitulo">
            {concl} de {e.documentos_biblioteca} documento(s) da biblioteca indexados semanticamente
            {ix ? ` · ${ix.segmentos_ativos} trecho(s) · ${formatarTamanho(ix.bytes_vetores + ix.bytes_metadados)} em disco${ix.bytes_por_segmento ? ` (${ix.bytes_por_segmento} bytes por trecho)` : ""}` : ""}.
            {" "}A indexação não começa sozinha: escolha o escopo e peça. Ela cede a vez às suas ações e, por padrão, espera o OCR e a indexação de texto.
          </p>
          {ix && !ix.compativel && <div className="aviso atencao" role="alert">A segmentação do índice é de outra versão. Apague e reconstrua o índice.</div>}
          <div className="grupo-radio" role="radiogroup" aria-label="Escopo da indexação semântica">
            <label className="caixa"><input type="radio" checked={tipo === "projeto"} onChange={() => setTipo("projeto")} /> Projeto</label>
            <label className="caixa"><input type="radio" checked={tipo === "colecao"} onChange={() => setTipo("colecao")} /> Coleções</label>
            <label className="caixa"><input type="radio" checked={tipo === "documentos"} onChange={() => setTipo("documentos")} /> Documentos selecionados</label>
            <label className="caixa"><input type="radio" checked={tipo === "biblioteca"} onChange={() => setTipo("biblioteca")} /> Biblioteca inteira</label>
          </div>
          {tipo === "projeto" && <select className="entrada" aria-label="Projeto a indexar" value={alvo[0] ?? ""} onChange={(ev) => setAlvo(ev.target.value ? [ev.target.value] : [])}>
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
