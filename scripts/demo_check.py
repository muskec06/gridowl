# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Called by demo.sh --check: sign in to the app and ask the simulator for its subscriptions."""

import os

import httpx2

APP = "http://127.0.0.1:8000/api"
PORTAL = "http://127.0.0.1:8100/portal-b/aril-portalserver/customer-rest-api"

with httpx2.Client(timeout=30) as http:
    login = {
        "email": os.environ["GRIDOWL_ADMIN_EMAIL"],
        "password": os.environ["GRIDOWL_ADMIN_PASSWORD"],
    }
    http.post(f"{APP}/login", json=login).raise_for_status()
    me = http.get(f"{APP}/me").raise_for_status().json()
    print(f"app: signed in as {me['role']} of {me['organization']['name']}")

    token = http.put(f"{PORTAL}/generate-token", json={"UserCode": "demo", "Password": "demo"})
    answer = http.post(
        f"{PORTAL}/proxy-aril/GetCustomerPortalSubscriptions",
        json={"PageNumber": 1, "PageSize": 10},
        headers={"aril-service-token": token.raise_for_status().json()},
    )
    titles = [row["Title"] for row in answer.raise_for_status().json()["ResultList"]]
    print(f"simulator: {len(titles)} subscriptions ({', '.join(titles)})")
print("demo: OK")
