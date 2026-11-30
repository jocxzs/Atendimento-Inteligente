# Atendimento Inteligente via WhatsApp

Backend que recebe a mensagem de um cliente, classifica com IA (Gemini), gera um JSON de roteamento para o departamento correto e sugere uma resposta para o funcionário.

```
Cliente → POST /mensagens → IA → JSON → departamento + resposta sugerida
```

> Status: estrutura base pronta, com a IA em modo stub (resposta fixa). Gemini e WhatsApp entram nas próximas partes.

## Departamentos

`financeiro`, `suporte_tecnico`, `cancelamento`, `outros` (editáveis no enum `Departamento`, em `app/schemas.py`).

## Como rodar

Requer Python 3.10+.

```bash
# 1. criar e ativar o ambiente virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1      # Windows PowerShell
# .venv\Scripts\activate          # Windows CMD
# source .venv/bin/activate       # Linux/Mac

# 2. instalar dependências
pip install -r requirements.txt

# 3. iniciar o servidor
python -m uvicorn app.main:app --reload
```

Crie um `.env` na raiz (a chave só é usada a partir da integração com o Gemini):

```
GEMINI_API_KEY=sua_chave_aqui
GEMINI_MODEL=gemini-2.5-flash
```

Se o PowerShell bloquear scripts: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Testando

Acesse http://localhost:8000/docs ou:

```bash
curl -X POST http://localhost:8000/mensagens \
  -H "Content-Type: application/json" \
  -d '{"telefone": "5519999999999", "texto": "Fui cobrado duas vezes no cartão!"}'
```

## Testes

Não chamam o Gemini, então não gastam token nem precisam de chave de API.

```bash
pip install -r requirements-dev.txt
python -m pytest -v
```

| Arquivo | O que testa |
|---|---|
| `tests/test_pre_processamento.py` | Regras de limpeza, respostas automáticas, descartes, duplicadas e limite por minuto |
| `tests/test_schemas.py` | Contrato do JSON (departamentos, limites de confiança, campos obrigatórios) |
| `tests/test_api.py` | API de ponta a ponta, incluindo a prova de que a IA só é chamada quando necessário |

## Estrutura

```
app/
├── main.py              # inicializa o FastAPI
├── config.py            # variáveis de ambiente
├── schemas.py           # contrato do JSON (Pydantic)
├── routers/mensagens.py # POST /mensagens
├── services/ia_service.py  # análise da mensagem (stub → Gemini)
└── services/pre_processamento.py  # regras antes da IA
tests/                   # testes automatizados
```

## Roadmap

- [x] Estrutura base e contrato do JSON
- [x] Pré-processamento e testes automatizados
- [ ] Integração com o Gemini (saída estruturada)
- [ ] Sinalização de triagem humana para baixa confiança
- [ ] Webhook do WhatsApp Cloud API
