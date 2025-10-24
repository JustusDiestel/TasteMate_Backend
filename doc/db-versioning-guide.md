## 🧱 Datenbank-Migrationen mit Alembic

Alembic wird verwendet, um Änderungen an der Datenbankstruktur (z. B. neue Tabellen oder Spalten) kontrolliert zu verwalten.  
Hier findest du eine Schritt-für-Schritt-Anleitung, wie du Alembic in der Entwicklungsumgebung benutzt.
Durch alembic + sqlmodel musst du niemals eigene Änderungen an Tabellen vornehmen, bzw. neue erstellen.
Dies doch zu tun zerstört mehr, als das es Dinge besser macht

---

### ⚙️ Voraussetzungen

Bevor du beginnst, stelle sicher, dass:
- du ein laufendes PostgreSQL-Docker-Setup hast (siehe `docker-compose-db.yml`)
- du alle Python-Abhängigkeiten installiert hast

--- 

### 🧩 Grundkonfiguration

Alembic wurde bereits mit folgendem Setup initialisiert:
alembic/
    versions/      # hier liegen alle Migrationen
    env.py         # zentrale Alembic-Konfiguration
alembic.ini

---

### 🧬 Migration erstellen

Wenn du neue SQLAlchemy-Modelle hinzugefügt oder geändert hast, kannst du eine neue Migration erzeugen:

```
  make revision "Beschreibung der Änderung"
```


Das legt im Ordner `alembic/versions/` eine neue Datei an, z. B.:
20251024120000_beschreibung_der_aenderung.py

**Wichtig:** Überprüfe die erzeugte Datei immer, bevor du sie ausführst.  
Alembic errät viel, aber nicht immer alles korrekt.
Schaue also einmal die Logik in der neuen Datei an

---

### 🚀 Migration anwenden

Um alle offenen Migrationen auf die Datenbank anzuwenden:

```bash
  make migrate
```

Das aktualisiert deine lokale Datenbank auf den neuesten Stand.

---

### 🔙 Migration rückgängig machen

Um eine Migration rückgängig zu machen (z. B. zum Testen):

```bash
  alembic downgrade -1
```

oder auf eine bestimmte Revision:
```bash
  alembic downgrade <revision_id>
```
Die Revision-ID findest du im Kopf der Migrationsdatei.

---

### 🧰 Nützliche Alembic-Kommandos

| Befehl | Beschreibung |
|--------|---------------|
| alembic current | Zeigt die aktuelle Revision der DB |
| alembic history | Zeigt alle bisherigen Migrationen |
| alembic heads | Zeigt die letzte(n) Revision(en) |
| alembic upgrade head | Bringt DB auf neuesten Stand |
| alembic downgrade base | Setzt DB komplett zurück |

---

### 🧱 Beispiel-Workflow für neue Models

1. Du änderst oder erstellst ein Model in `app/models/`.
2. Du führst aus:  
    ```
    make revision "Add User table"
    ```
3. Du überprüfst die neue Datei unter `alembic/versions/`.
4. Du führst aus:  
    ```
   alembic upgrade head
   ```
5. Fertig ✅ — deine Datenbank ist aktuell!

---

### 🧠 Hinweis für Docker-Entwickler:innen

Wenn du PostgreSQL über Docker verwendest, achte darauf, dass die Datenbank wirklich existiert.  
Manchmal muss das Volume zurückgesetzt werden:

docker compose down -v  
docker compose up -d

Dadurch wird das Volume neu erstellt und die in `POSTGRES_DB` angegebene Datenbank (`tastemate`) sauber angelegt.
Beachte nur das alles Daten in der DB gelöscht werden.
Wenn du alembic richtig nutzt, sollte das niemals notwendig sein
