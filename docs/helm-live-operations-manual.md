# Helm Live — Operations Manual

> **Verzia:** 2.0 · **Dátum:** 2026-10-18 · **Autor:** Bob (pre Filipa)
> **Účel:** Rýchla referencia pre ovládanie, diagnostiku a deploy Helm systému.

---

## 1. Architektúra v 30 sekundách

```
Filip píše v Live (8790)
        │
        ▼
┌─────────────────────────────────────────────┐
│  HELM LIVE  :8790  (stabilný, systemd)      │
│  kód:   /home/filip/ObsidianVault/helm/live           │
│  DB:    /home/filip/ObsidianVault/helm/data/workspace.db │
│  workspace: /home/filip/ObsidianVault/helm/workspace-live           │
│  → beží stále, prežíva reboot               │
└─────────────────────────────────────────────┘
        │                           ▲
        │   scripts/deploy_live.sh  │  (gate: Dev/Live trees clean)
        │   --dry-run / explicit approval     │
        ▼                           │
┌─────────────────────────────────────────────┐
│  HELM DEV   :8791  (vývojový, systemd)      │
│  kód:   /home/filip/ObsidianVault/helm/dev  (main)   │
│  DB:    /home/filip/ObsidianVault/helm/dev/data/dev/workspace.db │
│  workspace: /home/filip/ObsidianVault/helm/workspace-dev            │
│  → --reload, edit = hneď viditeľný          │
└─────────────────────────────────────────────┘
```

**Pravidlo:** Live = používaš denne. Dev = vyvíjaš. Deploy = jednosmerná brána z Dev do Live.

---

## 2. URL a porty

| Prostredie | URL | Port | Účel |
|------------|-----|------|------|
| **Live** | `http://home-server.tail2f547f.ts.net:8790/` | 8790 | Stabilné UI, zadávanie runov |
| **Dev** | `http://home-server.tail2f547f.ts.net:8791/` | 8791 | Testovanie zmien, review diffov |

---

## 3. Rýchle príkazy

### Status oboch prostredí
```bash
systemctl --user status helm-live.service   # Live
systemctl --user status helm-dev.service    # Dev
```

### Health check (oba majú /health)
```bash
curl -s http://127.0.0.1:8790/health   # Live → {"status":"ok","env":"live","label":"Helm-Live"}
curl -s http://127.0.0.1:8791/health   # Dev  → {"status":"ok","env":"dev","label":"Helm-Dev"}
```

### Reštart
```bash
systemctl --user restart helm-live.service
systemctl --user restart helm-dev.service
```

### Logy (posledných 50 riadkov)
```bash
journalctl --user -u helm-live.service -n 50 --no-pager
journalctl --user -u helm-dev.service -n 50 --no-pager
```

### Stop / Start
```bash
systemctl --user stop helm-live.service
systemctl --user start helm-live.service
```

---

## 4. Deploy z Dev do Live

### 4.1 Dry-run (ukáže čo sa zmení, nič nezmení)
```bash
cd /home/filip/ObsidianVault/helm/dev
scripts/deploy_live.sh --dry-run
```
Výpisuje:
- Aký commit je teraz na Live
- Aký commit ide nahor
- Zoznam commitov medzi nimi
- Zoznam zmenených súborov (diff --stat)

### 4.2 Deploy (naostro)
```bash
cd /home/filip/ObsidianVault/helm/dev
scripts/deploy_live.sh
```
Čo spraví:
1. **Odmietne** deploy, ak je Dev alebo Live checkout dirty.
2. Zoberie posledný commit aktuálnej Dev vetvy a vypíše rozdiel oproti Live.
3. Pri schválenom deployi vytvorí konzistentnú Live DB zálohu cez `scripts/backup_sqlite_db.py` (SQLite online backup, vrátane WAL) do `~/ObsidianVault/helm/backups/`.
4. Fetchne commit priamo z lokálneho Dev repa do Live checkoutu (nepoužíva starý `origin` path).
5. Reštartuje `helm-live.service` a overí `/health`.

`--dry-run` nemení súbory ani DB. Skutočný Live deploy vykonať až po úspešnom testovaní Deve a Filipovom výslovnom schválení.

### 4.3 Deploy flow krok za krokom
```
1. Vypracuj zmeny v `/home/filip/ObsidianVault/helm/dev`
2. Otestuj na Dev (8791)
3. Commitni iba overené zmeny
4. `scripts/deploy_live.sh --dry-run` (over čo ide nahor)
5. Získaj Filipovo výslovné schválenie Live deployu
6. `scripts/deploy_live.sh`
7. Otvor Live (8790) a over `/health` + očakávané UI správanie
```

---

## 5. Súbory a cesty

| Čo | Cesta |
|----|-------|
| Dev repo (main zdroj) | `/home/filip/ObsidianVault/helm/dev/` |
| Live checkout (čítaný kód) | `/home/filip/ObsidianVault/helm/live/` |
| Live DB | `/home/filip/ObsidianVault/helm/data/workspace.db` |
| Dev DB | `/home/filip/ObsidianVault/helm/dev/data/dev/workspace.db` |
| Live workspace | `/home/filip/ObsidianVault/helm/workspace-live/` |
| Dev workspace | `/home/filip/ObsidianVault/helm/workspace-dev/` |
| Live UI source | `/home/filip/ObsidianVault/helm/live/shared-ui/` |
| Dev UI source | `/home/filip/ObsidianVault/helm/dev/shared-ui/` |
| Shared UI mirror (Syncthing target) | `/home/filip/ObsidianVault/helm/ui/` |
| DB zálohy | `/home/filip/ObsidianVault/helm/backups/` |
| Deploy skript | `/home/filip/ObsidianVault/helm/dev/scripts/deploy_live.sh` |
| Sync UI skript | `/home/filip/ObsidianVault/helm/dev/scripts/sync_shared_ui.py` |
| Live service súbor | `/home/filip/.config/systemd/user/helm-live.service` |
| Dev service súbor | `/home/filip/.config/systemd/user/helm-dev.service` |

---

## 6. UI sync (shared-ui → helm/ui mirror)

```bash
cd /home/filip/ObsidianVault/helm/dev
python scripts/sync_shared_ui.py         # sync shared-ui/* → helm/ui/*
python scripts/sync_shared_ui.py --check  # verify without writing
python scripts/sync_shared_ui.py --pull   # explicitly pull helm/ui → shared-ui
```

Sync prenáša: `index.html`, `styles.css`, `app.js` a `assets/helm-logo.png`. Dev and Live serve their own `shared-ui` roots; the mirror is not served directly.

---

## 7. DB zálohy

- Deploy automaticky zálohuje Live DB pred každým nasadením
- Zálohy: `/home/filip/ObsidianVault/helm/backups/workspace.db.YYYYMMDDTHHMMSS`
- Ručné WAL-safe zálohovanie:
  ```bash
  python3 /home/filip/ObsidianVault/helm/dev/scripts/backup_sqlite_db.py \
    /home/filip/ObsidianVault/helm/data/workspace.db \
    /home/filip/ObsidianVault/helm/backups/workspace.db.manual-$(date +%Y%m%dT%H%M%S)
  ```
- Obnova zo zálohy:
  ```bash
  systemctl --user stop helm-live.service
  cp -a /home/filip/ObsidianVault/helm/backups/workspace.db.YYYYMMDDTHHMMSS \
        /home/filip/ObsidianVault/helm/data/workspace.db
  systemctl --user start helm-live.service
  ```

---

## 8. Riešenie problémov

### Live neodpovedá na /health
```bash
systemctl --user status helm-live.service
journalctl --user -u helm-live.service -n 50 --no-pager
```
Typické príčiny:
- Chyba v kóde po deploii → rollback (viď nižšie)
- Port obsadený → `ss -tlnp | grep 8790`

### Rollback na predchádzajúci commit

Neprepínaj Live ani Dev priamo na detached commit. Vytvor v Dev nový `git revert` commit,
spusti testy a `scripts/deploy_live.sh --dry-run`; Live rollback vyžaduje výslovné Filipovo
schválenie a prechod cez guarded deploy script. Databázu obnovuj zo zálohy iba pri
preukázanom dátovom probléme a po samostatnom schválení.

### Dev nevidí zmeny po editácii
- Dev beží s `--reload`, zmeny v `shared-ui/` sa preberú do sekundy
- Zmeny v `app/*.py` reštartujú uvicorn (môže prerušiť bežiaci run)
- Ak nič: `systemctl --user restart helm-dev.service`

### Live Diff tab ukazuje prázdno
- **Známe správanie:** Live Diff tab ukazuje diff svojho vlastného checkoutu (`helm/live`), nie Dev repa
- Po deploii je Live checkout aktuálny → diff je prázdny (správne)
- **Review rob v Dev UI (8791)**, kde je vidieť čo agent zmenil

### Dev --reload zabíja bežiace runy
- Ak agent edituje `app/*.py`, uvicorn sa restartuje
- Bežiaci run je subprocess toho procesu → zomrie
- Riešenie: počas coding runov nerob zmeny v `app/*.py`, alebo runy z Dev presuň mimo

---

## 9. Bezpečnostné pravidlá

1. **Live kód sa mení iba cez `deploy_live.sh`**
2. **Deploy odmieta dirty Dev aj Live checkout** — pred nasadením treba bezpečne zosúladiť obidva
3. **DB je mimo git** — `git clean` ju nezmaže, záloha pred každým schváleným deployom
4. **Dve nezávislé DB** — Dev a Live nezdieľajú dáta
5. **Review v Dev UI** — Live Diff tab ukazuje iba Live checkout

---

## 10. Základné čítanie stavu

```python
# Rýchly prehľad v jednom príkaze
cd /home/filip/ObsidianVault/helm/dev
echo "=== Live ==="
systemctl --user is-active helm-live.service
curl -s http://127.0.0.1:8790/health
echo
echo "=== Dev ==="
systemctl --user is-active helm-dev.service
curl -s http://127.0.0.1:8791/health
echo
echo "=== Git ==="
echo "Dev  HEAD: $(git rev-parse --short HEAD)"
echo "Live HEAD: $(git -C /home/filip/ObsidianVault/helm/live rev-parse --short HEAD)"
echo "Commits ahead: $(git --no-pager log --oneline $(git -C /home/filip/ObsidianVault/helm/live rev-parse HEAD)..HEAD | wc -l)"
```

---

*Manuál sa aktualizuje so systémom. Ak nájdeš chybu alebo chceš niečo pridať, povedz Bobovi.*
