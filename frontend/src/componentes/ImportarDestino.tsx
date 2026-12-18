// BIB-012: destino explícito da importação (padrão: só a biblioteca central), coleção e
// etiqueta opcionais; e vínculo/desvínculo de documentos a projetos em lote, com prévia.
import { useEffect, useState } from "react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import type { Agrupador } from "../tipos";
import { Modal } from "./FormularioProjeto";

export interface DestinoImportacao { projeto_id: string | null; colecao_id: string | null; etiqueta_id: string | null }

export function ImportarDestino({ arquivos, colecoes, etiquetas, aoConfirmar, aoFechar }: {
  arquivos: File[]; colecoes: Agrupador[]; etiquetas: Agrupador[]; aoConfirmar: (d: DestinoImportacao) => void; aoFechar: () => void;
}) {
  const { projetos, projetoAtivoId } = useEpisteme();
  const ativo = projetos.find((p) => p.id === projetoAtivoId);
  const [modo, setModo] = useState<"central" | "ativo" | "outro">("central");
  const [outro, setOutro] = useState("");
  const [colecao, setColecao] = useState("");
  const [etiqueta, setEtiqueta] = useState("");
  const projetoId = modo === "ativo" ? projetoAtivoId : modo === "outro" ? outro || null : null;
  const nomeProjeto = projetos.find((p) => p.id === projetoId)?.titulo;
  return (
    <Modal titulo={`Importar ${arquivos.length} arquivo(s)`} aoFechar={aoFechar}>
      <ul className="lista-compacta">
        {arquivos.slice(0, 6).map((a) => <li key={a.name}>{a.name}</li>)}
        {arquivos.length > 6 && <li>… e mais {arquivos.length - 6}</li>}
      </ul>
      <fieldset className="grupo-radio vertical">
        <legend>Destino</legend>
        <label><input type="radio" checked={modo === "central"} onChange={() => setModo("central")} /> Somente a biblioteca central</label>
        <label><input type="radio" disabled={!ativo} checked={modo === "ativo"} onChange={() => setModo("ativo")} /> Biblioteca central e projeto ativo{ativo ? ` (${ativo.nome_curto ?? ativo.titulo})` : " (nenhum projeto ativo)"}</label>
        <label><input type="radio" disabled={projetos.length === 0} checked={modo === "outro"} onChange={() => setModo("outro")} /> Biblioteca central e outro projeto</label>
        {modo === "outro" && (
          <select className="entrada" value={outro} onChange={(e) => setOutro(e.target.value)} aria-label="Projeto de destino">
            <option value="">Escolha o projeto</option>
            {projetos.map((p) => <option key={p.id} value={p.id}>{p.nome_curto ?? p.titulo}</option>)}
          </select>
        )}
      </fieldset>
      <div className="grade-form">
        <label htmlFor="imp-colecao">Coleção (opcional)</label>
        <select id="imp-colecao" className="entrada" value={colecao} onChange={(e) => setColecao(e.target.value)}>
          <option value="">Nenhuma</option>
          {colecoes.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
        </select>
        <label htmlFor="imp-etiqueta">Etiqueta (opcional)</label>
        <select id="imp-etiqueta" className="entrada" value={etiqueta} onChange={(e) => setEtiqueta(e.target.value)}>
          <option value="">Nenhuma</option>
          {etiquetas.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
        </select>
      </div>
      <div className="aviso informacao">
        Os arquivos irão para a biblioteca central{nomeProjeto ? ` e serão vinculados ao projeto “${nomeProjeto}”` : ", sem vínculo com projeto"}.
        {colecao ? ` Coleção: ${colecoes.find((c) => c.id === colecao)?.nome}.` : ""}{etiqueta ? ` Etiqueta: ${etiquetas.find((c) => c.id === etiqueta)?.nome}.` : ""}
      </div>
      <div className="acoes">
        <button className="botao primario" disabled={modo === "outro" && !outro} onClick={() => aoConfirmar({ projeto_id: projetoId, colecao_id: colecao || null, etiqueta_id: etiqueta || null })}>Importar</button>
        <button className="botao" onClick={aoFechar}>Cancelar</button>
      </div>
    </Modal>
  );
}

interface Previa { acao: string; documentos: number; novos_vinculos?: number; ja_vinculados?: number; vinculos_removidos?: number; nao_vinculados?: number;
  destaques_do_projeto_mantidos?: number; anotacoes_do_projeto_mantidas?: number; fichamentos_do_projeto_mantidos?: number; aviso?: string }

export function VincularProjetoLote({ documentos, acao, aoFechar, aoConcluir }: { documentos: string[]; acao: "adicionar" | "remover"; aoFechar: () => void; aoConcluir: () => void }) {
  const { projetos, projetoAtivoId, avisar, avisarErro, recarregarProjetos } = useEpisteme();
  const [pid, setPid] = useState(projetoAtivoId ?? "");
  const [previa, setPrevia] = useState<Previa | null>(null);
  useEffect(() => {
    setPrevia(null);
    if (!pid) return;
    api.post<Previa>(`/api/projetos/${pid}/documentos/lote`, { documentos, acao, simular: true }).then(setPrevia).catch(avisarErro);
  }, [pid, acao, documentos, avisarErro]);
  const confirmar = async () => {
    try {
      const r = await api.post<Previa>(`/api/projetos/${pid}/documentos/lote`, { documentos, acao, simular: false });
      avisar(acao === "adicionar" ? `${r.novos_vinculos} documento(s) vinculado(s).` : `${r.vinculos_removidos} documento(s) desvinculado(s). Nada foi excluído.`);
      await recarregarProjetos();
      aoConcluir(); aoFechar();
    } catch (e) { avisarErro(e); }
  };
  return (
    <Modal titulo={acao === "adicionar" ? "Vincular a um projeto" : "Desvincular de um projeto"} aoFechar={aoFechar}>
      <select className="entrada" value={pid} onChange={(e) => setPid(e.target.value)} aria-label="Projeto">
        <option value="">Escolha o projeto</option>
        {projetos.map((p) => <option key={p.id} value={p.id}>{p.nome_curto ?? p.titulo}</option>)}
      </select>
      {previa && (
        <div className="aviso informacao" style={{ marginTop: 8 }}>
          {acao === "adicionar"
            ? <>{previa.documentos} selecionado(s): {previa.novos_vinculos} serão vinculados; {previa.ja_vinculados} já estavam no projeto.</>
            : <>{previa.documentos} selecionado(s): {previa.vinculos_removidos} serão desvinculados; {previa.nao_vinculados} não estavam no projeto.
              Ficam mantidos: {previa.destaques_do_projeto_mantidos} destaque(s), {previa.anotacoes_do_projeto_mantidas} anotação(ões) e {previa.fichamentos_do_projeto_mantidos} fichamento(s) do projeto. {previa.aviso}</>}
        </div>
      )}
      <div className="acoes">
        <button className="botao primario" disabled={!previa} onClick={() => void confirmar()}>{acao === "adicionar" ? "Vincular" : "Desvincular"}</button>
        <button className="botao" onClick={aoFechar}>Cancelar</button>
      </div>
    </Modal>
  );
}
