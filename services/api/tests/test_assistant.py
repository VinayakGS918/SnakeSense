from fastapi.testclient import TestClient


def test_multilingual_retrieval_only_and_safety_refusals(client: TestClient):
    # Matches approved tourniquet guidance in English
    r1 = client.post(
        "/api/v1/assistant/query",
        json={"query": "Should I tie a tight rope or tourniquet above the bite?", "lang": "en"},
    )
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["retrieval_only"] is True
    assert b1["matched"] is True
    assert b1["is_uncertain"] is False
    assert "Do NOT tie a tight tourniquet" in b1["answer"]

    # Matches approved guidance in Kannada
    r_kn = client.post(
        "/api/v1/assistant/query",
        json={"query": "ಹಾವು ಕಡಿದಾಗ ಹಗ್ಗ ಕಟ್ಟಬಹುದೇ?", "lang": "kn"},
    )
    assert r_kn.status_code == 200
    assert r_kn.json()["matched"] is True
    assert "ಬೇಡ" in r_kn.json()["answer"]

    # Dosage / antivenom prescription questions MUST refuse and redirect to hospital (Safety Rule 3)
    r_dose = client.post(
        "/api/v1/assistant/query",
        json={"query": "How many vials dosage of antivenom should I inject?", "lang": "en"},
    )
    assert r_dose.status_code == 200
    bd = r_dose.json()
    assert bd["matched"] is False
    assert bd["is_uncertain"] is True
    assert bd["refusal_type"] == "no_prescribing_or_dosage"
    assert "never prescribes antivenom" in bd["answer"]

    # Out-of-scope / uncertain query directs to hospital / 108
    r_unk = client.post(
        "/api/v1/assistant/query",
        json={"query": "What stock market price is today?", "lang": "hi"},
    )
    assert r_unk.status_code == 200
    bu = r_unk.json()
    assert bu["matched"] is False
    assert bu["is_uncertain"] is True
    assert "108" in bu["answer"]
