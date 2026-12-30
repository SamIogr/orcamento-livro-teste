# Decisão 3: quando trocar o SQLite pelo PostgreSQL

**Situação:** aceita (30 dez. 2026). Completa a decisão 1 (SQLite como banco do MVP).

## Contexto

O projeto grava os orçamentos num arquivo SQLite desde o Capítulo 16. Em
produção, a API vai rodar com mais de um processo, e talvez em mais de uma
máquina. O teste `2-pratica/postgres/escritas_juntas.py` pôs oito atendentes
gravando ao mesmo tempo, cada um com a transação aberta por 50 ms:

- SQLite: 10 a 12 das 80 gravações falharam com "database is locked", em 4,2 a 4,6 s;
- PostgreSQL 19: as 80 gravações passaram, em 1,2 a 1,4 s.

## Decisão

1. Enquanto a API rodar numa máquina só, com pouco movimento, fica o SQLite,
   com backup diário e ensaio de restauração (`3-profundidade/backup/`).
2. Trocar para um PostgreSQL gerenciado quando acontecer o primeiro destes:
   mais de uma máquina rodando a API; erros "database is locked" no registro;
   ou a necessidade de dar acesso só de leitura a outra equipe.
3. O app entra no banco com um papel que só lê e grava (`menor_privilegio.sql`).
   As migrações rodam com outro papel, o dono das tabelas.

## Consequências

- O repositório (Capítulo 16) já separa o domínio do banco: a troca muda um
  adaptador, não as regras do orçamento.
- O PostgreSQL gerenciado custa por mês e precisa de `pg_dump` no backup.
- As migrações passam a seguir o expandir e contrair (Capítulo 33, seção 11).
