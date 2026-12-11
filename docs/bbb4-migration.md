# Moving to BigBlueButton 4

Status: implemented, December 2026. Not released yet.

## In short

BigBlueButton 4.0 came out on 14 October 2026. The upstream bigbluebutton/docker
project published the 4.0.3 images on 21 November 2026, on its `bbb-4.0.3`
branch. The module now builds on those.

The big change is the media server. LiveKit carries audio, cameras and screen
sharing. mediasoup is gone. FreeSWITCH is still in the upstream compose file, but
only behind `ENABLE_SIP_DIALIN`, together with a new `livekit-sip` service. The
module does not offer SIP dial-in, so it ships neither.

Shared notes also change. Etherpad and bbb-pads are replaced by
`bbb-shared-notes-server`, which keeps notes in a Postgres database called
`blocknote_app`.

Four services go away and two come in. The UDP split changes, one TCP port is
added, and the sound announcement settings disappear from the interface.

An in-place update from 3.x works. Greenlight data, the database and old
recordings stay. What is lost is the content of Etherpad pads, which is not
converted, and the sound announcement options.

## One caveat: the SFU is a beta

Upstream pins `bbb-webrtc-sfu` to `v2.25.0-beta.3` on the `bbb-4.0.3` branch, and
its CHANGELOG still reads `Unreleased`. There is no stable release of that
component for 4.0. The module carries the same beta.

`renovate.json` puts that one image on `semver` versioning so the stable is
offered when it appears. Docker versioning would read `-beta.3` as a
compatibility suffix that has to stay byte-identical, and `isCompatible` would be
false for every candidate, the stable included. Nothing would ever be proposed.
Drop that rule once a stable tag is pinned.

## Images

The `alangecker/*` tags move as a set. Mixing BigBlueButton component versions is
not supported upstream.

Added: `bbb-docker-livekit:v1.13.11` and `bbb-shared-notes-server:v4.0.3`.
Removed: `bbb-docker-freeswitch`, `bbb-docker-fsesl-akka`, `bbb-docker-etherpad`,
`bbb-docker-pads`. Everything else moves to `v4.0.3`, except the SFU and the
recorder, which carry their own version numbers, and nginx, whose tag carries its
own nginx version alongside the BigBlueButton one.

Greenlight, postgres, redis and eturnal do not move.

## Services

`livekit.service` runs in the host network namespace, like webrtc-sfu and the
recorder. WebRTC media has to bind the node's real addresses, and a userspace
relay would ruin it. It takes `SYS_NICE` and `SYS_RESOURCE`, which freeswitch
already took rootless, so nothing new is needed there.

Its API key is in the rendered config, not in the environment. The `LIVEKIT_KEYS`
variable takes `bbb: <secret>`, and the space would split the podman argument.
`state/overrides/livekit.yaml` is written with mode 0600 for the same reason the
Greenlight and eturnal environment files are.

`bbb-shared-notes-server-app.service` runs in the pod. Its entrypoint creates the
`blocknote_app` role and database itself on every start, so it needs the Postgres
superuser password and has to wait for postgres-app and bbb-web. The role
password is the upstream literal. Postgres is published on no port and stays
inside the pod.

`webrtc-sfu.service` stays, with `MEDIA_SERVER_ADAPTERS` set to an empty list.
That turns the mediasoup and FreeSWITCH adapters off. It signals to LiveKit over
loopback and still terminates the recorder leg.

It also keeps `seccomp=unconfined`, the widest trust boundary in the stack. That
flag was there for mediasoup's io_uring, and mediasoup is gone, so it is probably
removable now. This migration does not remove it: nothing proves the SFU still
starts and records without it, and a media stack that fails only under load is a
poor thing to discover in production. Closing it deserves its own change and its
own test.

## Ports

The UDP total stays at 9216, so an install that is updated keeps the range it was
given. The split changes: 8192 ports for LiveKit, which are public and declared
in the firewall, and 1024 for the eturnal relay, which is bound on the host and
not public. The 1024 FreeSWITCH RTP ports are gone.

TCP goes from 2 to 3. The third is LiveKit's signalling port. A fresh install
takes it from the contiguous range in `create-module/05setenvs`. An install
updated from 3.x only holds two, so `update-module.d/08livekit-port` asks the
node for one more with `agent.allocate_ports(1, "tcp", keep_existing=True)`. That
writes a second one-port range and leaves the first alone, which matters:
`NGINX_PORT` is in the Traefik route and `REDIS_PORT` is in the host-network
units, and both would otherwise move.

The node refuses the call when a module already holds as many TCP ports as its
image asks for. It does not here: ns8-core writes `cluster/tcp_ports_demand` and
the new authorizations from the image labels before it dispatches update-module
to the module, in `cluster/actions/update-module/50update`. The `portsadm` role
on `node` is declared in `build-images.sh` for the same reason.

## NAT

mediasoup took two listen addresses, one bound and one announced, from
`MS_WEBRTC_LISTEN_IPS`. LiveKit takes `rtc.node_ip` for the announced address and
`rtc.advertise_internal_ip` to keep the node's own address as a second candidate.
That spares internal clients the NAT reflection many routers do not do.
`rtc.use_external_ip` stays false, or `node_ip` has no effect.

`MS_WEBRTC_LISTEN_IPS` is removed from the environment on update, along with
`FS_RTP_MIN_PORT`, `FS_RTP_MAX_PORT`, `MEDIASOUP_MIN_PORT` and
`MEDIASOUP_MAX_PORT`. `STUN_SERVER` goes too, unset by `configure-module` itself
rather than by the cleanup hook.

LiveKit is also told which interfaces to ignore: `wg0`, `docker0`, `podman0` and
`cni-podman0`. `wg0` is the NethServer cluster mesh, which no participant can
reach, and leaving it in made every remote client wait for that candidate to time
out. A VPN interface is deliberately not excluded, since a remote worker reaches
the node through one.

## TURN

eturnal still runs, and bbb-web still hands the client its ICE servers through
`turn-stun-servers.xml`, rendered from `TURN_ENABLED`. LiveKit takes no TURN
configuration of its own.

The relay sub-range moves, though. It is still the last 1024 UDP ports of the
allocation, but it now sits after LiveKit's 8192 rather than after mediasoup's
7168, so on an updated install `TURN_RELAY_MIN_PORT` and `TURN_RELAY_MAX_PORT`
shift by 1024 and `eturnal.yml` is rendered again. Still bound on the host, still
not opened in the firewall.

TURN also matters more than it did. LiveKit is configured with `tcp_port: 0` and
`allow_tcp_fallback: false`, so a client that cannot send UDP has no ICE-TCP path
to fall back on: the TURN server, built in or external, is the only way in.

## Settings

The sound announcements belonged to FreeSWITCH. `sounds_language`,
`disable_sound_muted` and `disable_sound_alone` are gone from the interface, from
`configure-module` and from `get-configuration`. Neither schema sets
`additionalProperties: false`, so a payload from 3.x that still carries them
validates and is ignored. That is what keeps a restore of a 3.x backup working.

The vendored German and French sound packs are deleted, with the script that
refreshed them.

`get-configuration` renames `mediasoup_port_range` to `livekit_port_range`.

## Secrets

`LIVEKIT_SECRET` is the secret of the LiveKit API key, which is named `bbb`,
shared by livekit, webrtc-sfu and the recorder. `PAGE_TOKEN_SECRET` is new in 4.0 and signs bbb-web's page tokens.
Both are added to an existing install by `update-module.d/05secrets`, which runs
`generate-secrets`.

`ETHERPAD_API_KEY`, `FSESL_PASSWORD` and `ESL_PASSWORD` are deleted from
`state/passwords.env`. Dropping them from the generator was not enough: the merge
keeps whatever the file already holds, so they are removed explicitly.

## Backup

`blocknote_app` is dumped alongside Greenlight, so the shared notes of past
meetings survive a restore.

It is restored apart from the other three databases. It is not in
`POSTGRES_MULTIPLE_DATABASES`, because the notes server creates it itself owned by
a role of the same name, and the initdb script would hand it to postgres instead.
Its objects keep their owner for the same reason, so `pg_restore` runs without
`--no-owner`. A backup taken before 4.0 carries no such dump and the step is
skipped.

## What an update leaves behind

Two volumes are left with nothing to read them: `mediasoup` and
`freeswitch-sounds`, the large one. Removing a volume cannot be undone, so that
is the administrator's call.

`freeswitch-meetings` is not one of them. It keeps the old name but 4.0 still
mounts it in bbb-web, apps-akka and recordings as the per-meeting scratch, so
removing it deletes live data.

`update-module.d/15cleanup` stops and disables the four dead units, removes their
containers, deletes the settings of services that no longer exist, and drops the
Etherpad keys from Redis.

Etherpad kept every pad in Redis rather than in a volume, so the pads outlive the
update with nothing left to read them. The cleanup deletes the key names no other
service could own. `session:`, `group:`, `groups` and `sessionstorage:` are
Etherpad's too, but a Redis that Greenlight and bbb-web share is no place to
delete a generic name blind, so those stay.

Stopping the four units is the slow part of the update. Their unit files are gone
by then, so systemd has no `ExecStop` left and falls back to `SIGTERM`, which
conmon ignores: each one burns its full 90s `TimeoutStopSec` before the `SIGKILL`.
They are stopped in one call rather than one at a time, which bounds the step by
a single timeout instead of four.

## Release notes

Etherpad pads are not converted. The shared notes of past meetings are gone after
the update, and so are the notes of any meeting running at that moment. What
survives is the copy inside a recording made before the update: the pad text is
in its `notes.html`, and that recording still plays under 4.0.

The spoken conference prompts disappear with FreeSWITCH. Those were recorded
voice, played into the conference audio from a sound pack, which is why the
module carried German and French packs. BigBlueButton 4.0 has no server-side
prompt at all: it plays short tones in each browser instead, `conf-muted.mp3` and
`conf-unmuted.mp3` among them. There is nothing left for an announcement language
to select, so the setting is gone rather than migrated.

The two mute-announcement settings go with it. The 4.0 equivalent,
`muteUnmuteAudioAlerts`, sits under `userSettingsProps`, so each participant
already controls that tone from their own client settings menu.

Administrators who want the disk back can remove `mediasoup` and
`freeswitch-sounds` by hand. Not `freeswitch-meetings`, which 4.0 still uses.

## Sources

- bigbluebutton/docker, branch `bbb-4.0.3`, compared with tag `v3.0.39`.
- `mod/livekit/livekit.yaml`, `mod/webrtc-sfu/config.yaml`,
  `mod/nginx/bbb/livekit.nginx` and `mod/bbb-shared-notes-server/entrypoint.sh`
  from that branch.
- livekit/livekit `config-sample.yaml` at tag `v1.13.11` for `node_ip`,
  `advertise_internal_ip` and the interface filter.
- Docker Hub tags of `alangecker/*` checked on 10 December 2026.
