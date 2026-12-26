from fastapi import FastAPI, HTTPException, Request, Form, File, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path
import validation
import crypto_detector
import pqc_converter
import os
import tempfile
from reporter import generate_structured_output
from typing import Optional

try:
    import openai
    openai_available = True
except ImportError:
    openai_available = False

app = FastAPI()
PROJECT_ROOT = Path(__file__).resolve().parent

app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))


SAMPLE_CODE = """from Crypto.PublicKey import RSA
from Crypto.Cipher import AES
import hashlib

key = RSA.generate(2048)
cipher = AES.new(b'1234567890123456', AES.MODE_ECB)
digest = hashlib.md5(b'secret').hexdigest()
print(key, cipher, digest)
"""

PROJECT_STACK = [
    "FastAPI",
    "Jinja2 templates",
    "HTML/CSS/JavaScript",
    "Python AST",
    "Semgrep",
    "PyCryptodome",
    "liboqs-python",
    "OpenAI/Ollama optional",
]

DETECTION_COVERAGE = [
    {"label": "RSA", "risk": "HIGH", "rule": "detect-rsa"},
    {"label": "ECC", "risk": "HIGH", "rule": "detect-ecc"},
    {"label": "AES-ECB", "risk": "MEDIUM", "rule": "detect-aes-ecb"},
    {"label": "MD5", "risk": "MEDIUM", "rule": "detect-md5"},
    {"label": "SHA1", "risk": "LOW", "rule": "detect-sha1"},
]

PIPELINE_STEPS = [
    "Static scan",
    "AST detection",
    "PQC conversion",
    "Syntax validation",
    "Security rescan",
]

TRANSFORMATIONS = [
    {"from": "RSA.generate()", "to": "oqs.KeyEncapsulation('Kyber512')"},
    {"from": "ecdsa.generate_key()", "to": "oqs.Signature('Dilithium2')"},
    {"from": "AES.MODE_ECB", "to": "AES.MODE_GCM"},
    {"from": "hashlib.md5()", "to": "hashlib.sha256()"},
    {"from": "hashlib.sha1()", "to": "hashlib.sha256()"},
]


def _home_context(extra=None):
    context = {
        "sample_code": SAMPLE_CODE,
        "project_stack": PROJECT_STACK,
        "coverage": DETECTION_COVERAGE,
        "pipeline_steps": PIPELINE_STEPS,
    }
    if extra:
        context.update(extra)
    return context


def _render_template(request, name, context=None, status_code=200):
    template_context = {"request": request, **(context or {})}
    try:
        return templates.TemplateResponse(
            request,
            name,
            template_context,
            status_code=status_code,
        )
    except (TypeError, ValueError):
        return templates.TemplateResponse(
            name,
            template_context,
            status_code=status_code,
        )


def _risk_for_issue(issue):
    if issue.get("risk"):
        return issue["risk"]
    return {"ERROR": "HIGH", "WARNING": "MEDIUM", "INFO": "LOW"}.get(issue.get("severity"), "LOW")


def _display_path(path):
    if not path:
        return "unknown.py"
    if path.startswith("/tmp/"):
        return os.path.basename(path)
    try:
        return os.path.relpath(path, os.getcwd())
    except ValueError:
        return path


def _semgrep_rows(report):
    rows = []
    for finding in report.get("semgrep", []):
        start = finding.get("start") or {}
        extra = finding.get("extra") or {}
        rows.append({
            "path": _display_path(finding.get("path")),
            "line": start.get("line"),
            "rule_id": finding.get("check_id", "semgrep"),
            "message": extra.get("message", "Semgrep finding"),
            "severity": extra.get("severity", "INFO"),
        })
    return rows


def build_analysis_view(report):
    files = report.get("files", [])
    risk_counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    issues = []
    remaining_issues = 0
    syntax_valid = 0
    converted_files = 0

    for file_item in files:
        file_item["display_path"] = _display_path(file_item.get("path"))
        file_issues = file_item.get("issues", [])
        if file_item.get("converted"):
            converted_files += 1
        validation_result = file_item.get("validation") or {}
        if validation_result.get("syntax_valid"):
            syntax_valid += 1
        remaining_issues += len(validation_result.get("remaining_issues") or [])

        for issue in file_issues:
            risk = _risk_for_issue(issue)
            risk_counts[risk] = risk_counts.get(risk, 0) + 1
            issues.append({
                "path": file_item["display_path"],
                "line": issue.get("lineno"),
                "rule_id": issue.get("rule_id"),
                "message": issue.get("message"),
                "severity": issue.get("severity"),
                "risk": risk,
            })

    total_issues = len(issues)
    risk_items = []
    for risk in ("HIGH", "MEDIUM", "LOW"):
        count = risk_counts.get(risk, 0)
        pct = int((count / total_issues) * 100) if total_issues else 0
        risk_items.append({"name": risk, "count": count, "pct": pct})

    return {
        "summary": {
            "files": len(files),
            "issues": total_issues,
            "converted": converted_files,
            "syntax_valid": syntax_valid,
            "remaining": remaining_issues,
            "semgrep": len(report.get("semgrep", [])),
        },
        "risk_items": risk_items,
        "issues": issues,
        "semgrep_rows": _semgrep_rows(report),
        "transformations": TRANSFORMATIONS,
    }


def _write_temp_source(code, uploaded_name=None):
    suffix = Path(uploaded_name or "user_code.py").suffix or ".py"
    if suffix != ".py":
        suffix = ".py"

    temp_file = tempfile.NamedTemporaryFile(
        mode="w",
        suffix=suffix,
        prefix="quantum_secure_",
        delete=False,
        encoding="utf-8",
    )
    try:
        temp_file.write(code)
        return temp_file.name
    finally:
        temp_file.close()


def _source_from_form(code, file):
    if file is not None and file.filename:
        content = file.file.read().decode("utf-8")
        if content.strip():
            return _write_temp_source(content, file.filename)

    if code and code.strip():
        return _write_temp_source(code)

    return None


def _project_python_path(path, allow_directory=False):
    """Resolve API paths without exposing files outside this application."""
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate
    candidate = candidate.resolve()

    if not candidate.is_relative_to(PROJECT_ROOT):
        raise HTTPException(status_code=403, detail="Path must be inside the project directory")
    if not candidate.exists():
        raise HTTPException(status_code=404, detail="Path not found")
    if candidate.is_file() and candidate.suffix != ".py":
        raise HTTPException(status_code=400, detail="Only Python files can be analyzed")
    if not candidate.is_file() and not (allow_directory and candidate.is_dir()):
        raise HTTPException(status_code=400, detail="A Python file is required")
    return str(candidate)


@app.get("/")
def home(request: Request):
    return _render_template(request, "index.html", _home_context())

@app.post("/analyze_web")
def analyze_web(request: Request, code: Optional[str] = Form(None), file: Optional[UploadFile] = File(None), llm_enabled: bool = Form(False), use_local: bool = Form(False)):
    temp_path = None
    try:
        temp_path = _source_from_form(code, file)
        if not temp_path:
            return _render_template(
                request,
                "index.html",
                _home_context({"error": "Paste Python code or upload a .py file."}),
                status_code=400,
            )

        report = validation.run_full_pipeline(temp_path, llm_enabled=llm_enabled, use_local=use_local)
        structured = generate_structured_output(report)
        view = build_analysis_view(report)
        return _render_template(
            request,
            "result.html",
            {"structured": structured, "report": report, "view": view},
        )
    except Exception as e:
        return _render_template(
            request,
            "index.html",
            _home_context({"error": str(e)}),
            status_code=500,
        )
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


@app.get("/analyze/")
def analyze(path: str = "quantum_demo.py", llm_enabled: bool = False, use_local: bool = False):
    path = _project_python_path(path, allow_directory=True)
    report = validation.run_full_pipeline(path, llm_enabled=llm_enabled, use_local=use_local)
    structured = generate_structured_output(report)
    report["structured_output"] = structured
    return report


@app.post("/convert/")
def convert_file(path: str):
    path = _project_python_path(path)
    with open(path, "r") as f:
        src = f.read()
    converted = pqc_converter.convert_code_to_pqc(src)
    return {"path": path, "converted": converted}


@app.get("/detect/")
def detect(path: str):
    path = _project_python_path(path)
    issues = crypto_detector.detect_file(path)
    return {"path": path, "issues": issues}
