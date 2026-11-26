# Installation (macOS + VS Code)

**Database: MySQL 8.0.16 or newer** (the only supported database; `brew install mysql` installs a current 8.x/9.x).
Older MySQL versions silently ignore CHECK constraints, which TrackVision uses to guard the ten stage codes, roles
and statuses. Check yours with `mysql --version`.

Tested build environment: Python 3.11.15, MariaDB 10.11 (MySQL-compatible), Linux. A real MySQL 8 server was not
available in the build sandbox; the schema was checked against MySQL 8 reserved words and the MySQL 8 DDL is in
`docs/schema.sql`. The commands below are the macOS equivalents (Homebrew); they were not executed on a Mac in
this build, so report any difference you hit.

## 1. Python 3.11
```bash
brew install python@3.11
python3.11 --version          # Python 3.11.x
```

## 2. Project and virtual environment
```bash
unzip TrackVision-AI.zip && cd TrackVision-AI
code .                                   # open in VS Code
python3.11 -m venv .venv
source .venv/bin/activate                # prompt shows (.venv)
```
In VS Code: *Python: Select Interpreter* → `.venv/bin/python`.

## 3. Dependencies (application only — no PyTorch on the Mac)
```bash
pip install --upgrade pip
pip install -r requirements.txt
```
`requirements-ml.txt` is for Google Colab only.

## 4. MySQL
```bash
brew install mysql
brew services start mysql
mysql_secure_installation      # optional but recommended
```

## 5. Database and user
```bash
mysql -u root -p
```
```sql
CREATE DATABASE trackvision CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE trackvision_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;  -- for pytest (MySQL only)
CREATE USER 'trackvision'@'localhost' IDENTIFIED BY 'choose-a-strong-password';
GRANT ALL PRIVILEGES ON trackvision.* TO 'trackvision'@'localhost';
GRANT ALL PRIVILEGES ON trackvision_test.* TO 'trackvision'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

## 6. Environment configuration
```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"    # paste into SECRET_KEY
python -c "import secrets; print(secrets.token_hex(32))"    # paste into JWT_SECRET_KEY
```
Set `MYSQL_PASSWORD` to the password from step 5. Keep `GENERATION_MODE=placeholder` for now.

## 7. Migrations
```bash
flask --app run db upgrade
```
Creates the 19 application tables. After changing models later: `flask --app run db migrate -m "describe change"` then `db upgrade`.

## 8. Sample data (optional)
```bash
python scripts/create_dataset.py     # already included in the ZIP; re-creates the fictional brand images
flask --app run seed
```

## 9. Start Flask
```bash
python run.py
```

## 10. Open the frontend
http://127.0.0.1:5000 — landing page. Log in with `admin@northwind-sample.test / SampleAdmin123` (after seeding)
or register a new workspace. Public tracking: http://127.0.0.1:5000/track/TVSAMPLE0001

## 11. Tests
TrackVision AI uses MySQL only, for the app **and** the tests. The tests use the `trackvision_test`
database from step 4 and read your `.env` (`MYSQL_TEST_DATABASE`, default `trackvision_test`):
```bash
pytest
```
They delete all data in that database, and refuse to run if its name does not contain "test".

## 12-14. Git and GitHub
```bash
git init
git add .
git status                 # check that .env and storage files are NOT listed
git commit -m "Initial TrackVision AI project"
git branch -M main
git remote add origin https://github.com/<your-username>/TrackVision-AI.git
git push -u origin main
```

## Modes
| Mode | `.env` | Needs |
|---|---|---|
| Local application mode | default values | Python, MySQL |
| Development placeholder mode | `GENERATION_MODE=placeholder` | nothing else; images are labelled "not AI-generated" |
| Real GPU inference mode | `GENERATION_MODE=remote`, `GENERATION_SERVICE_URL`, `GENERATION_SERVICE_TOKEN` | running Colab notebook ([generation-setup.md](generation-setup.md)) |

## Troubleshooting
* `RuntimeError: SECRET_KEY must be set` → fill both secrets in `.env` (≥ 32 chars).
* `Access denied for user 'trackvision'` → password/host in `.env` do not match step 5.
* `cryptography package is required` → `pip install -r requirements.txt` (MySQL 8 `caching_sha2_password`).
* Port 5000 busy on macOS (AirPlay Receiver) → `PORT=5050 python run.py` and open http://127.0.0.1:5050.
* Fonts look different offline → Google Fonts are optional; system fonts are used as fallback.
