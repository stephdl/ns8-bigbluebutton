# Guide de l'administrateur

[English](../admin-guide.md) · **Français** · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Ce guide s'adresse à l'administrateur NS8 qui exploite le module. Les organisateurs et les
participants des réunions ont leur propre [guide de l'utilisateur](user-guide.md). Le
fonctionnement interne du module est décrit dans [architecture](architecture.md).

Les exemples utilisent l'instance `bigbluebutton1`.

## Prérequis

**Une seule instance par nœud.** Le module porte le label `max-per-node=1`. Il demande au nœud
9216 ports UDP, et LiveKit, qui relaie l'audio et la vidéo de tout le monde, sature le
processeur d'un nœud bien avant d'épuiser ses ports.

**Une adresse IP publique joignable en UDP.** Les flux WebRTC ne passent pas par le port HTTPS
de Traefik. La plage UDP de LiveKit doit être joignable depuis Internet. Le module l'ouvre
lui-même dans le pare-feu du nœud, mais un routeur placé devant le nœud doit la rediriger. La
page Paramètres affiche cette plage.

**TCP et UDP 3478 pour le serveur TURN intégré, si vous l'activez.** Les participants derrière
un pare-feu qui bloque l'UDP ne peuvent pas rejoindre une réunion sans TURN. Le port est fixe :
il doit donc être libre sur le nœud. Derrière un NAT, définissez aussi l'adresse du réseau
local. Voir [STUN et TURN](#stun-et-turn).

**Un certificat reconnu par le navigateur, pour le nom d'hôte du site.** Les navigateurs ne
donnent accès au microphone et à la caméra qu'à une page sécurisée. Sans certificat valide,
chaque participant tombe sur une page d'avertissement, et reste sans microphone ni caméra tant
qu'il ne l'a pas acceptée. Le certificat autosigné par défaut de Traefik porte le nom du nœud,
pas celui du site. L'approuver ne sert à rien : l'échec vient d'une différence de nom d'hôte.
Publiez le nom et utilisez Let's Encrypt, ou importez un certificat d'une autorité de
certification interne. Traefik refuse à l'import un certificat autosigné seul avec
`cert_verification_failed_chain` : il veut une chaîne qu'il peut vérifier.

Cela ne concerne que le navigateur. Greenlight communique avec BigBlueButton à l'intérieur du
pod, via nginx, avec un certificat que le module émet et approuve. Les salles démarrent avec ou
sans certificat public.

## Dimensionnement

BigBlueButton demande 8 cœurs et 16 GB pour un serveur de ce type. La pile démarre avec moins,
et c'est la mémoire qui manque en premier, pas le processeur.

**Ce que coûte la pile avant que quiconque se connecte.** Sur une instance inactive, les
conteneurs les plus lourds sont `bbb-web` avec environ 760 MB, `apps-akka` avec environ 400 MB,
`webrtc-sfu` avec environ 350 MB et `bbb-graphql-server` avec environ 310 MB, les autres
restant sous 200 MB chacun. Deux JVM, un moteur Hasura, une application Rails, un pont de
signalisation Node et le serveur multimédia LiveKit s'exécutent, avec ou sans réunion. Comptez
quelques gigaoctets consommés au repos sur un nœud de cette taille.

**Cœurs.** LiveKit transmet chaque flux audio et vidéo à chaque abonné sans transcodage. Le coût
croît donc avec le nombre de participants, pas avec le nombre de réunions. L'enregistrement est
le plus gros consommateur, et il est activé par défaut : son traitement entre en concurrence
avec la réunion en direct. Le désactiver libère de la capacité.

**La bande passante est rarement la limite**, grâce à `cameraQualityThresholds`. Chaque caméra
descend à 100 kbps dès qu'une réunion atteint 8 participants, puis à 90, 70, 50, 40 et 30 kbps
à 12, 15, 20, 25 et 30. Une réunion de 20 personnes où chacun affiche cinq caméras coûte environ
20 × 5 × 50 kbps = 5 Mbps en émission, plus environ 40 kbps d'audio par participant. Ne
modifiez pas ces seuils pour les supprimer : un SFU multiplie chaque kbps supplémentaire par le
nombre de destinataires.

**Les ports ne sont jamais la limite.** Les 8192 ports de LiveKit dépassent de loin le nombre de
participants qu'un nœud de cette taille peut porter.

**À quoi s'attendre.** Avec 8 vCPU et 7.5 GB, enregistrement désactivé, environ 25 à 40
participants avec caméra, ou 60 à 80 en audio seul. C'est un ordre de grandeur, déduit de
l'empreinte mesurée au repos et de la façon dont les composants montent en charge. Ce n'est
**pas** le résultat d'un test de charge. Doubler la mémoire à 16 GB déplace la limite de la RAM
vers le processeur, là où le projet amont la situe.

Un serveur surchargé ne refuse pas les connexions. Le son se hache, les caméras se figent et
les clients se reconnectent. Surveillez la mémoire et la charge avant la réunion importante,
pas après.

## Installation

```sh
add-module ghcr.io/stephdl/bigbluebutton:latest 1
```

La commande renvoie le nom de l'instance :

```json
{"module_id": "bigbluebutton1", "image_name": "bigbluebutton", "image_url": "ghcr.io/stephdl/bigbluebutton:latest"}
```

À l'installation, le module prend au nœud 3 ports TCP et 9216 ports UDP, ouvre la plage LiveKit
dans le pare-feu, génère ses secrets et détecte les adresses publique et locale du nœud.

## Pages du module

**État** affiche les services, les images, les volumes et l'état du serveur TURN.

**Paramètres** contient le nom d'hôte, Let's Encrypt, les adresses, TURN, l'enregistrement, les
fonctionnalités des réunions et le message d'accueil. La page avertit quand le certificat ne
correspond pas au nom d'hôte, ou quand le mot de passe d'amorçage est encore utilisé.

**Enregistrements** liste les enregistrements publiés avec leur salle, leur propriétaire, le
début, la fin et la durée. La page supprime un enregistrement des deux côtés, dans Greenlight et
sur le disque.

**Analyses** liste les tableaux de bord d'analyse pédagogique encore présents sur le disque, avec un
lien vers chacun, et les supprime.

## Paramètres

Remplissez la page Paramètres, ou exécutez `configure-module` :

```sh
api-cli run module/bigbluebutton1/configure-module --data - <<EOF
{
  "host": "bbb.example.org",
  "lets_encrypt": true,
  "public_address": "203.0.113.10",
  "private_address": "192.168.1.10",
  "turn_ext_server": "",
  "turn_ext_secret": "",
  "enable_recording": true,
  "recording_max_age_days": 30,
  "enable_learning_dashboard": true,
  "enable_external_videos": true,
  "enable_breakout_rooms": true,
  "show_presentation_on_join": true,
  "enable_audio_captions": false,
  "audio_captions_language": "browserLanguage",
  "learning_dashboard_max_age_days": 7,
  "welcome_message": "",
  "welcome_footer": ""
}
EOF
```

> **Avertissement :** l'enregistrement des paramètres redémarre tous les services du module.
> Cela met fin à toutes les réunions en cours, sans préavis. Choisissez un moment calme.

Tous les champs de l'exemple sont obligatoires, sauf `lets_encrypt` et `turn_ext_secret`.
L'action réécrit toute la configuration : un champ manquant réinitialiserait un réglage. Lisez
les valeurs actuelles avec `api-cli run module/bigbluebutton1/get-configuration`, modifiez ce
qu'il faut et renvoyez le résultat.

Trois champs se comportent différemment quand ils sont omis. `lets_encrypt` revient à `false`.
`turn_enabled` conserve son état actuel. `turn_ext_secret` conserve sa valeur enregistrée, car
`get-configuration` ne renvoie que `turn_ext_secret_set`. Envoyez une chaîne vide pour
l'effacer.

`host` est le nom d'hôte du site, avec au moins un point. Il ne doit pas être utilisé par une
autre route Traefik. HTTP est toujours redirigé vers HTTPS : BigBlueButton ne fonctionne pas
sans.

`public_address` est l'adresse que les participants utilisent pour joindre le nœud. Elle est
annoncée aux navigateurs, et le nœud n'écoute pas dessus. Une adresse publique convient donc
même derrière un NAT. Une valeur vide désigne l'adresse détectée à l'installation. La page
Paramètres peut détecter à nouveau les deux adresses.

| Paramètre | Installation neuve | Remarques |
| --- | --- | --- |
| `private_address` | détectée | Définissez-la quand des participants se connectent aussi depuis le réseau local. Le serveur annonce alors les deux adresses. Les clients internes se connectent donc directement au lieu de dépendre de la réflexion NAT. Vide pour n'annoncer que l'adresse publique. |
| `turn_enabled` | `false` | Exécute eturnal sur les ports TCP et UDP 3478 et ouvre le port dans le pare-feu du nœud. Refusé si un autre service occupe déjà 3478, ou si aucune adresse IPv4 du nœud n'est annoncée. Omettez-le pour conserver l'état actuel. |
| `turn_ext_server` | vide | Un serveur TURN supplémentaire sur un autre hôte, pour les réseaux qui n'autorisent que TCP 443. |
| `turn_ext_secret` | vide | Le secret partagé de ce serveur. Obligatoire avec lui. Omettez-le pour conserver la valeur enregistrée. |
| `enable_recording` | `true` | Les enregistrements capturent l'audio, la vidéo, le chat, les notes partagées et les présentations. Désactivé, les conteneurs d'enregistrement sont arrêtés. |
| `recording_max_age_days` | `0` | Durée de conservation d'un enregistrement après la réunion. `0` le garde pour toujours, sinon de 1 à 180 jours. La suppression passe par `bbb-record --delete` : la base de données et les fichiers publiés restent donc cohérents. |
| `welcome_message`, `welcome_footer` | vide | Affichés dans le chat au début d'une réunion. |
| `enable_learning_dashboard` | `true` | Les modérateurs peuvent ouvrir un tableau de bord avec le temps de connexion, le temps de parole, les messages du chat, les émojis et les réponses aux sondages de chaque participant. L'accès se fait par lien partagé, pas par rôle : quiconque détient le lien peut le lire. |
| `enable_external_videos` | `true` | Un modérateur peut lire une vidéo YouTube ou une URL multimédia de façon synchronisée pour tout le monde. Le serveur ne relaie rien, mais chaque navigateur la récupère chez le tiers. |
| `enable_breakout_rooms` | `true` | Chaque salle de travail en groupe est une réunion à part entière. Une répartition multiplie donc la charge. |
| `show_presentation_on_join` | `true` | Indique si le panneau de présentation est ouvert quand un participant arrive. Le document est toujours chargé, car le tableau blanc a besoin d'une surface. `false` ne fait que réduire le panneau. |
| `enable_audio_captions` | `false` | Sous-titres en direct. Voir ci-dessous. |
| `audio_captions_language` | `browserLanguage` | `browserLanguage`, `de-DE`, `en-US`, `es-ES`, `fr-FR`, `hi-IN`, `it-IT`, `ja-JP`, `pt-BR`, `ru-RU` ou `zh-CN`. |
| `learning_dashboard_max_age_days` | `0` | Durée pendant laquelle un tableau de bord reste lisible après la réunion. `0` le garde pour toujours, sinon de 1 à 180 jours. Le projet amont le supprime 2 minutes après la réunion, avec une temporisation qu'un redémarrage fait perdre. La tâche de maintenance applique cette valeur à la place. |

### Sous-titres en direct

La reconnaissance s'exécute dans le navigateur de la personne qui parle. Le nœud ne porte donc
aucune charge supplémentaire. L'audio est envoyé à l'éditeur du navigateur : Google pour Chrome
et Edge, Apple pour Safari. Firefox et les navigateurs mobiles ne produisent rien.

Une fois la fonction activée, chaque participant est transcrit dès qu'il réactive son micro, et
personne ne peut refuser. C'est volontaire : l'accessibilité ne peut pas dépendre de l'accord
de chaque intervenant. Prévenez les participants. Les lecteurs activent les sous-titres avec le
bouton CC, une fois à chaque connexion à une réunion. Ce bouton ne contrôle que leur propre
affichage.

`browserLanguage` suit le navigateur de chaque participant, ce qui convient à un public mixte.
Une langue fixe est plus prévisible quand tout le monde parle la même. Le navigateur ne détecte
pas la langue parlée : un navigateur réglé sur une autre langue que la langue parlée transcrit
n'importe quoi.

## Première connexion

Greenlight migre sa base de données au démarrage mais ne la remplit jamais : une instance neuve
n'aurait donc aucun administrateur. Le module crée un compte d'amorçage dès que Greenlight est
prêt :

| | |
| --- | --- |
| Email | `admin@nethserver.org` |
| Mot de passe | `Nethesis,1234` |

Ce mot de passe est livré avec ce module. Tout le monde le connaît donc. Connectez-vous, créez
votre propre compte, donnez-lui le rôle Administrateur, puis modifiez ou supprimez le compte
d'amorçage. Le module vérifie le mot de passe à chaque `get-configuration`, et la page
Paramètres avertit tant qu'il n'est pas changé.

Le compte n'est créé que si l'instance n'a aucun administrateur. Une fois que vous avez le
vôtre, supprimer le compte d'amorçage ne le fait pas réapparaître.

Le module ne modifie pas les réglages d'inscription de Greenlight. Greenlight 3.9 démarre en
Inscription libre : toute personne qui atteint le site peut créer un compte. Pour la
restreindre, ouvrez Panneau d’administration > Paramètres du site > Inscription, et choisissez
Rejoindre sur invitation ou Approuver/Refuser, ou définissez les domaines email autorisés.

### Emails de Greenlight

Greenlight envoie ses emails, comme les confirmations d'inscription, par le smarthost du
cluster. L'expéditeur est `no-reply@<host>`. Sans smarthost, un nouvel utilisateur ne peut pas
terminer son inscription. Un changement de smarthost ne redémarre que Greenlight. Aucune
réunion n'est donc interrompue.

## STUN et TURN

```mermaid
flowchart LR
    A["Browser<br/>UDP open"] -- "UDP, LiveKit range" --> S["livekit"]
    B["Browser<br/>UDP blocked"] -- "TCP or UDP 3478" --> E["eturnal<br/>on the node"]
    E -- "UDP relay range" --> S
    C["Browser<br/>only TCP 443 open"] -- "TURNS 443" --> X["extra TURN server<br/>on another host"]
    X --> S
```

**Les flux multimédias n'ont besoin ni de l'un ni de l'autre.** LiveKit annonce l'adresse
publique du nœud. Le navigateur émet donc directement vers elle. Il n'y a aucun réglage STUN :
le serveur TURN intégré répond aux requêtes STUN quand il est en marche.

**TURN sert quand l'UDP est bloqué.** Un client dont le pare-feu bloque l'UDP sortant ne peut
pas joindre LiveKit. TURN relaie ses flux par un port qu'il peut atteindre.

**Le serveur intégré.** `turn_enabled` exécute [eturnal](https://eturnal.net) sur le réseau de
l'hôte, sur les ports TCP et UDP 3478. BigBlueButton donne à chaque client une entrée STUN et
deux entrées TURN, une par transport, pour le nom d'hôte du site. L'audio, la vidéo et le
partage d'écran utilisent tous ce port. eturnal relaie depuis une adresse IPv4 que possède le
nœud. `private_address` doit donc être définie derrière un NAT, sinon l'activation de TURN est
refusée. Il ne relaie que vers les adresses annoncées par LiveKit. Le reste du réseau local
reste donc hors d'atteinte. eturnal filtre par adresse, pas par port : un participant peut
atteindre n'importe quel service UDP sur ces adresses, comme avec la configuration coturn que
documente BigBlueButton. Son secret partagé est généré à l'installation et ne quitte jamais le
nœud.

Le relais lui-même prend les **1024 derniers ports UDP** de l'allocation du module, après les
8192 que détient LiveKit. Ils sont ouverts sur l'hôte et volontairement laissés hors du
pare-feu : un client ne parle jamais qu'au port 3478, et le relais atteint LiveKit sans quitter
le nœud. Ne les redirigez pas sur un routeur.

Un client qui ne peut pas du tout envoyer d'UDP n'a pas d'autre accès. LiveKit est configuré
sans port ICE-TCP ni repli TCP. TURN, intégré ou externe, est donc le seul chemin pour ces
réseaux.

Le port est fixe, en dehors de l'allocateur NS8. L'activation du serveur échoue si un autre
service l'occupe. Si un service le prend plus tard, la page État l'indique et les autres
paramètres s'enregistrent quand même. Une restauration, un clonage ou un déplacement garde TURN
activé : redirigez le port 3478 vers le nouveau nœud sur le routeur. TURN n'est désactivé que
lorsque le nœud n'a aucune adresse IPv4 depuis laquelle relayer.

**Le serveur TURN supplémentaire est le dernier recours.** Certains réseaux bloquent tout sauf
TCP 443. Seul TURNS sur le port 443 passe, et Traefik occupe déjà le port 443 ici. Ce serveur doit
donc se trouver sur un autre hôte, ou venir d'un fournisseur. Les flux passent alors par TCP et
TLS, et la qualité peut baisser. Définissez `turn_ext_server`, par exemple
`turns:turn.example.org:443?transport=tcp`. Une possibilité est HAProxy sur votre pare-feu, qui
termine le TLS et transmet au port TCP 3478 de ce nœud avec le secret intégré, enregistré sous
`TURN_SECRET` dans `state/passwords.env`.

**Le serveur TURN supplémentaire a besoin de son secret.** BigBlueButton prend en charge un
seul mode d'authentification : `TurnServer.generatePasswordFor()` signe un identifiant de courte
durée avec `HMAC-SHA1(expiry:userId, secret)`, et le serveur TURN le recalcule à partir de son
propre `static-auth-secret`. Donnez à `turn_ext_secret` cette valeur, sinon toute allocation est
refusée. Il n'existe pas de mode avec nom d'utilisateur et mot de passe.

**Testez-le** avec la page
[Trickle ICE](https://webrtc.github.io/samples/src/content/peerconnection/trickle-ice/),
depuis un navigateur qui peut joindre le nœud. C'est le navigateur qui fait le travail. Un nom
limité au réseau local convient donc. Créez sur le nœud un identifiant valable une heure :

```sh
runagent -m bigbluebutton1 python3 -c 'import base64,hmac,hashlib,time,agent; s=agent.read_envfile("passwords.env")["TURN_SECRET"]; u=f"{int(time.time())+3600}:test"; print(u, base64.b64encode(hmac.new(s.encode(),u.encode(),hashlib.sha1).digest()).decode())'
```

Retirez le serveur par défaut, ajoutez `turn:<host>:3478?transport=udp` avec ce nom
d'utilisateur et ce mot de passe, cochez *relay*, puis lancez la collecte. Un candidat `relay`
signifie que TURN fonctionne. Un candidat `srflx`, avec *all* coché, signifie que STUN
fonctionne. Recommencez avec `?transport=tcp`. Un mauvais mot de passe ne doit donner aucun
candidat `relay`. Pendant une réunion, `chrome://webrtc-internals` affiche
`candidateType=relay` sur la paire active quand le client est passé par TURN.

Pour tester un point d'accès STUN depuis un shell, utilisez `stunclient` du paquet
`stuntman-client` :

```sh
stunclient --mode full --localport 30000 turn.example.org 3478
```

Référence amont : [configuration du serveur TURN](https://docs.bigbluebutton.org/administration/turn-server/),
la configuration coturn que ce module remplace par eturnal.

## Enregistrements

Avec `enable_recording`, les conteneurs recordings et recorder s'exécutent. Un enregistrement
est traité après la réunion, puis publié sous forme de lecteur web. Il n'y a pas de format MP4.

La page Enregistrements les liste, ou bien :

```sh
api-cli run module/bigbluebutton1/list-recordings
```

Supprimez un enregistrement depuis cette page. Elle retire d'abord la ligne dans Greenlight,
puis les fichiers avec `bbb-record`. La liste n'ouvre jamais `events.xml`, où se trouvent les
noms des participants : elle affiche seulement le propriétaire de la salle.

## Présentation par défaut personnalisée

Chaque salle reçoit `default.pdf` comme première diapositive. Le module en fournit un. Placez
le vôtre dans `state/custom/`, sous ce nom exact, pour l'utiliser à la place. En tant que `root`
sur le nœud :

```sh
cp yours.pdf /home/bigbluebutton1/.config/state/custom/default.pdf
chown -R bigbluebutton1:bigbluebutton1 /home/bigbluebutton1/.config/state/custom/
```

Le `chown` est important. Si l'utilisateur du module ne peut pas lire le fichier, la
présentation revient à celle fournie, avec un avertissement dans le journal, et la sauvegarde
l'ignore : restic s'exécute aussi avec l'utilisateur du module.

Redémarrez ensuite le module :

```sh
runagent -m bigbluebutton1 systemctl --user restart bigbluebutton
```

> **Avertissement :** cela met fin à toutes les réunions en cours. Les participants sont
> déconnectés sans préavis. Choisissez un moment calme.

Seules les réunions créées ensuite utilisent le nouveau fichier. Un fichier qui n'est pas un PDF
est refusé, avec un avertissement dans `journalctl --user -u bigbluebutton`, et celui fourni
reste utilisé. Supprimez `state/custom/default.pdf` et redémarrez à nouveau pour y revenir. Le
fichier est sauvegardé.

La modification de `state/overrides/default.pdf` ne fonctionne pas : ce répertoire est généré à
nouveau à chaque démarrage. La génération avertit quand elle écrase un fichier modifié à la
main.

Une salle dont le propriétaire a joint une présentation dans Greenlight reçoit ce fichier *à la
place de* `default.pdf`. Détachez la présentation de la salle pour retrouver `default.pdf`.

## Lire la configuration

```sh
api-cli run module/bigbluebutton1/get-configuration
```

La commande renvoie aussi des champs en lecture seule :

- `livekit_port_range` : la plage UDP à rediriger depuis Internet.
- `certificate_matches_host` : `false` quand Traefik sert un certificat pour un autre nom.
- `turn_status` : `disabled`, `running`, `stopped` ou `port_in_use`, ce dernier quand un autre
  service occupe le port 3478.
- `turn_ext_secret_set` : indique si un secret est enregistré pour le serveur TURN
  supplémentaire.
- `default_admin_password_in_use` : indique si le mot de passe d'amorçage fonctionne encore.

## Sauvegarde, restauration, clonage et déplacement

La sauvegarde contient le volume des enregistrements, la base de données Greenlight, la base
des notes partagées, la sortie brute de l'enregistreur, les fichiers téléversés dans
Greenlight, les secrets, et la présentation par défaut personnalisée. Elle exclut Redis, les
volumes de travail propres à chaque réunion et les deux bases de données GraphQL, que
BigBlueButton reconstruit à chaque démarrage.

**Une restauration perd toutes les réunions en cours, et les enregistrements encore en attente
de traitement.** Les médias bruts subsistent, mais pas la tâche qui les traiterait.

Une restauration, un clonage ou un déplacement produit une copie exacte : même nom d'hôte, mêmes
comptes et paramètres. Seul Let's Encrypt est désactivé. Le nom d'hôte n'est pas refusé, même
tant que la source l'utilise encore. La copie reçoit de nouveaux ports. Faites pointer le DNS et
le routeur vers le nouveau nœud, redirigez la nouvelle plage LiveKit, puis activez Let's Encrypt
dans Paramètres. Le secret TURN est conservé. Si les adresses du nœud diffèrent de celles
enregistrées, le module annonce les adresses détectées et avertit : vérifiez-les dans
Paramètres.

Le clonage ou le déplacement d'un nœud Rocky Linux vers un nœud Debian échoue à la dernière
étape avec le core NS8 3.22.0, pour toutes les applications, alors que l'application
fonctionne quand même. Voir
[NethServer/dev#8232](https://github.com/NethServer/dev/issues/8232).

## Mise à jour

```sh
api-cli run update-module --data '{"module_url":"ghcr.io/stephdl/bigbluebutton:latest","instances":["bigbluebutton1"],"force":true}'
```

La mise à jour redémarre tous les services. Elle met donc fin aux réunions en cours. Elle ajoute
les secrets qui manquent à une instance plus ancienne, demande au nœud le port de
signalisation LiveKit, recalcule la répartition des ports, et supprime les conteneurs des
services abandonnés par BigBlueButton 4.0.

La plage UDP publique passe à 8192 ports, car LiveKit reprend les ports que détenait
FreeSWITCH. Le pare-feu du nœud suit, mais un routeur qui redirige l'ancienne plage doit être
mis à jour : la nouvelle est plus large. La page Paramètres l'affiche.

Mettez à jour les images BigBlueButton toutes ensemble. Le projet amont ne prend pas en charge
le mélange de versions, et les tags épinglés dans `build-images.sh` viennent d'une même
référence `bigbluebutton/docker`.

## Désinstallation

```sh
remove-module --no-preserve bigbluebutton1
```

## Dépannage

Les participants rejoignent la réunion mais n'ont ni audio ni vidéo : la plage LiveKit n'est pas
joignable. Vérifiez la redirection sur le routeur, et `public_address`. Depuis le réseau local,
définissez `private_address`.

Toujours aucun flux, et l'adresse annoncée se trouve sur un tunnel : LiveKit est configuré pour
ignorer `wg0`, `docker0`, `podman0` et `cni-podman0`. `wg0` porte le maillage du cluster,
qu'aucun participant ne peut joindre, et le proposer ne faisait qu'obliger chaque client
distant à attendre que ce candidat expire. Un nœud dont l'adresse multimédia se trouve sur
l'une de ces interfaces n'annonce rien. Une interface VPN ne figure volontairement pas dans
cette liste. Un télétravailleur qui joint le nœud par ce moyen reçoit donc quand même les flux.

Les notes partagées ne s'ouvrent pas : `journalctl --user -u bbb-shared-notes-server-app`. Le
conteneur recrée le rôle et la base de données `blocknote_app` à chaque démarrage. Un Postgres
pas encore prêt est donc la cause habituelle, et il suffit de redémarrer l'unité une fois la
base de données disponible.

Les participants voient une page d'avertissement et n'ont pas de microphone : le certificat ne
correspond pas au nom d'hôte. La page Paramètres l'indique.

Affichez l'environnement du module, avec les plages de ports :

```sh
runagent -m bigbluebutton1 env | grep -E 'PORT|IP'
```

Devenez l'utilisateur du module :

```sh
runagent -m bigbluebutton1
podman ps
```

Les secrets ne sont pas dans l'environnement. Ils sont dans `state/passwords.env`, en mode 0600,
car l'environnement du module est stocké en clair dans Redis, où tout module du nœud peut le
lire.

Lisez ce que fait LiveKit :

```sh
runagent -m bigbluebutton1 podman logs livekit
```

Vérifiez que LiveKit occupe son port de signalisation, et ses ports UDP pendant une réunion.
Filtrez sur le processus, pas sur une plage de ports :

```sh
ss -ltnp | grep livekit
ss -uanp | grep livekit
```

Ne vous attendez à aucun socket UDP quand aucune réunion n'a lieu : les ports sont ouverts pour
chaque flux et libérés à sa fin.

La tâche de maintenance s'exécute 15 minutes après le démarrage, puis toutes les 30 minutes. La
minuterie est `Persistent=true` : une exécution manquée pendant que le nœud était éteint se
déclenche donc au démarrage suivant :

```sh
systemctl --user status bigbluebutton-periodic.timer
journalctl --user -u bigbluebutton-periodic.service
```

Elle fait quatre choses, sans `set -e`. Un échec n'arrête donc pas le reste.

Elle vérifie qu'un compte administrateur existe toujours, et recrée le compte d'amorçage sinon.

Elle supprime les répertoires de présentations téléversées vieux de plus de **5 jours**. Ce
nombre est codé en dur dans `bin/bigbluebutton-periodic`. Ce n'est pas un réglage, et aucune
page ne l'expose. Les présentations téléversées dans une salle disparaissent après cinq jours,
quelle que soit votre configuration.

Elle supprime les tableaux de bord d'analyse pédagogique qui dépassent
`learning_dashboard_max_age_days`.

Elle supprime les enregistrements qui dépassent `recording_max_age_days`, publiés comme bruts.
La ligne dans Greenlight est supprimée en premier ; si cela échoue, les fichiers sont conservés :
un enregistrement ne disparaît donc jamais du disque tout en restant listé dans l'interface.
