"""Curated realistic code & PR diff presets for instant interactive demos."""

from app.schemas import SamplePresetOut

SAMPLE_PRESETS: list[SamplePresetOut] = [
    SamplePresetOut(
        id="python-auth-sqli",
        title="FastAPI Auth & User Lookup Service",
        description="Realistic Python backend snippet with SQL injection, hardcoded secret, weak hashing, and bare exception handling.",
        language="python",
        input_mode="code",
        filename="auth_service.py",
        focus_areas=["security", "bugs", "quality"],
        tags=["Security", "Python", "FastAPI"],
        code='''import hashlib
import pickle
import requests

API_SECRET = "sk_live_demo_9f8a7b6c5d4e3f2a1b"


def login_user(cursor, email, password, tags=[]):
    password_hash = hashlib.md5(password.encode()).hexdigest()
    query = f"SELECT * FROM users WHERE email = '{email}' AND password_hash = '{password_hash}'"
    try:
        cursor.execute(query)
        row = cursor.fetchone()
        if not row:
            return None
        profile = pickle.loads(row["prefs_blob"])
        requests.post("https://audit.internal/login", json={"email": email}, verify=False)
        return {"user": row, "profile": profile, "tags": tags}
    except:
        pass
''',
    ),
    SamplePresetOut(
        id="react-ts-xss-perf",
        title="React User Feed Component",
        description="TypeScript React component showcasing XSS via dangerouslySetInnerHTML, missing AbortController, any typing, and N+1 fetches.",
        language="tsx",
        input_mode="code",
        filename="UserFeed.tsx",
        focus_areas=["security", "performance", "quality"],
        tags=["React", "TypeScript", "XSS"],
        code='''import React, { useEffect, useState } from "react";

export function UserFeed(props: any) {
  var [posts, setPosts] = useState<any[]>([]);

  useEffect(() => {
    fetch(`/api/users/${props.userId}/posts`)
      .then((res) => res.json())
      .then(async (items) => {
        const enriched = [];
        for (const item of items) {
          const author = await fetch(`/api/authors/${item.authorId}`).then((r) => r.json());
          if (item.status == "published") {
            enriched.push({ ...item, author });
          }
        }
        console.log("Loaded posts", enriched.length);
        setPosts(enriched);
      })
      .catch(() => {});
  }, [props.userId]);

  return (
    <div className="feed">
      {posts.map((post) => (
        <article
          key={post.id}
          dangerouslySetInnerHTML={{ __html: post.summaryHtml }}
        />
      ))}
    </div>
  );
}
''',
    ),
    SamplePresetOut(
        id="pr-diff-payments",
        title="PR #418: Checkout Webhook Handler",
        description="Unified Git diff introducing command injection risk, wildcard CORS, loose error swallowing, and a TODO item.",
        language="python",
        input_mode="diff",
        filename="webhooks/checkout.py",
        focus_areas=["security", "bugs", "performance"],
        tags=["PR Diff", "Security", "CI"],
        code='''diff --git a/webhooks/checkout.py b/webhooks/checkout.py
index 4c1b22a..9d81e44 100644
--- a/webhooks/checkout.py
+++ b/webhooks/checkout.py
@@ -12,10 +12,19 @@ from fastapi import APIRouter, Request
 router = APIRouter()
+WEBHOOK_TOKEN = "whsec_live_1234567890abcdef"
 
 @router.post("/webhook/stripe")
 async def handle_stripe_webhook(request: Request):
     payload = await request.json()
-    event_type = payload.get("type")
+    event_type = payload.get("type", "unknown")
+    # TODO: verify HMAC signature header before trusting payload
+    try:
+        subprocess.run(f"notify-ops --event {event_type}", shell=True)
+        resp = requests.post("https://billing.internal/sync", json=payload)
+        return {"ok": True, "status": resp.status_code}
+    except Exception:
+        return {"ok": False}
''',
    ),
    SamplePresetOut(
        id="java-order-repo",
        title="Java Order Repository Snippet",
        description="Enterprise Java example demonstrating weak hashing, SELECT *, SQL string concatenation, and stdout debug logging.",
        language="java",
        input_mode="code",
        filename="OrderRepository.java",
        focus_areas=["security", "performance", "quality"],
        tags=["Java", "SQL", "Backend"],
        code='''import java.security.MessageDigest;

public class OrderRepository {
    public String findOrder(String customerId, String token) throws Exception {
        MessageDigest md = MessageDigest.getInstance("MD5");
        String hash = new String(md.digest(token.getBytes()));
        String sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";
        System.out.println("Executing query: " + sql);
        return hash;
    }
}
''',
    ),
]
