"""Runs both scripts against a local server and checks the requests they send."""

import os
import subprocess
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Handler(BaseHTTPRequestHandler):
    def answer(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        self.server.requests.append((self.command, self.path, dict(self.headers), body))
        failures = self.server.failures
        failed = failures.get(self.path, 0) > 0
        if failed:
            failures[self.path] -= 1
        self.send_response(500 if failed else 200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_POST = answer

    def log_message(self, *args):
        pass


class ScriptTest(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.server.requests = []
        self.server.failures = {}
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def run_script(self, script, **env):
        return subprocess.run(
            ["bash", str(ROOT / script)],
            env={"PATH": os.environ["PATH"], **env},
            capture_output=True,
            text=True,
        )

    def notify(self, **env):
        env.setdefault("NTFY_URL", f"{self.url}/topic")
        env.setdefault("RUN_URL", "https://github.com/me/my-app/actions/runs/1")
        return self.run_script("notify/notify.sh", **env)

    def deploy(self, **env):
        return self.run_script("deploy/deploy.sh", FIRST_WAIT="0", RETRY_WAIT="0", ATTEMPTS="3", **env)

    def test_success(self):
        result = self.notify(
            STATUS="success",
            APP_NAME="My App",
            APP_URL="https://app.example.com/",
            IMAGES="ghcr.io/me/ui:latest\n\nghcr.io/me/api:latest\n",
            STARTED_AT=str(int(time.time()) - 125),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        method, path, headers, body = self.server.requests[0]
        self.assertEqual((method, path), ("POST", "/topic"))
        self.assertEqual(headers["Title"], "Build & Deploy Success")
        self.assertEqual(headers["Priority"], "default")
        self.assertEqual(headers["Tags"], "green_circle")
        self.assertEqual(headers["Icon"], "https://app.example.com/icon-512.png")
        self.assertEqual(headers["Actions"], "view, Open My App, https://app.example.com")
        self.assertRegex(
            body,
            r"^Image: ghcr.io/me/ui:latest\nImage: ghcr.io/me/api:latest\n"
            r"Arcane deployment triggered.\nDuration: 2m [5-9]s\n$",
        )

    def test_failure(self):
        self.notify(STATUS="failure", APP_NAME="My App", APP_URL="https://app.example.com", IMAGES="ghcr.io/me/ui:latest")
        _, _, headers, body = self.server.requests[0]
        self.assertEqual(headers["Title"], "Build & Deploy Failed")
        self.assertEqual(headers["Priority"], "high")
        self.assertEqual(headers["Actions"], "view, View Logs, https://github.com/me/my-app/actions/runs/1")
        self.assertEqual(body, "Build or deployment failed.\nCheck GitHub Actions logs for details.\n")

    def test_package(self):
        self.notify(
            STATUS="success",
            TITLE="my-package v1.0.0 Published",
            TAGS="package,green_circle",
            MESSAGE="Published $(id) `id`",
            ICON_URL="https://example.com/icon.png",
            LINK_LABEL="View on npm",
            LINK_URL="https://www.npmjs.com/package/my-package",
        )
        _, _, headers, body = self.server.requests[0]
        self.assertEqual(headers["Title"], "my-package v1.0.0 Published")
        self.assertEqual(headers["Tags"], "package,green_circle")
        self.assertEqual(headers["Icon"], "https://example.com/icon.png")
        self.assertEqual(headers["Actions"], "view, View on npm, https://www.npmjs.com/package/my-package")
        self.assertEqual(body, "Published $(id) `id`\n")

    def test_without_app_url(self):
        self.notify(STATUS="success")
        headers = self.server.requests[0][2]
        self.assertNotIn("Icon", headers)
        self.assertNotIn("Actions", headers)

    def test_notification_is_optional(self):
        self.assertEqual(self.notify(STATUS="success", NTFY_URL="").returncode, 0)
        self.assertEqual(self.server.requests, [])

    def test_failed_notification_is_only_a_warning(self):
        self.server.failures["/topic"] = 1
        result = self.notify(STATUS="success")
        self.assertEqual(result.returncode, 0)
        self.assertIn("::warning::", result.stdout)

    def test_unknown_status(self):
        self.assertEqual(self.notify(STATUS="cancelled").returncode, 1)
        self.assertEqual(self.server.requests, [])

    def test_deploy_waits_for_the_app(self):
        self.server.failures["/icon-512.png"] = 2
        result = self.deploy(ARCANE_WEBHOOK_URL=f"{self.url}/hook", APP_URL=f"{self.url}/")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            [request[:2] for request in self.server.requests],
            [("POST", "/hook")] + [("GET", "/icon-512.png")] * 3,
        )
        self.assertNotIn("::warning::", result.stdout)

    def test_deploy_warns_when_the_app_stays_away(self):
        self.server.failures["/icon-512.png"] = 9
        result = self.deploy(ARCANE_WEBHOOK_URL=f"{self.url}/hook", APP_URL=self.url)
        self.assertEqual(result.returncode, 0)
        self.assertIn("::warning::", result.stdout)

    def test_deploy_fails_when_the_webhook_fails(self):
        self.server.failures["/hook"] = 1
        result = self.deploy(ARCANE_WEBHOOK_URL=f"{self.url}/hook", APP_URL=self.url)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(self.server.requests), 1)

    def test_deploy_is_optional(self):
        self.assertEqual(self.deploy(APP_URL=self.url).returncode, 0)
        self.assertEqual(self.server.requests, [])


if __name__ == "__main__":
    unittest.main()
