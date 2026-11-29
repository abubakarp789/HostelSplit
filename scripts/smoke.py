"""End-to-end HTTP smoke check against a live HostelSplit deployment.

Usage:
    uv run --project backend --no-sync python scripts/smoke.py https://hostelsplit-391620382008.asia-south1.run.app
"""

import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def _request(method: str, url: str, *, token: str = "", payload: dict | None = None) -> tuple[int, dict | None]:
    headers: dict[str, str] = {}
    body: bytes | None = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")

    req = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else None)
    except HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return err.code, parsed


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].startswith(("http://", "https://")):
        print("Usage: python scripts/smoke.py <base_url>")
        return 1

    base_url = sys.argv[1].rstrip("/")
    household_id = ""
    token = ""

    try:
        status, body = _request("GET", f"{base_url}/api/health")
        if status != 200 or (body or {}).get("status") != "ok":
            print(f"FAIL: GET /api/health returned {status}")
            return 1
        print("PASS: GET /api/health -> 200 ok")

        status, sample = _request("POST", f"{base_url}/api/households/sample")
        if status != 201 or not sample or not sample.get("household_id") or not sample.get("token"):
            print(f"FAIL: POST /api/households/sample returned {status}")
            return 1
        household_id = sample["household_id"]
        token = sample["token"]
        members = sample.get("members") or []
        expenses = sample.get("expenses") or []
        if len(members) < 2 or not expenses:
            print("FAIL: Sample household missing seeded members or expenses")
            return 1
        print(f"PASS: POST /api/households/sample -> 201 ({household_id})")

        ali_id = members[0]["id"]
        bilal_id = members[1]["id"]
        expense_date = expenses[0]["expense_date"]

        status, _ = _request(
            "POST",
            f"{base_url}/api/households/{household_id}/expenses",
            token=token,
            payload={
                "title": "Smoke Test Tea",
                "payer_id": ali_id,
                "amount_paisa": 20_000,
                "expense_date": expense_date,
                "participant_ids": [ali_id, bilal_id],
            },
        )
        if status != 201:
            print(f"FAIL: POST expense returned {status}")
            return 1
        print("PASS: POST expense -> 201")

        status, snap = _request("GET", f"{base_url}/api/households/{household_id}", token=token)
        balances = (snap or {}).get("balances") or {}
        if status != 200 or not balances or sum(balances.values()) != 0:
            print(f"FAIL: GET balances returned {status} (sum={sum(balances.values()) if balances else 'missing'})")
            return 1
        if snap.get("total_expenses_paisa") != 440_000:
            print(f"FAIL: Unexpected total_expenses_paisa={snap.get('total_expenses_paisa')}")
            return 1
        print("PASS: GET balances -> 200 (sum=0, total_expenses_paisa=440000)")
        return 0
    except URLError as err:
        print(f"FAIL: Network error: {err.reason}")
        return 1
    finally:
        if household_id and token:
            del_status, _ = _request("DELETE", f"{base_url}/api/households/{household_id}", token=token)
            if del_status == 204:
                print(f"PASS: DELETE /api/households/{household_id} -> 204")
            else:
                print(f"FAIL: DELETE cleanup returned {del_status}")


if __name__ == "__main__":
    raise SystemExit(main())
