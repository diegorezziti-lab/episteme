// OCR local sob demanda (BIB-009). Usa o Tesseract instalado pelo pesquisador; o Episteme não
// baixa programas nem idiomas. O texto de OCR fica separado e identificado; o PDF original e o
// SHA-256 não mudam. A confiança média é registrada, mas não é garantia de exatidão.
import { useCallback, useEffect, useState } from "react";
import { Pause, Play, ScanText, X } from "lucide-react";
import { api, formatarData } from "../api";
import { useEpisteme } from "../contexto";
import type { Documento } from "../tipos";
import type { TarefaOcr } from "./FilaTrabalho";
import { Modal } from "./FormularioProjeto";

interface DiagnosticoOcr { disponivel: boolean; caminho: string | null; versao: string | null; idiomas: string[]; idiomas_suportados: Record<string, string>; faltam: string[]; mensagem: string | null; caminho_configurado: string | null; instrucoes: string }
interface PaginaOcr { numero: number; estado: string; confianca_media: number | null; palavras: number | null; ferramenta: string; versao_ferramenta: string | null; idioma: string; mensagem: string | null; processado_em: string; usado_na_busca: boolean }

export function PainelOcr({ documento, aoMudar }: { documento: Documento; aoMudar: () => Promise<void> }) {
  const { avisar, avisarErro, confirmar } = useEpisteme();
  const [diag, setDiag] = useState<DiagnosticoOcr | null>(null);
  const [dados, setDados] = useState<{ paginas: PaginaOcr[]; tarefas: TarefaOcr[] } | null>(null);
  const [modo, setModo] = useState("sem_texto");
  const [idioma, setIdioma] = useState("por+eng");
  const [considerarRotacao, setConsiderarRotacao] = useState(true);
  const [intervalo, setIntervalo] = useState("");
  const [caminho, setCaminho] = useState("");
  const [texto, setTexto] = useState<{ numero: number; texto: string; aviso: string; confianca_media: number | null } | null>(null);

  const carregar = useCallback(() => api.get<typeof dados>(`/api/documentos/${documento.id}/ocr`).then(setDados).catch(() => setDados(null)), [documento.id]);
  useEffect(() => { api.get<DiagnosticoOcr>("/api/ocr/diagnostico").then((d) => { setDiag(d); setCaminho(d.caminho_configurado ?? ""); }).catch(() => setDiag(null)); }, []);
  useEffect(() => { void carregar(); }, [carregar]);
  const ativa = dados?.tarefas.find((t) => ["pendente", "processando", "pausada"].includes(t.estado));
  useEffect(() => {
    if (!ativa) return;
    const t = window.setInterval(() => { void carregar(); }, 2000);
    return () => window.clearInterval(t);
  }, [ativa?.id, ativa?.estado, carregar]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (dados && !ativa) void aoMudar(); }, [ativa?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const pesquisab = documento.pesquisabilidade;
  const solicitar = async () => {
    const qtd = modo === "sem_texto" ? `as ${pesquisab?.paginas_sem_texto ?? "?"} página(s) sem texto` : modo === "todas" ? `todas as ${documento.num_paginas ?? "?"} páginas` : `as páginas ${intervalo}`;
    const ok = await confirmar({
      titulo: "Executar OCR neste documento?",
      mensagem: `O Tesseract local reconhecerá ${qtd} (idioma: ${idioma}). Nada sai do computador e o PDF original não é alterado. Páginas grandes podem levar vários segundos cada; você pode pausar ou cancelar a qualquer momento.`,
      rotuloConfirmar: "Executar OCR",
    });
    if (!ok) return;
    try {
      await api.post(`/api/documentos/${documento.id}/ocr`, { modo, idioma, intervalo: modo === "selecionadas" ? intervalo : null, considerar_rotacao: considerarRotacao });
      avisar("OCR enfileirado.");
      void carregar();
    } catch (e) { avisarErro(e); }
  };
  const comando = async (t: TarefaOcr, acao: string) => { try { await api.post(`/api/tarefas/${t.id}/${acao}`); void carregar(); } catch (e) { avisarErro(e); } };

  return (
    <section className="secao-compacta painel-ocr" aria-labelledby="titulo-ocr">
      <h4 id="titulo-ocr"><ScanText aria-hidden size={14} /> OCR local (opcional)</h4>
      {!diag ? <p className="subtitulo">Verificando o Tesseract…</p> : !diag.disponivel ? (
        <div className="aviso atencao">
          <p>{diag.mensagem ?? "Tesseract não encontrado."}</p>
          <p className="subtitulo">{diag.instrucoes}</p>
          <form className="grupo-botoes" onSubmit={async (e) => {
            e.preventDefault();
            try { const d = await api.put<DiagnosticoOcr>("/api/ocr/caminho", { caminho: caminho.trim() || null }); setDiag({ ...diag, ...d }); avisar(d.disponivel ? "Tesseract encontrado." : "Tesseract não encontrado nesse caminho.", d.disponivel ? "sucesso" : "atencao"); }
            catch (err) { avisarErro(err); }
          }}>
            <input value={caminho} onChange={(e) => setCaminho(e.target.value)} placeholder="C:\Program Files\Tesseract-OCR\tesseract.exe" aria-label="Caminho do tesseract.exe" style={{ flex: 1 }} />
            <button className="botao" type="submit">Verificar</button>
          </form>
        </div>
      ) : (
        <>
          <p className="subtitulo">Tesseract {diag.versao} · idiomas instalados: {diag.idiomas.filter((i) => i in diag.idiomas_suportados).map((i) => diag.idiomas_suportados[i]).join(", ") || "nenhum suportado"}
            {diag.faltam.length > 0 && <> · <span className="texto-atencao">faltam: {diag.faltam.map((i) => diag.idiomas_suportados[i] ?? i).join(", ")}</span></>}</p>
          {ativa ? (
            <div className="aviso informacao">
              OCR {ativa.estado === "pausada" ? "pausado" : ativa.estado === "pendente" ? "aguardando" : "em andamento"}: {ativa.processadas} de {ativa.total} página(s){ativa.falhas ? ` · ${ativa.falhas} com falha` : ""}.
              <div className="grupo-botoes">
                {ativa.estado === "pausada"
                  ? <button className="botao discreto" onClick={() => void comando(ativa, "retomar")}><Play aria-hidden size={13} /> Retomar</button>
                  : <button className="botao discreto" onClick={() => void comando(ativa, "pausar")}><Pause aria-hidden size={13} /> Pausar</button>}
                <button className="botao discreto" onClick={() => void comando(ativa, "cancelar")}><X aria-hidden size={13} /> Cancelar</button>
              </div>
            </div>
          ) : (
            <div className="grade-form">
              <label htmlFor="ocr-modo">Páginas</label>
              <select id="ocr-modo" className="entrada" value={modo} onChange={(e) => setModo(e.target.value)}>
                <option value="sem_texto">Só as páginas sem texto ({pesquisab?.paginas_sem_texto ?? "?"})</option>
                <option value="selecionadas">Páginas selecionadas</option>
                <option value="todas">Documento inteiro ({documento.num_paginas ?? "?"})</option>
              </select>
              {modo === "selecionadas" && <input value={intervalo} onChange={(e) => setIntervalo(e.target.value)} placeholder="ex.: 1-5, 9, 12-14" aria-label="Páginas para OCR" />}
              <label htmlFor="ocr-idioma">Idioma</label>
              <select id="ocr-idioma" className="entrada" value={idioma} onChange={(e) => setIdioma(e.target.value)}>
                <option value="por+eng">Português + Inglês</option>
                <option value="por">Português</option>
                <option value="eng">Inglês</option>
              </select>
              <label className="grupo-radio"><input type="checkbox" checked={considerarRotacao} onChange={(e) => setConsiderarRotacao(e.target.checked)} />
                Considerar a rotação de visualização definida no visualizador (páginas digitalizadas de lado)</label>
              <div className="acoes"><button className="botao" disabled={modo === "selecionadas" && !intervalo.trim()} onClick={() => void solicitar()}>Executar OCR</button></div>
              {modo === "todas" && <p className="subtitulo">Em páginas que já têm camada de texto, o OCR fica guardado à parte e não substitui o texto do PDF na busca.</p>}
            </div>
          )}
        </>
      )}
      {dados && dados.paginas.length > 0 && (
        <details>
          <summary>{dados.paginas.length} página(s) com OCR registrado</summary>
          <table className="tabela">
            <thead><tr><th>Pág.</th><th>Estado</th><th>Confiança média</th><th>Na busca</th><th /></tr></thead>
            <tbody>{dados.paginas.map((p) => (
              <tr key={p.numero}>
                <td>{p.numero}</td>
                <td>{p.estado === "ok" ? "reconhecida" : p.estado === "sem_texto" ? "nenhum texto reconhecido" : p.estado === "falha" ? "falha" : p.estado}{p.mensagem ? ` · ${p.mensagem}` : ""}</td>
                <td title="Média da confiança informada pelo Tesseract. Não é garantia de exatidão.">{p.confianca_media != null ? `${Math.round(p.confianca_media)}%` : "—"}</td>
                <td>{p.usado_na_busca ? "sim" : "não (página tem texto do PDF)"}</td>
                <td><button className="botao discreto" onClick={() => api.get<NonNullable<typeof texto>>(`/api/documentos/${documento.id}/ocr/${p.numero}`).then(setTexto).catch(avisarErro)}>ver texto</button></td>
              </tr>))}
            </tbody>
          </table>
          <p className="subtitulo">Ferramenta: {dados.paginas[0].ferramenta} {dados.paginas[0].versao_ferramenta ?? ""} · {formatarData(dados.paginas[0].processado_em)}</p>
        </details>
      )}
      {texto && (
        <Modal titulo={`Texto de OCR · página ${texto.numero}`} aoFechar={() => setTexto(null)} largo>
          <div className="aviso atencao">{texto.aviso}{texto.confianca_media != null ? ` Confiança média: ${Math.round(texto.confianca_media)}%.` : ""}</div>
          <pre className="texto-pagina" style={{ whiteSpace: "pre-wrap" }}>{texto.texto}</pre>
        </Modal>
      )}
    </section>
  );
}
