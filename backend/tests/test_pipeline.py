import os

os.environ["ENABLE_LLM"] = "false"

from app.services.dispatcher import generate_recommendations
from app.services.mock_data import generate_mock_request_payload
from app.services.routing import build_route_nearest_neighbor
from app.services.scoring import _tier_from_score, score_alert
from app.models.schemas import GPS


def test_tier_thresholds():
    assert _tier_from_score(80) == "CRITICAL"
    assert _tier_from_score(79) == "HIGH"
    assert _tier_from_score(50) == "HIGH"
    assert _tier_from_score(25) == "MEDIUM"
    assert _tier_from_score(24) == "LOW"


def test_scoring_is_deterministic_and_maps_skills():
    payload = generate_mock_request_payload(num_alerts=20, num_techs=4, seed=7)
    for alert in payload.alerts:
        a, b = score_alert(alert), score_alert(alert)
        assert (a.score, a.tier, a.required_skills) == (b.score, b.tier, b.required_skills)
        assert a.required_skills  # always at least "general"


def test_nearest_neighbor_route_visits_each_stop_once():
    start = GPS(lat=23.78, lon=90.41)
    stops = [GPS(lat=23.80, lon=90.41), GPS(lat=23.79, lon=90.41), GPS(lat=23.81, lon=90.41)]
    order, km = build_route_nearest_neighbor(start, stops)
    assert order == [1, 0, 2]
    assert km > 0


def test_end_to_end_without_llm():
    payload = generate_mock_request_payload(num_alerts=10, num_techs=4, seed=42)
    res = generate_recommendations(payload)
    scores = [a.priority_score for a in res.ranked_alerts]
    assert scores == sorted(scores, reverse=True)
    assert len(res.assignments) == len(payload.alerts)
    assert res.manager_summary.startswith("Rule-based summary (LLM not used):")
