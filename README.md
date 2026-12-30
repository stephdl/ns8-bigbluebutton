# ns8-bigbluebutton

**English** · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

[BigBlueButton](https://bigbluebutton.org/) 4.0 for [NethServer 8](https://github.com/NethServer/ns8-core),
ported from the community [bigbluebutton/docker](https://github.com/bigbluebutton/docker)
compose stack. Run video meetings with audio, cameras, screen sharing, a whiteboard, shared
notes, polls and recordings, from a browser. [Greenlight](https://github.com/bigbluebutton/greenlight)
is the front end: users sign in, create rooms and send the link to their guests.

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

Fifteen containers run rootless under podman, sixteen with the built-in TURN server. Twelve
share one pod behind Traefik. LiveKit, the SFU and the recorder run on the host network, because
audio and video must not cross a userspace relay.

## Sponsor

The port of BigBlueButton to NethServer 8 was funded by
[Constance Associés](https://www.constance-associes.fr/). Our thanks go to
Nicolas Braun, who sponsored the work and asked for it to be published under
the GPL-3.0-or-later rather than kept private, so that anyone can run, study
and improve it.

## Documentation

- [Admin guide](docs/admin-guide.md): for the NS8 administrator. Requirements and sizing,
  install, settings, first sign-in, TURN, recordings, default presentation, backup, update,
  troubleshooting.
- [User guide](docs/user-guide.md): for meeting hosts and attendees. Sign in, rooms, join from a
  browser, microphone and camera, recordings.
- [Architecture](docs/architecture.md): containers, ports, the pod and the host network,
  maintenance, backup, differences from upstream, actions.
- [Service topology](docs/service-topology.md): what each systemd unit does, and in which order.
- [Packaging analysis](docs/packaging-analysis.md): what the port required, with references into
  the upstream sources.
- [Moving to BigBlueButton 4](docs/bbb4-migration.md): the analysis behind the move to 4.0.

## Quick start

The node needs a public IP address reachable over UDP, and a host name with a certificate the
browsers trust. Read the requirements in the admin guide first.

```sh
add-module ghcr.io/stephdl/bigbluebutton:latest 1
```

The output returns the instance name, for example `bigbluebutton1`. The module detects the
public and LAN addresses of the node. Then fill in the Settings page: the host name, Let's
Encrypt, and check the addresses.

Forward the LiveKit UDP range shown in Settings from your router to the node. Without it,
participants join but get no audio and no video.

Open `https://<host>/` and sign in with the bootstrap account `admin@nethserver.org`, password
`Nethesis,1234`. That password is public: create your own administrator, then change or delete
this account.

## Known limits

- One instance per node. It takes 9216 UDP ports and saturates the CPU well before.
- Saving the settings restarts every service, so it ends the meetings in progress.
- A restore, a clone or an update also ends the meetings in progress. A restore loses the
  recordings still waiting to be processed.
- Recordings give the web player only, not MP4.
- No SIP dial-in, no Collabora, no webhooks, no Prometheus exporter.
- A restore, clone or move turns Let's Encrypt off. Turn it on again once the DNS points to the
  new node.

## Testing

The unit tests of `detect-addresses` and `render-overrides` need only podman. They run in a
container for Python 3.11 and 3.13, the versions of the NS8 core, and touch no node:

```sh
tests/unit/run.sh
```

The CI runs them before it builds the images.

The Robot Framework tests in [tests/](tests/) run on an NS8 node. They install the module, check
the port ranges, the secrets, LiveKit, the subtitles, the TURN server, the API with a real
meeting, Greenlight, the admission of a participant and the maintenance timer, then remove the
module.

With `-v SCENARIO:update`, they install the release of the stephdl forge first, then update it
to the image under test and check that the state survives. The CI runs the `install` scenario
in a QEMU virtual machine with 12 GB of memory.

The runner lives in `ns8-github-actions`, shared by every module. Install it once:

```sh
curl -o /tmp/run-ns8-tests https://raw.githubusercontent.com/NethServer/ns8-github-actions/v1/scripts/test-module.sh
install -m 0755 -Z /tmp/run-ns8-tests ~/.local/bin
```

Then, from this directory:

```sh
run-ns8-tests <NODE_ADDR> ghcr.io/stephdl/bigbluebutton:latest
```

Add `RUN_UI_TESTS=true` to also run the cases tagged `ui`, which capture the module pages of
cluster-admin in `tests/outputs/browser/screenshot/`.

## Translations

The UI is translated into English, French, Italian, German, Spanish, Portuguese, Brazilian
Portuguese and Basque, in `ui/public/i18n/<lang>/translation.json`. This README and the pages
of `docs/` are translated into French, Spanish, Italian and German, in `README.<lang>.md` and
`docs/<lang>/`. The service topology, the packaging analysis and the BigBlueButton 4 page stay
in English.
