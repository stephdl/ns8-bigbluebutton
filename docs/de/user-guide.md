# Benutzerhandbuch

[English](../user-guide.md) · [Français](../fr/user-guide.md) · [Español](../es/user-guide.md) · [Italiano](../it/user-guide.md) · **Deutsch**

Dieses Handbuch ist für die Personen, die Konferenzen abhalten, und für die, die daran
teilnehmen. Ihr Administrator gibt Ihnen die Adresse, zum Beispiel `https://bbb.example.org/`.

Die Bildschirme stammen von [Greenlight](https://github.com/bigbluebutton/greenlight) 3.9 und
BigBlueButton 4.0. Die Bezeichnungen unten sind die deutschen dieser Version.

## Was Sie brauchen

Einen aktuellen Browser: Chrome, Edge, Firefox oder Safari, auf einem Computer oder einem
Telefon. Sie müssen nichts installieren.

Der Browser fragt beim Beitritt nach dem Mikrofon und der Kamera. Erlauben Sie beides. Wenn die
Seite davor eine Sicherheitswarnung anzeigt, informieren Sie Ihren Administrator: das
Zertifikat der Website ist falsch, und der Browser gibt weder Mikrofon noch Kamera frei.

Ein Headset liefert den besten Ton. Ohne Headset hören die anderen möglicherweise ein Echo von
sich selbst.

## Eine Konferenz abhalten

```mermaid
flowchart LR
    S["Sign in<br/>to Greenlight"] --> R["Create Room"]
    R --> L["Copy Join Link"]
    L -- "mail, chat" --> G["Guests"]
    R --> M["Start Meeting"]
    G -- "Join Meeting" --> M
```

1. Öffnen Sie die Adresse und melden Sie sich an. Wenn Sie kein Konto haben, registrieren Sie
   sich oder fragen Sie Ihren Administrator: die Registrierung neuer Konten kann geschlossen
   sein.
2. Klicken Sie auf **Raum erstellen** und geben Sie dem Raum einen Namen. Ein Raum bleibt
   dauerhaft bestehen: verwenden Sie ihn für jede Konferenz derselben Gruppe wieder.
3. Klicken Sie auf **Einladungslink kopieren** und senden Sie den Link an Ihre Gäste. Sie
   brauchen kein Konto.
4. Klicken Sie auf **Konferenz starten**. Gäste, die vor Ihnen ankommen, warten und treten bei,
   sobald Sie starten.

In den Raumeinstellungen können Sie einen **Zugangscode** verlangen, die Zustimmung der
Moderation vor dem Beitritt vorschreiben oder alle als Moderatoren beitreten lassen. Ihr
Administrator entscheidet, was davon Sie ändern dürfen.

Der Moderator, standardmäßig der Eigentümer des Raums, kann Teilnehmer stummschalten, eine
Präsentation teilen, Gruppenräume erstellen, eine Umfrage starten und aufzeichnen, wenn die
Konferenz es erlaubt.

## Einer Konferenz beitreten

1. Öffnen Sie den Link, den Sie erhalten haben.
2. Geben Sie Ihren Namen ein und den Zugangscode, falls der Raum einen hat.
3. Klicken Sie auf **Konferenz beitreten**.
4. Wählen Sie **Mit Mikrofon** und führen Sie dann den Echotest durch, oder **Nur zuhören**,
   wenn Sie nicht sprechen werden.
5. Starten Sie bei Bedarf Ihre Kamera mit der Kamera-Schaltfläche.

Wenn Sie nichts hören und die anderen Sie nicht hören, blockiert Ihr Netzwerk möglicherweise
die Medien. Versuchen Sie es mit einem anderen Netzwerk. Ihr Administrator kann für diesen Fall
einen Relay-Server einschalten.

## In der Konferenz

Der Chat, die geteilten Notizen, das Whiteboard, die Umfragen und die Bildschirmfreigabe
befinden sich im Konferenzfenster. Ihr Browser spielt einen kurzen Ton ab, wenn Ihr Mikrofon
stumm- oder wieder freigeschaltet wird. Sie können diesen Ton in Ihren eigenen Einstellungen
ausschalten, unter den drei Punkten oben rechts. Es gibt keine gesprochene Ansage und keine
Sprache auszuwählen: der Server spricht nicht mehr.

Was Sie in die geteilten Notizen schreiben, bleibt beim Raum. Es überdauert die Konferenz und
wird im Backup des Servers aufbewahrt, sodass Sie es bei der nächsten Sitzung wiederfinden.

Wenn Ihr Administrator sie eingeschaltet hat, zeigen Live-Untertitel, was gesagt wird. Klicken
Sie auf die Schaltfläche **CC**, um sie zu sehen. Sie werden vom Browser der sprechenden Person
erzeugt. Wer mit Firefox oder mit einem Telefon spricht, bekommt daher keine Untertitel. Der
Ton der Sprechenden wird dann an Google oder Apple gesendet, den Hersteller ihres Browsers.

Die Kameraqualität sinkt von selbst, wenn viele Personen beitreten. So bleibt die Konferenz
flüssig.

## Aufzeichnungen

Wenn der Raum aufzeichnet, kann Greenlight jeden Teilnehmer bitten, dies vor dem Beitritt zur
Kenntnis zu nehmen. Die Aufzeichnung wird nach dem Ende der Konferenz verarbeitet. Sie
erscheint dann in der Liste **Aufzeichnungen** des Raums, als Web-Player, nicht als Videodatei.

Ihr Administrator kann Aufzeichnungen nach einer festgelegten Anzahl von Tagen löschen.

## Lernanalyse-Dashboard

Wenn Ihr Administrator es eingeschaltet hat, kann der Moderator ein Lernanalyse-Dashboard
öffnen. Es zeigt für jeden Teilnehmer die Verbindungsdauer, die Redezeit, die Chatnachrichten,
die Emojis und die Antworten auf Umfragen. Jeder, der den Link hat, kann es lesen. Geben Sie
ihn daher mit Bedacht weiter.
