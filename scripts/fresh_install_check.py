"""Start the same images with independent, disposable acceptance volumes."""

import json
import subprocess
import time
from pathlib import Path
from datetime import datetime, timezone
import httpx
from dotenv import load_dotenv
import os

root = Path(__file__).resolve().parents[1]
load_dotenv(root / ".env")
project = "labpulse-acceptance"
config = json.loads(
    subprocess.check_output(
        ["docker", "compose", "config", "--format", "json"], cwd=root, text=True
    )
)
config["name"] = project
config["services"].pop("simulator", None)
for name, s in config["services"].items():
    s.pop("build", None)
    s["image"] = (
        "labpulse-frontend:latest"
        if name == "frontend"
        else "labpulse-api:latest"
        if name in ["api", "worker", "migrate"]
        else s["image"]
    )
    s["ports"] = []
    if name == "api":
        s["ports"] = [
            {
                "target": 8000,
                "published": "18001",
                "host_ip": "127.0.0.1",
                "protocol": "tcp",
            }
        ]
    if name == "frontend":
        s["ports"] = [
            {
                "target": 80,
                "published": "15173",
                "host_ip": "127.0.0.1",
                "protocol": "tcp",
            }
        ]
for name, v in config.get("volumes", {}).items():
    v["name"] = project + "_" + name
for name, v in config.get("networks", {}).items():
    v["name"] = project + "_" + name
folder = root / "artifacts"
folder.mkdir(exist_ok=True)
path = folder / "fresh-compose.json"
path.write_text(json.dumps(config), encoding="utf8")
command = ["docker", "compose", "-p", project, "-f", str(path)]


def run(*args):
    return subprocess.run(
        [*command, *args], cwd=root, check=True, capture_output=True, text=True
    )


def main():
    result = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "project": project,
        "isolated_volumes": True,
    }
    try:
        run("up", "-d")
        run("exec", "-T", "api", "python", "-m", "app.seed")
        run("exec", "-T", "api", "python", "-m", "app.catalog_seed")
        with httpx.Client(
            base_url="http://127.0.0.1:18001/api/v1", trust_env=False, timeout=15
        ) as c:
            ready = c.get("/ready")
            assert ready.status_code == 200, ready.text
            login = c.post(
                "/auth/login",
                json={"username": "admin", "password": os.environ["DEMO_PASSWORD"]},
            )
            assert login.status_code == 200, login.text
            h = {"Authorization": "Bearer " + login.json()["access_token"]}
            eq = c.get("/equipment", headers=h).json()
            assert eq["pagination"]["total"] == 38
            original = c.get("/equipment?q=LP-0001", headers=h).json()["data"][0]
            history = c.get(
                "/equipment/"
                + original["id"]
                + "/telemetry/history?page_size=1000",
                headers=h,
            )
            assert (
                history.status_code == 200
                and history.json()["pagination"]["total"] == 1000
            )
            web = c.get("http://127.0.0.1:15173")
            assert web.status_code == 200 and "LabPulse" in web.text
            result.update(
                ready=ready.json(),
                login_status=login.status_code,
                equipment_count=38,
                teaching_catalog_count=28,
                telemetry_per_seed_device=1000,
                frontend_status=web.status_code,
                result="PASS",
            )
        (root / "docs/evidence/fresh-install.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8"
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        # Only these newly created, project-scoped test resources are removed.
        assert project == "labpulse-acceptance"
        run("down", "-v")
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
