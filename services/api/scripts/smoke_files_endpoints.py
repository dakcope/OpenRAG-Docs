import os
import sys
import urllib.error
import urllib.request


def request(url: str, method: str):
    req = urllib.request.Request(url, method=method)
    with urllib.request.urlopen(req, timeout=20) as response:
        status = response.status
        headers = dict(response.headers.items())
        if method == "GET":
            response.read(1)
        return status, headers


def assert_status(status: int, endpoint: str, method: str):
    if status != 200:
        raise AssertionError(f"{method} {endpoint}: expected 200, got {status}")


def assert_disposition(headers: dict, expected: str, endpoint: str, method: str):
    disposition = headers.get("Content-Disposition", "")
    if expected not in disposition:
        raise AssertionError(
            f"{method} {endpoint}: expected Content-Disposition to contain '{expected}', got '{disposition}'"
        )
    if "filename*=UTF-8''" not in disposition:
        raise AssertionError(
            f"{method} {endpoint}: expected UTF-8 filename* in Content-Disposition, got '{disposition}'"
        )


def main() -> int:
    api_base = os.getenv("API_BASE", "http://localhost:8000")
    doc_id = os.getenv("DOC_ID")
    if not doc_id:
        print("Set DOC_ID env var for smoke test, e.g. DOC_ID=<existing-doc-id>")
        return 2

    endpoints = [
        (f"{api_base}/api/files/{doc_id}/raw", "inline"),
        (f"{api_base}/api/files/{doc_id}/download", "attachment"),
    ]

    try:
        for endpoint, expected_disposition in endpoints:
            for method in ("HEAD", "GET"):
                status, headers = request(endpoint, method)
                assert_status(status, endpoint, method)
                assert_disposition(headers, expected_disposition, endpoint, method)
                content_type = headers.get("Content-Type", "")
                if not content_type:
                    raise AssertionError(f"{method} {endpoint}: missing Content-Type header")
                print(f"{method} OK {endpoint} Content-Type={content_type}")
    except urllib.error.HTTPError as exc:
        print(f"HTTP error: {exc.code} {exc.reason}")
        return 1
    except Exception as exc:
        print(f"Smoke test failed: {exc}")
        return 1

    print("Smoke test passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
