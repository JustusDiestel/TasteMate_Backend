## 🧰 Entwicklung & Setup (Development Guide)

### Voraussetzungen

- **Python 3.13+**
- **pip** & **venv**
- **PyCharm** oder **IntelliJ IDEA** (Community reicht)
- **Git**

---

### 🔧 Projekt einrichten

1. **Repository klonen**
2. **Virtuelle Umgebung erstellen**
    ``` bash
   python -m venv .venv  
   source .venv/bin/activate  # (Windows: .venv\Scripts\activate)
   ```

3. **Abhängigkeiten installieren**
    ``` bash
    pip install -r requirements.txt  
    ```

---

### ⚙️ FastAPI lokal starten

1. **Run Config in PyCharm erstellen**
    - Menü → Run → Edit Configurations
        - ➕ → Python  
          ![img.png](images/img.png)

2. **Docker compose für DB/Redis starten**
   - Docker muss laufen
   - [docker-compose-db.yaml](docker-compose-db.yml) ausführen

3. **Starten:** ▶️  
   → App läuft unter: http://127.0.0.1:8000  
   → Docs: http://127.0.0.1:8000/docs

---

### 🧪 Tests ausführen (Pytest)

Tests liegen im Ordner `tests/`.  
Zum Starten:

```bash
  pytest -v
```

PyCharm erkennt Pytest automatisch:

- Rechtsklick auf `tests/` → **Run 'pytest in tests'**
- Ergebnisse erscheinen unten im Test-Runner

---

### 🧼 Code Style & Linting

Dieses Projekt nutzt:

- **Black** → automatische Formatierung
- **Flake8** → Linting
- **isort** → Import-Sortierung

#### Formatierung prüfen

```bash
  black --check .  
  flake8 .
```

#### Formatierung automatisch anwenden

```bash  
  black .  
```

---

### 🧩 Typprüfung (mypy)

Das Projekt nutzt **mypy**, um Typfehler frühzeitig zu erkennen und saubere Type Hints durchzusetzen.

#### Prüfung starten
mypy app

#### Typregeln
Die wichtigsten Einstellungen sind in `mypy.ini` definiert:
- `disallow_untyped_defs = True` → Alle Funktionen müssen Typen haben
- `warn_return_any = True` → Keine Rückgabe von `Any`
- `ignore_missing_imports = True` → Fehlende Typen externer Pakete werden ignoriert

---

### 🧠 PyCharm / IntelliJ Setup für Entwickler:innen

#### 1. Interpreter konfigurieren

- File → Settings → Project → Python Interpreter
- Interpreter auf `.venv/bin/python` setzen (also auf den im projekt)

#### 2. Black als Formatter einrichten (Autoformat on Save)

1. File → Settings → Tools → File Watchers
2. ➕ Add New Watcher
    - Name: Black Formatter
    - File type: Python
    - Program: .venv/bin/python
    - Arguments: `-m black $FilePathRelativeToProjectRoot$`
    - Working directory: `$ProjectFileDir$  `
    - Trigger: *on Save*
3. Jetzt wird automatisch formatiert, sobald du speicherst

---

### 📦 CI / Qualitätssicherung

In `.github/workflows/ci.yml` läuft bei jedem Push/MR automatisch:

- pytest
- flake8
- black --check

Fehlerhafte Formatierung oder Tests brechen den Build ab.

---

### 🧾 Zusammenfassung

| Tool    | Zweck             | Befehle                       |
|---------|-------------------|-------------------------------|
| FastAPI | Backend-Framework | uvicorn app.main:app --reload |
| Pytest  | Tests             | pytest -v                     |
| Black   | Formatierung      | black .                       |
| Flake8  | Linting           | flake8 .                      |
