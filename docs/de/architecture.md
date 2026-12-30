# Architektur

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · **Deutsch**

Wie ns8-bigbluebutton intern funktioniert. Zur täglichen Nutzung des Moduls siehe das
[Administratorhandbuch](admin-guide.md). Was jede systemd-Unit tut und in welcher Reihenfolge,
steht in der [Diensttopologie](../service-topology.md) (auf Englisch). Die Überlegungen hinter den
Entscheidungen zur Portierung und zu rootless stehen in der
[Paketierungsanalyse](../packaging-analysis.md) (auf Englisch).

## Netzwerk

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

Der Pod veröffentlicht zwei Ports auf dem Loopback des Knotens: nginx, hinter Traefik, und
Redis, für die Container im Host-Netzwerk. Nichts im Pod ist von außen erreichbar.

Innerhalb des Pods wird jeder Peer über `--add-host` zu `127.0.0.1` aufgelöst. BigBlueButton
ist ein Produkt für einen einzelnen Host: die Adressierung `10.7.7.x` von
`bigbluebutton/docker` existiert nur, um zu Compose zu passen. Keine zwei der zwölf Dienste
kollidieren auf einem Port, daher wurde nichts umnummeriert. Der Pod erreicht `livekit` und
`webrtc-sfu` über `10.0.2.2`, den Loopback des Knotens aus Sicht von slirp4netns.

LiveKit, die SFU und der Recorder laufen im Host-Netzwerk. LiveKit überträgt den Ton, die
Kameras und die Bildschirmfreigabe. Innerhalb des Pods würde jedes Medienpaket durch
rootlessport im Userspace laufen.

## Komponenten

| | Container |
| --- | --- |
| **Pod** | postgres, redis, bbb-web, nginx, greenlight, bbb-shared-notes-server, bbb-export-annotations, apps-akka, bbb-graphql-server, bbb-graphql-actions, bbb-graphql-middleware, recordings |
| **Host-Netzwerk** | livekit, webrtc-sfu, bbb-webrtc-recorder, eturnal, wenn TURN eingeschaltet ist |

Die Images stammen aus `bigbluebutton/docker` mit BigBlueButton 4.0.3, mit LiveKit 1.13.11,
Greenlight 3.9.4, PostgreSQL 16, Redis 8 und eturnal 1.12.3. Sie sind in `build-images.sh`
festgelegt.

`recordings` und `bbb-webrtc-recorder` laufen nur mit `enable_recording`. `eturnal` läuft nur
mit `turn_enabled`. Andernfalls stoppt und deaktiviert `configure-module` sie.

## Ports

| | Bereich | Erreichbar aus |
| --- | --- | --- |
| LiveKit RTC | 8192 UDP, zugeteilt | dem Internet |
| eturnal-Relay | 1024 UDP, zugeteilt | nur vom Knoten |
| TURN und STUN | 3478 TCP und UDP, fest, nur wenn eingeschaltet | dem Internet |
| nginx, Redis | 2 TCP, zugeteilt | dem Loopback des Knotens |
| LiveKit-Signalisierung | 1 TCP, zugeteilt | nur vom Knoten |

```mermaid
flowchart LR
    A["9216 UDP ports<br/>from the core"] --> M["first 8192<br/>LiveKit, public"]
    A --> T["last 1024<br/>eturnal relay"]
```

`bin/apply-port-layout` teilt eine UDP-Zuteilung in zwei Bereiche. Es läuft beim Erstellen, bei
jeder Konfiguration und beim Update, sodass eine Wiederherstellung oder ein Klon auf einem
anderen Knoten nie die Nummern des alten Knotens wiederverwendet. Der Relay-Bereich wird davon
abgetrennt, statt bei Bedarf zugeteilt zu werden: der Core kann alle UDP-Ports eines Moduls nur
auf einmal freigeben. Der LiveKit-Upstream-Standard 16384-32768 wird nicht verwendet: er
überschneidet sich mit dem Bereich 20000-45000 des NS8-Allokators.

Der LiveKit-Signalisierungsport ist der dritte TCP-Port. LiveKit bindet ihn selbst im
Host-Namensraum, und das nginx des Pods leitet `/livekit/` über `10.0.2.2` an ihn weiter.

Die Firewall des Knotens öffnet den LiveKit-Bereich, und TCP und UDP 3478, wenn TURN
eingeschaltet ist. Sonst nichts.

## Einstellungen und Geheimnisse

`configure-module` schreibt die Einstellungen in die Modulumgebung. `bin/render-overrides`
erzeugt dann die Konfigurationsdateien der Container in `state/overrides/`, und jeder Dienst
startet neu.

Die Geheimnisse liegen in `state/passwords.env`, Modus 0600, nie in der Umgebung: die Umgebung
wird im Klartext in Redis gespeichert, wo jedes Modul des Knotens sie lesen kann.
`generate-secrets` erzeugt bei der Installation sieben davon: `SHARED_SECRET`,
`POSTGRES_PASSWORD`, `HASURA_GRAPHQL_ADMIN_SECRET`, `RAILS_SECRET`, `TURN_SECRET` und seit 4.0
`LIVEKIT_SECRET` und `PAGE_TOKEN_SECRET`. Das Update und die Wiederherstellung ergänzen
diejenigen, die einer älteren Instanz fehlen, und das Update löscht die drei, die von 3.x
übrig geblieben sind. `TURN_EXT_SECRET` ist die Ausnahme: es kommt aus dem Formular der
Einstellungen, nicht aus dem Generator.

Ein Geheimnis in einem podman-Argument würde in `ps` und in `systemctl show` sichtbar, daher
schreibt `render-overrides` stattdessen vier weitere Dateien, jede mit Modus 0600. Keine davon
wird gesichert, da sie bei jeder Konfiguration neu erzeugt werden: `state/eturnal.env`,
`state/overrides/greenlight.env`, `state/overrides/bbb-webrtc-recorder.env` und
`state/overrides/livekit.yaml`.

`render-overrides` stellt außerdem das interne Zertifikat aus. Mehrere Container rufen die
Website über ihren öffentlichen Namen auf und prüfen, was antwortet, daher liefert der Pod auf
seinem eigenen Port 443 ein selbstsigniertes Zertifikat für `TRAEFIK_HOST` aus. Es wird nur neu
ausgestellt, wenn der Hostname nicht mehr passt, weshalb eine Umbenennung erst nach einem
Neustart wirksam ist. Traefik kann es nicht liefern: `upload-certificate` lehnt ein
selbstsigniertes ab, sofern nicht der ganze Knoten auf die Prüfung im Modus selfsign
umgestellt wird, was nicht Sache dieses Moduls ist.

Greenlight erhält seine SMTP-Einstellungen von `bin/discover-smarthost`, bei jedem Start von
`greenlight-app`. Das Ereignis `smarthost-changed` startet nur Greenlight neu.

## Wartung

`bigbluebutton-periodic.timer` läuft 15 Minuten nach dem Boot und dann alle 30 Minuten. Er
ersetzt den Container `periodic` des Upstreams. Der Reihe nach:

1. legt er den Bootstrap-Administrator an, falls die Datenbank beim Start von Greenlight nicht
   bereit war,
2. löscht er Verzeichnisse mit Präsentations-Uploads, die älter als 5 Tage sind,
3. löscht er Lernanalyse-Dashboards, die älter als `learning_dashboard_max_age_days` sind, außer der
   Wert ist `0`,
4. löscht er Aufzeichnungen, die älter als `recording_max_age_days` sind, wenn die Aufzeichnung
   eingeschaltet ist und die Aufbewahrung nicht `0` ist.

Ein fehlschlagender Auftrag hält die anderen nicht an.

## Backup und Wiederherstellung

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

`module-dump-state` erstellt vor dem Backup Dumps der Greenlight-Datenbank und von
`blocknote_app`, den geteilten Notizen. Die beiden GraphQL-Datenbanken werden ausgelassen:
`bbb-graphql-server` löscht `bbb_graphql` bei jedem Start, legt sie neu an und wendet die
Metadaten von `hasura_app` aus dem Image an.

`restore-module` kopiert die Einstellungen zurück, lädt die Dumps in einen temporären
PostgreSQL-Container, ergänzt die fehlenden Geheimnisse und führt dann `configure-module` mit
den Einstellungen der Quelle und ausgeschaltetem Let's Encrypt aus. Der Hostname wird
akzeptiert, auch solange die Quelle ihn noch verwendet: `configure-module` prüft nur einen
neuen. TURN wird nur ausgeschaltet, wenn der Knoten keine Adresse hat, von der aus er
weiterleiten kann. Eine Instanz, die nie konfiguriert wurde, bleibt unkonfiguriert. Ein vor 4.0
erstelltes Backup enthält keinen Dump der Notizen, und die Wiederherstellung überspringt ihn.
Weichen die erkannten Adressen des neuen Knotens von den gespeicherten ab, teilt sie die
erkannten mit.
`clone-module` führt dieselben letzten Schritte aus. Es lädt keinen Dump: der Core kopiert die
Volumes, einschließlich der Datenbank.

## Update

`update-module.d` läuft in dieser Reihenfolge:

| Schritt | Aufgabe |
| --- | --- |
| `05secrets` | ergänzt die Geheimnisse, die einer älteren Instanz fehlen, und entfernt die veralteten |
| `08livekit-port` | fordert vom Knoten den dritten TCP-Port an, für Instanzen, die vor LiveKit installiert wurden |
| `10port-layout` | berechnet die Portaufteilung neu, für Instanzen ohne Relay-Bereich |
| `15cleanup` | stoppt und deaktiviert die Units, die BigBlueButton 4.0 gestrichen hat, setzt ihren Fehlerzustand zurück, entfernt ihre Container, löscht ihre Umgebungsvariablen und entfernt die verwaisten Etherpad-Schlüssel aus Redis. Die Volumes `mediasoup` und `freeswitch-sounds` bleiben für den Administrator erhalten |
| `20restart` | versucht jede Unit neu zu starten, da systemd einen Neustart nicht kaskadiert, und aktiviert und startet zusätzlich `livekit` und `bbb-shared-notes-server-app`, die in 4.0 neu sind und sonst übersprungen würden |

## Unterschiede zum Upstream

Die Portierung ist keine direkte Übersetzung von `bigbluebutton/docker`:

- **coturn ist durch eturnal ersetzt, standardmäßig aus.** Die Upstream-Vorlage trägt
  `turns:${DOMAIN}:443` fest ein, was mit Traefik kollidiert, und erzeugt immer die Bean
  `turn0`. Hier existieren die Beans nur, solange `turn_enabled` true ist.
- **Keine STUN-Einstellung.** `sample.env` liefert einen öffentlichen STUN-Server eines
  Drittanbieters mit, der die IP-Adresse jedes Teilnehmers erhalten würde. Hier teilt LiveKit
  seine eigene Adresse mit, und der integrierte TURN-Server beantwortet STUN.
- **Greenlight ist das Frontend**, im Wurzelpfad der Website, mit einem
  Bootstrap-Administrator. Die BigBlueButton-API bleibt für ein anderes Frontend verfügbar.
- **haproxy ist durch Traefik ersetzt**, und `periodic` durch einen systemd-Timer.
- **Collabora, Webhooks und der Prometheus-Exporter sind nicht enthalten.**
- **Die SIP-Einwahl ist aus.** Upstream hält sie hinter `ENABLE_SIP_DIALIN`, mit FreeSWITCH und
  `livekit-sip`. Keines der beiden Images wird hier ausgeliefert, daher wird Port 5060 nie
  gebunden und kollidiert nicht mit ns8-nethvoice-proxy auf demselben Knoten.
- **Aufzeichnungen gibt es nur für den Web-Player, nicht als MP4.** Das Format `video` ist im
  Upstream-Image recordings nicht eingebaut.
- **Das Lernanalyse-Dashboard bekommt seine Daten ausgeliefert.** Das Upstream-nginx leitet
  `/learning-analytics-dashboard/` nur auf die Anwendung, während `bbb-web` das JSON jeder
  Konferenz nach `/var/bigbluebutton/learning-dashboard` schreibt. Nichts lieferte es aus,
  sodass das Dashboard nach dem Ende der Konferenz leer geöffnet wurde. Dieses Modul ergänzt
  die fehlende Location.

## Aktionen

| Aktion | Aufgabe |
| --- | --- |
| `create-module` | TCP-Ports, Adresserkennung, Geheimnisse, Portaufteilung und Firewall |
| `configure-module` | validiert, setzt die Route, die Umgebung, TURN, erzeugt die Overrides, startet jeden Dienst neu |
| `get-configuration` | liest die Einstellungen, den Portbereich, den Zustand von Zertifikat und TURN, den Zustand des Bootstrap-Passworts |
| `detect-addresses` | erkennt die öffentliche Adresse und die LAN-Adresse erneut |
| `list-recordings`, `delete-recording` | veröffentlichte Aufzeichnungen mit ihrem Greenlight-Eigentümer, Löschen auf beiden Seiten |
| `list-learning-dashboards`, `delete-learning-dashboard` | noch auf der Festplatte vorhandene Dashboards |
| `clone-module`, `restore-module` | Kopie und Wiederherstellung |
| `destroy-module` | entfernt die Firewall-Regeln |
