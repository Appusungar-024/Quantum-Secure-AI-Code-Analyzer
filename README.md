# Quantum Secure AI Code Analyzer

A Python application that scans source code for cryptographic patterns, suggests post-quantum or safer replacements, validates converted syntax, and presents findings in a web interface or JSON/HTML reports.
# this is the direct link of my project you can directly test my project what i have built
 https://quantum-secure-ai-code-analyzer.onrender.com
## Requirements

- Python 3.10 or newer
- `pip`
- Optional: Semgrep CLI for additional static analysis findings
- Optional: Ollama running locally with the `codellama` model for local AI analysis
- Optional: an OpenAI API key and the OpenAI Python package for hosted AI analysis (see note below)

## Setup

From the project directory, create and activate a virtual environment:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On macOS or Linux, activate the environment with `source .venv/bin/activate`.

## Start the web app

```bash
uvicorn main:app --reload
```

Open <http://127.0.0.1:8000> and paste Python code or upload a `.py` file. The interactive API documentation is at <http://127.0.0.1:8000/docs>.

## Deploy on Render

This is a FastAPI application, so deploy it as a **Web Service** rather than a static site. The included `render.yaml` sets the Python build and server start commands, and `.python-version` selects Python 3.11.

1. Push this project to a GitHub repository. Include `main.py`, `templates/`, `static/`, `rules/`, `requirements.txt`, `render.yaml`, and `.python-version`.
2. In Render, create a new **Blueprint** and connect the GitHub repository. Render will read `render.yaml` and create the web service.
3. Wait for the first deploy to finish, then open the `onrender.com` URL shown on the service page. Add that URL to your resume.

The free Render web service can take about a minute to wake after inactivity. Uploaded code is analyzed in memory-backed temporary files and is removed after each request; the app does not save user submissions. The path-based API endpoints only accept Python files inside the project directory.

For the live UI, leave both optional AI switches off. Local Ollama is not available inside the hosted service, and hosted OpenAI analysis is not configured in this project.

## API endpoints

- `GET /` — web interface
- `POST /analyze_web` — analyze pasted or uploaded Python source from the web interface
- `GET /analyze/?path=quantum_demo.py` — analyze a Python file or directory and return JSON
- `POST /convert/?path=path/to/file.py` — convert a file's source and return the result as JSON
- `GET /detect/?path=path/to/file.py` — return detected cryptographic issues as JSON

Paths passed to the API are resolved by the server. Use paths accessible to the process running the app.

## Run a report from Python

```bash
python demo.py
```

`demo.py` analyzes `sample_code` by default, which is not included in this repository. To analyze a file you have, call the pipeline directly:

```bash
python -c "from validation import run_full_pipeline; from reporter import write_reports; report = run_full_pipeline('quantum_demo.py'); print(write_reports(report))"
```

The report writer creates `report.json` and `report.html` under a sibling `reports` directory.

## What the analyzer checks

The Python AST detector checks for RSA key generation, ECDSA key generation, AES ECB mode, MD5, and SHA-1 patterns. When findings are detected, the converter applies available source transformations and validates the resulting Python syntax. If Semgrep is installed, its configured rules run as an additional scan; the analyzer continues if the Semgrep executable is unavailable.

The converter emits `oqs` calls for some public-key transformations. Running converted code that uses those calls requires a compatible `liboqs-python` installation and the matching native liboqs library. The converter does not install or configure those libraries.

## Optional AI analysis

The web form includes local and hosted AI options. Local mode expects Ollama at `http://localhost:11434` with the `codellama` model available. The current `llm_engine.py` initializes its OpenAI client as unavailable, so hosted analysis needs additional client configuration before it can run; installing the optional OpenAI package alone does not enable it.

