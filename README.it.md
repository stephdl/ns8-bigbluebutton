# ns8-bigbluebutton

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · **Italiano** · [Deutsch](README.de.md)

[BigBlueButton](https://bigbluebutton.org/) 4.0 per
[NethServer 8](https://github.com/NethServer/ns8-core), portato a partire dallo stack compose
della community [bigbluebutton/docker](https://github.com/bigbluebutton/docker). Consente di
tenere videoriunioni con audio, webcam, condivisione dello schermo, lavagna, note condivise,
sondaggi e registrazioni, da un browser.
[Greenlight](https://github.com/bigbluebutton/greenlight) è il front end: gli utenti accedono,
creano aule e inviano il link ai loro ospiti.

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

Quindici container vengono eseguiti rootless con podman, sedici con il server TURN integrato.
Dodici condividono un unico pod dietro Traefik. LiveKit, la SFU e il recorder usano la rete
dell'host, perché audio e video non devono passare attraverso un relay in spazio utente.

## Sponsor

Il porting di BigBlueButton su NethServer 8 è stato finanziato da
[Constance Associés](https://www.constance-associes.fr/). Un ringraziamento a Nicolas Braun,
che ha sponsorizzato il lavoro e ha chiesto che fosse pubblicato con licenza GPL-3.0-or-later
invece di restare privato, così che chiunque possa eseguirlo, studiarlo e migliorarlo.

## Documentazione

- [Guida per l'amministratore](docs/it/admin-guide.md): per l'amministratore NS8. Requisiti e
  dimensionamento, installazione, impostazioni, primo accesso, TURN, registrazioni,
  presentazione predefinita, backup, aggiornamento, risoluzione dei problemi.
- [Guida utente](docs/it/user-guide.md): per chi organizza le riunioni e chi vi partecipa.
  Accesso, aule, partecipazione da browser, microfono e webcam, registrazioni.
- [Architettura](docs/it/architecture.md): container, porte, pod e rete dell'host, manutenzione,
  backup, differenze rispetto all'upstream, azioni.
- [Topologia dei servizi](docs/service-topology.md) (in inglese): cosa fa ogni unità systemd,
  e in quale ordine.
- [Analisi del packaging](docs/packaging-analysis.md) (in inglese): cosa ha richiesto il
  porting, con riferimenti ai sorgenti upstream.
- [Passaggio a BigBlueButton 4](docs/bbb4-migration.md) (in inglese): l'analisi alla base del
  passaggio alla 4.0.

## Avvio rapido

Il nodo richiede un indirizzo IP pubblico raggiungibile in UDP, e un nome host con un
certificato considerato attendibile dai browser. Leggere prima i requisiti nella guida per
l'amministratore.

```sh
add-module ghcr.io/stephdl/bigbluebutton:latest 1
```

L'output restituisce il nome dell'istanza, per esempio `bigbluebutton1`. Il modulo rileva gli
indirizzi pubblico e LAN del nodo. Compilare poi la pagina Impostazioni: il nome host, Let's
Encrypt, e controllare gli indirizzi.

Inoltrare dal router al nodo l'intervallo UDP di LiveKit indicato in Impostazioni. Senza, i
partecipanti si collegano ma non ricevono né audio né video.

Aprire `https://<host>/` e accedere con l'account iniziale `admin@nethserver.org`, password
`Nethesis,1234`. Questa password è pubblica: creare un proprio amministratore, poi modificare o
eliminare questo account.

## Limiti noti

- Un'istanza per nodo. Occupa 9216 porte UDP e satura la CPU molto prima di esaurirle.
- Il salvataggio delle impostazioni riavvia tutti i servizi, quindi termina le riunioni in
  corso.
- Anche un ripristino, una clonazione o un aggiornamento terminano le riunioni in corso. Un
  ripristino perde le registrazioni ancora in attesa di elaborazione.
- Le registrazioni forniscono solo il lettore web, non file MP4.
- Niente accesso telefonico SIP, né Collabora, webhook o exporter Prometheus.
- Un ripristino, una clonazione o uno spostamento disattivano Let's Encrypt. Riattivarlo quando
  il DNS punta al nuovo nodo.

## Test

I test unitari di `detect-addresses` e `render-overrides` richiedono solo podman. Vengono
eseguiti in un container con Python 3.11 e 3.13, le versioni del core NS8, e non toccano alcun
nodo:

```sh
tests/unit/run.sh
```

La CI li esegue prima di creare le immagini.

I test Robot Framework in [tests/](tests/) vengono eseguiti su un nodo NS8. Installano il
modulo, verificano gli intervalli di porte, i segreti, LiveKit, i sottotitoli, il server TURN,
l'API con una riunione reale, Greenlight, l'ammissione di un partecipante e il timer di
manutenzione, poi rimuovono il modulo.

Con `-v SCENARIO:update`, installano prima la release della forge stephdl, poi la aggiornano
all'immagine da testare e verificano che lo stato sia conservato. La CI esegue lo scenario
`install` in una macchina virtuale QEMU con 12 GB di memoria.

Il runner si trova in `ns8-github-actions`, condiviso da tutti i moduli. Installarlo una sola
volta:

```sh
curl -o /tmp/run-ns8-tests https://raw.githubusercontent.com/NethServer/ns8-github-actions/v1/scripts/test-module.sh
install -m 0755 -Z /tmp/run-ns8-tests ~/.local/bin
```

Poi, da questa directory:

```sh
run-ns8-tests <NODE_ADDR> ghcr.io/stephdl/bigbluebutton:latest
```

Aggiungere `RUN_UI_TESTS=true` per eseguire anche i casi con tag `ui`, che catturano le pagine
del modulo in cluster-admin in `tests/outputs/browser/screenshot/`.

## Traduzioni

L'interfaccia è tradotta in inglese, francese, italiano, tedesco, spagnolo, portoghese,
portoghese brasiliano e basco, in `ui/public/i18n/<lang>/translation.json`. Questo README e le
pagine di `docs/` sono tradotti in francese, spagnolo, italiano e tedesco, in
`README.<lang>.md` e `docs/<lang>/`. La topologia dei servizi, l'analisi del packaging e la
pagina su BigBlueButton 4 restano in inglese.
