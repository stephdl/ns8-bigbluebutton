# ns8-bigbluebutton

[English](README.md) · [Français](README.fr.md) · **Español** · [Italiano](README.it.md) · [Deutsch](README.de.md)

[BigBlueButton](https://bigbluebutton.org/) 4.0 para [NethServer 8](https://github.com/NethServer/ns8-core),
adaptado a partir de la pila compose de la comunidad
[bigbluebutton/docker](https://github.com/bigbluebutton/docker). Celebre videorreuniones con
audio, cámaras, pantalla compartida, pizarra, notas compartidas, encuestas y grabaciones, desde
un navegador. [Greenlight](https://github.com/bigbluebutton/greenlight) es la interfaz de
entrada: los usuarios inician sesión, crean salas y envían el enlace a sus invitados.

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

Quince contenedores se ejecutan en modo rootless con podman, dieciséis con el servidor TURN
integrado. Doce comparten un pod detrás de Traefik. LiveKit, el SFU y el grabador se ejecutan
en la red del host, porque el audio y el vídeo no deben pasar por un relé en espacio de
usuario.

## Patrocinador

La adaptación de BigBlueButton a NethServer 8 fue financiada por
[Constance Associés](https://www.constance-associes.fr/). Damos las gracias a
Nicolas Braun, que patrocinó el trabajo y pidió que se publicara bajo la
licencia GPL-3.0-or-later en lugar de mantenerlo privado, para que cualquiera
pueda ejecutarlo, estudiarlo y mejorarlo.

## Documentación

- [Guía del administrador](docs/es/admin-guide.md): para el administrador de NS8. Requisitos y
  dimensionamiento, instalación, configuración, primer inicio de sesión, TURN, grabaciones,
  presentación predeterminada, copia de seguridad, actualización, resolución de problemas.
- [Guía del usuario](docs/es/user-guide.md): para quienes organizan reuniones y quienes asisten.
  Iniciar sesión, salas, unirse desde un navegador, micrófono y cámara, grabaciones.
- [Arquitectura](docs/es/architecture.md): contenedores, puertos, el pod y la red del host,
  mantenimiento, copia de seguridad, diferencias con el proyecto original, acciones.
- [Topología de servicios](docs/service-topology.md) (en inglés): qué hace cada unidad de
  systemd, y en qué orden.
- [Análisis del empaquetado](docs/packaging-analysis.md) (en inglés): lo que exigió la
  adaptación, con referencias al código fuente original.
- [Paso a BigBlueButton 4](docs/bbb4-migration.md) (en inglés): el análisis en el que se basa
  el paso a la 4.0.

## Inicio rápido

El nodo necesita una dirección IP pública accesible por UDP, y un nombre de host con un
certificado en el que confíen los navegadores. Lea primero los requisitos en la guía del
administrador.

```sh
add-module ghcr.io/stephdl/bigbluebutton:latest 1
```

La salida devuelve el nombre de la instancia, por ejemplo `bigbluebutton1`. El módulo detecta
las direcciones pública y LAN del nodo. Después, rellene en la página Ajustes el nombre de host
y Let's Encrypt, y compruebe las direcciones.

Redirija el rango UDP de LiveKit que se muestra en Ajustes desde su router al nodo. Sin eso,
los participantes se unen pero no tienen audio ni vídeo.

Abra `https://<host>/` e inicie sesión con la cuenta inicial `admin@nethserver.org`, contraseña
`Nethesis,1234`. Esa contraseña es pública: cree su propio administrador y después cambie o
elimine esta cuenta.

## Limitaciones conocidas

- Una instancia por nodo. Ocupa 9216 puertos UDP y satura la CPU mucho antes.
- Guardar la configuración reinicia todos los servicios, así que termina las reuniones en curso.
- Una restauración, una clonación o una actualización también terminan las reuniones en curso.
  Una restauración pierde las grabaciones que aún están pendientes de procesar.
- Las grabaciones solo ofrecen el reproductor web, no MP4.
- Sin acceso telefónico SIP, sin Collabora, sin webhooks, sin exportador de Prometheus.
- Una restauración, clonación o traslado desactiva Let's Encrypt. Vuelva a activarlo cuando el
  DNS apunte al nuevo nodo.

## Pruebas

Las pruebas unitarias de `detect-addresses` y `render-overrides` solo necesitan podman. Se
ejecutan en un contenedor para Python 3.11 y 3.13, las versiones del núcleo de NS8, y no tocan
ningún nodo:

```sh
tests/unit/run.sh
```

La CI las ejecuta antes de construir las imágenes.

Las pruebas de Robot Framework de [tests/](tests/) se ejecutan en un nodo NS8. Instalan el
módulo, comprueban los rangos de puertos, los secretos, LiveKit, los subtítulos, el servidor
TURN, la API con una reunión real, Greenlight, la admisión de un participante y el temporizador
de mantenimiento, y después eliminan el módulo.

Con `-v SCENARIO:update`, instalan primero la versión de la forja stephdl, después la actualizan
a la imagen que se prueba y comprueban que el estado se conserva. La CI ejecuta el escenario
`install` en una máquina virtual QEMU con 12 GB de memoria.

El ejecutor está en `ns8-github-actions`, compartido por todos los módulos. Instálelo una vez:

```sh
curl -o /tmp/run-ns8-tests https://raw.githubusercontent.com/NethServer/ns8-github-actions/v1/scripts/test-module.sh
install -m 0755 -Z /tmp/run-ns8-tests ~/.local/bin
```

Después, desde este directorio:

```sh
run-ns8-tests <NODE_ADDR> ghcr.io/stephdl/bigbluebutton:latest
```

Añada `RUN_UI_TESTS=true` para ejecutar también los casos etiquetados como `ui`, que capturan
las páginas del módulo en cluster-admin en `tests/outputs/browser/screenshot/`.

## Traducciones

La interfaz está traducida al inglés, francés, italiano, alemán, español, portugués, portugués
de Brasil y euskera, en `ui/public/i18n/<lang>/translation.json`. Este README y las páginas de
`docs/` están traducidos al francés, español, italiano y alemán, en `README.<lang>.md` y
`docs/<lang>/`. La topología de servicios, el análisis del empaquetado y la página de
BigBlueButton 4 se mantienen en inglés.
