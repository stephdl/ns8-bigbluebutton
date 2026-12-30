# User guide

**English** · [Français](fr/user-guide.md) · [Español](es/user-guide.md) · [Italiano](it/user-guide.md) · [Deutsch](de/user-guide.md)

This guide is for the people who hold meetings and the people who join them. Your administrator
gives you the address, like `https://bbb.example.org/`.

The screens come from [Greenlight](https://github.com/bigbluebutton/greenlight) 3.9 and
BigBlueButton 4.0. The labels below are the English ones of that version.

## What you need

A recent browser: Chrome, Edge, Firefox or Safari, on a computer or a phone. Nothing to install.

The browser asks for the microphone and the camera when you join. Allow them. If the page shows
a security warning before that, tell your administrator: the site certificate is wrong, and the
browser will not give the microphone or the camera.

A headset gives the best sound. Without one, the others may hear an echo of themselves.

## Hold a meeting

```mermaid
flowchart LR
    S["Sign in<br/>to Greenlight"] --> R["Create Room"]
    R --> L["Copy Join Link"]
    L -- "mail, chat" --> G["Guests"]
    R --> M["Start Meeting"]
    G -- "Join Meeting" --> M
```

1. Open the address and sign in. If you have no account, sign up, or ask your administrator: it
   may be closed to new accounts.
2. Click **Create Room**, and give it a name. A room is permanent: reuse it for every meeting of
   the same group.
3. Click **Copy Join Link**, and send it to your guests. They need no account.
4. Click **Start Meeting**. Guests who arrive before you wait, and join as soon as you start.

In the room settings, you can ask for an **Access Code**, require moderator approval before
joining, or let everyone join as moderator. Your administrator decides which of these you may
change.

The moderator, by default the room owner, can mute participants, share a presentation, create
breakout rooms, start a poll, and record when the meeting allows it.

## Join a meeting

1. Open the link you received.
2. Type your name, and the access code if the room has one.
3. Click **Join Meeting**.
4. Choose **Microphone**, then run the echo test, or **Listen only** if you will not speak.
5. Start your camera with the camera button, if you want.

If you hear nothing and the others do not hear you, your network may block the media. Try
another network. Your administrator can turn on a relay server for this case.

## In the meeting

The chat, the shared notes, the whiteboard, the polls and the screen sharing are in the meeting
window. Your browser plays a short tone when your microphone is cut or reopened. You can turn
that tone off in your own settings, under the three dots at the top right. There is no spoken
announcement and no language to pick: the server no longer speaks.

What you write in the shared notes stays with the room. It outlives the meeting and is kept in
the server backup, so you find it again at the next session.

When your administrator turned them on, live subtitles show what is said. Click the **CC**
button to see them. They are made by the browser of whoever speaks, so a speaker on Firefox or
on a phone gets no subtitles. The audio of the speakers is then sent to Google or Apple, the
maker of their browser.

The camera quality drops by itself when many people join. This keeps the meeting smooth.

## Recordings

When the room records, Greenlight can ask each participant to acknowledge it before joining. The
recording is processed after the meeting ends. It then shows in the **Recordings** list of the
room, as a web player, not as a video file.

Your administrator may delete recordings after a set number of days.

## Learning dashboard

When your administrator turned it on, the moderator can open a learning dashboard. It shows for
each participant the time connected, the time talking, the chat messages, the emojis and the
poll answers. Anyone who has its link can read it, so share it with care.
