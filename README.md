# Spotify Sans Pub — panel CMD

Un seul fichier : `spotify_sanspub.py`. Panel CMD **SPOTIFY SANS PUB V.1.0.0** avec le patch SpotX intégré (aucune clé, gratuit, open source).

## Utilisation

```bash
python spotify_sanspub.py
```

Menu :
- **[1] Activer Spotify sans pub** — télécharge/installe la version patchée via SpotX (pubs audio et bannières bloquées, skip illimité, mises à jour bloquées). Si Spotify Microsoft Store est présent, il est remplacé automatiquement.
- **[2] Désactiver** — retire la version patchée et réinstalle Spotify officiel (winget).
- **[3] Ouvrir Spotify**
- **[4] Aide**
- **[0] Quitter**

Le statut s'affiche en haut du menu : ACTIF (SpotX), INACTIF (officiel / Microsoft Store), ABSENT.

## Contenu

- `spotify_sanspub.py` — panel CMD tout-en-un (Einstein + ASCII SPOTIFY, SpotX `run.ps1` + `patches.json` embarqués, extraits dans `%LOCALAPPDATA%\spotify-sanspub\spotx`).
- `README.md`

## Prérequis

- Windows 10/11, Python 3 (PIL + numpy pour le splash/portrait).
- `winget` pour la réinstallation officielle (optionnel).
