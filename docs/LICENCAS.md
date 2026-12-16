# Licenças das dependências — Episteme v0.1.0

Levantamento gerado a partir das bibliotecas efetivamente instaladas (`backend/.venv` e `frontend/node_modules`) em 16/12/2026.
Nenhuma dependência de execução usa licença AGPL/GPL. O PyMuPDF (AGPL) foi deliberadamente evitado (ver DECISIONS.md, E03).

## Python (backend)

| Pacote | Versão | Licença | Uso |
|---|---|---|---|
| alembic | 1.20.1 | MIT | execução |
| annotated-doc | 0.0.7 | MIT | execução |
| annotated-types | 0.8.0 | MIT | execução |
| anyio | 4.16.0 | MIT | execução |
| certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) | somente testes |
| click | 8.5.1 | BSD-3-Clause | execução |
| fastapi | 0.168.1 | MIT | execução |
| greenlet | 3.5.6 | MIT AND PSF-2.0 | somente testes |
| h11 | 0.16.0 | MIT License | execução |
| httpcore | 1.0.9 | BSD-3-Clause | somente testes |
| httpx | 0.29.0 | BSD-3-Clause | somente testes |
| idna | 3.22 | BSD-3-Clause | execução |
| iniconfig | 2.3.1 | MIT | somente testes |
| Mako | 1.4.3 | MIT | execução |
| MarkupSafe | 3.0.4 | BSD-3-Clause | execução |
| opentelemetry-api | 1.46.1 | Apache-2.0 | execução |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | somente testes |
| playwright | 1.66.0 | Apache-2.0 | somente testes |
| pluggy | 1.7.0 | MIT License | somente testes |
| pydantic | 2.14.4 | MIT | execução |
| pydantic_core | 2.50.5 | MIT | execução |
| Pygments | 2.21.0 | BSD-2-Clause | somente testes |
| pypdfium2 | 5.15.2 | BSD-3-Clause, Apache-2.0, dependency licenses | execução |
| pytest | 9.2.0 | MIT | somente testes |
| python-multipart | 0.0.34 | Apache-2.0 | execução |
| SQLAlchemy | 2.1.10 | MIT | execução |
| starlette | 1.10.0 | BSD-3-Clause | execução |
| typing-inspection | 0.4.5 | MIT | execução |
| typing_extensions | 4.16.0 | PSF-2.0 | execução |
| uvicorn | 0.57.0 | BSD-3-Clause | execução |

Observação: `opentelemetry-api` é instalado como dependência obrigatória do FastAPI. É apenas a interface de instrumentação, sem SDK nem exportador: não coleta nem envia dados. O teste `test_nenhuma_conexao_externa` confirma que nenhuma conexão de rede é aberta durante as operações.

## JavaScript (interface)

| Pacote | Versão | Licença | Uso |
|---|---|---|---|
| lucide-react | 1.92.0 | ISC | incluído na interface |
| pdfjs-dist | 5.7.284 | Apache-2.0 | incluído na interface |
| react | 19.2.9 | MIT | incluído na interface |
| react-dom | 19.2.9 | MIT | incluído na interface |
| scheduler | 0.27.0 | MIT | incluído na interface (dependência de react-dom) |
| react-resizable-panels | 3.0.6 | MIT | incluído na interface |
| @types/react | 19.2.18 | MIT | somente compilação |
| @types/react-dom | 19.2.7 | MIT | somente compilação |
| @vitejs/plugin-react | 5.2.0 | MIT | somente compilação |
| typescript | 5.9.3 | Apache-2.0 | somente compilação |
| vite | 7.3.8 | MIT | somente compilação |

## Ferramentas externas

| Ferramenta | Licença | Uso |
|---|---|---|
| uv (Astral) | MIT ou Apache-2.0 | instala Python e dependências |
| CPython 3.14 | PSF-2.0 | execução |
| SQLite (embutido no Python) | domínio público | banco de dados |
| Microsoft Edge / Google Chrome | proprietária | navegador do usuário e dos testes de ponta a ponta |
