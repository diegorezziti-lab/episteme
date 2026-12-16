import { useEffect, useState } from "react";
import { api, ErroApi } from "../api";
import { useEpisteme } from "../contexto";
import type { Documento } from "../tipos";
import { VisualizadorPdf } from "../componentes/VisualizadorPdf";

export function DocumentoVisualizar({ id, pagina, busca, aoCarregar }: { id: string; pagina?: number; busca?: string; aoCarregar: (d: Documento | null) => void }) {
  const { avisar, avisarErro, projetoAtivoId } = useEpisteme();
  const [doc, setDoc] = useState<Documento | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    setDoc(null);
    api.get<Documento>(`/api/documentos/${id}`).then(
      (d) => { setDoc(d); aoCarregar(d); },
      (e) => setErro(e instanceof ErroApi && e.status === 404 ? "Documento não encontrado." : (e as Error).message),
    );
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (erro) return <div style={{ padding: 24 }}><div className="aviso erro">{erro} <a href="#/biblioteca">Voltar à biblioteca</a></div></div>;
  if (!doc) return <p className="subtitulo" style={{ padding: 24 }}>Carregando…</p>;
  return (
    <VisualizadorPdf
      key={doc.id}
      documentoId={doc.id}
      paginaInicial={pagina}
      buscaInicial={busca}
      projetoId={projetoAtivoId}
      url={`/api/documentos/${doc.id}/arquivo`}
      titulo={doc.metadados.titulo ?? doc.nome_original ?? "Documento"}
      aoAbrirExterno={() =>
        api.post(`/api/documentos/${doc.id}/abrir-externo`).then(() => avisar("Abrindo no aplicativo padrão do sistema…", "informacao")).catch(avisarErro)
      }
    />
  );
}
