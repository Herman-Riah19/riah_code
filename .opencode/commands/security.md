# Revue et tests de sécurité

## Utilisation

`/security [chemin, branche ou commit]`

Sans argument, examiner en priorité les changements locaux (index, worktree et fichiers non suivis), puis leur contexte de sécurité direct. Avec un chemin, une branche ou un commit, limiter l'audit à cette portée et aux dépendances nécessaires pour vérifier le flux.

## Objectif

Auditer défensivement le code et exécuter des vérifications de sécurité sûres et pertinentes. L'audit porte sur ce dépôt et les environnements explicitement autorisés par l'utilisateur ; il ne constitue pas une autorisation de tester des systèmes tiers ou de production.

## Procédure

1. Avant l'analyse, utiliser l'agent spécialisé `security-review` s'il est disponible. Ne pas remplacer son analyse par une simple recherche de motifs.
2. Examiner les diffs et suivre les données depuis leurs entrées jusqu'aux opérations sensibles. Lire le contexte et vérifier qu'un motif suspect est réellement exploitable avant de le signaler.
3. Selon le code touché, vérifier notamment :
   - authentification, autorisation et contrôle d'accès ;
   - validation des entrées, injections et encodage des sorties ;
   - chemins, accès aux fichiers et traversée de répertoires ;
   - requêtes réseau et SSRF, y compris les redirections et les destinations résolues ;
   - désérialisation, exécution de commandes et chargement de code ;
   - secrets, gestion des erreurs et données sensibles dans les journaux ;
   - configuration de sécurité pertinente (CORS, cookies, CSRF, TLS, debug, limites de débit) ;
   - dépendances vulnérables uniquement si un outil et une base de données déjà configurés sont disponibles.
4. Exécuter uniquement les tests existants et outils déjà installés, ciblés sur le code concerné. Pour le backend, utiliser les tests pytest pertinents via `.venv\Scripts\python.exe`. Ne pas installer d'outil ou de dépendance sans demande explicite.
5. Si un test supplémentaire est nécessaire et autorisé, le limiter à un test automatisé local, isolé et non destructif (par exemple avec des mocks ou un répertoire temporaire). Ne pas modifier le code de production pendant l'audit.

## Limites de sécurité

- Ne pas lancer de scans, fuzzing, requêtes ou charges d'exploitation contre une adresse, un service ou un compte externe.
- Ne pas accéder à des données réelles, exfiltrer des informations, contourner des contrôles d'accès, perturber un service ou laisser des fichiers/processus persistants.
- Ne pas afficher ni recopier de secrets découverts ; indiquer seulement leur emplacement et leur type, avec la valeur masquée.
- Ne pas prétendre avoir testé une vulnérabilité si seul un motif statique a été observé.

## Format du rapport

Pour chaque constat confirmé, fournir :

- gravité (`critical`, `high`, `medium`, `low`) et niveau de confiance ;
- fichier et ligne exacte ;
- préconditions, cause et impact concret ;
- preuve minimale et sûre, sans divulguer de secret ;
- correction recommandée.

Séparer les vulnérabilités confirmées des risques à vérifier et des faux positifs écartés. Terminer par les tests/outils exécutés, leurs résultats et les limites de couverture. Si aucun problème n'est confirmé, l'indiquer sans présenter cela comme une preuve d'absence de vulnérabilités.
