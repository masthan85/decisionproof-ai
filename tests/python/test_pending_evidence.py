import pytest


@pytest.mark.parametrize("awarded", [True, False])
def test_pending_document_blocks_award(client, h, demo_event, awarded):
    url = f"/api/events/{demo_event}"
    buyer = h["buyer"]
    cid = client.get(url + "/clarifications", headers=buyer).json()[0]["id"]
    client.post(f"/api/clarifications/{cid}", headers=buyer, json={"action": "approve"}).raise_for_status()
    client.post(f"/api/supplier/clarifications/{cid}/reply", headers=h["Supplier D"],
                json={"text": "Our fixed price for data migration is £7,500."}).raise_for_status()
    version = client.get(url + "/versions", headers=buyer).json()[-1]["version"]
    args = dict(headers=h["approver"], json={"action": "approve", "version": version})
    if awarded:
        client.post(url + "/award", **args).raise_for_status()
    client.post(url + "/documents", headers=buyer, data={"supplier": "Supplier D"},
                files={"file": ("more.txt", "Licence £80,000.".encode(), "text/plain")}).raise_for_status()
    if awarded:
        assert client.get(url, headers=buyer).json()["award"]["stale"]
    assert client.post(url + "/award", **args).status_code == 409
