# Helm Live — Operations Manual

> **Verzia:** 1.0 · **Dátum:** 2026-08-18 · **Autor:** Bob (pre Filipa)
> **Účel:** Rýchla referencia pre ovládanie, diagnostiku a deploy Helm systému.

---

## 1. Architektúra v 30 sekundách

```
Filip píše v Live (8790)
        │
        ▼
┌─────────────────────────────────────────────┐
│  HELM LIVE  :8790  (stabilný, systemd)      │
│  kód:   /home/filip/helm-live-src           │
│  DB:    /home/filip/helm-live-data/workspace.db │
│  workspace: /home/filip/helm-live           │
│  → beží stále, prežíva reboot               │
└─────────────────────────────────────────────┘
        │                           ▲
        │   scripts/deploy_live.sh  │  (gate: iba čistý commit)
        │   --dry-run / --apply     │
        ▼                           │
┌─────────────────────────────────────────────┐
│  HELM DEV   :8791  (vývojový, systemd)      │
│  kód:   /home/filip/bob-workspace  (main)   │
│  DB:    /home/filip/bob-workspace/data/dev/workspace.db │
│  workspace: /home/filip/helm-dev            │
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
cd /home/filip/bob-workspace
scripts/deploy_live.sh --dry-run
```
Výpisuje:
- Aký commit je teraz na Live
- Aký commit ide nahor
- Zoznam commitov medzi nimi
- Zoznam zmenených súborov (diff --stat)

### 4.2 Deploy (naostro)
```bash
cd /home/filip/bob-workspace
scripts/deploy_live.sh
```
Čo spraví:
1. **Odmietne** ak je dev repo dirty (necommitované zmeny)
2. Zálohuje Live DB do `~/helm-backups/workspace.db.YYYYMMDDTHHMMSS`
3. `git fetch` + `git checkout <dev HEAD>` v Live checkoute
4. `systemctl --user restart helm-live.service`
3. Health check na `/health` — ak nevráti 200, vypíše log a skončí s chybou

### 4.3 Deploy flow krok za krokom
```
1. Vypracuj zmeny v /home/filip/bob-workspace
2. Otestuj na Dev (8791)
3. Commitni: git add . && git commit -m "..."
4. scripts/deploy_live.sh --dry-run    (over čo ide nahor)
5. scripts/deploy_live.sh              (deploy)
6. Otvor Live (8790) a over
```

---

## 5. Súbory a cesty

| Čo | Cesta |
|----|-------|
| Dev repo (main zdroj) | `/home/filip/bob-workspace/` |
| Live checkout (čítaný kód) | `/home/filip/helm-live-src/` |
| Live DB | `/home/filip/helm-live-data/workspace.db` |
| Dev DB | `/home/filip/bob-workspace/data/dev/workspace.db` |
| Live workspace | `/home/filip/helm-live/` |
| Dev workspace | `/home/filip/helm-dev/` |
| Shared UI (zdroj) | `/home/filip/bob-workspace/shared-ui/` |
| Bob-File-Share (sync cieľ) | `/home/filip/ObsidianVault/Bob-File-Share/` |
| DB zálohy | `/home/filip/helm-backups/` |
| Deploy skript | `/home/filip/bob-workspace/scripts/deploy_live.sh` |
| Sync UI skript | `/home/filip/bob-workspace/scripts/sync_shared_ui.py` |
| Live service súbor | `/home/filip/.config/systemd/user/helm-live.service` |
| Dev service súbor | `/home/filip/.config/systemd/user/helm-dev.service` |

---

## 6. UI sync (shared-ui → Bob-File-Share)

```bash
cd /home/filip/bob-workspace
python scripts/sync_shared_ui.py        # sync shared-ui/* → Bob-File-Share/*
python scripts/sync_shared_ui.py --check  # overí bez zápisu
python scripts/sync_shared_ui.py --pull   # opačný smer (Bob-File-Share → shared-ui)
```

Sync prenáša: `index.html`, `styles.css`, `app.js`.

---

## 7. DB zálohy

- Deploy automaticky zálohuje Live DB pred každým nasadením
- Zálohy: `/home/filip/helm-backups/workspace.db.YYYYMMDDTHHMMSS`
- Ručné zálohovanie:
  ```bash
  cp -a /home/filip/helm-live-data/workspace.db \
        /home/filip/helm-backups/workspace.db.manual-$(date +%Y%m%dT%H%M%S)
  ```
- Obnova zo zálohy:
  ```bash
  systemctl --user stop helm-live.service
  cp -a /home/filip/helm-backups/workspace.db.YYYYMMDDTHHMMSS \
        /home/filip/helm-live-data/workspace.db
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
```bash
cd /home/filip/bob-workspace
git log --oneline -5                      # nájdi predchádzajúci commit
git checkout <predchádzajúci-commit>      # dočasný checkout
scripts/deploy_live.sh                    # deploy staršie verzie
# Alebo — vráť dev repo na starý commit:
git checkout <predchádzajúci-commit>
```

### Dev nevidí zmeny po editácii
- Dev beží s `--reload`, zmeny v `shared-ui/` sa preberú do sekundy
- Zmeny v `app/*.py` reštartujú uvicorn (môže prerušiť bežiaci run)
- Ak nič: `systemctl --user restart helm-dev.service`

### Live Diff tab ukazuje prázdno
- **Známe správanie:** Live Diff tab ukazuje diff svojho vlastného checkoutu (`helm-live-src`), nie dev repa
- Po deploii je Live checkout aktuálny → diff je prázdny (správne)
- **Review rob v Dev UI (8791)**, kde je vidieť čo agent zmenil

### Dev --reload zabíja bežiace runy
- Ak agent edituje `app/*.py`, uvicorn sa restartuje
- Bežiaci run je subprocess toho procesu → zomrie
- Riešenie: počas coding runov nerob zmeny v `app/*.py`, alebo runy z Dev presuň mimo

---

## 9. Bezpečnostné pravidlá

1. **Live nikdy nemení kód sám** — vždy cez `deploy_live.sh`
2. **Deploy = iba čistý strom** — dirty tree je odmietnutá
3. **DB je mimo git** — `git clean` ju nezmaže, záloha pred každým deploii
4. **Dva nezávislé DB** — Dev a Live nezdieľajú dáta
5. **Review v Dev UI** — Live Diff tab klame po deploii

---

## 10. Základné čítanie stavu

```python
# Rýchly prehľad v jednom príkaze
cd /home/filip/bob-workspace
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
echo "Live HEAD: $(git -C /home/filip/helm-live-src rev-parse --short HEAD)"
echo "Commits ahead: $(git --no-pager log --oneline $(git -C /home/filip/helm-live-src rev-parse HEAD)..HEAD | wc -l)"
```

---

*Manuál sa aktualizuje so systémom. Ak nájdeš chybu alebo chceš niečo pridať, povedz Bobovi.*
