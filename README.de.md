# ns8-bigbluebutton

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · **Deutsch**

[BigBlueButton](https://bigbluebutton.org/) 4.0 für [NethServer 8](https://github.com/NethServer/ns8-core),
portiert aus dem Compose-Stack der Community
[bigbluebutton/docker](https://github.com/bigbluebutton/docker). Führen Sie Videokonferenzen
mit Audio, Kameras, Bildschirmfreigabe, Whiteboard, geteilten Notizen, Umfragen und
Aufzeichnungen aus dem Browser heraus durch.
[Greenlight](https://github.com/bigbluebutton/greenlight) ist das Frontend: die Benutzer melden
sich an, erstellen Räume und senden den Link an ihre Gäste.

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

Fünfzehn Container laufen rootless unter podman, mit dem integrierten TURN-Server sind es
sechzehn. Zwölf teilen sich einen Pod hinter Traefik. LiveKit, die SFU und der Recorder laufen
im Host-Netzwerk, weil Audio und Video kein Relay im Userspace durchlaufen dürfen.

## Sponsor

Die Portierung von BigBlueButton auf NethServer 8 wurde von
[Constance Associés](https://www.constance-associes.fr/) finanziert. Unser Dank gilt
Nicolas Braun, der die Arbeit gesponsert und darum gebeten hat, sie unter der
GPL-3.0-or-later zu veröffentlichen, statt sie privat zu halten, damit jeder sie ausführen,
studieren und verbessern kann.

## Dokumentation

- [Administratorhandbuch](docs/de/admin-guide.md): für den NS8-Administrator. Anforderungen und
  Dimensionierung, Installation, Einstellungen, erste Anmeldung, TURN, Aufzeichnungen,
  Standardpräsentation, Backup, Update, Fehlerbehebung.
- [Benutzerhandbuch](docs/de/user-guide.md): für Veranstalter und Teilnehmer von Konferenzen.
  Anmeldung, Räume, Beitritt aus dem Browser, Mikrofon und Kamera, Aufzeichnungen.
- [Architektur](docs/de/architecture.md): Container, Ports, der Pod und das Host-Netzwerk,
  Wartung, Backup, Unterschiede zum Upstream, Aktionen.
- [Diensttopologie](docs/service-topology.md) (auf Englisch): was jede systemd-Unit tut und in
  welcher Reihenfolge.
- [Paketierungsanalyse](docs/packaging-analysis.md) (auf Englisch): was die Portierung
  erforderte, mit Verweisen auf die Upstream-Quellen.
- [Umstieg auf BigBlueButton 4](docs/bbb4-migration.md) (auf Englisch): die Analyse hinter dem
  Wechsel zu 4.0.

## Schnellstart

Der Knoten braucht eine öffentliche IP-Adresse, die über UDP erreichbar ist, und einen
Hostnamen mit einem Zertifikat, dem die Browser vertrauen. Lesen Sie zuerst die Anforderungen
im Administratorhandbuch.

```sh
add-module ghcr.io/stephdl/bigbluebutton:latest 1
```

Die Ausgabe liefert den Namen der Instanz, zum Beispiel `bigbluebutton1`. Das Modul erkennt die
öffentliche Adresse und die LAN-Adresse des Knotens. Füllen Sie dann die Seite Einstellungen
aus: Hostname, Let's Encrypt, und prüfen Sie die Adressen.

Leiten Sie den in den Einstellungen angezeigten UDP-Bereich von LiveKit auf Ihrem Router an den
Knoten weiter. Ohne ihn treten die Teilnehmer bei, haben aber weder Ton noch Bild.

Öffnen Sie `https://<host>/` und melden Sie sich mit dem Bootstrap-Konto `admin@nethserver.org`
und dem Passwort `Nethesis,1234` an. Dieses Passwort ist öffentlich: erstellen Sie Ihren
eigenen Administrator und ändern oder löschen Sie dann dieses Konto.

## Bekannte Einschränkungen

- Eine Instanz pro Knoten. Sie belegt 9216 UDP-Ports und lastet die CPU lange vorher aus.
- Das Speichern der Einstellungen startet alle Dienste neu und beendet damit die laufenden
  Konferenzen.
- Auch eine Wiederherstellung, ein Klon oder ein Update beendet die laufenden Konferenzen. Bei
  einer Wiederherstellung gehen die Aufzeichnungen verloren, die noch auf ihre Verarbeitung
  warten.
- Aufzeichnungen gibt es nur für den Web-Player, nicht als MP4.
- Keine SIP-Einwahl, kein Collabora, keine Webhooks, kein Prometheus-Exporter.
- Eine Wiederherstellung, ein Klon oder ein Verschieben schaltet Let's Encrypt aus. Schalten
  Sie es wieder ein, sobald der DNS auf den neuen Knoten zeigt.

## Tests

Die Unit-Tests von `detect-addresses` und `render-overrides` brauchen nur podman. Sie laufen in
einem Container für Python 3.11 und 3.13, die Versionen des NS8 Core, und berühren keinen
Knoten:

```sh
tests/unit/run.sh
```

Die CI führt sie aus, bevor sie die Images baut.

Die Robot-Framework-Tests in [tests/](tests/) laufen auf einem NS8-Knoten. Sie installieren das
Modul, prüfen die Portbereiche, die Geheimnisse, LiveKit, die Untertitel, den TURN-Server, die
API mit einer echten Konferenz, Greenlight, die Zulassung eines Teilnehmers und den
Wartungstimer und entfernen dann das Modul.

Mit `-v SCENARIO:update` installieren sie zuerst das Release der stephdl-Forge, aktualisieren
es dann auf das zu testende Image und prüfen, dass der Zustand erhalten bleibt. Die CI führt
das Szenario `install` in einer virtuellen QEMU-Maschine mit 12 GB Arbeitsspeicher aus.

Der Runner liegt in `ns8-github-actions`, das sich alle Module teilen. Installieren Sie ihn
einmalig:

```sh
curl -o /tmp/run-ns8-tests https://raw.githubusercontent.com/NethServer/ns8-github-actions/v1/scripts/test-module.sh
install -m 0755 -Z /tmp/run-ns8-tests ~/.local/bin
```

Führen Sie dann aus diesem Verzeichnis aus:

```sh
run-ns8-tests <NODE_ADDR> ghcr.io/stephdl/bigbluebutton:latest
```

Fügen Sie `RUN_UI_TESTS=true` hinzu, um auch die mit `ui` markierten Fälle auszuführen, die die
Modulseiten von cluster-admin in `tests/outputs/browser/screenshot/` aufnehmen.

## Übersetzungen

Die Oberfläche ist ins Englische, Französische, Italienische, Deutsche, Spanische,
Portugiesische, brasilianische Portugiesisch und Baskische übersetzt, in
`ui/public/i18n/<lang>/translation.json`. Diese README und die Seiten in `docs/` sind ins
Französische, Spanische, Italienische und Deutsche übersetzt, in `README.<lang>.md` und
`docs/<lang>/`. Die Diensttopologie, die Paketierungsanalyse und die Seite zu BigBlueButton 4
bleiben auf Englisch.
