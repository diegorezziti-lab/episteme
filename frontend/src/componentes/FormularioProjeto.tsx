import { useEffect, useRef, useState } from "react";
import { ROTULOS_TIPO_PROJETO, type Projeto } from "../tipos";

export interface DadosProjeto { titulo: string; tipo: string; descricao: string | null; nome_curto: string | null; arquivado?: boolean }

export function FormularioProjeto({
  inicial, aoSalvar, aoCancelar, rotulo,
}: {
  inicial?: Projeto;
  aoSalvar: (d: DadosProjeto) => Promise<void>;
  aoCancelar: () => void;
  rotulo: string;
}) {
  const [titulo, setTitulo] = useState(inicial?.titulo ?? "");
  const [tipo, setTipo] = useState(inicial?.tipo ?? "mestrado_profissional");
  const [descricao, setDescricao] = useState(inicial?.descricao ?? "");
  const [nomeCurto, setNomeCurto] = useState(inicial?.nome_curto ?? "");
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => ref.current?.focus(), []);

  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        if (!titulo.trim()) return setErro("Informe um título.");
        setSalvando(true);
        setErro(null);
        try {
          await aoSalvar({ titulo, tipo, descricao: descricao || null, nome_curto: nomeCurto.trim() || null, arquivado: inicial?.arquivado });
        } catch (er) {
          setErro(er instanceof Error ? er.message : "Erro ao salvar.");
        } finally {
          setSalvando(false);
        }
      }}
    >
      {erro && <div className="aviso erro" role="alert">{erro}</div>}
      <div className="campo">
        <label htmlFor="proj-titulo">Título</label>
        <input id="proj-titulo" ref={ref} type="text" value={titulo} maxLength={300} onChange={(e) => setTitulo(e.target.value)} required />
      </div>
      <div className="campo">
        <label htmlFor="proj-curto">Nome curto (opcional)</label>
        <input id="proj-curto" type="text" value={nomeCurto} maxLength={40} onChange={(e) => setNomeCurto(e.target.value)} placeholder="Ex.: PAAPM" />
        <span className="ajuda">Exibido no seletor de projeto e em listas. Até 40 caracteres.</span>
      </div>
      <div className="campo">
        <label htmlFor="proj-tipo">Tipo de projeto</label>
        <select id="proj-tipo" className="entrada" value={tipo} onChange={(e) => setTipo(e.target.value)}>
          {Object.entries(ROTULOS_TIPO_PROJETO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
        </select>
      </div>
      <div className="campo">
        <label htmlFor="proj-desc">Descrição (opcional)</label>
        <textarea id="proj-desc" value={descricao} onChange={(e) => setDescricao(e.target.value)} rows={4} />
      </div>
      <div className="grupo-botoes" style={{ justifyContent: "flex-end" }}>
        <button type="button" className="botao" onClick={aoCancelar}>Cancelar</button>
        <button type="submit" className="botao primario" disabled={salvando}>{salvando ? "Salvando…" : rotulo}</button>
      </div>
    </form>
  );
}

export function Modal({ titulo, children, aoFechar, largo }: { titulo: string; children: React.ReactNode; aoFechar: () => void; largo?: boolean }) {
  useEffect(() => {
    const t = (e: KeyboardEvent) => e.key === "Escape" && aoFechar();
    window.addEventListener("keydown", t);
    return () => window.removeEventListener("keydown", t);
  }, [aoFechar]);
  return (
    <div className="fundo-modal" onMouseDown={(e) => e.target === e.currentTarget && aoFechar()}>
      <div className={`modal${largo ? " largo" : ""}`} role="dialog" aria-modal="true" aria-labelledby="titulo-modal">
        <h2 id="titulo-modal">{titulo}</h2>
        <div className="modal-corpo">{children}</div>
      </div>
    </div>
  );
}
