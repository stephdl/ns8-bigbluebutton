# Arquitectura

[English](../architecture.md) · [Français](../fr/architecture.md) · **Español** · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Cómo funciona ns8-bigbluebutton por dentro. Para el uso diario del módulo, consulte la
[guía del administrador](admin-guide.md). Qué hace cada unidad de systemd, y en qué orden, está
en la [topología de servicios](../service-topology.md) (en inglés). Las razones de las decisiones
sobre puertos y modo rootless están en el
[análisis del empaquetado](../packaging-analysis.md) (en inglés).

## Red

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

El pod publica dos puertos en la interfaz de loopback del nodo: nginx, detrás de Traefik, y
Redis, para los contenedores de la red del host. Nada del pod es accesible desde fuera.

Dentro del pod, cada par se resuelve a `127.0.0.1` mediante `--add-host`. BigBlueButton es un
producto para un solo host: el direccionamiento `10.7.7.x` de `bigbluebutton/docker` solo
existe para encajar en compose. Ninguno de los doce servicios entra en conflicto por un puerto,
así que no se renumeró nada. El pod llega a `livekit` y `webrtc-sfu` en `10.0.2.2`, el loopback
del nodo visto desde slirp4netns.

LiveKit, el SFU y el grabador se ejecutan en la red del host. LiveKit transporta el audio, las
cámaras y la pantalla compartida. Dentro del pod, cada paquete multimedia atravesaría
rootlessport en espacio de usuario.

## Componentes

| | Contenedores |
| --- | --- |
| **Pod** | postgres, redis, bbb-web, nginx, greenlight, bbb-shared-notes-server, bbb-export-annotations, apps-akka, bbb-graphql-server, bbb-graphql-actions, bbb-graphql-middleware, recordings |
| **Red del host** | livekit, webrtc-sfu, bbb-webrtc-recorder, eturnal cuando TURN está activado |

Las imágenes proceden de `bigbluebutton/docker` en BigBlueButton 4.0.3, con LiveKit 1.13.11,
Greenlight 3.9.4, PostgreSQL 16, Redis 8 y eturnal 1.12.3. Están fijadas en
`build-images.sh`.

`recordings` y `bbb-webrtc-recorder` solo se ejecutan con `enable_recording`. `eturnal` solo se
ejecuta con `turn_enabled`. En caso contrario, `configure-module` los detiene y los desactiva.

## Puertos

| | Rango | Accesible desde |
| --- | --- | --- |
| RTC de LiveKit | 8192 UDP, asignados | Internet |
| relé de eturnal | 1024 UDP, asignados | solo el nodo |
| TURN y STUN | 3478 TCP y UDP, fijo, solo si está activado | Internet |
| nginx, Redis | 2 TCP, asignados | el loopback del nodo |
| señalización de LiveKit | 1 TCP, asignado | solo el nodo |

```mermaid
flowchart LR
    A["9216 UDP ports<br/>from the core"] --> M["first 8192<br/>LiveKit, public"]
    A --> T["last 1024<br/>eturnal relay"]
```

`bin/apply-port-layout` divide una asignación UDP en dos rangos. Se ejecuta en la creación, en
cada configuración y en la actualización, así una restauración o clonación en otro nodo nunca
reutiliza los números del nodo antiguo. El rango del relé se recorta de la asignación en lugar
de pedirse bajo demanda: el núcleo no puede liberar solo una parte de los puertos UDP de un
módulo, sino todos a la vez. El valor predeterminado 16384-32768 del proyecto original de LiveKit no se usa: se
solapa con el intervalo 20000-45000 del asignador de NS8.

El puerto de señalización de LiveKit es el tercer puerto TCP. LiveKit lo vincula él mismo en el
espacio de nombres del host, y el nginx del pod hace de proxy de `/livekit/` hacia él en
`10.0.2.2`.

El cortafuegos del nodo abre el rango de LiveKit, y TCP y UDP 3478 cuando TURN está activado.
Nada más.

## Configuración y secretos

`configure-module` escribe los ajustes en el entorno del módulo. Después,
`bin/render-overrides` genera los archivos de configuración de los contenedores en
`state/overrides/`, y todos los servicios se reinician.

Los secretos están en `state/passwords.env`, con modo 0600, nunca en el entorno: el entorno se
guarda en Redis en texto plano, donde cualquier módulo del nodo puede leerlo.
`generate-secrets` crea siete en la instalación: `SHARED_SECRET`, `POSTGRES_PASSWORD`,
`HASURA_GRAPHQL_ADMIN_SECRET`, `RAILS_SECRET`, `TURN_SECRET`, y desde la 4.0 `LIVEKIT_SECRET` y
`PAGE_TOKEN_SECRET`. La actualización y la restauración añaden los que le faltan a una
instancia antigua, y la actualización borra los tres que dejó la 3.x. `TURN_EXT_SECRET` es la
excepción: viene del formulario Ajustes, no del generador.

Un secreto en un argumento de podman aparecería en `ps` y en `systemctl show`, así que
`render-overrides` escribe en su lugar otros cuatro archivos, todos con modo 0600 y ninguno incluido en la
copia de seguridad, ya que se vuelven a generar en cada configuración: `state/eturnal.env`,
`state/overrides/greenlight.env`, `state/overrides/bbb-webrtc-recorder.env` y
`state/overrides/livekit.yaml`.

`render-overrides` también emite el certificado interno. Varios contenedores llaman al sitio
por su nombre público y validan lo que responde, así que el pod sirve un certificado
autofirmado para `TRAEFIK_HOST` en su propio 443. Solo se vuelve a emitir cuando el nombre de
host deja de coincidir, por lo que un cambio de nombre necesita un reinicio para asentarse.
Traefik no puede proporcionarlo: `upload-certificate` rechaza uno autofirmado salvo que todo el
nodo pase a la verificación selfsign, y eso no le corresponde decidirlo a este módulo.

Greenlight obtiene sus ajustes SMTP de `bin/discover-smarthost`, en cada arranque de
`greenlight-app`. El evento `smarthost-changed` solo reinicia Greenlight.

## Mantenimiento

`bigbluebutton-periodic.timer` se ejecuta 15 minutos después del arranque y luego cada
30 minutos. Sustituye al contenedor `periodic` del proyecto original. En orden:

1. crea el administrador inicial, por si la base de datos no estaba lista cuando arrancó
   Greenlight,
2. elimina los directorios de presentaciones subidas con más de 5 días,
3. elimina los paneles de análisis del aprendizaje que superan
   `learning_dashboard_max_age_days`, salvo que sea `0`,
4. elimina las grabaciones que superan `recording_max_age_days`, cuando la grabación está
   activada y la retención no es `0`.

El fallo de una tarea no detiene las demás.

## Copia de seguridad y restauración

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

`module-dump-state` vuelca la base de datos de Greenlight y `blocknote_app`, las notas
compartidas, antes de la copia de seguridad. Las dos bases de datos de GraphQL se dejan fuera:
`bbb-graphql-server` borra y vuelve a crear `bbb_graphql` en cada arranque, y aplica los
metadatos de `hasura_app` desde la imagen.

`restore-module` copia de vuelta la configuración, carga los volcados en un contenedor
PostgreSQL temporal, añade los secretos que faltan y después ejecuta `configure-module` con la
configuración del origen y Let's Encrypt desactivado. El nombre de host se acepta aunque el
origen todavía lo use: `configure-module` solo comprueba uno nuevo. TURN solo se desactiva
cuando el nodo no tiene ninguna dirección desde la que retransmitir. Una instancia que nunca se
configuró sigue así. Una copia de seguridad hecha antes de la 4.0 no lleva el volcado de las
notas, y la restauración lo omite. Cuando las direcciones detectadas en el nuevo nodo difieren
de las guardadas, anuncia las detectadas.
`clone-module` ejecuta los mismos últimos pasos. No carga ningún volcado: el núcleo copia los
volúmenes, incluida la base de datos.

## Actualización

`update-module.d` ejecuta en orden:

| Paso | Hace |
| --- | --- |
| `05secrets` | añade los secretos que le faltan a una instancia antigua, y descarta los obsoletos |
| `08livekit-port` | pide al nodo el tercer puerto TCP, para las instancias instaladas antes de LiveKit |
| `10port-layout` | vuelve a calcular el reparto de puertos, para las instancias sin rango de relé |
| `15cleanup` | detiene, desactiva y limpia el estado fallido de las unidades que BigBlueButton 4.0 retiró, elimina sus contenedores, borra sus variables de entorno y quita de Redis las claves huérfanas de Etherpad. Deja los volúmenes `mediasoup` y `freeswitch-sounds` para el administrador |
| `20restart` | hace try-restart de cada unidad, ya que systemd no propaga un reinicio, y además habilita e inicia `livekit` y `bbb-shared-notes-server-app`, que son nuevos en la 4.0 y de otro modo se omitirían |

## Diferencias con el proyecto original

La adaptación no es una traducción directa de `bigbluebutton/docker`:

- **coturn se sustituye por eturnal, desactivado de forma predeterminada.** La plantilla
  original fija en el código `turns:${DOMAIN}:443`, que entra en conflicto con Traefik, y
  siempre genera el bean `turn0`. Aquí los beans solo existen mientras `turn_enabled` es true.
- **Sin ajuste de STUN.** `sample.env` incluye un servidor STUN público de un tercero, que
  recibiría la dirección IP de cada participante. Aquí LiveKit anuncia su propia dirección, y
  el servidor TURN integrado responde a STUN.
- **Greenlight es la interfaz de entrada**, en la raíz del sitio, con un administrador inicial.
  La API de BigBlueButton sigue disponible para otra interfaz.
- **haproxy se sustituye por Traefik**, y `periodic` por un temporizador de systemd.
- **Collabora, los webhooks y el exportador de Prometheus no están incluidos.**
- **El acceso telefónico SIP está desactivado.** El proyecto original lo mantiene detrás de
  `ENABLE_SIP_DIALIN`, con FreeSWITCH y `livekit-sip`. Aquí no se distribuye ninguna de las dos
  imágenes, así que el puerto 5060 nunca se vincula y no entra en conflicto con
  ns8-nethvoice-proxy en el mismo nodo.
- **Las grabaciones solo ofrecen el reproductor web, no MP4.** El formato `video` no está
  incluido en la imagen de grabaciones del proyecto original.
- **El panel de análisis del aprendizaje recibe sus datos.** El nginx del proyecto original
  apunta `/learning-analytics-dashboard/` solo a la aplicación, mientras que `bbb-web` escribe
  el JSON de cada reunión en `/var/bigbluebutton/learning-dashboard`. Nada lo servía, así que
  el panel se abría vacío una vez terminada la reunión. Este módulo añade la ubicación que
  faltaba.

## Acciones

| Acción | Hace |
| --- | --- |
| `create-module` | puertos TCP, detección de direcciones, secretos, reparto de puertos y cortafuegos |
| `configure-module` | valida, define la ruta, el entorno y TURN, genera los overrides, reinicia todos los servicios |
| `get-configuration` | lee la configuración, el rango de puertos, el estado del certificado y de TURN, el estado de la contraseña inicial |
| `detect-addresses` | detecta de nuevo las direcciones pública y LAN |
| `list-recordings`, `delete-recording` | grabaciones publicadas con su propietario en Greenlight, eliminación en los dos sitios |
| `list-learning-dashboards`, `delete-learning-dashboard` | paneles que siguen en disco |
| `clone-module`, `restore-module` | copia y restauración |
| `destroy-module` | elimina las reglas del cortafuegos |
