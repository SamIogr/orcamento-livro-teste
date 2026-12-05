# Registro de mudanças (Changelog)

Todas as mudanças relevantes do **Calculador de Orçamento** são registradas neste arquivo.

O formato segue a convenção [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), e o projeto adota o [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Não lançado]

### Adicionado
- Testes automáticos com `pytest` e execução contínua no GitHub Actions (Capítulo 13).

## [1.0.0] - 2026-12-04

Primeira versão estável para uso no terminal, com histórico persistente e documentação publicada.

### Adicionado
- Total de unidades no recibo (`contar_unidades`).
- Documentação publicada em `docs/index.md` para o GitHub Pages.
- Registro de mudanças (`CHANGELOG.md`) seguindo Keep a Changelog.
- Modelos de issue e de pull request, `CODEOWNERS` e guia de contribuição (`CONTRIBUTING.md`).

### Alterado
- Exemplo de como configurar a pasta de dados na documentação.

## [0.7.0] - 2026-12-03

### Adicionado
- Salvamento e leitura do histórico de orçamentos em JSON (`armazenamento.py`).
- Exportação do histórico para planilhas em CSV.
- Tratamento de arquivos ausentes ou corrompidos.

## [0.5.0] - 2026-12-03

### Adicionado
- Estrutura de pacote em `src/orcamento/`, `tests/` e `docs/`.
- Manifesto `pyproject.toml` com o comando `orcamento`.
- Tabela formatada no terminal usando a biblioteca `rich`.
