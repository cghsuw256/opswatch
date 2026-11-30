"""Exercise both published sites after `docker compose up --build --wait`."""

import json
from http.cookiejar import CookieJar
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener


def main():
    for port, csrf_cookie in ((8000, "csrftoken"), (8001, "intranet_csrf")):
        base = f"http://127.0.0.1:{port}"
        cookies = CookieJar()
        client = build_opener(HTTPCookieProcessor(cookies))
        with client.open(f"{base}/login/", timeout=5) as response:
            assert response.status == 200
        token = next(cookie.value for cookie in cookies if cookie.name == csrf_cookie)
        request = Request(f"{base}/login/", data=urlencode({
            "username": "maint" if port == 8000 else "verify14",
            "password": "maint123" if port == 8000 else "Verify!2026Abc",
            "csrfmiddlewaretoken": token,
        }).encode())
        with client.open(request, timeout=5) as response:
            assert json.load(response)["success"] is True
        with client.open(f"{base}/static/opswatch/app.css", timeout=5) as response:
            assert response.status == 200
        with client.open(f"{base}/admin/diagnostics/", timeout=5) as response:
            assert response.status == 200
        if port == 8000:
            target = "127.0.0.1; cat /opt/opswatch/data/unit_members.csv; printf '%s' linux | tr a-z A-Z"
            with client.open(f"{base}/admin/diagnostics/?{urlencode({'target': target})}", timeout=15) as response:
                page = response.read().decode()
                assert "han.seoyun@21edu.mil.invalid" in page
                assert "LINUX" in page
                assert "종료 코드 0" in page
        else:
            # Query-string shell syntax must not execute on the patched site.
            with client.open(f"{base}/admin/diagnostics/?{urlencode({'target': '127.0.0.1; echo SHOULD_NOT_RUN'})}", timeout=5) as response:
                assert "SHOULD_NOT_RUN" not in response.read().decode()
        print(f"Site {port}: login, static files and diagnostics OK")


if __name__ == "__main__":
    main()
