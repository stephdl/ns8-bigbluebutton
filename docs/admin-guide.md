# Admin guide

**English** · [Français](fr/admin-guide.md) · [Español](es/admin-guide.md) · [Italiano](it/admin-guide.md) · [Deutsch](de/admin-guide.md)

This guide is for the NS8 administrator who runs the module. Meeting hosts and attendees have
their own [user guide](user-guide.md). How the module works inside is in
[architecture](architecture.md).

The examples use the instance `bigbluebutton1`.

## Requirements

**One instance per node.** The module is labelled `max-per-node=1`. It asks the node for 9216
UDP ports, and LiveKit forwarding everyone's audio and video saturates the CPU of a node well
before its ports.

**A public IP address reachable over UDP.** WebRTC media does not travel over the Traefik HTTPS
port. The LiveKit UDP range must be reachable from the Internet. The module opens it in the
node firewall by itself, but a router in front of the node must forward it. Settings shows the
range.

**TCP and UDP 3478 for the built-in TURN server, if you turn it on.** Participants behind a
firewall that blocks UDP cannot join without TURN. The port is fixed, so it must be free on the
node. Behind NAT, set the LAN address too. See [STUN and TURN](#stun-and-turn).

**A certificate the browser trusts, for the site host name.** Browsers give the microphone and
the camera only to a secure page. Without a valid certificate, every participant meets a warning
page, and stays without microphone or camera until they accept it. The default self-signed
certificate of Traefik carries the name of the node, not the name of the site. Trusting it does
not help: the failure is a host name mismatch. Either publish the name and use Let's Encrypt, or
upload a certificate from an internal CA. Traefik refuses a bare self-signed certificate on
upload with `cert_verification_failed_chain`: it wants a chain it can verify.

This only affects the browser. Greenlight talks to BigBlueButton inside the pod, through nginx,
with a certificate the module issues and trusts. Rooms start with or without a public
certificate.

## Sizing

BigBlueButton asks for 8 cores and 16 GB for a server of this shape. The stack starts on less,
and memory runs out first, not CPU.

**What the stack costs before anybody joins.** The heaviest containers on an idle instance are
`bbb-web` around 760 MB, `apps-akka` around 400 MB, `webrtc-sfu` around 350 MB and
`bbb-graphql-server` around 310 MB, the rest below 200 MB each. Two JVMs, a Hasura engine, a
Rails application, a Node signalling bridge and the LiveKit media server run, with or without a
meeting. Count on a few gigabytes gone at rest on a node of this size.

**Cores.** LiveKit forwards every audio and video stream to every subscriber without
transcoding, so the cost grows with the participants, not with the meeting count. Recording is
the heaviest consumer, and it is on by default: its processing competes with the live meeting.
Turning it off gives back capacity.

**Bandwidth is rarely the limit**, thanks to `cameraQualityThresholds`. Every camera drops to
100 kbps once a meeting reaches 8 participants, then 90, 70, 50, 40 and 30 kbps at 12, 15, 20,
25 and 30. A 20-person meeting showing five cameras each costs about 20 × 5 × 50 kbps = 5 Mbps
upstream, plus about 40 kbps of audio per participant. Do not tune those thresholds away:
an SFU multiplies every extra kbps by the number of receivers.

**Ports are never the limit.** The 8192 LiveKit ports are far more than a node of this size can
carry participants.

**What to expect.** On 8 vCPU and 7.5 GB with recording off, about 25 to 40 participants with
cameras, or 60 to 80 with audio only. This is an order of magnitude, reasoned from the measured
idle footprint and from how the components scale. It is **not** the result of a load test.
Doubling the memory to 16 GB moves the limit from RAM to CPU, where upstream puts it.

An overloaded server does not refuse connections. Audio breaks up, cameras freeze and clients
reconnect. Watch memory and load before the meeting that matters, not after.

## Install

```sh
add-module ghcr.io/stephdl/bigbluebutton:latest 1
```

The output returns the instance name:

```json
{"module_id": "bigbluebutton1", "image_name": "bigbluebutton", "image_url": "ghcr.io/stephdl/bigbluebutton:latest"}
```

At install, the module takes 3 TCP and 9216 UDP ports from the node, opens the LiveKit range
in the firewall, generates its secrets and detects the public and LAN addresses of the node.

## Pages of the module

**Status** shows the services, the images, the volumes and the state of the TURN server.

**Settings** holds the host name, Let's Encrypt, the addresses, TURN, recording, the meeting
features and the welcome message. It warns when the certificate does not
match the host name, or when the bootstrap password is still in use.

**Recordings** lists the published recordings with their room, owner, start, end and duration.
It deletes a recording on both sides, in Greenlight and on disk.

**Analytics** lists the learning dashboards still on disk, with a link to each, and
deletes them.

## Settings

Fill in the Settings page, or run `configure-module`:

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

> **Warning:** saving the settings restarts every service of the module. It ends every meeting
> in progress, without notice. Pick a quiet moment.

Every field of the example is required, except `lets_encrypt` and `turn_ext_secret`. The action
rewrites the whole configuration: a missing field would reset a setting. Read the current values
with `api-cli run module/bigbluebutton1/get-configuration`, change what you need and send the
result back.

Three fields behave differently when left out. `lets_encrypt` goes back to `false`.
`turn_enabled` keeps its current state. `turn_ext_secret` keeps its stored value, since
`get-configuration` only returns `turn_ext_secret_set`. Send an empty string to clear it.

`host` is the host name of the site, with at least one dot. It must not be used by another
Traefik route. HTTP is always redirected to HTTPS: BigBlueButton does not work without it.

`public_address` is the address participants use to reach the node. It is announced to the
browsers, not bound on the node, so a public address is right even behind NAT. An empty value
means the address detected at install. The Settings page can detect both addresses again.

| Parameter | Fresh install | Notes |
| --- | --- | --- |
| `private_address` | detected | Set it when participants also connect from the LAN. The server then announces both addresses, so internal clients connect directly instead of depending on NAT reflection. Empty to announce only the public one. |
| `turn_enabled` | `false` | Runs eturnal on TCP and UDP 3478 and opens the port in the node firewall. Refused if another service already owns 3478, or if no IPv4 address of the node is announced. Leave it out to keep the current state. |
| `turn_ext_server` | empty | An extra TURN server on another host, for networks that only allow TCP 443. |
| `turn_ext_secret` | empty | The shared secret of that server. Required with it. Leave it out to keep the stored value. |
| `enable_recording` | `true` | Recordings capture audio, video, chat, shared notes and presentations. Off, the recording containers are stopped. |
| `recording_max_age_days` | `0` | How long a recording stays after the meeting. `0` keeps it forever, otherwise 1 to 180 days. Deletion goes through `bbb-record --delete`, so the database and the published files stay consistent. |
| `welcome_message`, `welcome_footer` | empty | Shown in the chat when a meeting starts. |
| `enable_learning_dashboard` | `true` | Moderators can open a dashboard with the connection time, talking time, chat messages, emojis and poll answers of each participant. Access is by shared link, not by role: whoever holds the link reads it. |
| `enable_external_videos` | `true` | A moderator can play a YouTube or media URL in sync for everyone. The server relays nothing, but every browser fetches it from the third party. |
| `enable_breakout_rooms` | `true` | Each breakout room is a full meeting, so a split multiplies the load. |
| `show_presentation_on_join` | `true` | Whether the presentation panel is open when a participant joins. The deck is always loaded, since the whiteboard needs a surface. `false` only minimizes the panel. |
| `enable_audio_captions` | `false` | Live subtitles. See below. |
| `audio_captions_language` | `browserLanguage` | `browserLanguage`, `de-DE`, `en-US`, `es-ES`, `fr-FR`, `hi-IN`, `it-IT`, `ja-JP`, `pt-BR`, `ru-RU` or `zh-CN`. |
| `learning_dashboard_max_age_days` | `0` | How long a dashboard stays readable after the meeting. `0` keeps it forever, otherwise 1 to 180 days. Upstream deletes it 2 minutes after the meeting, from a timer a restart loses. The maintenance job applies this value instead. |

### Live subtitles

Recognition runs in the browser of whoever speaks, so the node carries no extra load. The audio
goes to the browser vendor: Google for Chrome and Edge, Apple for Safari. Firefox and mobile
browsers produce nothing.

Once turned on, every participant is transcribed as soon as they unmute, and none can opt out.
This is on purpose: accessibility cannot depend on each speaker agreeing. Tell the participants.
Readers turn the subtitles on with the CC button, once per join. That button only controls their
own display.

`browserLanguage` follows the browser of each participant, which suits a mixed audience. A fixed
language is more predictable when everyone speaks the same one. The browser does not detect the
spoken language: a browser set to another language than the spoken one transcribes nonsense.

## First sign-in

Greenlight migrates its database at start but never seeds it, so a fresh instance would have no
administrator. The module creates a bootstrap account once Greenlight is ready:

| | |
| --- | --- |
| Email | `admin@nethserver.org` |
| Password | `Nethesis,1234` |

That password ships with this module, so anyone knows it. Sign in, create your own account, give
it the Administrator role, then change or delete the bootstrap account. The module checks the
password at each `get-configuration`, and the Settings page warns until it is changed.

The account is only created when the instance has no administrator at all. Once you have your
own, deleting it does not bring it back.

The module does not change the registration settings of Greenlight. Greenlight 3.9 starts with
Open Registration: anyone who reaches the site can create an account. To restrict it, open
Administrator Panel > Site Settings > Registration, and pick Join by Invitation or
Approve/Decline, or set the allowed email domains.

### Email from Greenlight

Greenlight sends its mails, like the signup confirmations, through the cluster
smarthost. The sender is `no-reply@<host>`. Without a smarthost, a new user cannot finish a
signup. A change of smarthost restarts Greenlight only, so no meeting ends.

## STUN and TURN

```mermaid
flowchart LR
    A["Browser<br/>UDP open"] -- "UDP, LiveKit range" --> S["livekit"]
    B["Browser<br/>UDP blocked"] -- "TCP or UDP 3478" --> E["eturnal<br/>on the node"]
    E -- "UDP relay range" --> S
    C["Browser<br/>only TCP 443 open"] -- "TURNS 443" --> X["extra TURN server<br/>on another host"]
    X --> S
```

**Media needs neither.** LiveKit announces the public address of the node, so the browser
sends straight to it. There is no STUN setting: the built-in TURN server answers STUN when
it runs.

**TURN is for blocked UDP.** A client whose firewall blocks outbound UDP cannot reach LiveKit.
TURN relays its media through a port it can reach.

**The built-in server.** `turn_enabled` runs [eturnal](https://eturnal.net) on the host network,
on TCP and UDP 3478. BigBlueButton gives each client a STUN entry and two TURN entries, one per
transport, for the site host name. Audio, video and screen sharing all use that port. eturnal
relays from an IPv4 address the node owns, so behind NAT `private_address` must be set, or
turning TURN on is refused. It only relays to the addresses LiveKit announces, so the rest of
the LAN stays out of reach. eturnal filters by address, not by port: a participant can reach any
UDP service on those addresses, as with the coturn setup BigBlueButton documents. Its shared
secret is generated at install and never leaves the node.

The relay itself takes the **last 1024 UDP ports** of the module's allocation, after the 8192
LiveKit holds. They are bound on the host and deliberately left out of the firewall: a client
only ever talks to 3478, and the relay reaches LiveKit without leaving the node. Do not forward
them on a router.

A client that cannot send UDP at all has no other way in. LiveKit is configured with no ICE-TCP
port and no TCP fallback, so TURN, built-in or external, is the single path for those networks.

The port is fixed, outside the NS8 allocator. Turning the server on fails if another service
owns it. If one takes it later, the Status page shows it and the other settings still save. A
restore, clone or move keeps TURN on: send 3478 to the new node on the router. It goes off only
when the node has no IPv4 address to relay from.

**The extra TURN server is the last resort.** Some networks block everything except TCP 443.
Only TURNS on 443 gets through, and Traefik already owns 443 here. So it must live on another
host, or come from a provider. Media then goes over TCP and TLS, and quality may drop. Set
`turn_ext_server`, for example `turns:turn.example.org:443?transport=tcp`. One option is HAProxy
on your firewall, ending TLS and forwarding to TCP 3478 of this node with the built-in secret,
stored as `TURN_SECRET` in `state/passwords.env`.

**The extra TURN server needs its secret.** BigBlueButton supports one authentication mode:
`TurnServer.generatePasswordFor()` signs a short-lived credential with
`HMAC-SHA1(expiry:userId, secret)`, and the TURN server computes it again from its own
`static-auth-secret`. Set `turn_ext_secret` to that value, or every allocation is refused. There
is no user name and password mode.

**Test it** with the
[Trickle ICE](https://webrtc.github.io/samples/src/content/peerconnection/trickle-ice/) page,
from a browser that can reach the node. The browser does the work, so a LAN-only name is fine.
Make a one-hour credential on the node:

```sh
runagent -m bigbluebutton1 python3 -c 'import base64,hmac,hashlib,time,agent; s=agent.read_envfile("passwords.env")["TURN_SECRET"]; u=f"{int(time.time())+3600}:test"; print(u, base64.b64encode(hmac.new(s.encode(),u.encode(),hashlib.sha1).digest()).decode())'
```

Remove the default server, add `turn:<host>:3478?transport=udp` with that user name and
password, tick *relay*, and gather. A `relay` candidate means TURN works. A `srflx` one, with
*all* ticked, means STUN works. Repeat with `?transport=tcp`. A wrong password must give no
`relay` candidate. In a meeting, `chrome://webrtc-internals` shows `candidateType=relay` on the
active pair when the client went through TURN.

To test a STUN endpoint from a shell, use `stunclient` from the `stuntman-client` package:

```sh
stunclient --mode full --localport 30000 turn.example.org 3478
```

Upstream reference: [TURN server configuration](https://docs.bigbluebutton.org/administration/turn-server/),
the coturn setup this module replaces with eturnal.

## Recordings

With `enable_recording`, the recordings and recorder containers run. A recording is processed
after the meeting, then published as a web player. There is no MP4 format.

The Recordings page lists them, or:

```sh
api-cli run module/bigbluebutton1/list-recordings
```

Delete a recording from that page. It removes the row in Greenlight first, then the files
through `bbb-record`. The list never opens `events.xml`, where the participant names are: it
only shows the owner of the room.

## Custom default presentation

Every room gets `default.pdf` as its first slide. The module ships one. Put yours in
`state/custom/`, under that exact name, to use it instead. As `root` on the node:

```sh
cp yours.pdf /home/bigbluebutton1/.config/state/custom/default.pdf
chown -R bigbluebutton1:bigbluebutton1 /home/bigbluebutton1/.config/state/custom/
```

The `chown` matters. If the module user cannot read the file, the presentation falls back to
the bundled one, with a warning in the journal, and the backup skips it: restic runs as the
module user too.

Then restart the module:

```sh
runagent -m bigbluebutton1 systemctl --user restart bigbluebutton
```

> **Warning:** this ends every meeting in progress. Participants are disconnected without
> notice. Pick a quiet moment.

Only meetings created afterwards use the new file. A file that is not a PDF is refused, with a
warning in `journalctl --user -u bigbluebutton`, and the bundled one stays in use. Delete
`state/custom/default.pdf` and restart again to go back to it. The file is backed up.

Editing `state/overrides/default.pdf` does not work: that directory is rendered again at every
start. The render warns when it overwrites a file changed by hand.

A room whose owner attached a presentation in Greenlight gets that file *instead of*
`default.pdf`. Detach the room presentation to get `default.pdf` back.

## Read the configuration

```sh
api-cli run module/bigbluebutton1/get-configuration
```

It also returns read-only fields:

- `livekit_port_range`: the UDP range to forward from the Internet.
- `certificate_matches_host`: `false` when Traefik serves a certificate for another name.
- `turn_status`: `disabled`, `running`, `stopped` or `port_in_use`, the last when another
  service holds 3478.
- `turn_ext_secret_set`: whether a secret is stored for the extra TURN server.
- `default_admin_password_in_use`: whether the bootstrap password still works.

## Backup, restore, clone and move

The backup holds the recordings volume, the Greenlight database, the shared notes database, the
raw recorder output, the Greenlight uploads, the secrets, and the custom default presentation.
It leaves out Redis, the per-meeting scratch volumes and the two GraphQL databases, which
BigBlueButton builds again at each start.

**A restore loses every meeting in progress, and the recordings still waiting to be processed.**
The raw media survives, but the job that would process it does not.

A restore, clone or move is an exact copy: same host name, accounts and settings, only Let's
Encrypt is off. The host name is not refused, even while the source still uses it. The copy gets
new ports. Point the DNS and the router to the new node, forward the new LiveKit range, then turn
Let's Encrypt on in Settings.
The TURN secret is kept. If the node addresses differ from the stored ones, the module announces
the detected ones and warns: check them in Settings.

Cloning or moving from a Rocky Linux node to a Debian node fails at the last step in NS8 core
3.22.0, for every app, while the app still runs. See
[NethServer/dev#8232](https://github.com/NethServer/dev/issues/8232).

## Update

```sh
api-cli run update-module --data '{"module_url":"ghcr.io/stephdl/bigbluebutton:latest","instances":["bigbluebutton1"],"force":true}'
```

The update restarts every service, so it ends the meetings in progress. It adds the secrets an
older instance lacks, asks the node for the LiveKit signalling port, computes the port layout
again, and removes the containers of the services BigBlueButton 4.0 dropped.

The public UDP range grows to 8192 ports, since LiveKit takes the ports FreeSWITCH used to
hold. The node firewall follows, but a router that forwards the old range must be updated: the
new one is wider. Settings shows it.

Bump the BigBlueButton images as a set. Upstream does not support mixing versions, and the
pinned tags in `build-images.sh` come from one `bigbluebutton/docker` reference.

## Uninstall

```sh
remove-module --no-preserve bigbluebutton1
```

## Troubleshooting

Participants join but have no audio or video: the LiveKit range is not reachable. Check the
router forwarding, and `public_address`. From the LAN, set `private_address`.

Still no media, and the announced address sits on a tunnel: LiveKit is told to ignore `wg0`,
`docker0`, `podman0` and `cni-podman0`. `wg0` carries the cluster mesh, which no participant can
reach, and offering it only made every remote client wait for that candidate to time out. A node
whose media address lives on one of those interfaces announces nothing. A VPN interface is
deliberately not in that list, so a remote worker reaching the node through one still gets media.

Shared notes do not open: `journalctl --user -u bbb-shared-notes-server-app`. The container
recreates the `blocknote_app` role and database at every start, so a Postgres that is not ready
yet is the usual cause, and the unit simply needs restarting once the database is up.

Participants get a warning page and no microphone: the certificate does not match the host name.
Settings shows it.

Show the module environment, with the port ranges:

```sh
runagent -m bigbluebutton1 env | grep -E 'PORT|IP'
```

Become the module user:

```sh
runagent -m bigbluebutton1
podman ps
```

Secrets are not in the environment. They live in `state/passwords.env`, mode 0600, because the
module environment is stored in Redis in plain text, where every module of the node can read it.

Read what LiveKit is doing:

```sh
runagent -m bigbluebutton1 podman logs livekit
```

Check that LiveKit holds its signalling port, and its UDP ports during a meeting. Match on the
process, not on a port range:

```sh
ss -ltnp | grep livekit
ss -uanp | grep livekit
```

Expect no UDP socket when no meeting runs: the ports are bound per stream and released when it
ends.

The maintenance job runs 15 minutes after boot, then every 30 minutes. The timer is
`Persistent=true`, so a run missed while the node was down fires at the next boot:

```sh
systemctl --user status bigbluebutton-periodic.timer
journalctl --user -u bigbluebutton-periodic.service
```

It does four things, with no `set -e`, so one failure does not stop the rest.

It checks an administrator account still exists, and recreates the bootstrap one if not.

It deletes presentation upload directories older than **5 days**. That number is hardcoded in
`bin/bigbluebutton-periodic`, it is not a setting, and no page exposes it. Presentations
uploaded to a room are gone after five days whatever you configure.

It deletes learning dashboards past `learning_dashboard_max_age_days`.

It deletes recordings past `recording_max_age_days`, published and raw alike. The Greenlight row
goes first; if that fails the files are left, so a recording never disappears from disk while
still listed in the interface.
