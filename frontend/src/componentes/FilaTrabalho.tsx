// Fila persistente de trabalho em segundo plano (SIS-002, BIB-009): indexação e OCR, com
// documento atual, páginas processadas, pendências, erros e controles de pausa/retomada.
// Não exibe percentuais estimados: só contagens reais de páginas.
import { useEffect, useState } from "react";
import { Pause, Play, RotateCcw, X } from "lucide-react";
import { api, formatarData } from "../api";
import { useEpisteme } from "../contexto";
import { linkDocumento } from "../rotas";
import type { ResumoIndexacao } from "../tipos";
import { Modal } from "./FormularioProjeto";

export interface TarefaOcr {
  id: string; tipo: string; documento_id: string; titulo?: string | null; estado: string; total: number; processadas: number; falhas: number;
  mensagem: string | null; parametros: Record<string, unknown>; paginas: number[]; criado_em: string; atualizado_em: string;
}

const ROTULOS_ESTADO: Record<string, string> = {
  pendente: "aguardando", processando: "em processamento", erro: "falha", cancelado: "interrompido", pausada: "pausada", concluida: "concluída", cancelada: "cancelada",
};

export function FilaTrabalho({ aoFechar }: { aoFechar: () => void }) {
  const { avisarErro } = useEpisteme();
  const [r, setR] = useState<ResumoIndexacao | null>(null);
  const [tarefas, setTarefas] = useState<TarefaOcr[]>([]);
  const carregar = () => {
    api.get<ResumoIndexacao>("/api/indexacao/fila").then(setR).catch(avisarErro);
    api.get<{ tarefas: TarefaOcr[] }>("/api/tarefas").then((x) => setTarefas(x.tarefas)).catch(() => undefined);
  };
  useEffect(() => { carregar(); const t = window.setInterval(carregar, 2000); return () => window.clearInterval(t); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const comando = async (p: Promise<unknown>) => { try { await p; carregar(); } catch (e) { avisarErro(e); } };
  const fila = r?.fila ?? [];
  return (
    <Modal titulo="Trabalho em segundo plano" aoFechar={aoFechar} largo>
      <p className="subtitulo">A interface continua disponível durante o processamento. Pausar mantém o progresso; ao reabrir o programa, a fila continua de onde parou (ou permanece pausada).</p>
      <h3>Indexação de texto</h3>
      {r && (
        <>
          <div className="grupo-botoes">
            <span className="chip">{r.pendentes} aguardando</span>
            <span className="chip">{r.concluidos} concluídos</span>
            {r.erros > 0 && <span className="chip perigo">{r.erros} com falha</span>}
            {r.cancelados > 0 && <span className="chip atencao">{r.cancelados} interrompidos</span>}
            {!!r.variantes_pendentes && <span className="chip" title="Formas alternativas de hifenização indexadas para recuperação">{r.variantes_pendentes} páginas com variantes a completar</span>}
            <span className="cresce" />
            {r.pausado
              ? <button className="botao primario" onClick={() => void comando(api.post("/api/indexacao/continuar"))}><Play aria-hidden size={14} /> Continuar indexação</button>
              : <button className="botao" onClick={() => void comando(api.post("/api/indexacao/pausar"))}><Pause aria-hidden size={14} /> Pausar indexação</button>}
          </div>
          {r.pausado && <div className="aviso atencao">Indexação pausada. Documentos aguardando não ficam pesquisáveis até continuar.</div>}
          {r.atual && (
            <div className="progresso-atual">
              <p>Agora: <a href={linkDocumento(r.atual.documento_id)} title={r.atual.titulo ?? undefined}>{r.atual.titulo ?? r.atual.documento_id}</a> · página {r.atual.paginas_processadas} de {r.atual.total_paginas ?? "?"}
                {r.pendentes > 0 ? ` · depois dele, ${r.pendentes} documento(s) na fila` : ""}</p>
              {r.atual.total_paginas ? <progress max={r.atual.total_paginas} value={r.atual.paginas_processadas} aria-label="Páginas processadas do documento atual" /> : null}
            </div>
          )}
          {fila.length > 0 ? (
            <table className="tabela">
              <thead><tr><th>Documento</th><th>Estado</th><th>Páginas</th><th>Mensagem</th><th /></tr></thead>
              <tbody>{fila.map((f) => (
                <tr key={f.documento_id}>
                  <td><a href={linkDocumento(f.documento_id)}>{f.titulo ?? f.documento_id}</a></td>
                  <td>{ROTULOS_ESTADO[f.estado] ?? f.estado}</td>
                  <td>{f.paginas_processadas}{f.total_paginas ? ` de ${f.total_paginas}` : ""}
                    {f.total_paginas && f.estado === "processando" ? <progress max={f.total_paginas} value={f.paginas_processadas} aria-hidden /> : null}</td>
                  <td>{f.mensagem ?? ""}</td>
                  <td>{(f.estado === "erro" || f.estado === "cancelado") && (
                    <button className="botao discreto" onClick={() => void comando(api.post(`/api/documentos/${f.documento_id}/reindexar`))}><RotateCcw aria-hidden size={13} /> Retomar</button>
                  )}</td>
                </tr>))}
              </tbody>
            </table>
          ) : <p className="subtitulo">Nenhum documento aguardando, em processamento ou com falha.</p>}
        </>
      )}
      <h3>OCR</h3>
      {tarefas.length === 0 ? <p className="subtitulo">Nenhuma tarefa de OCR ativa. O OCR é solicitado por documento, na aba técnica do documento.</p> : (
        <table className="tabela">
          <thead><tr><th>Documento</th><th>Estado</th><th>Páginas</th><th>Falhas</th><th>Atualizada</th><th /></tr></thead>
          <tbody>{tarefas.map((t) => (
            <tr key={t.id}>
              <td><a href={linkDocumento(t.documento_id)}>{t.titulo ?? t.documento_id}</a> <span className="subtitulo">({String(t.parametros.idioma ?? "")})</span></td>
              <td>{ROTULOS_ESTADO[t.estado] ?? t.estado}{t.mensagem ? ` · ${t.mensagem}` : ""}</td>
              <td>{t.processadas} de {t.total}{t.total > 0 && <progress max={t.total} value={t.processadas} aria-hidden />}</td>
              <td>{t.falhas}</td>
              <td>{formatarData(t.atualizado_em)}</td>
              <td className="grupo-botoes">
                {(t.estado === "pendente" || t.estado === "processando") && <button className="botao discreto" onClick={() => void comando(api.post(`/api/tarefas/${t.id}/pausar`))}><Pause aria-hidden size={13} /> Pausar</button>}
                {(t.estado === "pausada" || t.estado === "erro") && <button className="botao discreto" onClick={() => void comando(api.post(`/api/tarefas/${t.id}/retomar`))}><Play aria-hidden size={13} /> Retomar</button>}
                <button className="botao discreto" onClick={() => void comando(api.post(`/api/tarefas/${t.id}/cancelar`))}><X aria-hidden size={13} /> Cancelar</button>
              </td>
            </tr>))}
          </tbody>
        </table>
      )}
    </Modal>
  );
}
