# Architecture

[English](../architecture.md) · **Français** · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Le fonctionnement interne de ns8-bigbluebutton. Pour l'utilisation quotidienne du module,
consultez le [guide de l'administrateur](admin-guide.md). Ce que fait chaque unité systemd, et
dans quel ordre, est décrit dans la [topologie des services](../service-topology.md) (en anglais).
Le raisonnement derrière les choix de ports et de mode rootless est exposé dans
l'[analyse de l'empaquetage](../packaging-analysis.md) (en anglais).

## Réseau

```mermaid
flowchart LR
    B[Browser]
    subgraph NS8["NS8 node"]
        T["Traefik :443"]
        FW["node firewall"]
        subgraph Pod["rootless pod bigbluebutton, slirp4netns"]
            N["nginx-app"]
            GL["greenlight-app"]
            W["bbb-web, GraphQL,<br/>akka, shared notes"]
            R[("redis-app")]
            PG[("postgres-app")]
        end
        subgraph Host["host network"]
            L["livekit"]
            S["webrtc-sfu"]
            REC["bbb-webrtc-recorder"]
            E["eturnal, optional"]
        end
    end
    B -- "HTTPS" --> T -- "127.0.0.1:NGINX_PORT" --> N
    N --> GL
    N --> W
    N -- "/livekit/, 10.0.2.2" --> L
    W --- R
    W --- PG
    B -- "UDP LiveKit range" --> FW --> L
    B -. "TCP and UDP 3478" .-> FW -.-> E
    S -- "API and webhooks" --- L
    REC --- L
    S -- "127.0.0.1:REDIS_PORT" --> R
```

Le pod publie deux ports sur la boucle locale du nœud : nginx, derrière Traefik, et Redis, pour
les conteneurs sur le réseau de l'hôte. Rien dans le pod n'est joignable de l'extérieur.

Dans le pod, chaque pair se résout en `127.0.0.1` grâce à `--add-host`. BigBlueButton est un
produit prévu pour un seul hôte : l'adressage `10.7.7.x` de `bigbluebutton/docker` n'existe que
pour s'adapter à compose. Aucun des douze services n'entre en conflit sur un port. Rien n'a donc
été renuméroté. Le pod joint `livekit` et `webrtc-sfu` sur `10.0.2.2`, la boucle locale du nœud
vue depuis slirp4netns.

LiveKit, le SFU et l'enregistreur s'exécutent sur le réseau de l'hôte. LiveKit transporte
l'audio, les caméras et le partage d'écran. Dans le pod, chaque paquet multimédia traverserait
rootlessport en espace utilisateur.

## Composants

| | Conteneurs |
| --- | --- |
| **Pod** | postgres, redis, bbb-web, nginx, greenlight, bbb-shared-notes-server, bbb-export-annotations, apps-akka, bbb-graphql-server, bbb-graphql-actions, bbb-graphql-middleware, recordings |
| **Réseau de l'hôte** | livekit, webrtc-sfu, bbb-webrtc-recorder, eturnal quand TURN est activé |

Les images viennent de `bigbluebutton/docker` à la version BigBlueButton 4.0.3, avec LiveKit
1.13.11, Greenlight 3.9.4, PostgreSQL 16, Redis 8 et eturnal 1.12.3. Elles sont épinglées dans
`build-images.sh`.

`recordings` et `bbb-webrtc-recorder` ne s'exécutent qu'avec `enable_recording`. `eturnal` ne
s'exécute qu'avec `turn_enabled`. Sinon, `configure-module` les arrête et les désactive.

## Ports

| | Plage | Joignable depuis |
| --- | --- | --- |
| LiveKit RTC | 8192 UDP, alloués | Internet |
| relais eturnal | 1024 UDP, alloués | le nœud uniquement |
| TURN et STUN | 3478 TCP et UDP, fixe, seulement si activé | Internet |
| nginx, Redis | 2 TCP, alloués | la boucle locale du nœud |
| signalisation LiveKit | 1 TCP, alloué | le nœud uniquement |

```mermaid
flowchart LR
    A["9216 UDP ports<br/>from the core"] --> M["first 8192<br/>LiveKit, public"]
    A --> T["last 1024<br/>eturnal relay"]
```

`bin/apply-port-layout` découpe une allocation UDP en deux plages. Il s'exécute à la création,
à chaque configuration et à la mise à jour. Une restauration ou un clonage sur un autre nœud ne
réutilise donc jamais les numéros de l'ancien nœud. La plage du relais est prélevée dans
l'allocation au lieu d'être demandée à part : le core ne peut libérer que tous les ports UDP
d'un module à la fois. La plage par défaut du projet LiveKit, 16384-32768, n'est pas utilisée :
elle chevauche la plage 20000-45000 de l'allocateur NS8.

Le port de signalisation LiveKit est le troisième port TCP. LiveKit l'ouvre lui-même dans
l'espace de noms de l'hôte, et le nginx du pod transmet `/livekit/` vers lui sur `10.0.2.2`.

Le pare-feu du nœud ouvre la plage LiveKit, et les ports TCP et UDP 3478 quand TURN est activé.
Rien d'autre.

## Paramètres et secrets

`configure-module` écrit les paramètres dans l'environnement du module. `bin/render-overrides`
génère ensuite les fichiers de configuration des conteneurs dans `state/overrides/`, et tous les
services redémarrent.

Les secrets sont dans `state/passwords.env`, en mode 0600, jamais dans l'environnement :
l'environnement est stocké en clair dans Redis, où tout module du nœud peut le lire.
`generate-secrets` en crée sept à l'installation : `SHARED_SECRET`, `POSTGRES_PASSWORD`,
`HASURA_GRAPHQL_ADMIN_SECRET`, `RAILS_SECRET`, `TURN_SECRET`, et depuis la version 4.0
`LIVEKIT_SECRET` et `PAGE_TOKEN_SECRET`. La mise à jour et la restauration ajoutent ceux qui
manquent à une instance plus ancienne, et la mise à jour supprime les trois laissés par la
version 3.x. `TURN_EXT_SECRET` fait exception : il vient du formulaire des paramètres, pas du
générateur.

Un secret passé en argument à podman apparaîtrait dans `ps` et dans `systemctl show`.
`render-overrides` écrit donc à la place quatre fichiers supplémentaires, chacun en mode 0600 et
aucun n'étant sauvegardé puisqu'ils sont générés à nouveau à chaque configuration :
`state/eturnal.env`, `state/overrides/greenlight.env`,
`state/overrides/bbb-webrtc-recorder.env` et `state/overrides/livekit.yaml`.

`render-overrides` émet aussi le certificat interne. Plusieurs conteneurs appellent le site par
son nom public et valident ce qui répond. Le pod sert donc un certificat autosigné pour
`TRAEFIK_HOST` sur son propre port 443. Il n'est réémis que lorsque le nom d'hôte ne
correspond plus. C'est pourquoi un renommage demande un redémarrage pour être pris en compte.
Traefik ne peut pas le fournir : `upload-certificate` refuse un certificat autosigné à moins que
tout le nœud passe en vérification selfsign, et cette décision n'appartient pas à ce module.

Greenlight obtient ses paramètres SMTP de `bin/discover-smarthost`, à chaque démarrage de
`greenlight-app`. L'événement `smarthost-changed` ne redémarre que Greenlight.

## Maintenance

`bigbluebutton-periodic.timer` s'exécute 15 minutes après le démarrage, puis toutes les 30
minutes. Il remplace le conteneur `periodic` du projet amont. Dans l'ordre :

1. crée l'administrateur d'amorçage, au cas où la base de données n'était pas prête au démarrage
   de Greenlight,
2. supprime les répertoires de présentations téléversées vieux de plus de 5 jours,
3. supprime les tableaux de bord d'analyse pédagogique qui dépassent
   `learning_dashboard_max_age_days`, sauf si la valeur est `0`,
4. supprime les enregistrements qui dépassent `recording_max_age_days`, quand l'enregistrement
   est activé et que la conservation n'est pas `0`.

L'échec d'une tâche n'arrête pas les autres.

## Sauvegarde et restauration

```mermaid
flowchart LR
    subgraph Kept["backed up"]
        K1["state/passwords.env"]
        K2["state/custom"]
        K3["state/greenlight.pg_dump"]
        K4["state/blocknote.pg_dump"]
        K5[("volume bigbluebutton<br/>recordings, presentations")]
        K6[("volume bbb-webrtc-recorder<br/>raw media")]
        K7[("volume greenlight<br/>uploads")]
    end
    subgraph Lost["not backed up"]
        L1[("postgres-data<br/>rebuilt from the dumps")]
        L2[("redis-data<br/>live state, job queue")]
        L3[("freeswitch-meetings<br/>per-meeting scratch")]
    end
```

`module-dump-state` exporte la base de données Greenlight et `blocknote_app`, les notes
partagées, avant la sauvegarde. Les deux bases de données GraphQL sont exclues :
`bbb-graphql-server` supprime et recrée `bbb_graphql` à chaque démarrage, et applique les
métadonnées de `hasura_app` à partir de l'image.

`restore-module` recopie les paramètres, charge les exports dans un conteneur PostgreSQL
temporaire, ajoute les secrets manquants, puis exécute `configure-module` avec les paramètres de
la source et Let's Encrypt désactivé. Le nom d'hôte est accepté même tant que la source
l'utilise encore : `configure-module` ne vérifie qu'un nouveau nom. TURN n'est désactivé que
lorsque le nœud n'a aucune adresse depuis laquelle relayer. Une instance qui n'a jamais été
configurée le reste. Une sauvegarde faite avant la version 4.0 ne contient pas d'export des
notes, et la restauration l'ignore. Quand les adresses détectées du nouveau nœud diffèrent de
celles enregistrées, elle annonce les adresses détectées.
`clone-module` exécute les mêmes dernières étapes. Il ne charge aucun export : le core copie les
volumes, base de données comprise.

## Mise à jour

`update-module.d` exécute dans l'ordre :

| Étape | Action |
| --- | --- |
| `05secrets` | ajoute les secrets qui manquent à une instance plus ancienne, et supprime les secrets obsolètes |
| `08livekit-port` | demande au nœud le troisième port TCP, pour les instances installées avant LiveKit |
| `10port-layout` | recalcule la répartition des ports, pour les instances sans plage de relais |
| `15cleanup` | arrête, désactive et efface l'état d'échec des unités abandonnées par BigBlueButton 4.0, supprime leurs conteneurs, efface leurs variables d'environnement et retire de Redis les clés Etherpad orphelines. Il laisse les volumes `mediasoup` et `freeswitch-sounds` à l'administrateur |
| `20restart` | tente de redémarrer chaque unité, car systemd ne propage pas un redémarrage en cascade, et de plus active et démarre `livekit` et `bbb-shared-notes-server-app`, nouveaux dans la version 4.0 et qui seraient sinon ignorés |

## Différences avec la version amont

Le portage n'est pas une traduction directe de `bigbluebutton/docker` :

- **coturn est remplacé par eturnal, désactivé par défaut.** Le modèle amont code en dur
  `turns:${DOMAIN}:443`, qui entre en conflit avec Traefik, et émet toujours le bean `turn0`.
  Ici, les beans n'existent que tant que `turn_enabled` vaut true.
- **Aucun réglage STUN.** `sample.env` fournit un serveur STUN public tiers, qui recevrait
  l'adresse IP de chaque participant. Ici, LiveKit annonce sa propre adresse, et le serveur TURN
  intégré répond aux requêtes STUN.
- **Greenlight est l'interface**, à la racine du site, avec un administrateur d'amorçage. L'API
  BigBlueButton reste disponible pour une autre interface.
- **haproxy est remplacé par Traefik**, et `periodic` par une minuterie systemd.
- **Collabora, les webhooks et l'exportateur Prometheus ne sont pas inclus.**
- **L'accès téléphonique SIP est désactivé.** Le projet amont le place derrière
  `ENABLE_SIP_DIALIN`, avec FreeSWITCH et `livekit-sip`. Aucune des deux images n'est livrée
  ici. Le port 5060 n'est donc jamais ouvert et n'entre pas en conflit avec ns8-nethvoice-proxy
  sur le même nœud.
- **Les enregistrements ne fournissent que le lecteur web, pas de MP4.** Le format `video` n'est
  pas intégré à l'image recordings amont.
- **Le tableau de bord d'analyse pédagogique reçoit ses données.** Le nginx amont fait pointer
  `/learning-analytics-dashboard/` vers la seule application, alors que `bbb-web` écrit le JSON
  de chaque réunion dans `/var/bigbluebutton/learning-dashboard`. Rien ne le servait : le tableau
  de bord s'ouvrait donc vide une fois la réunion terminée. Ce module ajoute l'emplacement
  manquant.

## Actions

| Action | Effet |
| --- | --- |
| `create-module` | ports TCP, détection des adresses, secrets, répartition des ports et pare-feu |
| `configure-module` | valide, définit la route, l'environnement et TURN, génère les fichiers de configuration, redémarre tous les services |
| `get-configuration` | lit les paramètres, la plage de ports, l'état du certificat et de TURN, l'état du mot de passe d'amorçage |
| `detect-addresses` | détecte à nouveau les adresses publique et locale |
| `list-recordings`, `delete-recording` | enregistrements publiés avec leur propriétaire Greenlight, suppression des deux côtés |
| `list-learning-dashboards`, `delete-learning-dashboard` | tableaux de bord encore présents sur le disque |
| `clone-module`, `restore-module` | copie et restauration |
| `destroy-module` | supprime les règles de pare-feu |
