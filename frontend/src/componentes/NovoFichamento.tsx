// Criação de fichamento (FIC-001): a partir de um trecho selecionado no visualizador, de um
// destaque, de uma anotação, de um documento ou diretamente no projeto.
import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import { irPara } from "../rotas";
import { ROTULOS_TRECHO, type Fichamento, type ModeloFichamento } from "../tipos";
import { Modal } from "./FormularioProjeto";

export function NovoFichamento({ documentoId, pagina, trecho, destaqueId, anotacaoId, aoFechar, abrirAoCriar = true, aoCriar }: {
  documentoId?: string | null; pagina?: number; trecho?: string; destaqueId?: string; anotacaoId?: string;
  aoFechar: () => void; abrirAoCriar?: boolean; aoCriar?: (f: Fichamento) => void;
}) {
  const { projetos, projetoAtivoId, avisar, avisarErro } = useEpisteme();
  const [modelos, setModelos] = useState<ModeloFichamento[]>([]);
  const [modelo, setModelo] = useState("citacoes");
  const [titulo, setTitulo] = useState("");
  const [projeto, setProjeto] = useState(projetoAtivoId ?? "");
  const [tipo, setTipo] = useState("citacao_direta");
  const [nota, setNota] = useState("");
  const [editorial, setEditorial] = useState("");
  useEffect(() => { api.get<{ modelos: ModeloFichamento[] }>("/api/fichamentos/modelos").then((r) => setModelos(r.modelos)).catch(avisarErro); }, [avisarErro]);
  const m = modelos.find((x) => x.id === modelo);

  const criar = async (e: FormEvent) => {
    e.preventDefault();
    const trechos = [];
    if (trecho && !destaqueId) {
      trechos.push({ tipo, texto: tipo === "citacao_direta" ? "" : trecho,
        fonte: { documento_id: documentoId, pagina, trecho, pagina_editorial: editorial.trim() || null } });
    }
    if (nota.trim()) trechos.push({ tipo: "comentario_critico", texto: nota.trim(), fonte: null });
    try {
      const f = await api.post<Fichamento>("/api/fichamentos", {
        projeto_id: projeto || null, documento_id: documentoId ?? null, modalidade: m?.modalidade ?? modelo,
        modelo_id: m && !m.sistema ? m.id : null, titulo: titulo.trim() || null, trechos,
        de_destaques: destaqueId ? [destaqueId] : [], de_anotacoes: anotacaoId ? [anotacaoId] : [],
      });
      avisar("Fichamento criado.");
      aoCriar?.(f);
      aoFechar();
      if (abrirAoCriar) irPara(`/fichamentos/${f.id}`);
    } catch (err) { avisarErro(err); }
  };

  return (
    <Modal titulo="Novo fichamento" aoFechar={aoFechar} largo>
      <form onSubmit={criar} className="grade-form">
        <label htmlFor="nf-modelo">Modalidade ou modelo</label>
        <select id="nf-modelo" className="entrada" value={modelo} onChange={(e) => setModelo(e.target.value)}>
          {modelos.map((x) => <option key={x.id} value={x.id}>{x.nome}{x.sistema ? "" : " (modelo próprio)"}</option>)}
        </select>
        {m?.descricao && <p className="subtitulo">{m.descricao}</p>}
        <label htmlFor="nf-titulo">Título (opcional)</label>
        <input id="nf-titulo" value={titulo} onChange={(e) => setTitulo(e.target.value)} placeholder="Gerado a partir da modalidade e do documento" />
        <label htmlFor="nf-projeto">Projeto</label>
        <select id="nf-projeto" className="entrada" value={projeto} onChange={(e) => setProjeto(e.target.value)}>
          <option value="">Biblioteca central (sem projeto)</option>
          {projetos.map((p) => <option key={p.id} value={p.id}>{p.nome_curto ?? p.titulo}</option>)}
        </select>
        {trecho && !destaqueId && (
          <>
            <label htmlFor="nf-tipo">O trecho selecionado entra como</label>
            <select id="nf-tipo" className="entrada" value={tipo} onChange={(e) => setTipo(e.target.value)}>
              {Object.entries(ROTULOS_TRECHO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
            </select>
            <blockquote className="citacao-previa">{trecho}</blockquote>
            <p className="subtitulo">Página física {pagina}. {tipo === "citacao_direta"
              ? "Citação direta: o texto é do documento e será conferido automaticamente com o texto extraído."
              : "O texto será tratado como redação do pesquisador, com a localização registrada."}</p>
            <label htmlFor="nf-editorial">Página editorial deste trecho (opcional)</label>
            <input id="nf-editorial" value={editorial} onChange={(e) => setEditorial(e.target.value)} placeholder="Deixe vazio para usar só a paginação confirmada" style={{ maxWidth: 260 }} />
          </>
        )}
        {destaqueId && <p className="subtitulo">O destaque entra como citação direta, com a página e a localização dele.</p>}
        <label htmlFor="nf-nota">Comentário inicial do pesquisador (opcional)</label>
        <textarea id="nf-nota" rows={3} value={nota} onChange={(e) => setNota(e.target.value)} />
        <div className="acoes">
          <button className="botao primario" type="submit">Criar fichamento</button>
          <button className="botao" type="button" onClick={aoFechar}>Cancelar</button>
        </div>
      </form>
    </Modal>
  );
}
