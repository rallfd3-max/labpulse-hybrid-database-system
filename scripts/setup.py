"""Cross-platform first start; secrets remain in ignored .env."""

from pathlib import Path
import secrets
import subprocess

root = Path(__file__).resolve().parents[1]
env = root / ".env"
if not env.exists():
    env.write_text(
        "POSTGRES_USER=labpulse\nPOSTGRES_DB=labpulse\nPOSTGRES_PASSWORD="
        + secrets.token_hex(16)
        + "\nJWT_SECRET="
        + secrets.token_hex(32)
        + "\nSIMULATOR_API_KEY="
        + secrets.token_hex(24)
        + "\nDEMO_PASSWORD=LabPulse-Demo-2026!\n",
        encoding="utf8",
    )
subprocess.run(["docker", "compose", "up", "-d", "--build"], cwd=root, check=True)
subprocess.run(
    ["docker", "compose", "exec", "-T", "api", "python", "-m", "app.seed"],
    cwd=root,
    check=True,
)
subprocess.run(
    ["docker", "compose", "exec", "-T", "api", "python", "-m", "app.catalog_seed"],
    cwd=root,
    check=True,
)
print("LabPulse: http://localhost:5173 | API: http://localhost:8000/docs")
