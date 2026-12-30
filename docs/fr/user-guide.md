# Guide de l'utilisateur

[English](../user-guide.md) · **Français** · [Español](../es/user-guide.md) · [Italiano](../it/user-guide.md) · [Deutsch](../de/user-guide.md)

Ce guide s'adresse aux personnes qui organisent des réunions et à celles qui les rejoignent.
Votre administrateur vous donne l'adresse, comme `https://bbb.example.org/`.

Les écrans viennent de [Greenlight](https://github.com/bigbluebutton/greenlight) 3.9 et de
BigBlueButton 4.0. Les libellés ci-dessous sont ceux de l'interface française de cette version.

## Ce qu'il vous faut

Un navigateur récent : Chrome, Edge, Firefox ou Safari, sur un ordinateur ou un téléphone. Rien
à installer.

Le navigateur demande l'accès au microphone et à la caméra quand vous rejoignez une réunion.
Autorisez-le. Si la page affiche un avertissement de sécurité avant cela, prévenez votre
administrateur : le certificat du site est incorrect, et le navigateur ne donnera pas accès au
microphone ni à la caméra.

Un casque donne le meilleur son. Sans casque, les autres risquent de s'entendre en écho.

## Organiser une réunion

```mermaid
flowchart LR
    S["Sign in<br/>to Greenlight"] --> R["Create Room"]
    R --> L["Copy Join Link"]
    L -- "mail, chat" --> G["Guests"]
    R --> M["Start Meeting"]
    G -- "Join Meeting" --> M
```

1. Ouvrez l'adresse et connectez-vous. Si vous n'avez pas de compte, inscrivez-vous, ou
   demandez à votre administrateur : les inscriptions sont peut-être fermées.
2. Cliquez sur **Créer une salle**, et donnez-lui un nom. Une salle est permanente :
   réutilisez-la pour chaque réunion du même groupe.
3. Cliquez sur **Copier**, et envoyez le lien à vos invités. Ils n'ont pas besoin de compte.
4. Cliquez sur **Commencer la réunion**. Les invités arrivés avant vous patientent, et
   rejoignent la réunion dès que vous la démarrez.

Dans les paramètres de la salle, vous pouvez demander un **Code d’accès**, exiger l'approbation
d'un modérateur avant l'entrée, ou laisser tout le monde entrer en tant que modérateur. Votre
administrateur décide lesquels de ces réglages vous pouvez modifier.

Le modérateur, par défaut le propriétaire de la salle, peut couper le micro des participants,
partager une présentation, créer des salles pour les groupes de travail, lancer un sondage, et
enregistrer quand la réunion le permet.

## Rejoindre une réunion

1. Ouvrez le lien que vous avez reçu.
2. Saisissez votre nom, et le code d'accès si la salle en a un.
3. Cliquez sur **Rejoindre la réunion**.
4. Choisissez **Parler et écouter**, puis faites le test d'écho, ou **Écoute seule** si vous ne
   comptez pas parler.
5. Activez votre caméra avec le bouton caméra, si vous le souhaitez.

Si vous n'entendez rien et que les autres ne vous entendent pas, votre réseau bloque peut-être
les flux multimédias. Essayez un autre réseau. Votre administrateur peut activer un serveur
relais pour ce cas.

## Pendant la réunion

Le chat, les notes partagées, le tableau blanc, les sondages et le partage d'écran se trouvent
dans la fenêtre de la réunion. Votre navigateur joue une brève tonalité quand votre microphone
est coupé ou réactivé. Vous pouvez désactiver cette tonalité dans vos propres paramètres, sous
les trois points en haut à droite. Il n'y a pas d'annonce vocale ni de langue à choisir : le
serveur ne parle plus.

Ce que vous écrivez dans les notes partagées reste attaché à la salle. Cela survit à la réunion
et figure dans la sauvegarde du serveur. Vous le retrouvez donc à la séance suivante.

Quand votre administrateur les a activés, des sous-titres en direct affichent ce qui est dit.
Cliquez sur le bouton **CC** pour les voir. Ils sont produits par le navigateur de la personne
qui parle. Un intervenant sur Firefox ou sur un téléphone n'a donc pas de sous-titres. L'audio
des intervenants est alors envoyé à Google ou à Apple, l'éditeur de leur navigateur.

La qualité des caméras diminue automatiquement quand beaucoup de personnes rejoignent la
réunion. Cela permet de garder une réunion fluide.

## Enregistrements

Quand la salle enregistre, Greenlight peut demander à chaque participant d'en prendre acte avant
d'entrer. L'enregistrement est traité après la fin de la réunion. Il apparaît alors dans la
liste **Enregistrements** de la salle, sous forme de lecteur web, et non de fichier vidéo.

Votre administrateur peut supprimer les enregistrements après un nombre de jours défini.

## Tableau de bord d'activité des participants

Quand votre administrateur l'a activé, le modérateur peut ouvrir un tableau de bord d'activité
des participants. Il affiche pour chaque participant le temps de connexion, le temps de parole,
les messages du chat, les émojis et les réponses aux sondages. Toute personne qui possède son
lien peut le lire. Partagez-le donc avec précaution.
