# Riah Code

Riah Code est une plateforme expérimentale pour préparer des corpus, entraîner
des tokenizers et des modèles de langage, puis tester leur inférence depuis une
API Flask et un tableau de bord React.

> **État du projet :** en développement. Lancer les tests et les vérifications
localement avant de partager une modification. Le workflow CI automatique est
désactivé ; aucun serveur ou runner auto-hébergé n'est requis pour le
développement local.

## Fonctionnalités

- **Corpus** : collecte, nettoyage, déduplication et préparation des données.
- **Tokenizer** : entraînement BPE et encodage de corpus.
- **Modèles** : architecture Transformer, entraînement, checkpoints et inférence.
- **Chat** : API de conversation et streaming WebSocket.
- **Interface web** : tableau de bord React pour le corpus, le tokenizer et
  l'entraînement.
- **Observabilité** : endpoints de santé et Prometheus, configuration Docker,
  sauvegarde et restauration locales.

## Technologies

- Backend : Python 3.11+, Flask, PyTorch, Transformers et SQLite.
- Frontend : React 19, TypeScript et Vite.
- Déploiement local facultatif : Docker Compose.

## Prérequis

- Python 3.11 ou plus récent.
- Node.js 20+ et npm pour le tableau de bord.
- PyTorch compatible avec votre environnement si vous utilisez les fonctions
  d'entraînement/inférence. CUDA est facultatif.
- Docker Desktop uniquement pour le lancement via Docker Compose.

## Installation locale

Depuis la racine du dépôt, dans PowerShell :

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev,test]"
npm --prefix web ci --legacy-peer-deps
```

Le paquet PyTorch peut être volumineux. Pour choisir une version adaptée à votre
GPU ou installer une version CPU, suivez les instructions d'installation
officielles de PyTorch avant d'installer les dépendances du projet.

## Démarrer l'application

Démarrez l'API backend dans un terminal :

```powershell
.\.venv\Scripts\python.exe run.py
```

L'API est disponible par défaut sur `http://localhost:5000`. Vérifiez son état
avec `http://localhost:5000/health` ; les métriques Prometheus sont exposées sur
`http://localhost:5000/metrics`.

Démarrez le tableau de bord dans un autre terminal :

```powershell
npm --prefix web run dev
```

Vite affiche l'adresse locale à ouvrir dans le navigateur (généralement
`http://localhost:5173`).

Les paramètres backend peuvent être fournis via des variables d'environnement
ou un fichier `.env` à la racine. Consultez
[`apps/modules/shared/config.py`](apps/modules/shared/config.py) pour les noms
et valeurs par défaut.

## Tests et qualité

Le CI GitHub automatique n'est pas activé. Exécutez les vérifications localement
depuis PowerShell :

```powershell
.\scripts\runTests.ps1 -Suite fast
.\.venv\Scripts\python.exe -m ruff check --select F apps\ tests\
.\.venv\Scripts\python.exe -m ruff format --check apps\ tests\ conftest.py
.\.venv\Scripts\python.exe -m mypy apps\
npm --prefix web run lint
npm --prefix web run build
```

Pour lancer la suite GPU et exiger CUDA :

```powershell
.\scripts\runTests.ps1 -Suite gpu -RequireGpu
```

## Lancement avec Docker Compose

Docker Compose est une option pour exécuter localement les services et le
monitoring :

```powershell
docker compose -f docker\docker-compose.yml up --build
```

Le profil GPU est défini séparément :

```powershell
docker compose -f docker\docker-compose.yml -f docker\docker-compose.gpu.yml up --build
```

## Organisation du dépôt

```text
apps/                  API Flask, modules métier et services ML
web/                   Application React, TypeScript et Vite
tests/                 Tests unitaires et d'intégration
PRD/                   Spécifications fonctionnelles et techniques
docker/                Images Docker et configurations Compose
monitoring/            Configuration Prometheus et Grafana
scripts/               Tests, sauvegarde, restauration et santé
migrations/            Migrations de données
```

## Automatisation de publication

Le workflow de construction d'images dans
[`.github/workflows/build.yml`](.github/workflows/build.yml) est indépendant du
CI de tests et s'exécute lors de la publication d'un tag `v*`. Il construit et
publie des images sur GitHub Container Registry si les permissions du dépôt le
permettent. Il ne déploie pas l'application sur un serveur.

## Documentation

- [Spécifications du déploiement et du monitoring](PRD/RC_6_deploiement_monitoring.md)
- [Spécifications des tests et critères qualité](PRD/RC_7_tests_qualite.md)
- [Règles backend](CODING_RULES.md)
- [Règles frontend](web/CODING_RULES.md)
