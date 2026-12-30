# Guida per l'amministratore

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · **Italiano** · [Deutsch](../de/admin-guide.md)

Questa guida è per l'amministratore NS8 che gestisce il modulo. Chi organizza le riunioni e chi
vi partecipa ha la propria [guida utente](user-guide.md). Il funzionamento interno del modulo è
descritto in [architettura](architecture.md).

Gli esempi usano l'istanza `bigbluebutton1`.

## Requisiti

**Un'istanza per nodo.** Il modulo ha l'etichetta `max-per-node=1`. Chiede al nodo 9216 porte
UDP, e l'inoltro dell'audio e del video di tutti da parte di LiveKit satura la CPU di un nodo
molto prima di esaurire le porte.

**Un indirizzo IP pubblico raggiungibile in UDP.** I flussi multimediali WebRTC non passano
dalla porta HTTPS di Traefik. L'intervallo UDP di LiveKit deve essere raggiungibile da
Internet. Il modulo lo apre da solo nel firewall del nodo, ma un router davanti al nodo deve
inoltrarlo. Impostazioni mostra l'intervallo.

**TCP e UDP 3478 per il server TURN integrato, se lo si attiva.** I partecipanti dietro un
firewall che blocca l'UDP non possono collegarsi senza TURN. La porta è fissa, quindi deve
essere libera sul nodo. Dietro NAT, impostare anche l'indirizzo LAN. Vedere
[STUN e TURN](#stun-e-turn).

**Un certificato considerato attendibile dal browser, per il nome host del sito.** I browser
concedono l'accesso al microfono e alla webcam solo a una pagina sicura. Senza un certificato
valido, ogni partecipante incontra una pagina di avviso, e resta senza microfono né webcam
finché non la accetta. Il certificato autofirmato predefinito di Traefik porta il nome del
nodo, non il nome del sito. Considerarlo attendibile non serve: l'errore è una mancata
corrispondenza del nome host. Pubblicare il nome e usare Let's Encrypt, oppure caricare un
certificato di una CA interna. Al caricamento, Traefik rifiuta un semplice certificato
autofirmato con `cert_verification_failed_chain`: vuole una catena che possa verificare.

Questo riguarda solo il browser. Greenlight comunica con BigBlueButton all'interno del pod,
tramite nginx, con un certificato che il modulo emette e considera attendibile. Le aule si
avviano con o senza un certificato pubblico.

## Dimensionamento

BigBlueButton richiede 8 core e 16 GB per un server di questo tipo. Lo stack si avvia con meno,
e la memoria si esaurisce per prima, non la CPU.

**Quanto costa lo stack prima che qualcuno si colleghi.** I container più pesanti di un'istanza
inattiva sono `bbb-web` con circa 760 MB, `apps-akka` con circa 400 MB, `webrtc-sfu` con circa
350 MB e `bbb-graphql-server` con circa 310 MB, gli altri sotto i 200 MB ciascuno. Due JVM, un
motore Hasura, un'applicazione Rails, un bridge di segnalazione Node e il server multimediale
LiveKit sono in esecuzione, con o senza riunioni. Su un nodo di queste dimensioni, considerare
alcuni gigabyte occupati a riposo.

**Core.** LiveKit inoltra ogni flusso audio e video a ogni destinatario senza transcodifica,
quindi il costo cresce con i partecipanti, non con il numero di riunioni. La registrazione è
ciò che consuma di più, ed è attiva in modo predefinito: la sua elaborazione compete con la
riunione in corso. Disattivarla restituisce capacità.

**La banda è raramente il limite**, grazie a `cameraQualityThresholds`. Ogni webcam scende a
100 kbps quando una riunione raggiunge 8 partecipanti, poi 90, 70, 50, 40 e 30 kbps a 12, 15,
20, 25 e 30. Una riunione di 20 persone in cui ciascuna visualizza cinque webcam costa circa
20 × 5 × 50 kbps = 5 Mbps in uscita, più circa 40 kbps di audio per partecipante. Non
modificare queste soglie: una SFU moltiplica ogni kbps in più per il numero di destinatari.

**Le porte non sono mai il limite.** Le 8192 porte di LiveKit sono molte di più dei
partecipanti che un nodo di queste dimensioni può sostenere.

**Cosa aspettarsi.** Con 8 vCPU e 7,5 GB e la registrazione disattivata, da circa 25 a 40
partecipanti con webcam, o da 60 a 80 con solo audio. È un ordine di grandezza, dedotto
dall'occupazione misurata a riposo e da come i componenti scalano. **Non** è il risultato di un
test di carico. Raddoppiare la memoria a 16 GB sposta il limite dalla RAM alla CPU, dove lo
colloca l'upstream.

Un server sovraccarico non rifiuta le connessioni. L'audio si spezza, le webcam si bloccano e i
client si ricollegano. Controllare memoria e carico prima della riunione importante, non dopo.

## Installazione

```sh
add-module ghcr.io/stephdl/bigbluebutton:latest 1
```

L'output restituisce il nome dell'istanza:

```json
{"module_id": "bigbluebutton1", "image_name": "bigbluebutton", "image_url": "ghcr.io/stephdl/bigbluebutton:latest"}
```

Al momento dell'installazione, il modulo prende dal nodo 3 porte TCP e 9216 porte UDP, apre
l'intervallo di LiveKit nel firewall, genera i propri segreti e rileva gli indirizzi pubblico e
LAN del nodo.

## Pagine del modulo

**Stato** mostra i servizi, le immagini, i volumi e lo stato del server TURN.

**Impostazioni** contiene il nome host, Let's Encrypt, gli indirizzi, TURN, la registrazione,
le funzionalità delle riunioni e il messaggio di benvenuto. Avvisa quando il certificato non
corrisponde al nome host, o quando la password iniziale è ancora in uso.

**Registrazioni** elenca le registrazioni pubblicate con stanza, proprietario, inizio, fine e
durata. Elimina una registrazione da entrambe le parti, in Greenlight e su disco.

**Analisi** elenca le dashboard di analisi didattica ancora presenti su disco, con un link a
ciascuna, e le elimina.

## Impostazioni

Compilare la pagina Impostazioni, oppure eseguire `configure-module`:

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

> **Attenzione:** il salvataggio delle impostazioni riavvia tutti i servizi del modulo.
> Termina tutte le riunioni in corso, senza preavviso. Scegliere un momento tranquillo.

Tutti i campi dell'esempio sono obbligatori, tranne `lets_encrypt` e `turn_ext_secret`.
L'azione riscrive l'intera configurazione: un campo mancante reimposterebbe un'impostazione.
Leggere i valori attuali con `api-cli run module/bigbluebutton1/get-configuration`, modificare
ciò che serve e inviare di nuovo il risultato.

Tre campi si comportano diversamente quando vengono omessi. `lets_encrypt` torna a `false`.
`turn_enabled` mantiene il suo stato attuale. `turn_ext_secret` mantiene il valore memorizzato,
dato che `get-configuration` restituisce solo `turn_ext_secret_set`. Inviare una stringa vuota
per cancellarlo.

`host` è il nome host del sito, con almeno un punto. Non deve essere usato da un'altra route di
Traefik. HTTP viene sempre reindirizzato verso HTTPS: BigBlueButton non funziona senza.

`public_address` è l'indirizzo che i partecipanti usano per raggiungere il nodo. Viene
annunciato ai browser, non associato sul nodo, quindi un indirizzo pubblico è corretto anche
dietro NAT. Un valore vuoto indica l'indirizzo rilevato all'installazione. La pagina
Impostazioni può rilevare di nuovo entrambi gli indirizzi.

| Parametro | Nuova installazione | Note |
| --- | --- | --- |
| `private_address` | rilevato | Impostarlo quando i partecipanti si collegano anche dalla LAN. Il server annuncia allora entrambi gli indirizzi, così i client interni si collegano direttamente invece di dipendere dalla NAT reflection. Vuoto per annunciare solo quello pubblico. |
| `turn_enabled` | `false` | Esegue eturnal su TCP e UDP 3478 e apre la porta nel firewall del nodo. Rifiutato se un altro servizio occupa già la 3478, o se non viene annunciato alcun indirizzo IPv4 del nodo. Ometterlo per mantenere lo stato attuale. |
| `turn_ext_server` | vuoto | Un server TURN aggiuntivo su un altro host, per le reti che consentono solo il TCP 443. |
| `turn_ext_secret` | vuoto | Il segreto condiviso di quel server. Obbligatorio insieme a esso. Ometterlo per mantenere il valore memorizzato. |
| `enable_recording` | `true` | Le registrazioni catturano audio, video, chat, note condivise e presentazioni. Se disattivata, i container di registrazione vengono fermati. |
| `recording_max_age_days` | `0` | Per quanto tempo una registrazione resta dopo la riunione. `0` la conserva per sempre, altrimenti da 1 a 180 giorni. L'eliminazione passa da `bbb-record --delete`, così il database e i file pubblicati restano coerenti. |
| `welcome_message`, `welcome_footer` | vuoto | Mostrati nella chat all'inizio di una riunione. |
| `enable_learning_dashboard` | `true` | I moderatori possono aprire una dashboard con il tempo di connessione, il tempo di parola, i messaggi in chat, gli emoji e le risposte ai sondaggi di ogni partecipante. L'accesso avviene tramite link condiviso, non in base al ruolo: chi possiede il link la legge. |
| `enable_external_videos` | `true` | Un moderatore può riprodurre un URL di YouTube o di un media in sincronia per tutti. Il server non trasmette nulla, ma ogni browser lo scarica dal servizio terzo. |
| `enable_breakout_rooms` | `true` | Ogni stanza di lavoro è una riunione a sé, quindi una suddivisione moltiplica il carico. |
| `show_presentation_on_join` | `true` | Se il pannello della presentazione è aperto quando entra un partecipante. La presentazione viene sempre caricata, dato che la lavagna richiede una superficie. `false` si limita a ridurre il pannello. |
| `enable_audio_captions` | `false` | Sottotitoli in tempo reale. Vedere sotto. |
| `audio_captions_language` | `browserLanguage` | `browserLanguage`, `de-DE`, `en-US`, `es-ES`, `fr-FR`, `hi-IN`, `it-IT`, `ja-JP`, `pt-BR`, `ru-RU` o `zh-CN`. |
| `learning_dashboard_max_age_days` | `0` | Per quanto tempo una dashboard resta leggibile dopo la riunione. `0` la conserva per sempre, altrimenti da 1 a 180 giorni. L'upstream la elimina 2 minuti dopo la riunione, con un timer che un riavvio fa perdere. L'attività di manutenzione applica invece questo valore. |

### Sottotitoli in tempo reale

Il riconoscimento avviene nel browser di chi parla, quindi il nodo non ha carico aggiuntivo.
L'audio va al produttore del browser: Google per Chrome ed Edge, Apple per Safari. Firefox e i
browser mobili non producono nulla.

Una volta attivati, ogni partecipante viene trascritto non appena riattiva il microfono, e
nessuno può rifiutare. È voluto: l'accessibilità non può dipendere dal consenso di ogni
oratore. Informare i partecipanti. Chi legge attiva i sottotitoli con il pulsante CC, una volta
per ingresso. Quel pulsante controlla solo la propria visualizzazione.

`browserLanguage` segue il browser di ogni partecipante, adatto a un pubblico misto. Una lingua
fissa è più prevedibile quando tutti parlano la stessa. Il browser non rileva la lingua
parlata: un browser impostato su una lingua diversa da quella parlata trascrive frasi senza
senso.

## Primo accesso

Greenlight migra il proprio database all'avvio ma non vi inserisce mai dati iniziali, quindi
una nuova istanza non avrebbe alcun amministratore. Il modulo crea un account iniziale quando
Greenlight è pronto:

| | |
| --- | --- |
| Email | `admin@nethserver.org` |
| Password | `Nethesis,1234` |

Questa password è distribuita con il modulo, quindi chiunque la conosce. Accedere, creare un
proprio account, assegnargli il ruolo Amministratore, poi modificare o eliminare l'account
iniziale. Il modulo verifica la password a ogni `get-configuration`, e la pagina Impostazioni
avvisa finché non viene modificata.

L'account viene creato solo quando l'istanza non ha alcun amministratore. Una volta che se ne
ha uno proprio, eliminare l'account iniziale non lo fa ricomparire.

Il modulo non modifica le impostazioni di iscrizione di Greenlight. Greenlight 3.9 parte con
Iscrizione aperta: chiunque raggiunga il sito può creare un account. Per limitarla, aprire
Pannello di amministrazione > Impostazioni del sito > Iscrizione, e scegliere Su invito o
Approva/Rifiuta, oppure impostare i domini di posta elettronica consentiti.

### Email da Greenlight

Greenlight invia le sue email, come le conferme di iscrizione, tramite lo smarthost del
cluster. Il mittente è `no-reply@<host>`. Senza uno smarthost, un nuovo utente non può
completare l'iscrizione. Una modifica dello smarthost riavvia solo Greenlight, quindi nessuna
riunione termina.

## STUN e TURN

```mermaid
flowchart LR
    A["Browser<br/>UDP open"] -- "UDP, LiveKit range" --> S["livekit"]
    B["Browser<br/>UDP blocked"] -- "TCP or UDP 3478" --> E["eturnal<br/>on the node"]
    E -- "UDP relay range" --> S
    C["Browser<br/>only TCP 443 open"] -- "TURNS 443" --> X["extra TURN server<br/>on another host"]
    X --> S
```

**I flussi multimediali non richiedono né l'uno né l'altro.** LiveKit annuncia l'indirizzo
pubblico del nodo, quindi il browser invia direttamente a quello. Non c'è alcuna impostazione
STUN: il server TURN integrato risponde a STUN quando è in esecuzione.

**TURN serve quando l'UDP è bloccato.** Un client il cui firewall blocca l'UDP in uscita non
può raggiungere LiveKit. TURN inoltra i suoi flussi attraverso una porta che il client può
raggiungere.

**Il server integrato.** `turn_enabled` esegue [eturnal](https://eturnal.net) sulla rete
dell'host, su TCP e UDP 3478. BigBlueButton fornisce a ogni client una voce STUN e due voci
TURN, una per protocollo di trasporto, per il nome host del sito. Audio, video e condivisione
dello schermo usano tutti quella porta. eturnal effettua il relay da un indirizzo IPv4 che
appartiene al nodo, quindi dietro NAT `private_address` deve essere impostato, altrimenti
l'attivazione di TURN viene rifiutata. Effettua il relay solo verso gli indirizzi annunciati da
LiveKit, così il resto della LAN resta irraggiungibile. eturnal filtra per indirizzo, non per
porta: un partecipante può raggiungere qualsiasi servizio UDP su quegli indirizzi, come nella
configurazione con coturn documentata da BigBlueButton. Il suo segreto condiviso viene generato
all'installazione e non lascia mai il nodo.

Il relay stesso occupa le **ultime 1024 porte UDP** dell'allocazione del modulo, dopo le 8192
di LiveKit. Sono in ascolto sull'host e volutamente escluse dal firewall: un client parla
sempre e solo con la 3478, e il relay raggiunge LiveKit senza uscire dal nodo. Non inoltrarle
su un router.

Un client che non può inviare UDP in alcun modo non ha altre vie d'accesso. LiveKit è
configurato senza porta ICE-TCP e senza ripiego TCP, quindi TURN, integrato o esterno, è
l'unico percorso per quelle reti.

La porta è fissa, fuori dall'allocatore di NS8. L'attivazione del server fallisce se un altro
servizio la occupa. Se un servizio la occupa in seguito, la pagina Stato lo segnala e le altre
impostazioni si salvano comunque. Un ripristino, una clonazione o uno spostamento mantengono
TURN attivo: sul router, inviare la 3478 al nuovo nodo. Viene disattivato solo quando il nodo
non ha alcun indirizzo IPv4 da cui effettuare il relay.

**Il server TURN aggiuntivo è l'ultima risorsa.** Alcune reti bloccano tutto tranne il TCP 443.
Passa solo TURNS sulla 443, e qui la 443 è già di Traefik. Deve quindi trovarsi su un altro
host, o essere fornito da un provider. I flussi passano allora su TCP e TLS, e la qualità può
calare. Impostare `turn_ext_server`, per esempio `turns:turn.example.org:443?transport=tcp`.
Una possibilità è HAProxy sul firewall, che termina TLS e inoltra al TCP 3478 di questo nodo
con il segreto integrato, memorizzato come `TURN_SECRET` in `state/passwords.env`.

**Il server TURN aggiuntivo richiede il proprio segreto.** BigBlueButton supporta una sola
modalità di autenticazione: `TurnServer.generatePasswordFor()` firma una credenziale di breve
durata con `HMAC-SHA1(expiry:userId, secret)`, e il server TURN la ricalcola dal proprio
`static-auth-secret`. Impostare `turn_ext_secret` a quel valore, altrimenti ogni allocazione
viene rifiutata. Non esiste una modalità con nome utente e password.

**Verificarlo** con la pagina
[Trickle ICE](https://webrtc.github.io/samples/src/content/peerconnection/trickle-ice/), da un
browser che possa raggiungere il nodo. Il lavoro è fatto dal browser, quindi va bene un nome
risolvibile solo in LAN. Creare sul nodo una credenziale valida un'ora:

```sh
runagent -m bigbluebutton1 python3 -c 'import base64,hmac,hashlib,time,agent; s=agent.read_envfile("passwords.env")["TURN_SECRET"]; u=f"{int(time.time())+3600}:test"; print(u, base64.b64encode(hmac.new(s.encode(),u.encode(),hashlib.sha1).digest()).decode())'
```

Rimuovere il server predefinito, aggiungere `turn:<host>:3478?transport=udp` con quel nome
utente e quella password, selezionare *relay*, e raccogliere i candidati. Un candidato `relay`
indica che TURN funziona. Un candidato `srflx`, con *all* selezionato, indica che STUN
funziona. Ripetere con `?transport=tcp`. Una password errata non deve produrre alcun candidato
`relay`. In una riunione, `chrome://webrtc-internals` mostra `candidateType=relay` sulla coppia
attiva quando il client è passato da TURN.

Per testare un endpoint STUN da una shell, usare `stunclient` del pacchetto `stuntman-client`:

```sh
stunclient --mode full --localport 30000 turn.example.org 3478
```

Riferimento upstream:
[configurazione del server TURN](https://docs.bigbluebutton.org/administration/turn-server/),
la configurazione con coturn che questo modulo sostituisce con eturnal.

## Registrazioni

Con `enable_recording`, i container recordings e recorder sono in esecuzione. Una registrazione
viene elaborata dopo la riunione, poi pubblicata come lettore web. Non esiste il formato MP4.

La pagina Registrazioni le elenca, oppure:

```sh
api-cli run module/bigbluebutton1/list-recordings
```

Eliminare una registrazione da quella pagina. Rimuove prima la riga in Greenlight, poi i file
tramite `bbb-record`. L'elenco non apre mai `events.xml`, dove si trovano i nomi dei
partecipanti: mostra solo il proprietario dell'aula.

## Presentazione predefinita personalizzata

Ogni aula riceve `default.pdf` come prima diapositiva. Il modulo ne fornisce una. Per usare la
propria, metterla in `state/custom/`, con quel nome esatto. Come `root` sul nodo:

```sh
cp yours.pdf /home/bigbluebutton1/.config/state/custom/default.pdf
chown -R bigbluebutton1:bigbluebutton1 /home/bigbluebutton1/.config/state/custom/
```

Il `chown` è importante. Se l'utente del modulo non può leggere il file, la presentazione torna
a quella inclusa, con un avviso nel journal, e il backup la salta: anche restic viene eseguito
come utente del modulo.

Riavviare poi il modulo:

```sh
runagent -m bigbluebutton1 systemctl --user restart bigbluebutton
```

> **Attenzione:** questo termina tutte le riunioni in corso. I partecipanti vengono
> disconnessi senza preavviso. Scegliere un momento tranquillo.

Solo le riunioni create in seguito usano il nuovo file. Un file che non è un PDF viene
rifiutato, con un avviso in `journalctl --user -u bigbluebutton`, e resta in uso quello
incluso. Per tornare a quest'ultimo, eliminare `state/custom/default.pdf` e riavviare di nuovo.
Il file è incluso nel backup.

Modificare `state/overrides/default.pdf` non funziona: quella directory viene rigenerata a ogni
avvio. La generazione avvisa quando sovrascrive un file modificato a mano.

Un'aula il cui proprietario ha allegato una presentazione in Greenlight riceve quel file
*al posto di* `default.pdf`. Rimuovere la presentazione dell'aula per riavere `default.pdf`.

## Leggere la configurazione

```sh
api-cli run module/bigbluebutton1/get-configuration
```

Restituisce anche campi in sola lettura:

- `livekit_port_range`: l'intervallo UDP da inoltrare da Internet.
- `certificate_matches_host`: `false` quando Traefik presenta un certificato per un altro nome.
- `turn_status`: `disabled`, `running`, `stopped` o `port_in_use`, quest'ultimo quando un altro
  servizio occupa la 3478.
- `turn_ext_secret_set`: se è memorizzato un segreto per il server TURN aggiuntivo.
- `default_admin_password_in_use`: se la password iniziale funziona ancora.

## Backup, ripristino, clonazione e spostamento

Il backup contiene il volume delle registrazioni, il database di Greenlight, il database delle
note condivise, l'output grezzo del recorder, i file caricati in Greenlight, i segreti e la
presentazione predefinita personalizzata. Esclude Redis, i volumi temporanei delle singole
riunioni e i due database GraphQL, che BigBlueButton ricostruisce a ogni avvio.

**Un ripristino perde tutte le riunioni in corso, e le registrazioni ancora in attesa di
elaborazione.** I flussi grezzi sopravvivono, ma il job che li elaborerebbe no.

Un ripristino, una clonazione o uno spostamento producono una copia esatta: stesso nome host,
account e impostazioni, solo Let's Encrypt è disattivato. Il nome host non viene rifiutato,
anche se l'origine lo usa ancora. La copia riceve nuove porte. Far puntare il DNS e il router al
nuovo nodo, inoltrare il nuovo intervallo di LiveKit, poi attivare Let's Encrypt in
Impostazioni.
Il segreto TURN viene mantenuto. Se gli indirizzi del nodo differiscono da quelli memorizzati,
il modulo annuncia quelli rilevati e avvisa: controllarli in Impostazioni.

La clonazione o lo spostamento da un nodo Rocky Linux a un nodo Debian falliscono all'ultimo
passaggio in NS8 core 3.22.0, per ogni applicazione, mentre l'applicazione continua a
funzionare. Vedere
[NethServer/dev#8232](https://github.com/NethServer/dev/issues/8232).

## Aggiornamento

```sh
api-cli run update-module --data '{"module_url":"ghcr.io/stephdl/bigbluebutton:latest","instances":["bigbluebutton1"],"force":true}'
```

L'aggiornamento riavvia tutti i servizi, quindi termina le riunioni in corso. Aggiunge i segreti
che mancano a un'istanza più vecchia, chiede al nodo la porta di segnalazione di LiveKit,
ricalcola la disposizione delle porte, e rimuove i container dei servizi abbandonati da
BigBlueButton 4.0.

L'intervallo UDP pubblico cresce a 8192 porte, dato che LiveKit prende le porte che prima erano
di FreeSWITCH. Il firewall del nodo si adegua, ma un router che inoltra il vecchio intervallo
va aggiornato: quello nuovo è più ampio. Impostazioni lo mostra.

Aggiornare le immagini di BigBlueButton tutte insieme. L'upstream non supporta la combinazione
di versioni diverse, e i tag fissati in `build-images.sh` provengono da un unico riferimento di
`bigbluebutton/docker`.

## Disinstallazione

```sh
remove-module --no-preserve bigbluebutton1
```

## Risoluzione dei problemi

I partecipanti si collegano ma non hanno audio o video: l'intervallo di LiveKit non è
raggiungibile. Controllare l'inoltro sul router e `public_address`. Dalla LAN, impostare
`private_address`.

Ancora nessun flusso, e l'indirizzo annunciato è su un tunnel: LiveKit è configurato per
ignorare `wg0`, `docker0`, `podman0` e `cni-podman0`. `wg0` trasporta la mesh del cluster, che
nessun partecipante può raggiungere, e proporla faceva solo attendere a ogni client remoto il
timeout di quel candidato. Un nodo il cui indirizzo multimediale si trova su una di queste
interfacce non annuncia nulla. Un'interfaccia VPN è volutamente assente da questo elenco, così
un lavoratore remoto che raggiunge il nodo tramite VPN riceve comunque i flussi.

Le note condivise non si aprono: `journalctl --user -u bbb-shared-notes-server-app`. Il
container ricrea il ruolo e il database `blocknote_app` a ogni avvio, quindi la causa abituale è
un Postgres non ancora pronto, e basta riavviare l'unità quando il database è attivo.

I partecipanti ricevono una pagina di avviso e nessun microfono: il certificato non corrisponde
al nome host. Impostazioni lo mostra.

Mostrare l'ambiente del modulo, con gli intervalli di porte:

```sh
runagent -m bigbluebutton1 env | grep -E 'PORT|IP'
```

Diventare l'utente del modulo:

```sh
runagent -m bigbluebutton1
podman ps
```

I segreti non sono nell'ambiente. Si trovano in `state/passwords.env`, con permessi 0600, perché
l'ambiente del modulo è memorizzato in Redis in chiaro, dove ogni modulo del nodo può leggerlo.

Leggere cosa sta facendo LiveKit:

```sh
runagent -m bigbluebutton1 podman logs livekit
```

Verificare che LiveKit occupi la sua porta di segnalazione, e le sue porte UDP durante una
riunione. Filtrare sul processo, non su un intervallo di porte:

```sh
ss -ltnp | grep livekit
ss -uanp | grep livekit
```

Non aspettarsi alcun socket UDP quando non ci sono riunioni: le porte vengono occupate per
singolo flusso e rilasciate quando termina.

L'attività di manutenzione viene eseguita 15 minuti dopo l'avvio del sistema, poi ogni 30
minuti. Il timer è `Persistent=true`, quindi un'esecuzione saltata mentre il nodo era spento
parte al riavvio successivo:

```sh
systemctl --user status bigbluebutton-periodic.timer
journalctl --user -u bigbluebutton-periodic.service
```

Fa quattro cose, senza `set -e`, quindi un errore non ferma il resto.

Verifica che esista ancora un account amministratore, e in caso contrario ricrea quello
iniziale.

Elimina le directory delle presentazioni caricate più vecchie di **5 giorni**. Questo numero è
scritto direttamente in `bin/bigbluebutton-periodic`, non è un'impostazione, e nessuna pagina lo
mostra. Le presentazioni caricate in un'aula spariscono dopo cinque giorni qualunque sia la
configurazione.

Elimina le dashboard di analisi didattica più vecchie di `learning_dashboard_max_age_days`.

Elimina le registrazioni più vecchie di `recording_max_age_days`, sia pubblicate sia grezze. La
riga di Greenlight viene rimossa per prima; se questo fallisce i file vengono lasciati, così una
registrazione non sparisce mai dal disco mentre è ancora elencata nell'interfaccia.
