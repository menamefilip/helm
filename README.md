# Helm Backend

Lokálny MVP backend pre Filipov Helm workspace.

## Cieľ

Backend drží produktový stav workspace: projekty, chaty, správy, runy/eventy, režimy, artifacts, approvals a Agent Console orchestration. Hermes zostáva agent runtime; tento backend je UI/orchestration vrstva nad ním.

## Spustenie

```bash
cd ~/bob-workspace
python3 -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8790
```

Potom otvor:

- `http://127.0.0.1:8790/health`
- `http://127.0.0.1:8790/api/state`

## Testy

```bash
cd ~/bob-workspace
pytest -q
```
