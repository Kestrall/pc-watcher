<p align="center"><img src="docs/logo.svg" width="96" alt="PC Watcher logo"></p>
<h1 align="center">PC Watcher</h1>
<p align="center">Un petit dashboard pour voir les mises à jour d'un PC Debian/Ubuntu et les installer maintenant, ou plus tard.</p>

<p align="center">
  <img alt="Python 3" src="https://img.shields.io/badge/python-3-3776AB?logo=python&logoColor=white">
  <img alt="Dépendances: aucune" src="https://img.shields.io/badge/d%C3%A9pendances-aucune-4ade80">
  <img alt="Debian / Ubuntu" src="https://img.shields.io/badge/Debian%20%2F%20Ubuntu-A81D33?logo=debian&logoColor=white">
  <img alt="Licence MIT" src="https://img.shields.io/badge/licence-MIT-blue">
</p>

![Capture du dashboard](docs/screenshot.png)

![Progression de l'installation paquet par paquet](docs/screenshot-progress.png)

## Fonctionnalités

- Paquets APT à mettre à jour, avec les mises à jour de sécurité en rouge 🔒
- Mises à jour Flatpak en attente, redémarrage requis, état du disque, charge, uptime
- Dernière mise à jour et prochaine passe automatique
- Bouton **Installer maintenant** et bouton **Installer plus tard** (choix de l'heure, une seule fois)
- Pendant l'installation: barre de progression pour chaque paquet (en attente, décompression, configuration), les paquets installés disparaissent de la liste au fur et à mesure, barre globale, commandes lancées et sortie détaillée
- Mises à jour automatiques chaque nuit à 03:00 (sans redémarrage automatique)
- Python standard uniquement, une seule page, rafraîchie chaque minute

## Installation

```sh
git clone https://github.com/Kestrall/pc-watcher ~/pc-watcher
cd ~/pc-watcher

# 1. dashboard (service utilisateur, http://localhost:8765)
mkdir -p ~/.config/systemd/user && cp pc-watcher.service ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now pc-watcher

# 2. nuit + boutons (root)
sudo sh setup-nightly.sh
```

Le script `setup-nightly.sh` installe `unattended-upgrades`, règle la passe automatique à 03:00 et crée `/usr/local/sbin/pcw-upgrade` (point d'entrée sudo) et `pcw-run` (qui écrit la sortie dans `/var/log/pcw-upgrade.log`, lue par le dashboard). Une règle sudo n'autorise que ce script, avec `now` ou `later HH:MM`.

## Sécurité

- Le serveur n'écoute que sur `127.0.0.1`, sans authentification.
- Les boutons refusent toute requête dont l'`Origin` ou le `Host` n'est pas `localhost:8765`.
- Les boutons lancent `apt-get --with-new-pkgs upgrade` : de nouvelles dépendances peuvent être installées, mais aucun paquet n'est jamais supprimé (ceux qui l'exigeraient restent en attente).
- Flatpak et Snap sont affichés, pas installés par les boutons.

## Licence

MIT
