import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./estilos/tokens.css";
import "./estilos/global.css";
import { App } from "./App";
import { ProvedorEpisteme } from "./contexto";

createRoot(document.getElementById("raiz")!).render(
  <StrictMode>
    <ProvedorEpisteme>
      <App />
    </ProvedorEpisteme>
  </StrictMode>,
);
