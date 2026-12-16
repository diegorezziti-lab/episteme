import { useState, type FormEvent } from "react";
import { Trash2 } from "lucide-react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import { avisarAgrupadoresAlterados, useAgrupadores } from "../paginas/Biblioteca";
import type { Agrupador } from "../tipos";

export const CORES_ETIQUETA: Record<string, string> = {
  bronze: "Bronze", azul: "Azul", verde: "Verde", vermelho: "Vermelho", roxo: "Roxo", cinza: "Cinza",
};

/** Coleções (agrupamentos virtuais) e etiquetas. Excluir um agrupador nunca exclui documentos. */
export function GerenciarAgrupadores({ aoFechar }: { aoFechar: () => void }) {
  const { avisar, avisarErro, confirmar } = useEpisteme();
  const { colecoes, etiquetas } = useAgrupadores();
  const [novaColecao, setNovaColecao] = useState("");
  const [novaEtiqueta, setNovaEtiqueta] = useState("");
  const [cor, setCor] = useState("bronze");

  const criar = async (e: FormEvent, tipo: "colecoes" | "etiquetas") => {
    e.preventDefault();
    const nome = tipo === "colecoes" ? novaColecao : novaEtiqueta;
    if (!nome.trim()) return;
    try {
      await api.post(`/api/${tipo}`, tipo === "colecoes" ? { nome } : { nome, cor });
      if (tipo === "colecoes") setNovaColecao(""); else setNovaEtiqueta("");
      avisarAgrupadoresAlterados();
    } catch (err) { avisarErro(err); }
  };

  const excluir = async (tipo: "colecoes" | "etiquetas", a: Agrupador) => {
    const ok = await confirmar({
      titulo: `Excluir ${tipo === "colecoes" ? "a coleção" : "a etiqueta"} “${a.nome}”?`,
      mensagem: `Os ${a.num_documentos} documento(s) associados continuam na biblioteca; apenas a associação é removida.`,
      rotuloConfirmar: "Excluir",
      perigo: true,
    });
    if (!ok) return;
    try {
      await api.del(`/api/${tipo}/${a.id}`);
      avisar("Excluída.");
      avisarAgrupadoresAlterados();
    } catch (err) { avisarErro(err); }
  };

  const renomear = async (tipo: "colecoes" | "etiquetas", a: Agrupador, nome: string) => {
    if (!nome.trim() || nome === a.nome) return;
    try {
      await api.put(`/api/${tipo}/${a.id}`, tipo === "colecoes" ? { nome } : { nome, cor: a.cor });
      avisarAgrupadoresAlterados();
    } catch (err) { avisarErro(err); }
  };

  const lista = (tipo: "colecoes" | "etiquetas", itens: Agrupador[]) => (
    <ul className="lista-agrupadores">
      {itens.length === 0 && <li className="subtitulo">Nenhuma ainda.</li>}
      {itens.map((a) => (
        <li key={a.id}>
          {a.cor && <span className={`marcador-cor etiqueta-${a.cor}`} aria-hidden />}
          <input aria-label={`Nome de ${a.nome}`} type="text" defaultValue={a.nome} onBlur={(e) => void renomear(tipo, a, e.target.value)} />
          <span className="subtitulo">{a.num_documentos} doc.</span>
          <button className="botao discreto perigo" aria-label={`Excluir ${a.nome}`} onClick={() => void excluir(tipo, a)}><Trash2 aria-hidden /></button>
        </li>
      ))}
    </ul>
  );

  return (
    <div className="fundo-modal" role="dialog" aria-modal="true" aria-labelledby="titulo-agrupadores" onKeyDown={(e) => { if (e.key === "Escape") aoFechar(); }}>
      <div className="modal largo">
        <h2 id="titulo-agrupadores">Coleções e etiquetas</h2>
        <p className="subtitulo">Organização virtual: um documento pode estar em várias coleções e ter várias etiquetas, sem cópia do arquivo.</p>
        <div className="duas-colunas">
          <section>
            <h3>Coleções</h3>
            <form className="grupo-botoes" onSubmit={(e) => void criar(e, "colecoes")}>
              <input aria-label="Nova coleção" type="text" placeholder="Nova coleção" value={novaColecao} onChange={(e) => setNovaColecao(e.target.value)} style={{ flex: 1 }} />
              <button className="botao" type="submit">Criar</button>
            </form>
            {lista("colecoes", colecoes)}
          </section>
          <section>
            <h3>Etiquetas</h3>
            <form className="grupo-botoes" onSubmit={(e) => void criar(e, "etiquetas")}>
              <input aria-label="Nova etiqueta" type="text" placeholder="Nova etiqueta" value={novaEtiqueta} onChange={(e) => setNovaEtiqueta(e.target.value)} style={{ flex: 1 }} />
              <select aria-label="Cor da etiqueta" className="entrada" style={{ width: "auto" }} value={cor} onChange={(e) => setCor(e.target.value)}>
                {Object.entries(CORES_ETIQUETA).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
              </select>
              <button className="botao" type="submit">Criar</button>
            </form>
            {lista("etiquetas", etiquetas)}
          </section>
        </div>
        <div className="acoes"><button className="botao primario" onClick={aoFechar}>Concluir</button></div>
      </div>
    </div>
  );
}
