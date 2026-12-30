# Architettura

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · **Italiano** · [Deutsch](../de/architecture.md)

Come funziona ns8-bigbluebutton al suo interno. Per l'uso quotidiano del modulo, vedere la
[guida per l'amministratore](admin-guide.md). Cosa fa ogni unità systemd, e in quale ordine, si
trova nella [topologia dei servizi](../service-topology.md) (in inglese). Le motivazioni delle
scelte sulle porte e sul rootless si trovano nel documento
[analisi del packaging](../packaging-analysis.md) (in inglese).

## Rete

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

Il pod pubblica due porte sul loopback del nodo: nginx, dietro Traefik, e Redis, per i container
sulla rete dell'host. Nulla nel pod è raggiungibile dall'esterno.

All'interno del pod, ogni peer si risolve in `127.0.0.1` tramite `--add-host`. BigBlueButton è
un prodotto per un singolo host: l'indirizzamento `10.7.7.x` di `bigbluebutton/docker` esiste
solo per adattarsi a compose. Nessuno dei dodici servizi entra in conflitto su una porta, quindi
nulla è stato rinumerato. Il pod raggiunge `livekit` e `webrtc-sfu` su `10.0.2.2`, il loopback
del nodo visto da slirp4netns.

LiveKit, la SFU e il recorder usano la rete dell'host. LiveKit trasporta l'audio, le webcam e la
condivisione dello schermo. All'interno del pod, ogni pacchetto multimediale passerebbe
attraverso rootlessport in spazio utente.

## Componenti

| | Container |
| --- | --- |
| **Pod** | postgres, redis, bbb-web, nginx, greenlight, bbb-shared-notes-server, bbb-export-annotations, apps-akka, bbb-graphql-server, bbb-graphql-actions, bbb-graphql-middleware, recordings |
| **Rete dell'host** | livekit, webrtc-sfu, bbb-webrtc-recorder, eturnal quando TURN è attivo |

Le immagini provengono da `bigbluebutton/docker` in versione BigBlueButton 4.0.3, con LiveKit
1.13.11, Greenlight 3.9.4, PostgreSQL 16, Redis 8 ed eturnal 1.12.3. Sono fissate in
`build-images.sh`.

`recordings` e `bbb-webrtc-recorder` vengono eseguiti solo con `enable_recording`. `eturnal`
viene eseguito solo con `turn_enabled`. Altrimenti `configure-module` li ferma e li disabilita.

## Porte

| | Intervallo | Raggiungibile da |
| --- | --- | --- |
| LiveKit RTC | 8192 UDP, allocate | Internet |
| relay eturnal | 1024 UDP, allocate | solo il nodo |
| TURN e STUN | 3478 TCP e UDP, fissa, solo se attivi | Internet |
| nginx, Redis | 2 TCP, allocate | il loopback del nodo |
| segnalazione LiveKit | 1 TCP, allocata | solo il nodo |

```mermaid
flowchart LR
    A["9216 UDP ports<br/>from the core"] --> M["first 8192<br/>LiveKit, public"]
    A --> T["last 1024<br/>eturnal relay"]
```

`bin/apply-port-layout` divide un'unica allocazione UDP in due intervalli. Viene eseguito alla
creazione, a ogni configurazione e all'aggiornamento, così un ripristino o una clonazione su un
altro nodo non riutilizza mai i numeri del vecchio nodo. L'intervallo di relay viene ricavato da
quell'allocazione invece di essere allocato su richiesta: il core può solo rilasciare tutte insieme le
porte UDP di un modulo. L'intervallo predefinito upstream di LiveKit, 16384-32768, non viene
usato: si sovrappone all'intervallo 20000-45000 dell'allocatore di NS8.

La porta di segnalazione di LiveKit è la terza porta TCP. LiveKit vi si mette in ascolto da
solo nel namespace dell'host, e l'nginx del pod inoltra `/livekit/` verso di essa su
`10.0.2.2`.

Il firewall del nodo apre l'intervallo di LiveKit, e TCP e UDP 3478 quando TURN è attivo.
Nient'altro.

## Impostazioni e segreti

`configure-module` scrive le impostazioni nell'ambiente del modulo. `bin/render-overrides`
genera poi i file di configurazione dei container in `state/overrides/`, e tutti i servizi si
riavviano.

I segreti si trovano in `state/passwords.env`, con permessi 0600, mai nell'ambiente: l'ambiente
è memorizzato in Redis in chiaro, dove ogni modulo del nodo può leggerlo. `generate-secrets` ne
crea sette all'installazione: `SHARED_SECRET`, `POSTGRES_PASSWORD`,
`HASURA_GRAPHQL_ADMIN_SECRET`, `RAILS_SECRET`, `TURN_SECRET`, e dalla 4.0 `LIVEKIT_SECRET` e
`PAGE_TOKEN_SECRET`. L'aggiornamento e il ripristino aggiungono quelli che mancano a
un'istanza più vecchia, e l'aggiornamento elimina i tre lasciati dalla 3.x. `TURN_EXT_SECRET` è
l'eccezione: proviene dal form delle Impostazioni, non dal generatore.

Un segreto passato come argomento a podman comparirebbe in `ps` e in `systemctl show`, perciò
`render-overrides` scrive invece altri quattro file, tutti con permessi 0600 e nessuno incluso
nel backup, dato che vengono rigenerati a ogni configurazione: `state/eturnal.env`,
`state/overrides/greenlight.env`, `state/overrides/bbb-webrtc-recorder.env` e
`state/overrides/livekit.yaml`.

`render-overrides` emette anche il certificato interno. Diversi container chiamano il sito con
il suo nome pubblico e convalidano ciò che risponde, perciò il pod presenta un certificato
autofirmato per `TRAEFIK_HOST` sulla propria porta 443. Viene riemesso solo quando il nome host
non corrisponde più, motivo per cui un cambio di nome richiede un riavvio per assestarsi.
Traefik non può fornirlo: `upload-certificate` ne rifiuta uno autofirmato, a meno che l'intero
nodo passi alla verifica selfsign, decisione che non spetta a questo modulo.

Greenlight riceve le impostazioni SMTP da `bin/discover-smarthost`, a ogni avvio di
`greenlight-app`. L'evento `smarthost-changed` riavvia solo Greenlight.

## Manutenzione

`bigbluebutton-periodic.timer` viene eseguito 15 minuti dopo l'avvio del sistema, poi ogni 30
minuti. Sostituisce il container `periodic` dell'upstream. In ordine:

1. crea l'amministratore iniziale, nel caso il database non fosse pronto all'avvio di
   Greenlight,
2. elimina le directory delle presentazioni caricate più vecchie di 5 giorni,
3. elimina le dashboard di analisi didattica più vecchie di `learning_dashboard_max_age_days`,
   a meno che sia `0`,
4. elimina le registrazioni più vecchie di `recording_max_age_days`, quando la registrazione è
   attiva e la conservazione non è `0`.

Un job che fallisce non ferma gli altri.

## Backup e ripristino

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

`module-dump-state` esegue il dump del database di Greenlight e di `blocknote_app`, le note
condivise, prima del backup. I due database GraphQL sono esclusi: `bbb-graphql-server` elimina e
ricrea `bbb_graphql` a ogni avvio, e applica i metadati di `hasura_app` presi dall'immagine.

`restore-module` ricopia le impostazioni, carica i dump in un container PostgreSQL temporaneo,
aggiunge i segreti mancanti, poi esegue `configure-module` con le impostazioni dell'origine e
Let's Encrypt disattivato. Il nome host viene accettato anche se l'origine lo usa ancora:
`configure-module` controlla solo un nome nuovo. TURN viene disattivato solo quando il nodo non
ha alcun indirizzo da cui effettuare il relay. Un'istanza mai configurata resta tale. Un backup
eseguito prima della 4.0 non contiene il dump delle note, e il ripristino lo salta. Quando gli
indirizzi rilevati sul nuovo nodo differiscono da quelli memorizzati, annuncia quelli rilevati.
`clone-module` esegue gli stessi ultimi passaggi. Non carica alcun dump: il core copia i
volumi, database incluso.

## Aggiornamento

`update-module.d` viene eseguito in ordine:

| Passaggio | Operazione |
| --- | --- |
| `05secrets` | aggiunge i segreti che mancano a un'istanza più vecchia, ed elimina quelli obsoleti |
| `08livekit-port` | chiede al nodo la terza porta TCP, per le istanze installate prima di LiveKit |
| `10port-layout` | ricalcola la disposizione delle porte, per le istanze senza intervallo di relay |
| `15cleanup` | ferma, disabilita e azzera lo stato di errore delle unità abbandonate da BigBlueButton 4.0, rimuove i loro container, elimina le loro variabili d'ambiente, ed elimina da Redis le chiavi orfane di Etherpad. Lascia all'amministratore i volumi `mediasoup` e `freeswitch-sounds` |
| `20restart` | esegue try-restart su tutte le unità, dato che systemd non propaga il riavvio, e inoltre abilita e avvia `livekit` e `bbb-shared-notes-server-app`, che sono nuovi nella 4.0 e altrimenti verrebbero saltati |

## Differenze rispetto all'upstream

Il porting non è una semplice traduzione di `bigbluebutton/docker`:

- **coturn è sostituito da eturnal, disattivato in modo predefinito.** Il template upstream
  scrive in modo fisso `turns:${DOMAIN}:443`, che entra in conflitto con Traefik, ed emette
  sempre il bean `turn0`. Qui i bean esistono solo quando `turn_enabled` è true.
- **Nessuna impostazione STUN.** `sample.env` include un server STUN pubblico di terze parti,
  che riceverebbe l'indirizzo IP di ogni partecipante. Qui LiveKit annuncia il proprio
  indirizzo, e il server TURN integrato risponde a STUN.
- **Greenlight è il front end**, nella radice del sito, con un amministratore iniziale. L'API di
  BigBlueButton resta disponibile per un altro front end.
- **haproxy è sostituito da Traefik**, e `periodic` da un timer systemd.
- **Collabora, i webhook e l'exporter Prometheus non sono inclusi.**
- **L'accesso telefonico SIP è disattivato.** L'upstream lo tiene dietro `ENABLE_SIP_DIALIN`,
  con FreeSWITCH e `livekit-sip`. Nessuna delle due immagini è distribuita qui, quindi la porta
  5060 non viene mai occupata e non entra in conflitto con ns8-nethvoice-proxy sullo stesso
  nodo.
- **Le registrazioni forniscono solo il lettore web, non file MP4.** Il formato `video` non è
  incluso nell'immagine recordings dell'upstream.
- **La dashboard di analisi didattica riceve i suoi dati.** L'nginx dell'upstream fa puntare
  `/learning-analytics-dashboard/` solo all'applicazione, mentre `bbb-web` scrive il JSON di
  ogni riunione in `/var/bigbluebutton/learning-dashboard`. Nulla lo serviva, quindi la
  dashboard si apriva vuota al termine della riunione. Questo modulo aggiunge la location
  mancante.

## Azioni

| Azione | Operazione |
| --- | --- |
| `create-module` | porte TCP, rilevamento degli indirizzi, segreti, disposizione delle porte e firewall |
| `configure-module` | convalida, imposta la route, l'ambiente e TURN, genera gli override, riavvia tutti i servizi |
| `get-configuration` | legge le impostazioni, l'intervallo di porte, lo stato del certificato e di TURN, lo stato della password iniziale |
| `detect-addresses` | rileva di nuovo gli indirizzi pubblico e LAN |
| `list-recordings`, `delete-recording` | registrazioni pubblicate con il loro proprietario in Greenlight, eliminazione da entrambe le parti |
| `list-learning-dashboards`, `delete-learning-dashboard` | dashboard ancora presenti su disco |
| `clone-module`, `restore-module` | clonazione e ripristino |
| `destroy-module` | rimuove le regole del firewall |
