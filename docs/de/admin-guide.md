# Administratorhandbuch

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · **Deutsch**

Dieses Handbuch ist für den NS8-Administrator, der das Modul betreibt. Veranstalter und
Teilnehmer von Konferenzen haben ein eigenes [Benutzerhandbuch](user-guide.md). Wie das Modul
intern funktioniert, steht in [Architektur](architecture.md).

Die Beispiele verwenden die Instanz `bigbluebutton1`.

## Anforderungen

**Eine Instanz pro Knoten.** Das Modul ist mit `max-per-node=1` gekennzeichnet. Es fordert vom
Knoten 9216 UDP-Ports an, und LiveKit, das Ton und Bild aller Teilnehmer weiterleitet, lastet
die CPU eines Knotens lange vor seinen Ports aus.

**Eine öffentliche IP-Adresse, die über UDP erreichbar ist.** WebRTC-Medien laufen nicht über
den HTTPS-Port von Traefik. Der UDP-Bereich von LiveKit muss aus dem Internet erreichbar sein.
Das Modul öffnet ihn selbst in der Firewall des Knotens, aber ein Router vor dem Knoten muss
ihn weiterleiten. Die Einstellungen zeigen den Bereich an.

**TCP und UDP 3478 für den integrierten TURN-Server, falls Sie ihn einschalten.** Teilnehmer
hinter einer Firewall, die UDP blockiert, können ohne TURN nicht beitreten. Der Port ist fest,
er muss also auf dem Knoten frei sein. Hinter NAT geben Sie auch die LAN-Adresse an. Siehe
[STUN und TURN](#stun-und-turn).

**Ein Zertifikat für den Hostnamen der Website, dem der Browser vertraut.** Browser geben das
Mikrofon und die Kamera nur einer sicheren Seite frei. Ohne gültiges Zertifikat sieht jeder
Teilnehmer eine Warnseite und bleibt ohne Mikrofon und Kamera, bis er sie akzeptiert. Das
selbstsignierte Standardzertifikat von Traefik trägt den Namen des Knotens, nicht den Namen der
Website. Ihm zu vertrauen hilft nicht: der Fehler ist ein nicht passender Hostname.
Veröffentlichen Sie entweder den Namen und verwenden Sie Let's Encrypt, oder laden Sie ein
Zertifikat einer internen CA hoch. Traefik lehnt beim Hochladen ein bloßes selbstsigniertes
Zertifikat mit `cert_verification_failed_chain` ab: es verlangt eine Kette, die es prüfen kann.

Dies betrifft nur den Browser. Greenlight spricht innerhalb des Pods über nginx mit
BigBlueButton, mit einem Zertifikat, das das Modul ausstellt und dem es vertraut. Räume starten
mit oder ohne öffentliches Zertifikat.

## Dimensionierung

BigBlueButton verlangt für einen Server dieser Art 8 Kerne und 16 GB. Der Stack startet auch
mit weniger, und zuerst geht der Arbeitsspeicher aus, nicht die CPU.

**Was der Stack kostet, bevor jemand beitritt.** Die schwersten Container einer unbenutzten
Instanz sind `bbb-web` mit etwa 760 MB, `apps-akka` mit etwa 400 MB, `webrtc-sfu` mit etwa 350
MB und `bbb-graphql-server` mit etwa 310 MB, die übrigen liegen jeweils unter 200 MB. Zwei
JVMs, eine Hasura-Engine, eine Rails-Anwendung, eine Signalisierungsbrücke in Node und der
LiveKit-Medienserver laufen, mit oder ohne Konferenz. Rechnen Sie damit, dass auf einem Knoten
dieser Größe im Ruhezustand einige Gigabyte belegt sind.

**Kerne.** LiveKit leitet jeden Audio- und Videostream ohne Transkodierung an jeden Abonnenten
weiter, daher wächst der Aufwand mit den Teilnehmern, nicht mit der Anzahl der Konferenzen. Die
Aufzeichnung ist der größte Verbraucher, und sie ist standardmäßig eingeschaltet: ihre
Verarbeitung konkurriert mit der laufenden Konferenz. Das Ausschalten gibt Kapazität zurück.

**Die Bandbreite ist selten die Grenze**, dank `cameraQualityThresholds`. Jede Kamera sinkt auf
100 kbps, sobald eine Konferenz 8 Teilnehmer erreicht, dann auf 90, 70, 50, 40 und 30 kbps bei
12, 15, 20, 25 und 30. Eine Konferenz mit 20 Personen, die jeweils fünf Kameras anzeigen,
kostet etwa 20 × 5 × 50 kbps = 5 Mbps im Upload, plus etwa 40 kbps Audio pro Teilnehmer.
Stellen Sie diese Schwellenwerte nicht ab: eine SFU multipliziert jedes zusätzliche kbps mit
der Anzahl der Empfänger.

**Die Ports sind nie die Grenze.** Die 8192 LiveKit-Ports reichen für weit mehr Teilnehmer, als
ein Knoten dieser Größe tragen kann.

**Was Sie erwarten können.** Mit 8 vCPU und 7,5 GB bei ausgeschalteter Aufzeichnung etwa 25 bis
40 Teilnehmer mit Kameras oder 60 bis 80 nur mit Audio. Dies ist eine Größenordnung,
abgeleitet aus dem gemessenen Verbrauch im Ruhezustand und daraus, wie die Komponenten
skalieren. Es ist **nicht** das Ergebnis eines Lasttests. Eine Verdoppelung des
Arbeitsspeichers auf 16 GB verschiebt die Grenze vom RAM zur CPU, wo Upstream sie sieht.

Ein überlasteter Server lehnt keine Verbindungen ab. Der Ton bricht ab, die Kameras frieren
ein, und die Clients verbinden sich neu. Beobachten Sie Arbeitsspeicher und Last vor der
wichtigen Konferenz, nicht danach.

## Installation

```sh
add-module ghcr.io/stephdl/bigbluebutton:latest 1
```

Die Ausgabe liefert den Namen der Instanz:

```json
{"module_id": "bigbluebutton1", "image_name": "bigbluebutton", "image_url": "ghcr.io/stephdl/bigbluebutton:latest"}
```

Bei der Installation belegt das Modul 3 TCP- und 9216 UDP-Ports des Knotens, öffnet den
LiveKit-Bereich in der Firewall, erzeugt seine Geheimnisse und erkennt die öffentliche Adresse
und die LAN-Adresse des Knotens.

## Seiten des Moduls

**Status** zeigt die Dienste, die Images, die Volumes und den Zustand des TURN-Servers.

**Einstellungen** enthält den Hostnamen, Let's Encrypt, die Adressen, TURN, die Aufzeichnung,
die Konferenzfunktionen und die Willkommensnachricht. Die Seite warnt, wenn das Zertifikat
nicht zum Hostnamen passt oder wenn das Bootstrap-Passwort noch verwendet wird.

**Aufzeichnungen** listet die veröffentlichten Aufzeichnungen mit Raum, Eigentümer, Beginn,
Ende und Dauer auf. Die Seite löscht eine Aufzeichnung auf beiden Seiten, in Greenlight und auf
der Festplatte.

**Analysen** listet die noch auf der Festplatte vorhandenen Lernanalyse-Dashboards mit je einem Link
auf und löscht sie.

## Einstellungen

Füllen Sie die Seite Einstellungen aus, oder führen Sie `configure-module` aus:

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

> **Warnung:** Das Speichern der Einstellungen startet alle Dienste des Moduls neu. Es beendet
> ohne Vorankündigung jede laufende Konferenz. Wählen Sie einen ruhigen Zeitpunkt.

Alle Felder des Beispiels sind erforderlich, außer `lets_encrypt` und `turn_ext_secret`. Die
Aktion schreibt die gesamte Konfiguration neu: ein fehlendes Feld würde eine Einstellung
zurücksetzen. Lesen Sie die aktuellen Werte mit
`api-cli run module/bigbluebutton1/get-configuration`, ändern Sie, was Sie brauchen, und senden
Sie das Ergebnis zurück.

Drei Felder verhalten sich anders, wenn sie weggelassen werden. `lets_encrypt` wird wieder
`false`. `turn_enabled` behält seinen aktuellen Zustand. `turn_ext_secret` behält seinen
gespeicherten Wert, da `get-configuration` nur `turn_ext_secret_set` zurückgibt. Senden Sie
eine leere Zeichenkette, um ihn zu löschen.

`host` ist der Hostname der Website, mit mindestens einem Punkt. Er darf nicht von einer
anderen Traefik-Route verwendet werden. HTTP wird immer auf HTTPS umgeleitet: ohne HTTPS
funktioniert BigBlueButton nicht.

`public_address` ist die Adresse, über die die Teilnehmer den Knoten erreichen. Sie wird den
Browsern mitgeteilt, nicht auf dem Knoten gebunden, daher ist eine öffentliche Adresse auch
hinter NAT richtig. Ein leerer Wert bedeutet die bei der Installation erkannte Adresse. Die
Seite Einstellungen kann beide Adressen erneut erkennen.

| Parameter | Neuinstallation | Hinweise |
| --- | --- | --- |
| `private_address` | erkannt | Setzen Sie ihn, wenn Teilnehmer sich auch aus dem LAN verbinden. Der Server teilt dann beide Adressen mit, sodass interne Clients sich direkt verbinden, statt von NAT-Reflection abzuhängen. Leer, um nur die öffentliche mitzuteilen. |
| `turn_enabled` | `false` | Betreibt eturnal auf TCP und UDP 3478 und öffnet den Port in der Firewall des Knotens. Wird abgelehnt, wenn ein anderer Dienst 3478 bereits belegt oder wenn keine IPv4-Adresse des Knotens mitgeteilt wird. Weglassen, um den aktuellen Zustand zu behalten. |
| `turn_ext_server` | leer | Ein zusätzlicher TURN-Server auf einem anderen Host, für Netzwerke, die nur TCP 443 erlauben. |
| `turn_ext_secret` | leer | Das gemeinsame Geheimnis dieses Servers. Zusammen mit ihm erforderlich. Weglassen, um den gespeicherten Wert zu behalten. |
| `enable_recording` | `true` | Aufzeichnungen erfassen Audio, Video, Chat, geteilte Notizen und Präsentationen. Ist die Option aus, werden die Aufzeichnungs-Container gestoppt. |
| `recording_max_age_days` | `0` | Wie lange eine Aufzeichnung nach der Konferenz erhalten bleibt. `0` behält sie für immer, sonst 1 bis 180 Tage. Das Löschen läuft über `bbb-record --delete`, sodass die Datenbank und die veröffentlichten Dateien konsistent bleiben. |
| `welcome_message`, `welcome_footer` | leer | Werden beim Start einer Konferenz im Chat angezeigt. |
| `enable_learning_dashboard` | `true` | Moderatoren können ein Dashboard mit Verbindungsdauer, Redezeit, Chatnachrichten, Emojis und Antworten auf Umfragen jedes Teilnehmers öffnen. Der Zugriff erfolgt über einen geteilten Link, nicht über eine Rolle: wer den Link hat, kann es lesen. |
| `enable_external_videos` | `true` | Ein Moderator kann eine YouTube- oder Medien-URL synchron für alle abspielen. Der Server leitet nichts weiter, aber jeder Browser ruft sie beim Drittanbieter ab. |
| `enable_breakout_rooms` | `true` | Jeder Breakout-Raum ist eine vollständige Konferenz, eine Aufteilung vervielfacht also die Last. |
| `show_presentation_on_join` | `true` | Ob der Präsentationsbereich beim Beitritt eines Teilnehmers geöffnet ist. Der Foliensatz wird immer geladen, da das Whiteboard eine Fläche braucht. `false` minimiert nur den Bereich. |
| `enable_audio_captions` | `false` | Live-Untertitel. Siehe unten. |
| `audio_captions_language` | `browserLanguage` | `browserLanguage`, `de-DE`, `en-US`, `es-ES`, `fr-FR`, `hi-IN`, `it-IT`, `ja-JP`, `pt-BR`, `ru-RU` oder `zh-CN`. |
| `learning_dashboard_max_age_days` | `0` | Wie lange ein Dashboard nach der Konferenz lesbar bleibt. `0` behält es für immer, sonst 1 bis 180 Tage. Upstream löscht es 2 Minuten nach der Konferenz, über einen Timer, der bei einem Neustart verloren geht. Stattdessen wendet der Wartungsauftrag diesen Wert an. |

### Live-Untertitel

Die Spracherkennung läuft im Browser der sprechenden Person, der Knoten wird also nicht
zusätzlich belastet. Der Ton geht an den Browserhersteller: Google bei Chrome und Edge, Apple
bei Safari. Firefox und mobile Browser erzeugen nichts.

Sobald die Funktion eingeschaltet ist, wird jeder Teilnehmer transkribiert, sobald er sein
Mikrofon aktiviert, und niemand kann sich dem entziehen. Das ist Absicht: Barrierefreiheit darf
nicht von der Zustimmung jedes Sprechenden abhängen. Informieren Sie die Teilnehmer. Die
Lesenden schalten die Untertitel mit der Schaltfläche CC ein, einmal pro Beitritt. Diese
Schaltfläche steuert nur ihre eigene Anzeige.

`browserLanguage` folgt dem Browser jedes Teilnehmers, was zu einem gemischten Publikum passt.
Eine feste Sprache ist berechenbarer, wenn alle dieselbe sprechen. Der Browser erkennt die
gesprochene Sprache nicht: ein Browser, der auf eine andere als die gesprochene Sprache
eingestellt ist, transkribiert Unsinn.

## Erste Anmeldung

Greenlight migriert seine Datenbank beim Start, befüllt sie aber nie mit Startdaten, eine
frische Instanz hätte also keinen Administrator. Das Modul erstellt ein Bootstrap-Konto, sobald
Greenlight bereit ist:

| | |
| --- | --- |
| E-Mail | `admin@nethserver.org` |
| Passwort | `Nethesis,1234` |

Dieses Passwort wird mit dem Modul ausgeliefert, jeder kennt es also. Melden Sie sich an,
erstellen Sie Ihr eigenes Konto, geben Sie ihm die Rolle Administrator und ändern oder löschen
Sie dann das Bootstrap-Konto. Das Modul prüft das Passwort bei jedem `get-configuration`, und
die Seite Einstellungen warnt, bis es geändert ist.

Das Konto wird nur erstellt, wenn die Instanz überhaupt keinen Administrator hat. Sobald Sie
einen eigenen haben, bringt das Löschen es nicht zurück.

Das Modul ändert die Registrierungseinstellungen von Greenlight nicht. Greenlight 3.9 startet
mit Offene Registrierung: jeder, der die Website erreicht, kann ein Konto erstellen. Um dies
einzuschränken, öffnen Sie Administration > Grundeinstellungen > Registrierung und wählen Sie
Per Einladung teilnehmen oder Zulassen/Ablehnen, oder legen Sie die erlaubten E-Mail-Domains
fest.

### E-Mails von Greenlight

Greenlight sendet seine E-Mails, etwa die Registrierungsbestätigungen, über den Smarthost des
Clusters. Der Absender ist `no-reply@<host>`. Ohne Smarthost kann ein neuer Benutzer die
Registrierung nicht abschließen. Eine Änderung des Smarthosts startet nur Greenlight neu, es
wird also keine Konferenz beendet.

## STUN und TURN

```mermaid
flowchart LR
    A["Browser<br/>UDP open"] -- "UDP, LiveKit range" --> S["livekit"]
    B["Browser<br/>UDP blocked"] -- "TCP or UDP 3478" --> E["eturnal<br/>on the node"]
    E -- "UDP relay range" --> S
    C["Browser<br/>only TCP 443 open"] -- "TURNS 443" --> X["extra TURN server<br/>on another host"]
    X --> S
```

**Die Medien brauchen keines von beiden.** LiveKit teilt die öffentliche Adresse des Knotens
mit, sodass der Browser direkt dorthin sendet. Es gibt keine STUN-Einstellung: der integrierte
TURN-Server beantwortet STUN, wenn er läuft.

**TURN ist für blockiertes UDP da.** Ein Client, dessen Firewall ausgehendes UDP blockiert,
kann LiveKit nicht erreichen. TURN leitet seine Medien über einen Port weiter, den er erreichen
kann.

**Der integrierte Server.** `turn_enabled` betreibt [eturnal](https://eturnal.net) im
Host-Netzwerk, auf TCP und UDP 3478. BigBlueButton gibt jedem Client einen STUN-Eintrag und
zwei TURN-Einträge, einen pro Transportprotokoll, für den Hostnamen der Website. Audio, Video
und Bildschirmfreigabe nutzen alle diesen Port. eturnal leitet von einer IPv4-Adresse weiter,
die dem Knoten gehört, hinter NAT muss also `private_address` gesetzt sein, sonst wird das
Einschalten von TURN abgelehnt. Es leitet nur an die Adressen weiter, die LiveKit mitteilt, der
Rest des LAN bleibt also unerreichbar. eturnal filtert nach Adresse, nicht nach Port: ein
Teilnehmer kann jeden UDP-Dienst auf diesen Adressen erreichen, wie bei der
coturn-Konfiguration, die BigBlueButton dokumentiert. Sein gemeinsames Geheimnis wird bei der
Installation erzeugt und verlässt den Knoten nie.

Das Relay selbst belegt die **letzten 1024 UDP-Ports** der Zuteilung des Moduls, nach den 8192,
die LiveKit hält. Sie sind auf dem Host gebunden und bewusst nicht in der Firewall freigegeben:
ein Client spricht immer nur mit 3478, und das Relay erreicht LiveKit, ohne den Knoten zu
verlassen. Leiten Sie sie auf einem Router nicht weiter.

Ein Client, der überhaupt kein UDP senden kann, hat keinen anderen Zugang. LiveKit ist ohne
ICE-TCP-Port und ohne TCP-Fallback konfiguriert, TURN, integriert oder extern, ist also für
diese Netzwerke der einzige Weg.

Der Port ist fest und liegt außerhalb des NS8-Allokators. Das Einschalten des Servers schlägt
fehl, wenn ein anderer Dienst den Port belegt. Belegt ihn später ein Dienst, zeigt die Seite
Status dies an, und die anderen Einstellungen lassen sich weiterhin speichern. Eine
Wiederherstellung, ein Klon oder ein Verschieben lässt TURN eingeschaltet: leiten Sie auf dem
Router 3478 an den neuen Knoten. TURN wird nur ausgeschaltet, wenn der Knoten keine
IPv4-Adresse hat, von der aus er weiterleiten kann.

**Der zusätzliche TURN-Server ist das letzte Mittel.** Manche Netzwerke blockieren alles außer
TCP 443. Nur TURNS auf 443 kommt durch, und Traefik belegt 443 hier bereits. Der Server muss
also auf einem anderen Host liegen oder von einem Anbieter kommen. Die Medien laufen dann über
TCP und TLS, und die Qualität kann sinken. Setzen Sie `turn_ext_server`, zum Beispiel
`turns:turn.example.org:443?transport=tcp`. Eine Möglichkeit ist HAProxy auf Ihrer Firewall,
der TLS beendet und an TCP 3478 dieses Knotens weiterleitet, mit dem integrierten Geheimnis,
das als `TURN_SECRET` in `state/passwords.env` gespeichert ist.

**Der zusätzliche TURN-Server braucht sein Geheimnis.** BigBlueButton unterstützt nur einen
Authentifizierungsmodus: `TurnServer.generatePasswordFor()` signiert kurzlebige Zugangsdaten
mit `HMAC-SHA1(expiry:userId, secret)`, und der TURN-Server berechnet sie erneut aus seinem
eigenen `static-auth-secret`. Setzen Sie `turn_ext_secret` auf diesen Wert, sonst wird jede
Zuteilung abgelehnt. Einen Modus mit Benutzername und Passwort gibt es nicht.

**Testen Sie ihn** mit der Seite
[Trickle ICE](https://webrtc.github.io/samples/src/content/peerconnection/trickle-ice/), aus
einem Browser, der den Knoten erreichen kann. Der Browser erledigt die Arbeit, ein nur im LAN
gültiger Name ist also in Ordnung. Erzeugen Sie auf dem Knoten Zugangsdaten, die eine Stunde
gelten:

```sh
runagent -m bigbluebutton1 python3 -c 'import base64,hmac,hashlib,time,agent; s=agent.read_envfile("passwords.env")["TURN_SECRET"]; u=f"{int(time.time())+3600}:test"; print(u, base64.b64encode(hmac.new(s.encode(),u.encode(),hashlib.sha1).digest()).decode())'
```

Entfernen Sie den Standardserver, fügen Sie `turn:<host>:3478?transport=udp` mit diesem
Benutzernamen und Passwort hinzu, haken Sie *relay* an und starten Sie das Sammeln der
Kandidaten. Ein Kandidat vom Typ `relay` bedeutet, dass TURN funktioniert. Ein `srflx` bei
angehaktem *all* bedeutet, dass STUN funktioniert. Wiederholen Sie dies mit `?transport=tcp`.
Ein falsches Passwort darf keinen Kandidaten `relay` liefern. In einer Konferenz zeigt
`chrome://webrtc-internals` `candidateType=relay` auf dem aktiven Paar, wenn der Client über
TURN gegangen ist.

Um einen STUN-Endpunkt aus einer Shell zu testen, verwenden Sie `stunclient` aus dem Paket
`stuntman-client`:

```sh
stunclient --mode full --localport 30000 turn.example.org 3478
```

Upstream-Referenz:
[TURN server configuration](https://docs.bigbluebutton.org/administration/turn-server/), die
coturn-Konfiguration, die dieses Modul durch eturnal ersetzt.

## Aufzeichnungen

Mit `enable_recording` laufen die Container recordings und recorder. Eine Aufzeichnung wird
nach der Konferenz verarbeitet und dann als Web-Player veröffentlicht. Ein MP4-Format gibt es
nicht.

Die Seite Aufzeichnungen listet sie auf, oder:

```sh
api-cli run module/bigbluebutton1/list-recordings
```

Löschen Sie eine Aufzeichnung auf dieser Seite. Zuerst wird der Eintrag in Greenlight entfernt,
dann die Dateien über `bbb-record`. Die Liste öffnet nie `events.xml`, wo die Namen der
Teilnehmer stehen: sie zeigt nur den Eigentümer des Raums.

## Eigene Standardpräsentation

Jeder Raum erhält `default.pdf` als erste Folie. Das Modul liefert eine mit. Legen Sie Ihre
unter genau diesem Namen in `state/custom/` ab, um sie stattdessen zu verwenden. Als `root` auf
dem Knoten:

```sh
cp yours.pdf /home/bigbluebutton1/.config/state/custom/default.pdf
chown -R bigbluebutton1:bigbluebutton1 /home/bigbluebutton1/.config/state/custom/
```

Das `chown` ist wichtig. Kann der Modulbenutzer die Datei nicht lesen, fällt die Präsentation
auf die mitgelieferte zurück, mit einer Warnung im Journal, und das Backup überspringt die
Datei: restic läuft ebenfalls als Modulbenutzer.

Starten Sie dann das Modul neu:

```sh
runagent -m bigbluebutton1 systemctl --user restart bigbluebutton
```

> **Warnung:** Dies beendet jede laufende Konferenz. Die Verbindung der Teilnehmer wird ohne
> Vorankündigung getrennt. Wählen Sie einen ruhigen Zeitpunkt.

Nur danach erstellte Konferenzen verwenden die neue Datei. Eine Datei, die kein PDF ist, wird
mit einer Warnung in `journalctl --user -u bigbluebutton` abgelehnt, und die mitgelieferte
bleibt in Gebrauch. Löschen Sie `state/custom/default.pdf` und starten Sie erneut neu, um zu
ihr zurückzukehren. Die Datei wird gesichert.

Das Bearbeiten von `state/overrides/default.pdf` funktioniert nicht: dieses Verzeichnis wird
bei jedem Start neu erzeugt. Das Erzeugen warnt, wenn es eine von Hand geänderte Datei
überschreibt.

Ein Raum, dessen Eigentümer in Greenlight eine Präsentation angehängt hat, erhält diese Datei
*anstelle von* `default.pdf`. Entfernen Sie die Präsentation des Raums, um wieder `default.pdf`
zu erhalten.

## Die Konfiguration lesen

```sh
api-cli run module/bigbluebutton1/get-configuration
```

Der Befehl gibt auch schreibgeschützte Felder zurück:

- `livekit_port_range`: der UDP-Bereich, der aus dem Internet weitergeleitet werden muss.
- `certificate_matches_host`: `false`, wenn Traefik ein Zertifikat für einen anderen Namen
  ausliefert.
- `turn_status`: `disabled`, `running`, `stopped` oder `port_in_use`, Letzteres, wenn ein
  anderer Dienst 3478 belegt.
- `turn_ext_secret_set`: ob für den zusätzlichen TURN-Server ein Geheimnis gespeichert ist.
- `default_admin_password_in_use`: ob das Bootstrap-Passwort noch funktioniert.

## Backup, Wiederherstellung, Klonen und Verschieben

Das Backup enthält das Volume der Aufzeichnungen, die Greenlight-Datenbank, die Datenbank der
geteilten Notizen, die Rohausgabe des Recorders, die Greenlight-Uploads, die Geheimnisse und
die eigene Standardpräsentation. Redis, die temporären Volumes je Konferenz und die beiden
GraphQL-Datenbanken, die BigBlueButton bei jedem Start neu aufbaut, sind nicht enthalten.

**Bei einer Wiederherstellung gehen jede laufende Konferenz und die Aufzeichnungen verloren,
die noch auf ihre Verarbeitung warten.** Die Rohmedien bleiben erhalten, der Auftrag, der sie
verarbeiten würde, jedoch nicht.

Eine Wiederherstellung, ein Klon oder ein Verschieben ergibt eine exakte Kopie: gleicher
Hostname, gleiche Konten und Einstellungen, nur Let's Encrypt ist aus. Der Hostname wird nicht
abgelehnt, auch solange die Quelle ihn noch verwendet. Die Kopie erhält neue Ports. Lassen Sie
DNS und Router auf den neuen Knoten zeigen, leiten Sie den neuen LiveKit-Bereich weiter und
schalten Sie dann Let's Encrypt in den Einstellungen ein. Das TURN-Geheimnis bleibt erhalten.
Weichen die Adressen des Knotens von den gespeicherten ab, teilt das Modul die erkannten mit
und warnt: prüfen Sie sie in den Einstellungen.

Das Klonen oder Verschieben von einem Rocky-Linux-Knoten auf einen Debian-Knoten schlägt in NS8
core 3.22.0 im letzten Schritt fehl, bei jeder Anwendung, obwohl die Anwendung weiterläuft.
Siehe [NethServer/dev#8232](https://github.com/NethServer/dev/issues/8232).

## Update

```sh
api-cli run update-module --data '{"module_url":"ghcr.io/stephdl/bigbluebutton:latest","instances":["bigbluebutton1"],"force":true}'
```

Das Update startet alle Dienste neu und beendet damit die laufenden Konferenzen. Es ergänzt die
Geheimnisse, die einer älteren Instanz fehlen, fordert vom Knoten den LiveKit-Signalisierungsport
an, berechnet die Portaufteilung neu und entfernt die Container der Dienste, die BigBlueButton
4.0 gestrichen hat.

Der öffentliche UDP-Bereich wächst auf 8192 Ports, da LiveKit die Ports übernimmt, die früher
FreeSWITCH belegt hat. Die Firewall des Knotens wird angepasst, aber ein Router, der den alten
Bereich weiterleitet, muss aktualisiert werden: der neue ist größer. Die Einstellungen zeigen
ihn an.

Aktualisieren Sie die BigBlueButton-Images gemeinsam als Satz. Upstream unterstützt das Mischen
von Versionen nicht, und die festgelegten Tags in `build-images.sh` stammen aus einem einzigen
Stand von `bigbluebutton/docker`.

## Deinstallation

```sh
remove-module --no-preserve bigbluebutton1
```

## Fehlerbehebung

Teilnehmer treten bei, haben aber weder Ton noch Bild: der LiveKit-Bereich ist nicht
erreichbar. Prüfen Sie die Weiterleitung am Router und `public_address`. Setzen Sie für das LAN
`private_address`.

Immer noch keine Medien, und die mitgeteilte Adresse liegt auf einem Tunnel: LiveKit wird
angewiesen, `wg0`, `docker0`, `podman0` und `cni-podman0` zu ignorieren. `wg0` trägt das
Cluster-Mesh, das kein Teilnehmer erreichen kann, und es anzubieten führte nur dazu, dass jeder
entfernte Client auf den Timeout dieses Kandidaten wartete. Ein Knoten, dessen Medienadresse
auf einer dieser Schnittstellen liegt, teilt nichts mit. Eine VPN-Schnittstelle steht bewusst
nicht in dieser Liste, sodass ein Mitarbeiter im Homeoffice, der den Knoten über eine solche
erreicht, weiterhin Medien erhält.

Die geteilten Notizen öffnen sich nicht: `journalctl --user -u bbb-shared-notes-server-app`.
Der Container legt die Rolle und die Datenbank `blocknote_app` bei jedem Start neu an. Die
übliche Ursache ist daher ein Postgres, das noch nicht bereit ist. Dann muss die Unit nur neu
gestartet werden, sobald die Datenbank läuft.

Teilnehmer sehen eine Warnseite und haben kein Mikrofon: das Zertifikat passt nicht zum
Hostnamen. Die Einstellungen zeigen dies an.

Zeigen Sie die Umgebung des Moduls mit den Portbereichen an:

```sh
runagent -m bigbluebutton1 env | grep -E 'PORT|IP'
```

Wechseln Sie zum Modulbenutzer:

```sh
runagent -m bigbluebutton1
podman ps
```

Die Geheimnisse stehen nicht in der Umgebung. Sie liegen in `state/passwords.env`, Modus 0600,
weil die Modulumgebung im Klartext in Redis gespeichert wird, wo jedes Modul des Knotens sie
lesen kann.

Lesen Sie, was LiveKit gerade tut:

```sh
runagent -m bigbluebutton1 podman logs livekit
```

Prüfen Sie, dass LiveKit seinen Signalisierungsport hält, und während einer Konferenz seine
UDP-Ports. Suchen Sie nach dem Prozess, nicht nach einem Portbereich:

```sh
ss -ltnp | grep livekit
ss -uanp | grep livekit
```

Wenn keine Konferenz läuft, ist kein UDP-Socket zu erwarten: die Ports werden pro Stream
gebunden und freigegeben, wenn er endet.

Der Wartungsauftrag läuft 15 Minuten nach dem Boot und dann alle 30 Minuten. Der Timer ist
`Persistent=true`, ein Lauf, der verpasst wurde, während der Knoten aus war, wird also beim
nächsten Boot nachgeholt:

```sh
systemctl --user status bigbluebutton-periodic.timer
journalctl --user -u bigbluebutton-periodic.service
```

Er erledigt vier Dinge, ohne `set -e`, sodass ein Fehler den Rest nicht anhält.

Er prüft, ob noch ein Administratorkonto existiert, und legt andernfalls das Bootstrap-Konto
neu an.

Er löscht Verzeichnisse mit Präsentations-Uploads, die älter als **5 Tage** sind. Diese Zahl
ist in `bin/bigbluebutton-periodic` fest eingetragen, sie ist keine Einstellung, und keine
Seite zeigt sie an. In Räume hochgeladene Präsentationen sind nach fünf Tagen weg, egal was Sie
konfigurieren.

Er löscht Lernanalyse-Dashboards, die älter als `learning_dashboard_max_age_days` sind.

Er löscht Aufzeichnungen, die älter als `recording_max_age_days` sind, veröffentlichte ebenso
wie rohe. Der Eintrag in Greenlight wird zuerst entfernt. Schlägt das fehl, bleiben die Dateien
erhalten, sodass eine Aufzeichnung nie von der Festplatte verschwindet, während sie noch in der
Oberfläche aufgeführt ist.
