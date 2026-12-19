# FahameyAI — « Comprendre pourquoi tu te trompes. »

Tuteur pédagogique intelligent **bilingue (FR/EN)** qui diagnostique la **cause** des erreurs d'un étudiant en Python
(sujet n°5, 5IASD6-G2), génère des exercices ciblés et **vérifie chaque correction en l'exécutant** avant de l'afficher.
Application web complète : backend Python/FastAPI, interface HTML/CSS/JavaScript (sans dépendance, hors-ligne).

> Choix de langages : le rapport prévoit Python + FastAPI ; l'interface est en **JavaScript** + CSS (le « Java » demandé
> a été compris comme JavaScript). Le code analysé est du Python.

## Lancer (2 minutes)

Prérequis : Python 3.10 à 3.13 (recommandé 3.12). Windows : installer depuis python.org en cochant « Add python.exe to PATH ».

```bash
# Windows (PowerShell) — si « pip » n'est pas reconnu, utiliser le lanceur py :
py -m pip install -r requirements.txt
py run.py                # http://127.0.0.1:8000

# Linux / macOS
python3 -m pip install -r requirements.txt
python3 run.py
```
Tout fonctionne **sans clé API ni GPU**. Code enseignant par défaut : `1234` (`FAHAMEY_TEACHER_PIN`).
Tests : `python -m pytest tests -q` (38 tests) · Évaluation : `python scripts/evaluate.py`.
Pour l'essayer côté enseignant : onglet **Enseignant** → code `1234` → « Charger des données de démonstration ».

## Ce que fait chaque fonctionnalité du rapport (section 6)

| Fonctionnalité | Implémentation |
|---|---|
| Diagnostic de la cause | 10 conceptions erronées (`backend/taxonomy.py`) ; détecteurs AST (`detectors.py`) + classifieur TF-IDF/régression logistique (`classifier.py`) fusionnés (hybride) |
| Correction commentée | verdict, ligne fautive surlignée, croyance fausse barrée / vérité, diff, version corrigée |
| **Vérifiée par exécution** | `tutor.verify_fix` : le code corrigé est exécuté dans le bac à sable, on contrôle exécution OK, syntaxe, diagnostic disparu et (si fournie) sortie attendue |
| Exercices ciblés + tests | 20 exercices pytest-compatibles ; validité contrôlée (solution passe, départ échoue) ; génération LLM optionnelle, régénérée tant qu'elle n'est pas valide |
| Traduction des erreurs | `translator.py` (22 familles de messages, FR/EN) |
| Explication de notions | 3 niveaux × FR/EN, termes techniques dans les deux langues |
| Profil + révision espacée | SQLite, boîtes de Leitner (1, 3, 7, 14, 30 jours) |
| Tableau de bord enseignant | fréquences, regroupement k-means (silhouette), mini-leçon dont les réponses sont **calculées par exécution** |
| Réponses fondées sur le cours | RAG (`rag.py`) sur `course/*.md`, source citée ; l'enseignant ajoute ses documents |
| Photo de code | LLM vision si clé, sinon Tesseract ; l'étudiant **confirme** le texte lu |
| Détection de langue | `lang.py` (+ `langdetect` si installé) |
| Interface web mobile | responsive, thème clair/sombre, FR/EN |

## Architecture

```
frontend/ (HTML+CSS+JS)  ->  backend/main.py (FastAPI, /api/*)
                                 |- tutor.py       chaîne : langue -> exécution -> diagnostic -> RAG -> correction -> vérification -> trace
                                 |- detectors.py   10 détecteurs AST + correctifs (edits positionnels)
                                 |- classifier.py  ML + fusion hybride ;  evaluation.py (GroupKFold)
                                 |- sandbox.py     exécution isolée (rlimits, timeout, liste blanche d'imports)
                                 |- exercises.py, rag.py, clustering.py, db.py, translator.py, llm.py, ocr.py
data/dataset.jsonl : 300 exemples annotés FR/EN (message d'erreur = vrai résultat d'exécution)
```
La logique du tuteur est séparée de l'interface : une passerelle WhatsApp Business peut appeler `POST /api/diagnose`.

## Options (variables d'environnement)
`ANTHROPIC_API_KEY` active vision manuscrite, reformulation à partir du cours et génération d'exercices (toujours validés
par exécution) · `FAHAMEY_MODEL` · `FAHAMEY_TIMEOUT` · `FAHAMEY_MEM_MB` · `FAHAMEY_DB`. Voir `.env.example`.
Le chemin LLM est testé avec un faux client (test de régénération) mais **pas contre l'API réelle** dans cet environnement.

## Limites honnêtes (à écrire dans le rapport)
1. **Jeu de données synthétique** : 50 amorces écrites à partir d'erreurs typiques, démultipliées par renommage et traduites. Les scores
   (hybride ≈ 96 %, ML seul ≈ 89 %, règles ≈ 94 % en validation croisée par groupes) sont **optimistes** car les détecteurs ont été écrits en
   connaissant les amorces. Ajoute de vraies erreurs d'étudiants dans `data/dataset.jsonl` (mêmes champs), puis `python scripts/evaluate.py`.
2. **Bac à sable** : sous Windows, seuls le délai maximal et la liste blanche d'imports s'appliquent (pas de limite mémoire/CPU, qui nécessitent Linux/macOS ou Docker). Bonne défense de base (processus isolé, limites CPU/mémoire/temps, imports en liste blanche, pas d'`open`/`exec`/`eval`)
   mais **pas une isolation de niveau sécurité**. Déploie avec le `Dockerfile` (non-root) pour une vraie classe.
3. **« Vérifié » = le code corrigé s'exécute, la conception erronée a disparu et, si tu donnes la sortie attendue, elle correspond.**
   Ce n'est pas une preuve que le programme fait ce que l'étudiant voulait.
4. Classifieur léger (TF-IDF) à la place de CodeBERT/XLM-R, TF-IDF à la place de multilingual-e5/Chroma : mêmes interfaces
   (`TextModel.predict_proba`, `Retriever.search`), remplaçables sans toucher au reste. Extensions prévues par le rapport : fine-tuning, e5, WhatsApp.
5. Détecteurs limités à 10 classes et à 3 notions (variables/références, boucles, portée), comme le périmètre du rapport.
6. Test auprès de 10-15 étudiants et questionnaire de satisfaction : à réaliser sur le terrain (les données enrichissent le jeu).
