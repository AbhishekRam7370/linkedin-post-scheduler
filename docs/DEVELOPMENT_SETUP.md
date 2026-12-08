# Windows 11 Development Setup

This guide prepares a local development workspace for the LinkedIn Post Scheduler assignment. It is documentation only: the commands below are intended for the candidate to run and verify on their own Windows computer.

> **Current status:** These steps have not been executed on the candidate's computer. Do not treat the environment or application as verified until the candidate runs the checks and records the results.

## 1. Prerequisites

Install or confirm:

- Python 3.11 or a compatible version selected by the candidate.
- Git for Windows.
- Visual Studio Code.
- The VS Code Python extension.

Open a new PowerShell terminal after installing tools so that updated PATH settings are loaded.

Check the tools:

```powershell
python --version
git --version
code --version
where.exe python
```

If `python` is not recognised, check the Python installation and Windows PATH before continuing. Do not install a second Python version without first checking which interpreter is already available.

## 2. Clone and open the repository

Choose a development location. The following example uses the current user's Documents folder:

```powershell
Set-Location "$HOME\Documents"
git clone https://github.com/AbhishekRam7370/linkedin-post-scheduler.git
Set-Location .\linkedin-post-scheduler
code .
```

If the repository has already been cloned, do not clone it again. Open the existing folder in VS Code and inspect its Git status first:

```powershell
git status
git branch --show-current
git log -1 --oneline
```

If Git reports local modifications, preserve and review them before pulling or switching branches.

## 3. Create an isolated Python environment

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip --version
```

If PowerShell blocks activation, use a process-scoped policy for the current terminal only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

This does not change the machine-wide execution policy. When the environment is active, the terminal prompt normally displays `(.venv)`.

In VS Code, select the interpreter located at `.venv\Scripts\python.exe` using **Python: Select Interpreter**.

To leave the environment:

```powershell
deactivate
```

## 4. Proposed project layout

The following is a planning proposal, not a requirement to create every folder immediately. The candidate should adapt it to the actual design and be able to explain each component.

```text
linkedin-post-scheduler/
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DATABASE_DESIGN.md
│   ├── DEVELOPMENT_SETUP.md
│   └── PROJECT_PLAN.md
├── app/                    # Candidate-authored application package
│   ├── api/                # HTTP routes and request handling
│   ├── services/           # Scheduling and publishing workflows
│   ├── database/           # Database setup and persistence
│   └── ...                 # Other modules chosen by the candidate
├── tests/                  # Candidate-authored tests
├── .env.example            # Placeholder names only; no real secrets
├── .gitignore
├── requirements.txt        # Candidate-selected dependencies
└── README.md
```

Do not create empty placeholder modules just to match this diagram. Create files when their responsibilities and interfaces are understood.

## 5. Dependencies

The proposed stack is listed in the repository README. The candidate must confirm the final libraries and versions, then write and maintain the dependency manifest independently.

Once a valid `requirements.txt` exists, install its declared dependencies inside the active virtual environment:

```powershell
python -m pip install -r requirements.txt
python -m pip check
```

Do not install packages from an unreviewed list or assume that a successful package installation means the application works.

## 6. Configuration and secrets

The candidate should create a local `.env` file for development configuration and a committed `.env.example` containing placeholder variable names only. The exact variable names should match the candidate's own configuration design.

Security rules:

- Never put real LinkedIn client secrets, access tokens, refresh tokens, encryption keys, or passwords in source code or documentation.
- Never commit `.env`, private keys, local database files containing real user data, or log files that may contain credentials.
- Keep `.env.example` free of real values. Example placeholders must not be usable credentials.
- Do not paste secrets into GitHub issues, commits, screenshots, terminal output, or chat.
- If a secret is accidentally committed, revoke or rotate it; deleting it in a later commit does not make the exposed secret safe.

## 7. Recommended ignore rules

The candidate should create and review a root `.gitignore` before adding local environment files or generated data. At minimum, consider these patterns and adapt them to the actual project:

```gitignore
# Python bytecode and test/tool caches
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
.ruff_cache/

# Virtual environments
.venv/
venv/
ENV/

# Local configuration and secrets
.env
.env.*
!.env.example

# Local databases and generated runtime data
*.db
*.sqlite
*.sqlite3
instance/

# Logs and local editor/OS files
*.log
.vscode/
.DS_Store
Thumbs.db
```

Review each pattern before using it. Do not ignore source files, dependency manifests, or safe example configuration. If the project later needs to track a specific database fixture, add a narrow exception rather than committing a live local database.

## 8. Initial local verification

After cloning and creating the environment, run:

```powershell
git status
git branch --show-current
python --version
python -m pip --version
```

After the candidate has created the dependency manifest, install dependencies and run:

```powershell
python -m pip install -r requirements.txt
python -m pip check
```

Application startup and test commands should be documented only after the candidate has implemented those entry points and verified the exact commands locally.

## 9. Evidence to record for Milestone 0

Record the following in the project tracker when personally verified:

- Python, Git, and VS Code versions.
- Active repository path and branch.
- Successful virtual-environment activation.
- Selected VS Code interpreter.
- Candidate-authored dependency manifest and successful dependency check.
- Reviewed `.gitignore` and safe `.env.example`.
- Exact application startup result, once an application entry point exists.

Do not upload screenshots or logs that expose access tokens, client secrets, encryption keys, personal data, or other credentials.

## 10. Safe Git workflow

Before committing, inspect exactly what will be included:

```powershell
git status --short
git diff --check
git diff
```

Stage only the specific files you intend to commit, for example:

```powershell
git add README.md docs/DEVELOPMENT_SETUP.md
git diff --cached
```

Commit only after reviewing the staged diff. Avoid destructive cleanup commands, force pushes, and broad staging when the working tree contains changes you have not inspected.
