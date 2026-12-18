// Classificação em lote (BIB-003): adiciona ou remove vínculos específicos com coleções e
// etiquetas em vários documentos, sem substituir as classificações existentes.
import { useState } from "react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import type { Agrupador } from "../tipos";
import { SeletorEtiquetas } from "./Etiquetas";
import { Modal } from "./FormularioProjeto";
import { colecoesEmOrdem } from "./LateralBiblioteca";

interface Resumo {
  documentos: number; vinculos_criados: number; vinculos_ja_existentes: number; vinculos_removidos: number; vinculos_inexistentes: number;
}

export function ClassificarLote({ documentos, colecoes, etiquetas, acaoInicial, aoFechar, aoConcluir }: {
  documentos: string[]; colecoes: Agrupador[]; etiquetas: Agrupador[]; acaoInicial: "adicionar" | "remover";
  aoFechar: () => void; aoConcluir: () => void;
}) {
  const { avisar, avisarErro } = useEpisteme();
  const [acao, setAcao] = useState(acaoInicial);
  const [cols, setCols] = useState<string[]>([]);
  const [etqs, setEtqs] = useState<string[]>([]);
  const [filtro, setFiltro] = useState("");
  const [resumo, setResumo] = useState<Resumo | null>(null);
  const [enviando, setEnviando] = useState(false);

  const aplicar = async () => {
    setEnviando(true);
    try {
      const r = await api.post<Resumo>("/api/lote/classificacao", { documentos, acao, colecoes: cols, etiquetas: etqs });
      setResumo(r);
      avisar(acao === "adicionar"
        ? `${r.vinculos_criados} vínculo(s) criado(s) em ${r.documentos} documento(s).`
        : `${r.vinculos_removidos} vínculo(s) removido(s) de ${r.documentos} documento(s).`, "sucesso");
      aoConcluir();
    } catch (e) { avisarErro(e); } finally { setEnviando(false); }
  };

  const listaCols = colecoesEmOrdem(colecoes).filter(({ c }) => !filtro.trim() || c.nome.toLocaleLowerCase("pt-BR").includes(filtro.toLocaleLowerCase("pt-BR")));

  return (
    <Modal titulo={`Classificar ${documentos.length} documento(s)`} aoFechar={aoFechar} largo>
      {resumo ? (
        <>
          <div className="aviso sucesso" role="status">
            <strong>Operação concluída em {resumo.documentos} documento(s).</strong>
            <ul className="lista-compacta">
              {acao === "adicionar" ? (
                <>
                  <li>{resumo.vinculos_criados} vínculo(s) novo(s).</li>
                  <li>{resumo.vinculos_ja_existentes} já existiam e foram mantidos.</li>
                </>
              ) : (
                <>
                  <li>{resumo.vinculos_removidos} vínculo(s) removido(s).</li>
                  <li>{resumo.vinculos_inexistentes} não existiam (nada a remover).</li>
                </>
              )}
              <li>As demais coleções, etiquetas e os metadados bibliográficos não foram alterados.</li>
            </ul>
          </div>
          <div className="acoes"><button className="botao primario" onClick={aoFechar}>Fechar</button></div>
        </>
      ) : (
        <>
          <fieldset className="grupo-radio">
            <legend>Operação</legend>
            <label className="caixa"><input type="radio" name="acao-lote" checked={acao === "adicionar"} onChange={() => setAcao("adicionar")} /> Adicionar vínculos</label>
            <label className="caixa"><input type="radio" name="acao-lote" checked={acao === "remover"} onChange={() => setAcao("remover")} /> Remover vínculos</label>
          </fieldset>
          <p className="subtitulo">
            {acao === "adicionar"
              ? "Os documentos passam a pertencer também às coleções e etiquetas escolhidas. Classificações existentes são mantidas."
              : "Só os vínculos escolhidos são removidos. Os documentos continuam na biblioteca e nas demais coleções."}
          </p>
          <div className="duas-colunas">
            <section>
              <h3>Coleções</h3>
              {colecoes.length > 10 && <input type="search" aria-label="Pesquisar coleções" placeholder="Pesquisar coleções" value={filtro} onChange={(e) => setFiltro(e.target.value)} />}
              <ul className="lista-selecao rolavel" aria-label="Coleções">
                {colecoes.length === 0 && <li className="subtitulo">Nenhuma coleção criada.</li>}
                {listaCols.map(({ c, nivel }) => (
                  <li key={c.id} style={{ paddingLeft: nivel * 14 }}>
                    <label className="caixa">
                      <input type="checkbox" checked={cols.includes(c.id)} onChange={(e) => setCols((x) => (e.target.checked ? [...x, c.id] : x.filter((y) => y !== c.id)))} />
                      {c.nome} <span className="contagem">{c.num_documentos}</span>
                    </label>
                  </li>
                ))}
              </ul>
            </section>
            <section>
              <h3>Etiquetas</h3>
              <SeletorEtiquetas etiquetas={etiquetas} selecionadas={etqs} rotulo="Etiqueta"
                aoAdicionar={(id) => setEtqs((x) => [...x, id])} aoRemover={(id) => setEtqs((x) => x.filter((y) => y !== id))} />
            </section>
          </div>
          <div className="acoes">
            <button className="botao" onClick={aoFechar}>Cancelar</button>
            <button className={`botao ${acao === "remover" ? "perigo-contorno" : "primario"}`} disabled={enviando || (!cols.length && !etqs.length)} onClick={() => void aplicar()}>
              {acao === "adicionar" ? "Adicionar" : "Remover"} em {documentos.length} documento(s)
            </button>
          </div>
        </>
      )}
    </Modal>
  );
}
