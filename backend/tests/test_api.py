"""End-to-end API tests covering analysis, persistence, export, chat, SSE, and analytics."""

import json


def test_health_endpoint_reports_local_fallback(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["ai_provider"] in {"local", "gemini", "openai"}
    assert "local" in body["available_providers"]
    assert "X-Request-ID" in resp.headers


def test_samples_endpoint_returns_curated_presets(client):
    resp = client.get("/api/v1/samples")
    assert resp.status_code == 200
    presets = resp.json()
    assert len(presets) >= 3
    assert any(p["input_mode"] == "diff" for p in presets)


def test_analyze_python_detects_security_and_ast_issues(client):
    payload = {
        "title": "Vulnerable Auth Check",
        "language": "python",
        "input_mode": "code",
        "filename": "auth.py",
        "focus_areas": ["security", "bugs", "quality"],
        "provider": "local",
        "code": (
            'API_KEY = "sk_test_1234567890abcdef"\n'
            "import pickle\n"
            "def login(cursor, user, items=[]):\n"
            '    cursor.execute(f"SELECT * FROM users WHERE name = \'{user}\'")\n'
            "    try:\n"
            "        return pickle.loads(items[0])\n"
            "    except:\n"
            "        pass\n"
        ),
    }
    resp = client.post("/api/v1/reviews/analyze", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["provider_used"] == "local"
    assert data["overall_score"] < 60
    assert data["risk_level"] == "critical"
    rule_ids = {f["rule_id"] for f in data["findings"]}
    assert "SEC-SECRET-001" in rule_ids
    assert "SEC-SQLI-001" in rule_ids
    assert "SEC-DESER-001" in rule_ids
    assert "PY-BUG-002" in rule_ids
    assert "PY-BUG-003" in rule_ids

    # Fetch detail & list filtering
    detail = client.get(f"/api/v1/reviews/{data['id']}")
    assert detail.status_code == 200
    listed = client.get("/api/v1/reviews?language=python&search=Vulnerable")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    # Export Markdown report
    md_resp = client.get(f"/api/v1/reviews/{data['id']}/export?format=markdown")
    assert md_resp.status_code == 200
    assert "text/markdown" in md_resp.headers["content-type"]
    assert "Vulnerable Auth Check" in md_resp.text

    # Delete review
    del_resp = client.delete(f"/api/v1/reviews/{data['id']}")
    assert del_resp.status_code == 204
    assert client.get(f"/api/v1/reviews/{data['id']}").status_code == 404


def test_clean_code_receives_high_score(client):
    payload = {
        "title": "Clean Math Helper",
        "language": "python",
        "input_mode": "code",
        "provider": "local",
        "code": "def add(a: int, b: int) -> int:\n    return a + b\n",
    }
    resp = client.post("/api/v1/reviews/analyze", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["overall_score"] >= 90
    assert data["complexity_grade"] == "A"
    assert data["risk_level"] == "low"


def test_validation_rejects_blank_code(client):
    resp = client.post(
        "/api/v1/reviews/analyze",
        json={"title": "Empty", "language": "python", "code": "   \n  "},
    )
    assert resp.status_code == 422


def test_chat_and_sse_streaming_and_analytics(client):
    create = client.post(
        "/api/v1/reviews/analyze",
        json={
            "title": "React Feed Check",
            "language": "tsx",
            "input_mode": "code",
            "provider": "local",
            "code": '<div dangerouslySetInnerHTML={{ __html: userHtml }} />',
        },
    )
    assert create.status_code == 201
    review_id = create.json()["id"]

    # JSON chat endpoint
    chat_resp = client.post(
        f"/api/v1/reviews/{review_id}/chat",
        json={"message": "Explain the security risks", "provider": "local"},
    )
    assert chat_resp.status_code == 200
    assert "security" in chat_resp.json()["assistant_message"]["content"].lower()

    # SSE streaming endpoint
    events = []
    with client.stream(
        "POST",
        f"/api/v1/reviews/{review_id}/chat/stream",
        json={"message": "How do I fix this?", "provider": "local"},
    ) as stream_resp:
        assert stream_resp.status_code == 200
        for line in stream_resp.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))

    event_types = [e["type"] for e in events]
    assert event_types[0] == "user"
    assert "delta" in event_types
    assert event_types[-1] == "done"

    # Analytics reflects created review & finding
    analytics = client.get("/api/v1/analytics")
    assert analytics.status_code == 200
    body = analytics.json()
    assert body["total_reviews"] == 1
    assert body["critical_open"] >= 1
    assert "tsx" in body["language_breakdown"]


def test_finding_resolution_compare_and_sarif_export(client):
    # Create baseline review with security issues
    before = client.post(
        "/api/v1/reviews/analyze",
        json={
            "title": "Auth v1 (Before)",
            "language": "python",
            "input_mode": "code",
            "filename": "auth.py",
            "provider": "local",
            "code": (
                'API_SECRET = "sk_live_1234567890abcdef"\n'
                "def check(cursor, email):\n"
                '    cursor.execute(f"SELECT * FROM users WHERE email = \'{email}\'")\n'
            ),
        },
    ).json()

    # Create improved target review
    after = client.post(
        "/api/v1/reviews/analyze",
        json={
            "title": "Auth v2 (After Fix)",
            "language": "python",
            "input_mode": "code",
            "filename": "auth.py",
            "provider": "local",
            "code": (
                "def check(cursor, email: str) -> None:\n"
                '    cursor.execute("SELECT id, email FROM users WHERE email = %s", (email,))\n'
            ),
        },
    ).json()

    # Toggle a finding status -> resolved
    finding_id = before["findings"][0]["id"]
    patch = client.patch(
        f"/api/v1/reviews/findings/{finding_id}",
        json={"status": "resolved"},
    )
    assert patch.status_code == 200
    assert patch.json()["status"] == "resolved"

    refreshed = client.get(f"/api/v1/reviews/{before['id']}").json()
    assert refreshed["resolved_count"] == 1

    # Compare before vs after
    cmp_resp = client.get(
        f"/api/v1/reviews/compare?base_id={before['id']}&target_id={after['id']}"
    )
    assert cmp_resp.status_code == 200
    cmp_data = cmp_resp.json()
    assert cmp_data["overall_delta"] > 0
    assert len(cmp_data["resolved_findings"]) >= 2

    # SARIF 2.1.0 export
    sarif_resp = client.get(f"/api/v1/reviews/{before['id']}/sarif")
    assert sarif_resp.status_code == 200
    sarif = sarif_resp.json()
    assert sarif["version"] == "2.1.0"
    assert sarif["runs"][0]["tool"]["driver"]["name"] == "DevLens AI"
    assert len(sarif["runs"][0]["results"]) >= 1


def test_github_url_validation_and_resolution(client):
    from app.services.github_importer import resolve_github_target

    # SSRF guard rejects non-GitHub hosts
    bad = client.post(
        "/api/v1/reviews/import-github",
        json={"url": "http://127.0.0.1:8000/secret"},
    )
    assert bad.status_code == 422

    # PR URL resolves to .diff
    fetch_url, title, filename, mode = resolve_github_target(
        "https://github.com/octocat/hello-world/pull/42"
    )
    assert fetch_url == "https://github.com/octocat/hello-world/pull/42.diff"
    assert mode == "diff"
    assert "PR #42" in title
    assert filename.endswith(".diff")

    # Blob URL resolves to raw.githubusercontent.com
    raw_url, _, raw_name, raw_mode = resolve_github_target(
        "https://github.com/octocat/hello-world/blob/main/src/app.py"
    )
    assert raw_url == "https://raw.githubusercontent.com/octocat/hello-world/main/src/app.py"
    assert raw_name == "app.py"
    assert raw_mode == "code"

