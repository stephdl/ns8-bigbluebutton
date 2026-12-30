# Guida utente

[English](../user-guide.md) · [Français](../fr/user-guide.md) · [Español](../es/user-guide.md) · **Italiano** · [Deutsch](../de/user-guide.md)

Questa guida è per chi organizza le riunioni e per chi vi partecipa. L'amministratore fornisce
l'indirizzo, per esempio `https://bbb.example.org/`.

Le schermate provengono da [Greenlight](https://github.com/bigbluebutton/greenlight) 3.9 e
BigBlueButton 4.0. Le etichette riportate di seguito sono quelle italiane di queste versioni.

## Cosa serve

Un browser recente: Chrome, Edge, Firefox o Safari, su computer o telefono. Non c'è nulla da
installare.

Al momento di partecipare, il browser chiede di usare il microfono e la webcam. Consentirlo. Se
prima la pagina mostra un avviso di sicurezza, informare l'amministratore: il certificato del
sito è errato, e il browser non darà accesso al microfono o alla webcam.

Le cuffie con microfono offrono l'audio migliore. Senza, gli altri potrebbero sentire la
propria voce in eco.

## Organizzare una riunione

```mermaid
flowchart LR
    S["Sign in<br/>to Greenlight"] --> R["Create Room"]
    R --> L["Copy Join Link"]
    L -- "mail, chat" --> G["Guests"]
    R --> M["Start Meeting"]
    G -- "Join Meeting" --> M
```

1. Aprire l'indirizzo e accedere. Se non si ha un account, registrarsi, oppure chiedere
   all'amministratore: la registrazione di nuovi account può essere chiusa.
2. Fare clic su **Crea aula** e darle un nome. Un'aula è permanente: riutilizzarla per tutte le
   riunioni dello stesso gruppo.
3. Fare clic su **Copia l'Indirizzo di accesso** e inviarlo agli ospiti. Non serve loro un
   account.
4. Fare clic su **Avvia sessione**. Gli ospiti che arrivano prima attendono, e partecipano non
   appena la sessione viene avviata.

Nelle impostazioni dell'aula si può richiedere un **Codice di accesso**, richiedere
l'approvazione di un moderatore prima dell'ingresso, oppure far partecipare tutti come
moderatori. L'amministratore decide quali di queste opzioni si possono modificare.

Il moderatore, per impostazione predefinita il proprietario dell'aula, può silenziare i
partecipanti, condividere una presentazione, creare aule separate, avviare un sondaggio, e
registrare quando la riunione lo consente.

## Partecipare a una riunione

1. Aprire il link ricevuto.
2. Digitare il proprio nome, e il codice di accesso se l'aula ne ha uno.
3. Fare clic su **Partecipa alla sessione**.
4. Scegliere **Con microfono** ed eseguire il test dell'eco, oppure **Solo ascolto** se non si
   intende parlare.
5. Se lo si desidera, attivare la webcam con il pulsante della webcam.

Se non si sente nulla e gli altri non sentono, la rete potrebbe bloccare i flussi audio e
video. Provare un'altra rete. L'amministratore può attivare un server di relay per questo caso.

## Durante la riunione

La chat, le note condivise, la lavagna, i sondaggi e la condivisione dello schermo si trovano
nella finestra della riunione. Il browser emette un breve suono quando il microfono viene
disattivato o riattivato. Si può disattivare il suono nelle proprie impostazioni, sotto i tre
puntini in alto a destra. Non ci sono annunci vocali né lingue da scegliere: il server non
parla più.

Ciò che si scrive nelle note condivise resta nell'aula. Sopravvive alla riunione ed è incluso
nel backup del server, quindi lo si ritrova alla sessione successiva.

Quando l'amministratore li ha attivati, i sottotitoli in tempo reale mostrano ciò che viene
detto. Fare clic sul pulsante **CC** per vederli. Sono generati dal browser di chi parla,
quindi chi parla da Firefox o da un telefono non ha sottotitoli. L'audio di chi parla viene
allora inviato a Google o Apple, i produttori del loro browser.

La qualità delle webcam si riduce da sola quando partecipano molte persone. In questo modo la
riunione resta fluida.

## Registrazioni

Quando l'aula registra, Greenlight può chiedere a ogni partecipante di prenderne atto prima di
entrare. La registrazione viene elaborata dopo la fine della riunione. Compare poi nell'elenco
**Registrazioni** dell'aula, come lettore web, non come file video.

L'amministratore può eliminare le registrazioni dopo un numero di giorni prestabilito.

## Dashboard di analisi dell'apprendimento

Quando l'amministratore l'ha attivata, il moderatore può aprire la Dashboard di analisi
dell'apprendimento. Mostra per ogni partecipante il tempo di
connessione, il tempo di parola, i messaggi in chat, gli emoji e le risposte ai sondaggi.
Chiunque abbia il suo link può leggerla, quindi condividerlo con prudenza.
