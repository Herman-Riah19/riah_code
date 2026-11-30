# Revue de code

## Utilisation

`/review [chemin, branche ou commit]`

Sans argument, examiner les changements locaux (index, worktree et fichiers non suivis) par rapport à leur contexte. Avec un chemin, une branche ou un commit, limiter la revue à cette portée. Ne jamais supposer que les changements locaux appartiennent tous à la demande en cours.

## Objectif

Effectuer une revue de code rigoureuse et en lecture seule. Rechercher les défauts introduits par les changements, sans modifier le code, supprimer des fonctions, reformater ou créer un commit.

## Procédure

1. Examiner `git status`, les diffs indexés et non indexés, et lire le contexte utile des fichiers touchés. Lire les fichiers non suivis pertinents sans les ajouter à l'index.
2. Vérifier les changements pour les erreurs fonctionnelles, régressions, cas limites, problèmes de gestion d'erreurs, de concurrence, de typage et de compatibilité avec les interfaces existantes.
3. Vérifier les tests concernés et les règles applicables (`AGENTS.md`, `CODING_RULES.md`, et `web/CODING_RULES.md` si le frontend est touché). Ne pas appliquer mécaniquement une règle qui contredit la baseline documentée du dépôt.
4. Lancer les validations les plus ciblées pertinentes, sans installer de dépendances ni modifier de fichiers. Backend Python :
   - `.venv\Scripts\python.exe -m pytest <tests ciblés>`
   - si le changement touche Python : `ruff check --select F apps/ tests/`
   - si les fichiers concernés sont touchés : `ruff format --check apps/ tests/ conftest.py`
   - si le changement touche `apps/` : `mypy apps/`
   Frontend : utiliser les scripts disponibles dans `web/package.json`, notamment le lint ou le build ciblé si pertinent.
5. Présenter uniquement des constats concrets et actionnables. Vérifier les appels indirects, exports, callbacks et points d'entrée avant de qualifier un symbole d'inutilisé.

## Format du rapport

Commencer par les constats, triés par gravité. Pour chaque constat, fournir :

- gravité (`critical`, `high`, `medium`, `low`) ;
- fichier et ligne exacte ;
- scénario et impact ;
- recommandation de correction.

Puis résumer les zones examinées, les commandes lancées et leurs résultats. Distinguer clairement les échecs des validations non exécutées. Si aucun défaut n'est trouvé, le dire explicitement et mentionner les limites de la revue. Ne pas annoncer qu'une validation complète a réussi si elle n'a pas été exécutée.
