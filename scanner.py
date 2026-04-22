import subprocess
import json
import os

def run_semgrep_scan(target_path):
    rules_path = os.path.join(os.path.dirname(__file__), "rules", "crypto_rules.yaml")
    try:
        result = subprocess.run(
            ["semgrep", f"--config={rules_path}", target_path, "--json"],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []

    if not result.stdout.strip():
        return []

    try:
        findings = json.loads(result.stdout)
    except json.JSONDecodeError:
        return []

    return findings.get("results", [])
