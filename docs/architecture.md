# Architecture

How ns8-bigbluebutton works inside. For the daily use of the module, see the
[admin guide](admin-guide.md). What each systemd unit does, and in which order, is in
[service topology](service-topology.md). The reasoning behind the port and rootless choices is in
[packaging analysis](packaging-analysis.md).

## Network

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

The pod publishes two ports on the node loopback: nginx, behind Traefik, and Redis, for the
containers on the host network. Nothing in the pod is reachable from outside.

Inside the pod, every peer resolves to `127.0.0.1` through `--add-host`. BigBlueButton is a
single-host product: the `10.7.7.x` addressing of `bigbluebutton/docker` only exists to fit
compose. None of the twelve services collide on a port, so nothing was renumbered. The pod
reaches `livekit` and `webrtc-sfu` on `10.0.2.2`, the node loopback seen from slirp4netns.

LiveKit, the SFU and the recorder run on the host network. LiveKit carries the audio, the
cameras and the screen sharing. Inside the pod, every media packet would cross rootlessport in
userspace.

## Components

| | Containers |
| --- | --- |
| **Pod** | postgres, redis, bbb-web, nginx, greenlight, bbb-shared-notes-server, bbb-export-annotations, apps-akka, bbb-graphql-server, bbb-graphql-actions, bbb-graphql-middleware, recordings |
| **Host network** | livekit, webrtc-sfu, bbb-webrtc-recorder, eturnal when TURN is on |

The images come from `bigbluebutton/docker` at BigBlueButton 4.0.3, with LiveKit 1.13.11,
Greenlight 3.9.2.1, PostgreSQL 16, Redis 8 and eturnal 1.12.3. They are pinned in
`build-images.sh`.

`recordings` and `bbb-webrtc-recorder` run only with `enable_recording`. `eturnal` runs only with
`turn_enabled`. `configure-module` stops and disables them otherwise.

## Ports

| | Range | Reachable from |
| --- | --- | --- |
| LiveKit RTC | 8192 UDP, allocated | the Internet |
| eturnal relay | 1024 UDP, allocated | the node only |
| TURN and STUN | 3478 TCP and UDP, fixed, only when on | the Internet |
| nginx, Redis | 2 TCP, allocated | the node loopback |
| LiveKit signalling | 1 TCP, allocated | the node only |

```mermaid
flowchart LR
    A["9216 UDP ports<br/>from the core"] --> M["first 8192<br/>LiveKit, public"]
    A --> T["last 1024<br/>eturnal relay"]
```

`bin/apply-port-layout` splits one UDP allocation into two ranges. It runs at create, at every
configure and at update, so a restore or clone on another node never reuses the numbers of the
old node. The relay range is carved out instead of allocated on demand: the core can only
release all the UDP ports of a module at once. The LiveKit upstream default of 16384-32768 is
not used: it overlaps the NS8 allocator span of 20000-45000.

The LiveKit signalling port is the third TCP port. LiveKit binds it itself in the host
namespace, and the pod's nginx proxies `/livekit/` to it on `10.0.2.2`.

The node firewall opens the LiveKit range, and TCP and UDP 3478 when TURN is on. Nothing else.

## Settings and secrets

`configure-module` writes the settings in the module environment. `bin/render-overrides` then
renders the configuration files of the containers in `state/overrides/`, and every service
restarts.

Secrets live in `state/passwords.env`, mode 0600, never in the environment: the environment is
stored in Redis in plain text, where every module of the node can read it. `generate-secrets`
creates them at install. The update and the restore add the ones an older instance lacks.

Greenlight gets its SMTP settings from `bin/discover-smarthost`, at each start of
`greenlight-app`. The `smarthost-changed` event restarts Greenlight only.

## Maintenance

`bigbluebutton-periodic.timer` runs 15 minutes after boot, then every 30 minutes. It replaces the
upstream `periodic` container. In order:

1. seeds the bootstrap administrator, in case the database was not ready when Greenlight
   started,
2. deletes presentation upload directories older than 5 days,
3. deletes learning dashboards past `learning_dashboard_max_age_days`, unless it is `0`,
4. deletes recordings past `recording_max_age_days`, when recording is on and the retention is
   not `0`.

One failing job does not stop the others.

## Backup and restore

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

`module-dump-state` dumps the Greenlight database and `blocknote_app`, the shared notes, before
the backup. The two GraphQL databases are left out: `bbb-graphql-server` drops and creates
`bbb_graphql` again at every start, and applies the metadata of `hasura_app` from the image.

`restore-module` copies the settings back, loads the dumps in a temporary PostgreSQL container,
adds the missing secrets, then runs `configure-module` with Let's Encrypt and TURN off. A backup
taken before 4.0 carries no notes dump, and the restore skips it. When the
detected addresses of the new node differ from the stored ones, it announces the detected ones.
`clone-module` does the same, with a fresh database.

## Update

`update-module.d` runs in order:

| Step | Does |
| --- | --- |
| `05secrets` | adds the secrets an older instance lacks, and drops the obsolete ones |
| `08livekit-port` | asks the node for the third TCP port, for instances installed before LiveKit |
| `10port-layout` | computes the port layout again, for instances without a relay range |
| `15cleanup` | stops and removes the containers of the services BigBlueButton 4.0 dropped, and clears their environment variables |
| `20restart` | restarts the pod and every container, since systemd does not cascade a restart |

## Differences from upstream

The port is not a straight translation of `bigbluebutton/docker`:

- **coturn is replaced by eturnal, off by default.** The upstream template hardcodes
  `turns:${DOMAIN}:443`, which collides with Traefik, and always emits the `turn0` bean. Here the
  beans exist only while `turn_enabled` is true.
- **No STUN setting.** `sample.env` ships a third-party public STUN server, which would receive
  the IP address of every participant. Here LiveKit announces its own address, and the
  built-in TURN server answers STUN.
- **Greenlight is the front end**, at the site root, with a bootstrap administrator. The
  BigBlueButton API stays available for another front end.
- **haproxy is replaced by Traefik**, and `periodic` by a systemd timer.
- **Collabora, webhooks and the Prometheus exporter are not included.**
- **SIP dial-in is off.** Upstream keeps it behind `ENABLE_SIP_DIALIN`, with FreeSWITCH and
  `livekit-sip`. Neither image is shipped here, so port 5060 is never bound and does not collide
  with ns8-nethvoice-proxy on the same node.
- **Recordings give the web player only, not MP4.** The `video` format is not built into the
  upstream recordings image.
- **The learning dashboard is served its data.** The upstream nginx points
  `/learning-analytics-dashboard/` at the app alone, while `bbb-web` writes the JSON of each
  meeting to `/var/bigbluebutton/learning-dashboard`. Nothing served it, so the dashboard opened
  empty once the meeting ended. This module adds the missing location.

## Actions

| Action | Does |
| --- | --- |
| `create-module` | TCP ports, address detection, secrets, port layout and firewall |
| `configure-module` | validates, sets the route, the environment, TURN, renders the overrides, restarts every service |
| `get-configuration` | reads the settings, the port range, the certificate and TURN state, the bootstrap password state |
| `detect-addresses` | detects the public and LAN addresses again |
| `list-recordings`, `delete-recording` | published recordings with their Greenlight owner, deletion on both sides |
| `list-learning-dashboards`, `delete-learning-dashboard` | dashboards still on disk |
| `clone-module`, `restore-module` | copy and restore |
| `destroy-module` | removes the firewall rules |
