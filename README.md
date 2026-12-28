# Sistema de Orçamentos Públicos

Sistema para auxiliar na obtenção de orçamentos de empresas fornecedoras, para embasar processos de compra pública (licitações, dispensas e adiantamentos).

---

## Como usar

### 1. Iniciar o sistema

Dê **duplo clique** no arquivo:
```
INICIAR_SERVIDOR.bat
```
O navegador abrirá automaticamente em **http://localhost:8000**

> **Na primeira vez:** o sistema baixará o catálogo CATMAT/CATSER do governo (~5 min). Nas próximas buscas será instantâneo.

---

### 2. Fluxo de uso

```
ETAPA 1 → Escolhe: Produto (CATMAT) ou Serviço (CATSER)
           + Digita o nome e descrição

ETAPA 2 → Sistema busca no catálogo do governo e apresenta
           até 10 opções ranqueadas por relevância
           → Você seleciona o código correto

ETAPA 3 → Informa: Estado + Cidade + Raio de busca (1–200 km)
           + Fonte dos dados (Receita Federal / Google Maps / Ambas)
           + Tipo de busca (Exata ou Por Similaridade)

ETAPA 4 → Lista de empresas fornecedoras com:
           - % de relevância (0–100%)
           - CNPJ, CNAE e situação cadastral (fonte Receita)
           - Endereço, telefone, site
           - Avaliação Google (quando a fonte for o Google)
           → Exporta em Excel ou PDF
           → Salva a busca para consulta futura
```

---

## Fontes de busca de empresas

O sistema busca fornecedores **automaticamente em todas as fontes disponíveis**
e combina os resultados (deduplicando por CNPJ) — o usuário não precisa escolher
nada. As fontes são:

| Fonte | O que faz | Precisa de chave? |
|-------|-----------|-------------------|
| ✅ **PNCP** (alta precisão) | Encontra empresas que **já forneceram este tipo de item ao poder público** (histórico de contratações). Comprovadamente vendem o produto → vão para o **topo** da lista com o selo "já forneceu". | **Não** |
| 🏛️ **Receita Federal** (cobertura) | Lista empresas **ativas** da base CNPJ filtrando por **CNAE (atividade) + município + UF**. Completa a lista quando o histórico é escasso. | **Não** |
| 🧭 **Geoapify** (usada se houver chave) | Busca de estabelecimentos por categoria + raio (base OpenStreetMap, com busca estruturada). **Grátis e sem cartão de crédito** (~3.000 buscas/dia). | Sim (opcional, grátis) |
| 🗺️ **Google Maps** (usada se houver chave) | Enriquece os resultados com estabelecimentos do Google (avaliação, telefone). ⚠️ Exige **cartão de crédito** para ativar a chave, mesmo na cota grátis. | Sim (opcional) |

> **Por que a busca ficou mais precisa:** o CNAE diz só a *atividade declarada*
> da empresa (genérico). O **PNCP** mostra quem **realmente já vendeu** aquele
> item em compras públicas — evidência concreta de que fornece o produto. Essas
> empresas recebem um piso alto de relevância e o selo ✓. A Receita entra como
> complemento de cobertura. Há um filtro **"Só quem já forneceu"** nos resultados.

### Cruzamentos adicionais de dados

- **OpenStreetMap (mapa) — grátis, sem chave:** cruza os resultados com o
  **OpenStreetMap** via a Overpass API (pública, sem chave, sem cartão). Faz
  duas coisas: **(1) descoberta** — traz estabelecimentos do mapa que casam com
  o produto na região (marcados com 🗺️ "do mapa"), com telefone/site/horário; e
  **(2) enriquecimento** — completa telefone/site/horário das empresas da
  Receita/PNCP que estavam sem contato, cruzando por nome + proximidade
  (marcado com 🗺️ "contato do mapa"). Ligado por padrão; `OSM_ENABLED=0` desliga.
- **CNAEs secundários:** além da atividade principal, o sistema cruza os
  **CNAEs secundários** da empresa com o item buscado — uma empresa de "comércio
  geral" com secundário de "móveis/estofados" sobe na relevância.
- **Mais contatos:** quando disponíveis, mostra **2º telefone** e **e-mail**
  (além do telefone principal em destaque).
- **Empresas sancionadas (CEIS/CNEP) — opcional:** se você configurar uma chave
  gratuita do Portal da Transparência (`PORTAL_TRANSPARENCIA_KEY`), as empresas
  **impedidas de contratar** com a administração pública recebem um alerta 🚫 e
  podem ser ocultadas com um filtro. Sem a chave, esse cruzamento é ignorado.

> A seleção de fonte **não aparece na tela**. Se uma chave do Google estiver
> configurada, ela entra automaticamente na busca; caso contrário, o sistema
> usa apenas a Receita, de forma transparente.

Como o item CATMAT/CATSER escolhido vira uma busca de empresas: o sistema
mapeia o item para um conjunto de **CNAEs** compatíveis
(`backend/services/cnae_map.py`) e usa esses códigos para filtrar a base CNPJ.
O mapa é facilmente expansível — basta adicionar palavras-chave → CNAEs.

> A fonte Receita usa o **MinhaReceita** (projeto open-source que expõe a base
> de dados abertos da Receita Federal com busca por **CNAE + município + UF**).
> Por padrão aponta para a instância pública `minhareceita.org`. Você pode
> **auto-hospedar** sua própria instância e apontar `RECEITA_CUSTOM_URL` para ela
> no `.env` — recomendado para uso intenso e sem limites de terceiros.
>
> Se a consulta à base falhar (URL errada, instância fora do ar, limite de
> requisições), o sistema **mostra o motivo na tela** em vez de simplesmente
> retornar "0 empresas".
>
> O MinhaReceita filtra o município pelo **código IBGE** (não pelo nome). O app
> resolve isso automaticamente via a API pública de Localidades do IBGE
> (`servicodados.ibge.gov.br`), convertendo "cidade + UF" no código correto.
> Por isso **selecionar o Estado (UF)** torna a busca mais precisa.

### Raio real em km (também sem Google)

A base da Receita entrega empresas por **município/UF**. Para respeitar o
**raio em km**, o sistema geocodifica (via **OpenStreetMap/Nominatim**, grátis e
sem chave, com cache local) o centro da busca e o município de cada empresa,
calcula a distância real (Haversine) e descarta quem está fora do raio. Se a
geocodificação falhar, a busca continua por município (sem o filtro fino),
em vez de quebrar. A distância aparece em cada card de empresa.

---

## Configuração das APIs

### Google Maps API Key (OPCIONAL)

A busca **funciona sem o Google** usando a fonte Receita Federal. A chave só é
necessária se você escolher a fonte **🗺️ Google Maps** ou **🔀 Ambas**.

1. Acesse [console.cloud.google.com](https://console.cloud.google.com)
2. Crie um projeto e ative as APIs:
   - **Geocoding API**
   - **Places API**
3. Crie uma Chave de API em **Credenciais → Criar Credencial**
4. No sistema, clique em **⚙️ Configurações** e cole a chave

> O tier gratuito do Google oferece ~\$200/mês de crédito (~5.000 buscas grátis/mês)

### Gemini API Key (opcional — melhora o ranqueamento CATMAT/CATSER)

1. Acesse [aistudio.google.com](https://aistudio.google.com)
2. Gere uma chave gratuita
3. No sistema, clique em **⚙️ Configurações** e cole a chave no campo Gemini

> As chaves são salvas **apenas no seu navegador** (localStorage). Nunca são enviadas ao servidor.

---

## Estrutura do projeto

```
Orçamentos/
├── INICIAR_SERVIDOR.bat       ← Iniciar com duplo clique
├── .env                       ← Configurações do servidor
├── backend/
│   ├── main.py                ← Servidor FastAPI
│   ├── requirements.txt       ← Dependências Python
│   ├── database/
│   │   ├── models.py          ← Banco de dados SQLite
│   │   ├── orcamentos.db      ← Buscas salvas
│   │   └── catmat_cache.db    ← Cache CATMAT/CATSER
│   ├── routes/
│   │   ├── catmat.py          ← Busca CATMAT/CATSER
│   │   ├── empresas.py        ← Busca de empresas (Google Maps)
│   │   ├── buscas.py          ← Salvar/carregar buscas
│   │   └── export.py          ← Exportar Excel/PDF
│   └── services/
│       ├── governo_api.py     ← Busca CATMAT/CATSER (online + cache fallback)
│       ├── cnae_map.py        ← Mapeia item → CNAEs (p/ busca na Receita)
│       ├── geocode.py         ← Geocodificação OSM/Nominatim + raio real (km)
│       ├── maps_api.py        ← Integração Google Maps/Places (baixo nível)
│       ├── relevancia.py      ← Algoritmo de relevância (adapta por fonte)
│       ├── gemini_api.py      ← Integração Gemini (opcional)
│       └── empresas/          ← Provedores de busca de empresas
│           ├── base.py        ← Contrato comum + schema canônico
│           ├── receita_cnpj.py← Fonte Receita Federal (CNAE+município+UF)
│           ├── google_maps.py ← Fonte Google Maps (opcional)
│           └── agregador.py   ← Combina fontes e deduplica
└── frontend/
    ├── index.html             ← Interface web
    ├── css/style.css          ← Estilos
    └── js/app.js              ← Lógica frontend
```

---

## Endpoints da API

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| GET | `/api/health` | Status do servidor |
| POST | `/api/catmat/buscar` | Busca CATMAT/CATSER |
| GET | `/api/catmat/status-cache` | Status do cache local |
| POST | `/api/catmat/recarregar-cache` | Recarrega cache do governo |
| POST | `/api/empresas/buscar` | Busca empresas no Google Maps |
| GET | `/api/buscas/listar` | Lista buscas salvas do cliente |
| POST | `/api/buscas/salvar` | Salva uma busca do cliente |

As rotas de buscas exigem o header `X-Client-Token` (o frontend gera um token anônimo por navegador e guarda só o hash no servidor). O `ADMIN_TOKEN`, quando enviado em `X-Admin-Token`, permite listar/excluir buscas de qualquer cliente. Tokens administrativos não são aceitos em query string.
| POST | `/api/export/excel` | Exporta para Excel |
| POST | `/api/export/pdf` | Exporta para PDF |

---

## Tecnologias

- **Backend:** Python 3.14 + FastAPI + SQLite
- **Frontend:** HTML5 + CSS3 + JavaScript puro
- **APIs:** ComprasGov (CATMAT/CATSER) + Google Maps/Places + Gemini (opcional)
- **Exportação:** openpyxl (Excel) + reportlab (PDF)

---

## Iniciar manualmente (linha de comando)

```powershell
cd "C:\Users\matheus.ribeiro\Desktop\Matheus\5. IA\Orçamentos\backend"
C:\Users\matheus.ribeiro\AppData\Local\Programs\Python\Python314\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

---

## Publicar no Fly.io (recomendado — SQLite persistente)

O app roda em qualquer host com Docker. O **Fly.io** é a opção recomendada
porque oferece um **volume persistente**: assim os bancos SQLite (buscas salvas
e caches) **não se perdem a cada deploy** — diferente do disco efêmero do Render.

Arquivos de deploy já incluídos no projeto:
- `Dockerfile` — imagem de produção (Python 3.12 + FastAPI, serve o frontend).
- `fly.toml` — configuração do Fly (porta 8080, volume em `/data`, região GRU).
- `.dockerignore` — mantém a imagem enxuta e sem os `.db` locais.

> **Como o SQLite persiste:** os caminhos dos bancos agora respeitam a variável
> `DATA_DIR` (ver `backend/database/paths.py`). No Fly, `DATA_DIR=/data` aponta
> para o volume montado; localmente/no Render, sem essa variável, continua em
> `backend/database/` (nada muda).

### Passo a passo

```bash
# 1. Instale o CLI do Fly e faça login
#    (Windows PowerShell)  iwr https://fly.io/install.ps1 -useb | iex
#    (Linux/macOS)         curl -L https://fly.io/install.sh | sh
fly auth login

# 2. Na raiz do projeto, crie o app (use um nome único; pode editar o fly.toml)
fly launch --no-deploy --copy-config --name orcamentos-publicos-SEUNOME

# 3. Crie o volume persistente (mesmo nome do [mounts] do fly.toml) na região GRU
fly volumes create orcamentos_data --region gru --size 1

# 4. (Opcional) Configure chaves como secrets — nunca ficam no código
fly secrets set GEOAPIFY_API_KEY=sua_chave          # opcional (grátis, sem cartão)
fly secrets set PORTAL_TRANSPARENCIA_KEY=sua_chave  # opcional (sanções CEIS/CNEP)
# RECEITA_CUSTOM_URL=... se um dia você hospedar seu próprio MinhaReceita

# 5. Suba a aplicação
fly deploy

# 6. Abra no navegador
fly open
```

Pronto — o app fica em `https://orcamentos-publicos-SEUNOME.fly.dev`.
A máquina **dorme quando ociosa** e acorda na primeira requisição (economia).

> Para voltar ao Render a qualquer momento, nada foi removido: `Procfile` e
> `runtime.txt` continuam no projeto.

---

## App instalável (PWA)

O sistema é um **PWA**: pode ser **instalado como app** no celular ou no
computador (ícone na tela inicial, abre em janela própria, carrega rápido).

- No **Chrome/Edge (desktop)**: aparece um ícone de instalar na barra de endereço.
- No **Android**: menu → "Instalar aplicativo" / "Adicionar à tela inicial".
- No **iPhone (Safari)**: Compartilhar → "Adicionar à Tela de Início".

Arquivos: `frontend/manifest.webmanifest`, `frontend/sw.js` (service worker) e
`frontend/icons/`. O service worker guarda a "casca" do app (HTML/CSS/JS) para
abrir rápido, mas **nunca** cacheia as chamadas de API (`/api/...`) — os dados
de busca são sempre atuais.

## Motor de busca em mapa (chave fixa no servidor)

A busca de estabelecimentos em mapa (Geoapify) usa uma **chave fixa configurada
no servidor** (variável `GEOAPIFY_API_KEY`). Ela vale para todos os usuários,
que **não a veem nem precisam configurar nada**. No Render, defina em
*Environment → GEOAPIFY_API_KEY*.

---

## Vincular como ferramenta interna (embed no Portal Gestor Público)

O app pode ser **embutido** em outro site (ex.: Portal Gestor Público) via iframe:

```html
<iframe
  src="https://SEU-APP.onrender.com/?embed=1"
  style="width:100%;height:900px;border:0"
  title="Orçamentos Públicos"></iframe>
```

- O parâmetro **`?embed=1`** ativa o *modo ferramenta interna*: o cabeçalho
  grande some, para o app se integrar ao visual do portal (ele também detecta
  automaticamente quando está dentro de um iframe).
- O backend libera o embed via cabeçalho `Content-Security-Policy: frame-ancestors`.
  Os domínios autorizados ficam na variável **`EMBED_ANCESTORS`** (padrão já
  inclui `portalgestorpublico.com.br`). Ajuste no Render se o domínio for outro.

## Seleção de cidade (IBGE)

Na etapa de localização, escolha o **Estado** primeiro (SP vem no topo) e a lista
de **municípios** daquele estado é carregada automaticamente (API de Localidades
do IBGE, com cache). O campo de cidade tem **autocomplete**: conforme você digita,
a lista vai sendo filtrada — mas você também pode escrever o nome livremente.
