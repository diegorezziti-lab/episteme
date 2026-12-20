import { useEffect, useState } from "react";
import { Layout } from "./componentes/Layout";
import { PainelDocumento } from "./componentes/PainelDocumento";
import { useEpisteme } from "./contexto";
import { Biblioteca } from "./paginas/Biblioteca";
import { Busca } from "./paginas/Busca";
import { Configuracoes } from "./paginas/Configuracoes";
import { DocumentoVisualizar } from "./paginas/DocumentoVisualizar";
import { Evidencias } from "./paginas/Evidencias";
import { Fichamentos } from "./paginas/Fichamentos";
import { Investigacoes } from "./paginas/Investigacao";
import { RevisaoMetadados } from "./paginas/RevisaoMetadados";
import { ProjetoDetalhe } from "./paginas/ProjetoDetalhe";
import { Projetos } from "./paginas/Projetos";
import { VisaoGeral } from "./paginas/VisaoGeral";
import { useRota } from "./rotas";
import type { Documento } from "./tipos";

export function App() {
  const rota = useRota();
  const { erroConexao, estado } = useEpisteme();
  const [docSelecionado, setDocSelecionado] = useState<Documento | null>(null);

  useEffect(() => {
    if (rota.nome !== "biblioteca" && rota.nome !== "documento" && rota.nome !== "revisao") setDocSelecionado(null);
    document.getElementById("conteudo")?.focus({ preventScroll: true });
  }, [rota]);

  if (erroConexao) {
    return (
      <main style={{ padding: 48, maxWidth: 720, margin: "auto" }}>
        <h1>Episteme</h1>
        <div className="aviso erro" role="alert">{erroConexao}</div>
      </main>
    );
  }

  if (!estado) return <p className="subtitulo" style={{ padding: 48 }}>Carregando o Episteme…</p>;

  const painelDoc = docSelecionado ? <PainelDocumento documento={docSelecionado} aoAtualizar={setDocSelecionado} /> : undefined;

  switch (rota.nome) {
    case "projetos":
      return <Layout rota={rota}><Projetos novo={rota.novo} /></Layout>;
    case "projeto":
      return <Layout rota={rota}><ProjetoDetalhe key={rota.id} id={rota.id} /></Layout>;
    case "biblioteca":
      return <Layout rota={rota} direita={painelDoc}><Biblioteca selecionado={docSelecionado} aoSelecionar={setDocSelecionado} /></Layout>;
    case "documento":
      return (
        <Layout rota={rota} direita={painelDoc} semMargem>
          <DocumentoVisualizar id={rota.id} pagina={rota.pagina} busca={rota.busca} aoCarregar={setDocSelecionado} />
        </Layout>
      );
    case "busca":
      return <Layout rota={rota}><Busca q={rota.q} escopo={rota.escopo} docs={rota.docs} agrupar={rota.agrupar} ordem={rota.ordem} grupos={rota.grupos} mecanismo={rota.mecanismo} k={rota.k} /></Layout>;
    case "configuracoes":
      return <Layout rota={rota}><Configuracoes /></Layout>;
    case "fichamentos":
      return <Layout rota={rota}><Fichamentos id={rota.id} /></Layout>;
    case "evidencias":
      return <Layout rota={rota}><Evidencias aba={rota.aba} id={rota.id} /></Layout>;
    case "investigacoes":
      return <Layout rota={rota}><Investigacoes id={rota.id} aba={rota.aba} /></Layout>;
    case "revisao":
      return <Layout rota={rota} direita={painelDoc}><RevisaoMetadados documentoInicial={rota.documento} aoSelecionar={setDocSelecionado} /></Layout>;
    default:
      return <Layout rota={rota}><VisaoGeral /></Layout>;
  }
}
