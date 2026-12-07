"""Run only against a local/isolated teaching deployment."""

import os
from uuid import uuid4
from datetime import datetime, timezone
from locust import HttpUser, task, between


class LabPulseUser(HttpUser):
    wait_time = between(0.1, 0.5)

    def on_start(self):
        response = self.client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": os.environ["DEMO_PASSWORD"]},
        )
        self.headers = {"Authorization": "Bearer " + response.json()["access_token"]}
        self.equipment = self.client.get(
            "/api/v1/equipment", headers=self.headers
        ).json()["data"]

    @task(4)
    def dashboard(self):
        self.client.get("/api/v1/dashboard/summary", headers=self.headers)

    @task(2)
    def equipment_list(self):
        self.client.get("/api/v1/equipment", headers=self.headers)

    @task(1)
    def telemetry(self):
        eq = self.equipment[0]
        self.client.post(
            "/api/v1/telemetry/ingest",
            headers={"X-API-Key": os.environ["SIMULATOR_API_KEY"]},
            json={
                "event_id": str(uuid4()),
                "equipment_id": eq["id"],
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "temperature": 45,
                "power": 500,
                "vibration": 1,
                "runtime_hours": 100,
                "source": "SIMULATED",
            },
        )
