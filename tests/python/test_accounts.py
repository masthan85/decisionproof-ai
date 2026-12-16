import secrets


def test_new_buyer_has_private_empty_workspace(client, h):
    credentials = dict(username="buyer_"+secrets.token_hex(5), password=secrets.token_urlsafe(22),
                       purpose="Business", name="Sample Buyer")
    registration = client.post("/api/auth/local/register", json=credentials)
    assert registration.status_code == 200
    token = registration.json()["token"]
    headers = {"Authorization": "Bearer " + token}
    assert client.get("/api/events", headers=headers).json() == []
    assert client.post("/api/demo/reset", headers=headers).status_code == 403
    assert client.post("/api/auth/local/login", json={**credentials,"password":"another-long-test-password"}).status_code == 403
    assert client.post("/api/auth/local/register", json=credentials).status_code == 409
    event = client.post("/api/events", headers=headers, json=dict(title="Sample CRM",requirement="We need CRM licences with migration and support for 12 months."))
    assert event.status_code in (200,201)
    assert client.get("/api/events/"+str(event.json()["id"]),headers=h["buyer"]).status_code == 404
    assert client.post("/api/auth/logout",headers=headers).status_code == 200
    assert client.get("/api/events",headers=headers).status_code == 401
    login = client.post("/api/auth/local/login",json=credentials)
    assert login.status_code == 200
    assert len(client.get("/api/events",headers={"Authorization":"Bearer "+login.json()["token"]}).json()) == 1
