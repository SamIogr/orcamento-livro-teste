# A imagem do Calculador de Orçamento (Capítulo 33, seção 6).
# Construir: docker build -t orcamento:1.10.0 .
# Rodar:     docker run -p 8000:8000 -v orcamento-dados:/dados orcamento:1.10.0

# 1. A base: um Linux pequeno com o Python já instalado.
FROM python:3.14-slim

# Sem arquivos .pyc no disco e com a saída do programa direto no log.
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /app

# 2. O projeto. Só o que a API precisa: nada de testes, .git ou senhas.
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

# 3. Um usuário sem poderes: se alguém invadir a API, não vira dono da máquina.
RUN useradd --create-home --uid 10001 orcamento \
    && mkdir /dados && chown orcamento /dados
USER orcamento

# 4. A configuração vem do ambiente (Capítulo 12). O banco fica em /dados, um
# volume que sobrevive quando o contêiner é trocado por uma versão nova.
ENV ORCAMENTO_DADOS=/dados ORCAMENTO_LOG=json
VOLUME /dados
EXPOSE 8000

# 5. O próprio Docker pergunta à API, a cada 30 s, se ela está de pé.
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/saude', timeout=2)"

CMD ["uvicorn", "orcamento.adaptadores.api:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
