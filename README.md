# Helm Backend

Lokálny MVP backend pre Filipov Helm workspace.

## Cieľ

Backend drží produktový stav workspace: projekty, chaty, správy, runy/eventy, režimy, artifacts, approvals a Agent Console orchestration. Hermes zostáva agent runtime; tento backend je UI/orchestration vrstva nad ním.

## Spustenie

```bash
cd ~/ObsidianVault/helm/dev
BOB_WORKSPACE_DB="$HOME/ObsidianVault/helm/dev/data/dev/workspace.db" \
HELM_WORKSPACE_ROOT="$HOME/ObsidianVault/helm/workspace-dev" \
HELM_SHARED_UI_ROOT="$HOME/ObsidianVault/helm/dev/shared-ui" \
python3 -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8791
```

Ak `helm-dev.service` už beží, nepúšťaj druhú inštanciu na porte 8791; skontroluj službu cez `systemctl --user status helm-dev.service`.

Potom otvor:

- `http://127.0.0.1:8791/health`
- `http://127.0.0.1:8791/api/state`

## Testy

```bash
cd ~/ObsidianVault/helm/dev
scripts/verify_dev.sh
```
