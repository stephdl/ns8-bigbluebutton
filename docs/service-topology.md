# Service topology

What each systemd unit in `imageroot/systemd/user/` is for, and how they are
ordered. Nineteen services and one timer.

The port map lives in [architecture](architecture.md#ports), the sizing numbers in the
[admin guide](admin-guide.md#sizing); the reasoning behind the port and rootless decisions lives in
[packaging-analysis.md](packaging-analysis.md). This file is the operational
reference: which unit does what, and why four of them are not in the pod.

## The boundary

The pod isolates every container behind slirp4netns, where each packet crosses
a userspace relay. Fine for HTTP, ruinous for RTP. The four media endpoints
therefore stay in the host network namespace — and lose access to the pod's
Redis in the process, which is why the pod publishes it back on the node
loopback.

```mermaid
flowchart TB
    browser([browser])
    traefik[Traefik on the node]

    subgraph pod["pod bigbluebutton — slirp4netns"]
        nginx[nginx-app]
        gl[greenlight-app]
        web[bbb-web-app]
        pg[(postgres-app)]
        akka[apps-akka-app]
        redis[(redis-app)]
        rest["graphql x3 · shared notes<br/>export · recordings"]
    end

    subgraph host["host network namespace"]
        lk[livekit]
        sfu[webrtc-sfu]
        rec[bbb-webrtc-recorder]
        tn["eturnal<br/>when TURN is on"]
    end

    browser -->|HTTPS 443| traefik
    traefik -->|127.0.0.1:NGINX_PORT| nginx
    nginx --> gl
    nginx --> web
    gl -->|create / join| web
    gl -->|SQL| pg
    web -->|meeting state| akka
    akka -->|event bus| redis
    rest --- redis
    sfu <-->|API and webhooks| lk
    rec -->|WebSocket| lk

    browser -.->|"WebRTC, the node's real addresses"| lk
    nginx -.->|"/livekit/, 10.0.2.2:LIVEKIT_PORT"| lk
    redis -.->|"127.0.0.1:REDIS_PORT — published"| host
```

Three flows cross the boundary: WebRTC media, which must see the node's real
addresses, the LiveKit signalling the pod's nginx proxies back out on
`10.0.2.2`, and Redis, republished on the host loopback so the three outside
containers stay on the event bus.

## The pod master

| Unit | What it is for |
|---|---|
| `bigbluebutton.service` | Creates the pod and nothing else — no application container. Publishes `127.0.0.1:NGINX_PORT` and `127.0.0.1:REDIS_PORT`, then points every peer name at `127.0.0.1` with `--add-host`, which is BigBlueButton's native addressing. Its `ExecStartPre` runs `render-overrides`. Every pod unit is `BindsTo=` this one. |

## Data

| Unit | What it is for |
|---|---|
| `postgres-app.service` | Greenlight's database (accounts, rooms, recordings) and the one Hasura exposes the meeting views from. |
| `redis-app.service` | The bus every BigBlueButton component talks over. Not the node's Redis, which already owns `127.0.0.1:6379`: this one keeps 6379 inside the pod and is published on `REDIS_PORT`. |

## Meeting core

| Unit | What it is for |
|---|---|
| `bbb-web-app.service` | The BigBlueButton API — `create`, `join`, `end`. Also downloads and converts presentations to SVG, which is the path where the SSRF guard rejects a URL resolving to a loopback address. |
| `apps-akka-app.service` | The meeting state machine: users, whiteboard, breakouts, presentation pods. Its entrypoint also patches `hidePresentationOnJoin` into the HTML5 client settings. |

## Client state

| Unit | What it is for |
|---|---|
| `bbb-graphql-server-app.service` | Hasura over Postgres. Serves the meeting views the client reads. |
| `bbb-graphql-actions-app.service` | The other direction: client mutations, written onto Redis. |
| `bbb-graphql-middleware-app.service` | The websocket the browser actually connects to. Multiplexes subscriptions in front of Hasura. |

## Collaboration

| Unit | What it is for |
|---|---|
| `bbb-shared-notes-server-app.service` | The shared notes, since BigBlueButton 4.0. Replaces Etherpad and bbb-pads. Its entrypoint creates the `blocknote_app` role and database on every start, so it needs the Postgres superuser password and waits for `postgres-app`. |
| `bbb-export-annotations-app.service` | Flattens whiteboard annotations onto the slides, for download and for recordings. |

## Front

| Unit | What it is for |
|---|---|
| `nginx-app.service` | The single HTTP entrypoint. Serves the HTML5 client and `/default.pdf` from `/www/`, proxies `/` to Greenlight, and gates the graphql and sfu routes behind `auth_request`. It also proxies `/livekit/` to LiveKit on `10.0.2.2`, the node loopback seen from the pod. |
| `greenlight-app.service` | The Rails front end: accounts, rooms, room presentations, recording library. Its entrypoint appends the public name to `/etc/hosts` pointing at the pod's nginx, and trusts the internal certificate. |
| `greenlight-seed-admin.service` | Creates the bootstrap administrator. Deliberately not an `ExecStartPost` of Greenlight: that fires when `podman run -d` returns, while Greenlight is still migrating and the users table does not exist. Pulled in by `Wants=`, and returns immediately once an administrator exists. |

## Recording

| Unit | What it is for |
|---|---|
| `recordings-app.service` | The archive → sanity → process → publish → notify pipeline. The last stage calls Greenlight back on the public name, so without the internal certificate a recording publishes but never appears in any room's library. |

## Outside the pod

These four run with `--network=host` and are `Wants=` rather than `BindsTo=`
the pod unit. Two of them are conditional, and `configure-module` disables what
is off rather than leaving it running: `eturnal` follows the built-in TURN
server, `bbb-webrtc-recorder` follows recording, together with `recordings-app`
inside the pod.

| Unit | Why it is outside |
|---|---|
| `livekit.service` | The media server since BigBlueButton 4.0. It carries the audio, the cameras and the screen sharing. WebRTC media must bind the node's real addresses; inside the pod each packet would cross rootlessport in userspace. Its configuration is rendered to `state/overrides/livekit.yaml`, mode 0600, because the API secret is in it. Its signalling port comes from the node allocator: upstream fixes it at 7880, which is not ours to take in the host namespace. |
| `webrtc-sfu.service` | The signalling and recording bridge in front of LiveKit. It is no longer a media server: `MEDIA_SERVER_ADAPTERS=[]` turns the mediasoup and FreeSWITCH adapters off. It still terminates WebRTC for the recorder leg, so it needs the node's real addresses. That plus `seccomp=unconfined` makes it the widest trust boundary in the stack. |
| `bbb-webrtc-recorder.service` | Records webcam and screen-share streams, same namespace reason. It creates its own mount point rather than letting podman do it: podman creates a missing mount point owned by root, so whichever of this container and `recordings-app` started last decided the owner, and losing that race produced sound over a blank picture. |
| `eturnal.service` | The built-in TURN server, off by default. It relays for clients that cannot send UDP to the node, so it has to own 3478 on a real address and a relay range of its own. Its secret and cookie live in `state/eturnal.env`, mode 0600, not in the environment. |

## Maintenance

| Unit | What it is for |
|---|---|
| `bigbluebutton-periodic.timer` | Fires 15 minutes after boot, then every 30 minutes. The initial delay lets the stack settle rather than firing into a half-started pod. |
| `bigbluebutton-periodic.service` | Four jobs, with no `set -e` so one failure does not stop the rest: check an administrator exists, drop presentation upload directories older than 5 days, apply learning dashboard retention, apply recording retention. Replaces the upstream `periodic` container, which existed only to hold the Docker socket. |

## Startup order

The `After=` declarations are not parallel layers but a chain. The longest one
is nine units deep:

```
bigbluebutton → redis-app → apps-akka-app → bbb-graphql-actions-app
  → bbb-graphql-server-app → bbb-graphql-middleware-app → nginx-app
  → greenlight-app → greenlight-seed-admin
```

Every unit not on that path hangs off one of its links; none of them make it
longer. This is why the public name answers 502 for the first minute after a
pod restart — the chain has not reached Greenlight yet.

## Notes for debugging

- `bigbluebutton.service` carries `ExecStartPre=runagent render-overrides`, and
  restarting *any* pod member pulls that in. A hand edit under
  `state/overrides/` is therefore wiped on the next start. To test a template
  change without rebuilding the image, patch `$AGENT_INSTALL_DIR/overrides/`
  instead — that is what the render reads.
- `runagent -m <module_id> journalctl --user` fails with a permissions error.
  Read the module's logs as root with
  `journalctl _UID=$(id -u <module_id>)`.
