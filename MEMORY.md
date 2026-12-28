# MEMORY — Sistema de Orçamentos Públicos

## [2026-12-28 11:45] - Revisão e Correção Automática (/autofix)

### 🔍 Problemas Identificados & Causa Raiz
- **Controle de acesso**: `/api/buscas/listar`, `/{id}` e `DELETE /{id}` não tinham dono; qualquer cliente listava, lia ou excluía buscas de todos.
- **Dependências**: `python-multipart==0.0.9` (24 alertas Dependabot), `python-dotenv==1.0.1` (3) e `pytest==8.3.3` (1) tinham versões vulneráveis.
- **Configuração**: CORS caía em `*`; `DEBUG=true` e `HOST=0.0.0.0` eram o padrão local; `ADMIN_TOKEN` era aceito em `?token=`; imagem Docker rodava como root.
- **Documentação/execução local**: `INICIAR_SERVIDOR.bat` e README subiam em `0.0.0.0`.

### 🛠️ Correções Implementadas
- Buscas salvas agora têm `owner_hash` (SHA-256 de um token anônimo por navegador). O frontend gera `X-Client-Token`; o servidor exige o header e isola listagem/leitura/exclusão. `X-Admin-Token` do servidor pode listar/excluir todas.
- Migração automática de bancos existentes (`ALTER TABLE buscas ADD COLUMN owner_hash`) e índice por dono.
- Dependências atualizadas: `python-multipart==0.0.31`, `python-dotenv==1.2.2`, `pytest==9.0.3`.
- CORS padrão restrito a `https://matheusdochapeu-hub.github.io` e localhost; sem credenciais. `ALLOWED_ORIGINS` permite configurar outros domínios.
- `ADMIN_TOKEN` só em header; `DEBUG=false`, `HOST=127.0.0.1` e launchers locais em localhost.
- Docker cria usuário `appuser` (UID 10001); diretório de dados tenta cair para o backend se o volume não for gravável.
- Cabeçalhos `X-Content-Type-Options` e `Referrer-Policy` adicionados.
- Cache do service worker atualizado para `v5`.
- Testes novos: isolamento de buscas por cliente, admin, ausência de token, token admin em query rejeitado.

### 🧪 Validação
- `pytest tests -q`: **15 passed** (11 antigos + 4 novos).
- `python -m compileall -q backend`: sucesso.
- `node --check frontend/js/app.js`: sucesso.

### 🧠 Regras & Decisões Aprendidas (Para Próximos Chats)
- Nunca aceitar `ADMIN_TOKEN` por query string; usar somente `X-Admin-Token`.
- Toda rota de buscas salvas deve exigir `X-Client-Token`; o banco guarda somente o hash.
- Manter o CORS restrito; para novo frontend, adicionar origem em `ALLOWED_ORIGINS`.
- Não voltar a imagem Docker para root; se o volume não for gravável, o app deve continuar subindo com o fallback.


## [2026-12-28 13:35] - Revisão e Correção Automática (/autofix) — tratamento de erros

### 🔍 Problemas Identificados & Causa Raiz
- Rotas de CATMAT/CATSER e empresas devolviam str(e) ao cliente em falhas de serviços externos, expondo detalhes internos.

### 🛠️ Correções Implementadas
- catmat.py e empresas.py passaram a logar a exceção e responder mensagem genérica (502) / parâmetros inválidos (400).
- Erros de domínio continuam com HTTPException própria; sem stack/SQL no JSON.

### 🧪 Validação
- pytest tests -q: **15 passed**.
- python -m compileall -q backend: sucesso.
- Dependabot: 0 alertas abertos em Orcamentos_v1.

### 🧠 Regras & Decisões Aprendidas
- Serviços externos falham; não refletir exceção bruta ao usuário. Logar internamente e manter mensagem acionável.
