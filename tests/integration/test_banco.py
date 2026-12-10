from radar_macro.banco import conectar


def test_parametro_vale_mais_que_o_ambiente(banco_migrado):
    with conectar(dbname=banco_migrado) as conexao:
        [banco] = conexao.execute("SELECT current_database()").fetchone()
        autocommit = conexao.autocommit

    assert banco == banco_migrado
    assert autocommit
