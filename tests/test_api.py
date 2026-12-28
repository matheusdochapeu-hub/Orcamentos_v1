"""
Testes de fumaça da API do Sistema de Orçamentos Públicos.

Não batem em serviços externos (Receita, PNCP, Google, OSM): validam apenas a
aplicação em si — rotas, cabeçalhos de PWA, tratamento de erro e o fallback
do SPA. É a barreira mínima que impede um commit quebrado de ir ao ar.
"""
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    from main import app

    with TestClient(app) as c:
        yield c


def test_health_responde_ok(client):
    resposta = client.get("/api/health")
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["status"] == "ok"
    assert "versao" in corpo


def test_raiz_serve_o_frontend(client):
    resposta = client.get("/")
    assert resposta.status_code == 200
    assert "text/html" in resposta.headers["content-type"]
    assert "Orçamentos" in resposta.text or "orcamentos" in resposta.text.lower()


def test_service_worker_tem_escopo_na_raiz(client):
    resposta = client.get("/sw.js")
    assert resposta.status_code == 200
    assert resposta.headers.get("service-worker-allowed") == "/"
    assert "no-cache" in resposta.headers.get("cache-control", "")


def test_manifest_pwa_e_servido(client):
    resposta = client.get("/manifest.webmanifest")
    assert resposta.status_code == 200
    dados = resposta.json()
    assert "name" in dados
    assert "icons" in dados and len(dados["icons"]) > 0


def test_rota_de_api_inexistente_retorna_404(client):
    resposta = client.get("/api/rota-que-nao-existe")
    assert resposta.status_code == 404


def test_rota_desconhecida_cai_no_fallback_do_spa(client):
    resposta = client.get("/alguma/tela/interna")
    assert resposta.status_code == 200
    assert "text/html" in resposta.headers["content-type"]


def test_headers_de_embed_presentes(client):
    # O app é embutido como ferramenta interna do Portal Gestor Público;
    # sem frame-ancestors o navegador bloqueia o iframe.
    resposta = client.get("/")
    assert "frame-ancestors" in resposta.headers.get("content-security-policy", "")


def test_status_do_cache_catmat_responde(client):
    # Não baixa o catálogo do governo (isso levaria minutos); apenas garante que
    # a rota de diagnóstico responde e devolve o formato esperado.
    resposta = client.get("/api/catmat/status-cache")
    assert resposta.status_code == 200
    assert isinstance(resposta.json(), (dict, list))


def test_spa_bloqueia_path_traversal(client):
    # Tenta sair de frontend/ usando barras codificadas.
    resposta = client.get("/%2e%2e%2f%2e%2e%2fbackend%2fmain.py")
    assert resposta.status_code == 404
    assert "aplicação principal" not in resposta.text.lower()


def test_recarregar_cache_exige_admin_token(client, monkeypatch):
    monkeypatch.delenv("ADMIN_TOKEN", raising=False)
    resposta = client.post("/api/catmat/recarregar-cache", params={"tipo": "invalido"})
    assert resposta.status_code == 403

    monkeypatch.setenv("ADMIN_TOKEN", "token-de-teste-admin")
    resposta = client.post(
        "/api/catmat/recarregar-cache",
        params={"tipo": "invalido"},
        headers={"X-Admin-Token": "token-de-teste-admin"},
    )
    # Com token válido a rota avança e cai na validação do tipo, sem baixar o catálogo.
    assert resposta.status_code == 400


def test_export_recusa_lista_gigante(client):
    resposta = client.post(
        "/api/export/excel",
        json={"empresas": [{} for _ in range(2001)]},
    )
    assert resposta.status_code == 422


def _payload_busca(nome="Busca de teste"):
    return {
        "nome_busca": nome,
        "tipo": "CATMAT",
        "catcodigo": "123456",
        "catdescricao": "Item de teste",
        "cidade": "Sao Paulo",
        "estado": "SP",
        "raio_km": 10,
        "tipo_busca": "exata",
        "empresas": [{"nome": "Empresa de teste"}],
    }


def test_buscas_exigem_identificacao_do_cliente(client):
    assert client.get("/api/buscas/listar").status_code == 401
    assert client.post("/api/buscas/salvar", json=_payload_busca()).status_code == 401


def test_busca_salva_fica_isolada_por_cliente(client):
    token_a = "cliente-a-" + "a" * 24
    token_b = "cliente-b-" + "b" * 24
    salvo = client.post(
        "/api/buscas/salvar",
        json=_payload_busca("Busca privada A"),
        headers={"X-Client-Token": token_a},
    )
    assert salvo.status_code == 200
    busca_id = salvo.json()["id"]

    listagem_a = client.get(
        "/api/buscas/listar", headers={"X-Client-Token": token_a}
    )
    listagem_b = client.get(
        "/api/buscas/listar", headers={"X-Client-Token": token_b}
    )
    assert listagem_a.status_code == 200
    assert any(b["id"] == busca_id for b in listagem_a.json()["buscas"])
    assert not any(b["id"] == busca_id for b in listagem_b.json()["buscas"])

    leitura_b = client.get(
        f"/api/buscas/{busca_id}", headers={"X-Client-Token": token_b}
    )
    assert leitura_b.status_code == 404
    exclusao_b = client.delete(
        f"/api/buscas/{busca_id}", headers={"X-Client-Token": token_b}
    )
    assert exclusao_b.status_code == 404

    leitura_a = client.get(
        f"/api/buscas/{busca_id}", headers={"X-Client-Token": token_a}
    )
    assert leitura_a.status_code == 200
    assert "owner_hash" not in leitura_a.json()["busca"]

    exclusao_a = client.delete(
        f"/api/buscas/{busca_id}", headers={"X-Client-Token": token_a}
    )
    assert exclusao_a.status_code == 200


def test_admin_lista_buscas_de_todos_os_clientes(client, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "admin-buscas-teste")
    token = "cliente-admin-" + "c" * 24
    salvo = client.post(
        "/api/buscas/salvar",
        json=_payload_busca("Busca admin"),
        headers={"X-Client-Token": token},
    )
    assert salvo.status_code == 200
    busca_id = salvo.json()["id"]

    resposta = client.get(
        "/api/buscas/listar", headers={"X-Admin-Token": "admin-buscas-teste"}
    )
    assert resposta.status_code == 200
    assert any(b["id"] == busca_id for b in resposta.json()["buscas"])

    client.delete(
        f"/api/buscas/{busca_id}",
        headers={"X-Admin-Token": "admin-buscas-teste"},
    )


def test_admin_token_nao_e_aceito_em_query_string(client, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "admin-query-teste")
    resposta = client.post(
        "/api/catmat/recarregar-cache",
        params={"tipo": "invalido", "token": "admin-query-teste"},
    )
    assert resposta.status_code == 403
