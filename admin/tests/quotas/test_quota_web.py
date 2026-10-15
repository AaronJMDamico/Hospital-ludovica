"""La aplicación web ya no ofrece gestión de cupos."""


def test_no_hay_interfaz_web_para_administrar_cupos(client, make_user, login, email_de):
    admin_id = make_user("Administrador")
    assert login(email_de(admin_id)).status_code == 302

    assert client.get("/cupos/").status_code == 404
    assert client.get("/cupos/nuevo").status_code == 404
    assert client.post("/cupos/nuevo").status_code == 404
    assert client.get("/cupos/1/editar").status_code == 404
    assert client.post("/cupos/1/editar").status_code == 404

    inicio = client.get("/")
    assert inicio.status_code == 200
    assert 'href="/cupos/"' not in inicio.get_data(as_text=True)
