# Règles de développement — Riah Code

Ce dossier contient la version **canonique et strictement appliquée** des règles de
développement du projet. Les fichiers `CODING_RULES.md` à la racine et dans `web/`
sont des points d'entrée de compatibilité : toute règle détaillée ou modification
doit être faite ici.

| Fichier | Périmètre |
|---------|-----------|
| [`frontendRules.md`](./frontendRules.md) | `web/` — React 19, TypeScript, Atomic Design, Storybook |
| [`backendRules.md`](./backendRules.md) | `apps/` — Python, Flask, ML, pipelines, tools |

## Principe général

Une règle n'est valide que si elle est **vérifiable**. Chaque règle ci-dessous est
donc associée à un contrôle automatique ou à une checklist de revue explicite.

## Portes de qualité bloquantes

Aucune contribution n'est acceptable si l'une de ces commandes échoue :

```powershell
# Backend
./scripts/runTests.ps1
.venv\Scripts\python.exe -m ruff check --select F apps/ tests/
.venv\Scripts\python.exe -m ruff format --check apps/ tests/ conftest.py
python -m mypy apps/

# Frontend
npm --prefix web run build
npm --prefix web run lint
npm --prefix web run storybook:build
```

## Règle d'or

> **Ne jamais dupliquer un motif d'interface ou un motif d'orchestration.**
> Si un assemblage apparaît deux fois, il devient un composant (frontend) ou un
> service/tool (backend). Si un fichier ne respecte pas sa couche ou son nom, il est
> déplacé ou renommé avant tout ajout de fonctionnalité.
