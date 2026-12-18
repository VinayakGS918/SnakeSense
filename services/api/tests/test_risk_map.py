from fastapi.testclient import TestClient


def test_risk_map_geojson_aggregated_cells_only_and_metrics(client: TestClient):
    resp_july = client.get("/api/v1/risk-map?month=7")
    assert resp_july.status_code == 200
    body = resp_july.json()
    assert body["type"] == "FeatureCollection"
    assert body["month"] == 7
    assert body["is_synthetic"] is True
    assert "SYNTHETIC" in body["synthetic_notice"]
    assert len(body["features"]) >= 5

    # Every feature must be an aggregated Polygon grid cell, never a Point victim coordinate
    for feat in body["features"]:
        assert feat["geometry"]["type"] == "Polygon"
        props = feat["properties"]
        assert "reporting_coverage_score" in props
        assert "uncertainty_low_95" in props
        assert "uncertainty_high_95" in props
        assert props["uncertainty_high_95"] >= props["uncertainty_low_95"]

    # Monsoon month (July) should have higher mean predicted count than winter (Jan)
    resp_jan = client.get("/api/v1/risk-map?month=1")
    assert resp_jan.status_code == 200
    mean_july = sum(f["properties"]["predicted_incidents"] for f in body["features"]) / len(body["features"])
    mean_jan = sum(f["properties"]["predicted_incidents"] for f in resp_jan.json()["features"]) / len(
        resp_jan.json()["features"]
    )
    assert mean_july > mean_jan

    metrics = client.get("/api/v1/risk-map/metrics")
    assert metrics.status_code == 200
    m = metrics.json()
    assert m["is_synthetic"] is True
    assert len(m["models"]) == 2
    assert len(m["by_region"]) >= 4
