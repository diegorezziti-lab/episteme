// Etiquetas (BIB-004/005): gerenciamento (pesquisa, cores, renomear, unificar com prévia) e
// campo de atribuição com autocompletar e criação sem sair do fluxo.
import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Merge, Plus, Trash2, X } from "lucide-react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import type { Agrupador } from "../tipos";
import { Modal } from "./FormularioProjeto";

export const CORES_ETIQUETA: Record<string, string> = {
  bronze: "Bronze", azul: "Azul", verde: "Verde", vermelho: "Vermelho", roxo: "Roxo", cinza: "Cinza",
  laranja: "Laranja", turquesa: "Turquesa", rosa: "Rosa", oliva: "Oliva",
};

const comparar = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("pt-BR").trim();

/** Campo com autocompletar: escolhe etiquetas existentes ou cria uma nova pelo nome digitado. */
export function SeletorEtiquetas({ etiquetas, selecionadas, aoAdicionar, aoRemover, rotulo = "Adicionar etiqueta" }: {
  etiquetas: Agrupador[]; selecionadas: string[]; aoAdicionar: (id: string) => Promise<void> | void;
  aoRemover?: (id: string) => Promise<void> | void; rotulo?: string;
}) {
  const { avisarErro } = useEpisteme();
  const [texto, setTexto] = useState("");
  const [aberto, setAberto] = useState(false);
  const [ativo, setAtivo] = useState(0);
  const entrada = useRef<HTMLInputElement>(null);
  const t = comparar(texto);
  const opcoes = useMemo(
    () => etiquetas.filter((e) => !selecionadas.includes(e.id) && (!t || comparar(e.nome).includes(t))).slice(0, 12),
    [etiquetas, selecionadas, t],
  );
  const exata = etiquetas.find((e) => comparar(e.nome) === t);
  const podeCriar = t.length > 0 && !exata;
  const total = opcoes.length + (podeCriar ? 1 : 0);

  const escolher = async (i: number) => {
    try {
      if (i < opcoes.length) await aoAdicionar(opcoes[i].id);
      else if (podeCriar) {
        const nova = await api.post<Agrupador>("/api/etiquetas", { nome: texto.trim(), cor: "bronze" });
        window.dispatchEvent(new Event("episteme:agrupadores"));
        await aoAdicionar(nova.id);
      }
      setTexto(""); setAtivo(0);
      entrada.current?.focus();
    } catch (e) { avisarErro(e); }
  };

  const tecla = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setAberto(true); setAtivo((a) => Math.min(total - 1, a + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setAtivo((a) => Math.max(0, a - 1)); }
    else if (e.key === "Enter") { e.preventDefault(); if (total) void escolher(Math.min(ativo, total - 1)); else if (exata && !selecionadas.includes(exata.id)) void escolher(0); }
    else if (e.key === "Escape") setAberto(false);
  };

  return (
    <div className="seletor-etiquetas">
      {aoRemover && selecionadas.length > 0 && (
        <div className="linha-chips">
          {selecionadas.map((id) => {
            const e = etiquetas.find((x) => x.id === id);
            if (!e) return null;
            return (
              <span key={id} className={`chip etiqueta-${e.cor}`}>
                {e.nome}
                <button className="botao-icone" aria-label={`Remover etiqueta ${e.nome}`} onClick={() => void aoRemover(id)}><X aria-hidden size={11} /></button>
              </span>
            );
          })}
        </div>
      )}
      <div className="combobox">
        <input ref={entrada} type="text" role="combobox" aria-expanded={aberto && total > 0} aria-controls="opcoes-etiquetas"
          aria-autocomplete="list" aria-label={rotulo} placeholder={`${rotulo} (digite para pesquisar ou criar)`}
          value={texto} onChange={(e) => { setTexto(e.target.value); setAberto(true); setAtivo(0); }}
          onFocus={() => setAberto(true)} onBlur={() => window.setTimeout(() => setAberto(false), 150)} onKeyDown={tecla} />
        {aberto && total > 0 && (
          <ul id="opcoes-etiquetas" role="listbox" className="lista-opcoes">
            {opcoes.map((e, i) => (
              <li key={e.id} role="option" aria-selected={i === ativo} className={i === ativo ? "ativo" : ""}
                onMouseDown={(ev) => { ev.preventDefault(); void escolher(i); }}>
                <span className={`marcador-cor etiqueta-${e.cor}`} aria-hidden /> {e.nome} <span className="contagem">{e.num_documentos}</span>
              </li>
            ))}
            {podeCriar && (
              <li role="option" aria-selected={ativo === opcoes.length} className={ativo === opcoes.length ? "ativo" : ""}
                onMouseDown={(ev) => { ev.preventDefault(); void escolher(opcoes.length); }}>
                <Plus aria-hidden size={13} /> Criar etiqueta “{texto.trim()}”
              </li>
            )}
          </ul>
        )}
      </div>
    </div>
  );
}

interface Previa {
  destino: { id: string; nome: string; num_documentos: number };
  origens: { id: string; nome: string; num_documentos: number }[];
  documentos_resultantes: number;
  documentos_envolvidos?: { id: string; titulo: string | null }[];
  documentos_excluidos?: number;
}

export function GerenciarEtiquetas({ etiquetas, aoFechar, aoMudar }: { etiquetas: Agrupador[]; aoFechar: () => void; aoMudar: () => void }) {
  const { avisar, avisarErro, confirmar } = useEpisteme();
  const [filtro, setFiltro] = useState("");
  const [nova, setNova] = useState("");
  const [cor, setCor] = useState("bronze");
  const [marcadas, setMarcadas] = useState<Set<string>>(new Set());
  const [destino, setDestino] = useState("");
  const [previa, setPrevia] = useState<Previa | null>(null);

  const visiveis = etiquetas.filter((e) => !filtro.trim() || comparar(e.nome).includes(comparar(filtro)));

  const criar = async (e: FormEvent) => {
    e.preventDefault();
    if (!nova.trim()) return;
    try { await api.post("/api/etiquetas", { nome: nova, cor }); setNova(""); aoMudar(); } catch (err) { avisarErro(err); }
  };
  const atualizar = async (a: Agrupador, campos: { nome?: string; cor?: string }) => {
    if (campos.nome !== undefined && (!campos.nome.trim() || campos.nome.trim() === a.nome)) return;
    try { await api.put(`/api/etiquetas/${a.id}`, { nome: campos.nome ?? a.nome, ...(campos.cor ? { cor: campos.cor } : {}) }); aoMudar(); } catch (err) { avisarErro(err); }
  };
  const excluir = async (a: Agrupador) => {
    const ok = await confirmar({
      titulo: `Excluir a etiqueta “${a.nome}”?`,
      mensagem: `Os ${a.num_documentos} documento(s) com esta etiqueta continuam na biblioteca; só a etiqueta é removida.`,
      rotuloConfirmar: "Excluir etiqueta", perigo: true,
    });
    if (!ok) return;
    try { await api.del(`/api/etiquetas/${a.id}`); setMarcadas((m) => { const n = new Set(m); n.delete(a.id); return n; }); aoMudar(); } catch (err) { avisarErro(err); }
  };
  const verPrevia = async () => {
    try {
      setPrevia(await api.post<Previa>("/api/etiquetas/unificar", { origens: [...marcadas].filter((x) => x !== destino), destino, simular: true }));
    } catch (err) { avisarErro(err); }
  };
  // BIB-011: a prévia só vale para a seleção em que foi feita; qualquer mudança a descarta.
  useEffect(() => { setPrevia(null); }, [marcadas, destino]);
  const unificar = async () => {
    if (!previa) return;
    try {
      await api.post("/api/etiquetas/unificar", { origens: previa.origens.map((o) => o.id), destino: previa.destino.id, simular: false });
      avisar(`Etiquetas unificadas em “${previa.destino.nome}”. ${previa.documentos_resultantes} documento(s) com a etiqueta; nenhum vínculo perdido.`, "sucesso");
      setPrevia(null); setMarcadas(new Set()); setDestino("");
      aoMudar();
    } catch (err) { avisarErro(err); }
  };
  const alternar = (id: string) => setMarcadas((m) => { const n = new Set(m); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  const selecionadas = etiquetas.filter((e) => marcadas.has(e.id));

  return (
    <Modal titulo="Gerenciar etiquetas" aoFechar={aoFechar} largo>
      <p className="subtitulo">Renomeie, mude a cor ou unifique etiquetas duplicadas. Nada é unificado ou removido sem a sua confirmação.</p>
      <form className="grupo-botoes" onSubmit={criar}>
        <input aria-label="Nova etiqueta" type="text" placeholder="Nova etiqueta" value={nova} onChange={(e) => setNova(e.target.value)} style={{ flex: 1 }} />
        <select aria-label="Cor da nova etiqueta" className="entrada" style={{ width: "auto" }} value={cor} onChange={(e) => setCor(e.target.value)}>
          {Object.entries(CORES_ETIQUETA).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
        </select>
        <button className="botao" type="submit"><Plus aria-hidden /> Criar</button>
      </form>
      <input type="search" aria-label="Pesquisar etiquetas" placeholder={`Pesquisar entre ${etiquetas.length} etiqueta(s)`} value={filtro} onChange={(e) => setFiltro(e.target.value)} style={{ margin: "10px 0" }} />
      <ul className="lista-agrupadores rolavel">
        {visiveis.length === 0 && <li className="subtitulo">Nenhuma etiqueta.</li>}
        {visiveis.map((a) => (
          <li key={a.id}>
            <input type="checkbox" aria-label={`Selecionar ${a.nome} para unificar`} checked={marcadas.has(a.id)} onChange={() => alternar(a.id)} />
            <select aria-label={`Cor de ${a.nome}`} className={`seletor-cor etiqueta-${a.cor}`} value={a.cor} onChange={(e) => void atualizar(a, { cor: e.target.value })}>
              {Object.entries(CORES_ETIQUETA).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
            </select>
            <input aria-label={`Nome de ${a.nome}`} type="text" defaultValue={a.nome} onBlur={(e) => void atualizar(a, { nome: e.target.value })}
              onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />
            <span className="subtitulo" title="Documentos com esta etiqueta">{a.num_documentos} doc.</span>
            <button className="botao discreto perigo" aria-label={`Excluir ${a.nome}`} title="Excluir etiqueta (não exclui documentos)" onClick={() => void excluir(a)}><Trash2 aria-hidden /></button>
          </li>
        ))}
      </ul>
      {selecionadas.length >= 2 && (
        <div className="aviso informacao">
          <strong>Unificar {selecionadas.length} etiquetas</strong>
          <div className="grupo-botoes" style={{ marginTop: 6 }}>
            <label htmlFor="destino-unificacao">Manter</label>
            <select id="destino-unificacao" className="entrada" style={{ width: "auto" }} value={destino} onChange={(e) => { setDestino(e.target.value); setPrevia(null); }}>
              <option value="">(escolha a etiqueta que fica)</option>
              {selecionadas.map((e) => <option key={e.id} value={e.id}>{e.nome}</option>)}
            </select>
            <button className="botao" disabled={!destino} onClick={() => void verPrevia()}><Merge aria-hidden /> Ver prévia</button>
          </div>
          {previa && (
            <div style={{ marginTop: 8 }}>
              <p>As etiquetas abaixo deixarão de existir; os documentos delas passam a ter “{previa.destino.nome}” ({previa.destino.num_documentos} documento(s) hoje):</p>
              <ul className="lista-compacta">{previa.origens.map((o) => <li key={o.id}>{o.nome}: {o.num_documentos} documento(s)</li>)}</ul>
              <p>Resultado: {previa.documentos_resultantes} documento(s) com “{previa.destino.nome}”. Nenhum vínculo documental é perdido{previa.documentos_excluidos === 0 ? " e nenhum documento é excluído" : ""}.</p>
              {previa.documentos_envolvidos && previa.documentos_envolvidos.length > 0 && (
                <details>
                  <summary>Documentos envolvidos ({previa.documentos_envolvidos.length}{previa.documentos_envolvidos.length >= 200 ? "+" : ""})</summary>
                  <ul className="lista-compacta">{previa.documentos_envolvidos.map((d) => <li key={d.id}>{d.titulo ?? "(sem título aprovado)"}</li>)}</ul>
                </details>
              )}
              <div className="grupo-botoes">
                <button className="botao primario" onClick={() => void unificar()}>Unificar</button>
                <button className="botao" onClick={() => setPrevia(null)}>Cancelar</button>
              </div>
            </div>
          )}
        </div>
      )}
      <div className="acoes"><button className="botao primario" onClick={aoFechar}>Concluir</button></div>
    </Modal>
  );
}
