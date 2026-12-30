"""Sessões: o token é sorteado, vale por um turno e só o hash fica guardado."""

from datetime import datetime, timedelta

from orcamento.adaptadores.sessoes import DURACAO_DA_SESSAO, Sessoes


def test_sessao_vence_depois_de_um_turno():
    agora = [datetime(2026, 12, 7, 8, 0, 0)]
    sessoes = Sessoes(relogio=lambda: agora[0])
    token = sessoes.abrir("ana")
    assert len(token) == 43  # 32 bytes em Base64url, sem o "=" do fim
    agora[0] += DURACAO_DA_SESSAO - timedelta(seconds=1)
    assert sessoes.usuario(token) == "ana"
    agora[0] += timedelta(seconds=1)
    assert sessoes.usuario(token) is None


def test_tokens_diferentes_e_nao_guardados_como_texto():
    sessoes = Sessoes()
    um, outro = sessoes.abrir("ana"), sessoes.abrir("ana")
    assert um != outro
    assert um not in repr(vars(sessoes))
    assert sessoes.usuario("token inventado") is None
