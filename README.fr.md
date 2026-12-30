# ns8-bigbluebutton

[English](README.md) · **Français** · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

[BigBlueButton](https://bigbluebutton.org/) 4.0 pour [NethServer 8](https://github.com/NethServer/ns8-core),
porté depuis la pile compose communautaire
[bigbluebutton/docker](https://github.com/bigbluebutton/docker). Organisez des réunions vidéo
avec audio, caméras, partage d'écran, tableau blanc, notes partagées, sondages et
enregistrements, depuis un navigateur. [Greenlight](https://github.com/bigbluebutton/greenlight)
est l'interface : les utilisateurs se connectent, créent des salles et envoient le lien à leurs
invités.

```mermaid
flowchart LR
    B[Browser] -- "HTTPS 443<br/>pages, API, signalling" --> T["Traefik"]
    B -- "UDP, LiveKit range<br/>audio, video, screen" --> L
    B -. "TCP and UDP 3478<br/>only with TURN" .-> E
    subgraph NS8["NS8 node"]
        T --> P["pod bigbluebutton<br/>nginx, Greenlight, bbb-web,<br/>GraphQL, shared notes, Redis, PostgreSQL"]
        L["LiveKit<br/>media server"]
        S["webrtc-sfu<br/>signalling bridge"]
        E["eturnal<br/>TURN, optional"]
        S --- L
        P --- L
        P --- S
    end
```

Quinze conteneurs s'exécutent en rootless sous podman, seize avec le serveur TURN intégré.
Douze partagent un même pod derrière Traefik. LiveKit, le SFU et l'enregistreur s'exécutent sur
le réseau de l'hôte, car l'audio et la vidéo ne doivent pas traverser un relais en espace
utilisateur.

## Sponsor

Le portage de BigBlueButton sur NethServer 8 a été financé par
[Constance Associés](https://www.constance-associes.fr/). Nous remercions
Nicolas Braun, qui a parrainé ce travail et a demandé qu'il soit publié sous
licence GPL-3.0-or-later plutôt que gardé privé, afin que chacun puisse l'exécuter, l'étudier
et l'améliorer.

## Documentation

- [Guide de l'administrateur](docs/fr/admin-guide.md) : pour l'administrateur NS8. Prérequis et
  dimensionnement, installation, paramètres, première connexion, TURN, enregistrements,
  présentation par défaut, sauvegarde, mise à jour, dépannage.
- [Guide de l'utilisateur](docs/fr/user-guide.md) : pour les organisateurs et les participants des
  réunions. Connexion, salles, rejoindre depuis un navigateur, microphone et caméra,
  enregistrements.
- [Architecture](docs/fr/architecture.md) : conteneurs, ports, pod et réseau de l'hôte,
  maintenance, sauvegarde, différences avec la version amont, actions.
- [Topologie des services](docs/service-topology.md) (en anglais) : ce que fait chaque unité
  systemd, et dans quel ordre.
- [Analyse de l'empaquetage](docs/packaging-analysis.md) (en anglais) : ce que le portage a
  demandé, avec des références aux sources amont.
- [Passage à BigBlueButton 4](docs/bbb4-migration.md) (en anglais) : l'analyse qui a précédé le
  passage à la version 4.0.

## Démarrage rapide

Le nœud a besoin d'une adresse IP publique joignable en UDP, et d'un nom d'hôte avec un
certificat reconnu par les navigateurs. Lisez d'abord les prérequis dans le guide de
l'administrateur.

```sh
add-module ghcr.io/stephdl/bigbluebutton:latest 1
```

La commande renvoie le nom de l'instance, par exemple `bigbluebutton1`. Le module détecte les
adresses publique et locale du nœud. Remplissez ensuite la page Paramètres : le nom d'hôte,
Let's Encrypt, et vérifiez les adresses.

Redirigez depuis votre routeur vers le nœud la plage UDP de LiveKit affichée dans Paramètres.
Sans cela, les participants rejoignent la réunion mais n'ont ni audio ni vidéo.

Ouvrez `https://<host>/` et connectez-vous avec le compte d'amorçage `admin@nethserver.org`, mot
de passe `Nethesis,1234`. Ce mot de passe est public : créez votre propre administrateur, puis
modifiez ou supprimez ce compte.

## Limites connues

- Une seule instance par nœud. Elle prend 9216 ports UDP et sature le processeur bien avant de
  les épuiser.
- L'enregistrement des paramètres redémarre tous les services, ce qui met fin aux réunions en
  cours.
- Une restauration, un clonage ou une mise à jour met aussi fin aux réunions en cours. Une
  restauration perd les enregistrements encore en attente de traitement.
- Les enregistrements ne fournissent que le lecteur web, pas de MP4.
- Pas d'accès téléphonique SIP, pas de Collabora, pas de webhooks, pas d'exportateur
  Prometheus.
- Une restauration, un clonage ou un déplacement désactive Let's Encrypt. Réactivez-le une fois
  que le DNS pointe vers le nouveau nœud.

## Tests

Les tests unitaires de `detect-addresses` et `render-overrides` ne nécessitent que podman. Ils
s'exécutent dans un conteneur avec Python 3.11 et 3.13, les versions du core NS8, et ne
touchent à aucun nœud :

```sh
tests/unit/run.sh
```

La CI les exécute avant de construire les images.

Les tests Robot Framework de [tests/](tests/) s'exécutent sur un nœud NS8. Ils installent le
module, vérifient les plages de ports, les secrets, LiveKit, les sous-titres, le serveur TURN,
l'API avec une vraie réunion, Greenlight, l'admission d'un participant et la minuterie de
maintenance, puis suppriment le module.

Avec `-v SCENARIO:update`, ils installent d'abord la version publiée sur la forge stephdl, puis
la mettent à jour vers l'image testée et vérifient que l'état est conservé. La CI exécute le
scénario `install` dans une machine virtuelle QEMU avec 12 GB de mémoire.

Le lanceur se trouve dans `ns8-github-actions`, partagé par tous les modules. Installez-le une
fois :

```sh
curl -o /tmp/run-ns8-tests https://raw.githubusercontent.com/NethServer/ns8-github-actions/v1/scripts/test-module.sh
install -m 0755 -Z /tmp/run-ns8-tests ~/.local/bin
```

Ensuite, depuis ce répertoire :

```sh
run-ns8-tests <NODE_ADDR> ghcr.io/stephdl/bigbluebutton:latest
```

Ajoutez `RUN_UI_TESTS=true` pour exécuter aussi les cas marqués `ui`, qui capturent les pages
du module dans cluster-admin vers `tests/outputs/browser/screenshot/`.

## Traductions

L'interface est traduite en anglais, français, italien, allemand, espagnol, portugais,
portugais du Brésil et basque, dans `ui/public/i18n/<lang>/translation.json`. Ce README et les
pages de `docs/` sont traduits en français, espagnol, italien et allemand, dans
`README.<lang>.md` et `docs/<lang>/`. La topologie des services, l'analyse de l'empaquetage et
la page sur BigBlueButton 4 restent en anglais.
