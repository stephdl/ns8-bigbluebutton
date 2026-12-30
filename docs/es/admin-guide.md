# Guía del administrador

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · **Español** · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Esta guía es para el administrador de NS8 que gestiona el módulo. Quienes organizan reuniones y
quienes asisten tienen su propia [guía del usuario](user-guide.md). El funcionamiento interno
del módulo se describe en [arquitectura](architecture.md).

Los ejemplos usan la instancia `bigbluebutton1`.

## Requisitos

**Una instancia por nodo.** El módulo lleva la etiqueta `max-per-node=1`. Pide al nodo 9216
puertos UDP, y LiveKit, al reenviar el audio y el vídeo de todos, satura la CPU de un nodo
mucho antes que sus puertos.

**Una dirección IP pública accesible por UDP.** El audio y el vídeo de WebRTC no viajan por el
puerto HTTPS de Traefik. El rango UDP de LiveKit debe ser accesible desde Internet. El módulo
lo abre por sí mismo en el cortafuegos del nodo, pero un router situado delante del nodo debe
redirigirlo. Ajustes muestra el rango.

**TCP y UDP 3478 para el servidor TURN integrado, si lo activa.** Los participantes detrás de
un cortafuegos que bloquea UDP no pueden unirse sin TURN. El puerto es fijo, así que debe estar
libre en el nodo. Detrás de NAT, indique también la dirección LAN. Consulte
[STUN y TURN](#stun-y-turn).

**Un certificado en el que confíe el navegador, para el nombre de host del sitio.** Los
navegadores solo dan acceso al micrófono y a la cámara a una página segura. Sin un certificado
válido, cada participante se encuentra con una página de advertencia, y se queda sin micrófono
ni cámara hasta que la acepta. El certificado autofirmado predeterminado de Traefik lleva el
nombre del nodo, no el nombre del sitio. Confiar en él no sirve: el fallo es que el nombre de
host no coincide. Publique el nombre y use Let's Encrypt, o bien suba un certificado de una CA
interna. Al subirlo, Traefik rechaza un certificado autofirmado aislado con
`cert_verification_failed_chain`: quiere una cadena que pueda verificar.

Esto solo afecta al navegador. Greenlight se comunica con BigBlueButton dentro del pod, a
través de nginx, con un certificado que el módulo emite y en el que confía. Las salas arrancan
con o sin un certificado público.

## Dimensionamiento

BigBlueButton pide 8 núcleos y 16 GB para un servidor de este tipo. La pila arranca con menos,
y lo primero que se agota es la memoria, no la CPU.

**Lo que cuesta la pila antes de que nadie se una.** Los contenedores más pesados de una
instancia en reposo son `bbb-web`, con unos 760 MB, `apps-akka`, con unos 400 MB,
`webrtc-sfu`, con unos 350 MB y `bbb-graphql-server`, con unos 310 MB. Los demás están por debajo de
200 MB cada uno. Dos JVM, un motor Hasura, una aplicación Rails, un puente de señalización en
Node y el servidor multimedia LiveKit se ejecutan, haya o no una reunión. Cuente con que en un
nodo de este tamaño se vayan unos cuantos gigabytes en reposo.

**Núcleos.** LiveKit reenvía cada flujo de audio y vídeo a cada suscriptor sin transcodificar,
así que el coste crece con los participantes, no con el número de reuniones. La grabación es el
mayor consumidor, y está activada de forma predeterminada: su procesamiento compite con la
reunión en directo. Desactivarla devuelve capacidad.

**El ancho de banda rara vez es el límite**, gracias a `cameraQualityThresholds`. Cada cámara
baja a 100 kbps cuando una reunión alcanza 8 participantes, y después a 90, 70, 50, 40 y
30 kbps con 12, 15, 20, 25 y 30. Una reunión de 20 personas en la que cada una ve cinco cámaras
cuesta unos 20 × 5 × 50 kbps = 5 Mbps de subida, más unos 40 kbps de audio por participante. No
quite esos umbrales: un SFU multiplica cada kbps adicional por el número de receptores.

**Los puertos nunca son el límite.** Los 8192 puertos de LiveKit son muchos más que los
participantes que puede soportar un nodo de este tamaño.

**Qué esperar.** Con 8 vCPU y 7,5 GB y la grabación desactivada, unos 25 a 40 participantes con
cámara, o de 60 a 80 solo con audio. Es un orden de magnitud, deducido del consumo medido en
reposo y de cómo escalan los componentes. **No** es el resultado de una prueba de carga. Doblar
la memoria hasta 16 GB traslada el límite de la RAM a la CPU, que es donde lo sitúa el proyecto
original.

Un servidor sobrecargado no rechaza conexiones. El audio se entrecorta, las cámaras se congelan
y los clientes se reconectan. Vigile la memoria y la carga antes de la reunión importante, no
después.

## Instalación

```sh
add-module ghcr.io/stephdl/bigbluebutton:latest 1
```

La salida devuelve el nombre de la instancia:

```json
{"module_id": "bigbluebutton1", "image_name": "bigbluebutton", "image_url": "ghcr.io/stephdl/bigbluebutton:latest"}
```

Durante la instalación, el módulo toma del nodo 3 puertos TCP y 9216 puertos UDP, abre el rango
de LiveKit en el cortafuegos, genera sus secretos y detecta las direcciones pública y LAN del
nodo.

## Páginas del módulo

**Estado** muestra los servicios, las imágenes, los volúmenes y el estado del servidor TURN.

**Ajustes** contiene el nombre de host, Let's Encrypt, las direcciones, TURN, la grabación, las
funciones de las reuniones y el mensaje de bienvenida. Avisa cuando el certificado no coincide
con el nombre de host, o cuando la contraseña inicial sigue en uso.

**Grabaciones** enumera las grabaciones publicadas con su sala, propietario, inicio, fin y
duración. Elimina una grabación en los dos sitios, en Greenlight y en disco.

**Análisis** enumera los paneles de análisis del aprendizaje que siguen en disco, con un enlace
a cada uno, y los elimina.

## Configuración

Rellene la página Ajustes, o ejecute `configure-module`:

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

> **Advertencia:** guardar la configuración reinicia todos los servicios del módulo. Termina
> todas las reuniones en curso, sin previo aviso. Elija un momento tranquilo.

Todos los campos del ejemplo son obligatorios, excepto `lets_encrypt` y `turn_ext_secret`. La
acción reescribe la configuración entera: un campo ausente restablecería un ajuste. Lea los
valores actuales con `api-cli run module/bigbluebutton1/get-configuration`, cambie lo que
necesite y vuelva a enviar el resultado.

Tres campos se comportan de otra manera cuando se omiten. `lets_encrypt` vuelve a `false`.
`turn_enabled` mantiene su estado actual. `turn_ext_secret` mantiene su valor guardado, ya que
`get-configuration` solo devuelve `turn_ext_secret_set`. Envíe una cadena vacía para borrarlo.

`host` es el nombre de host del sitio, con al menos un punto. No debe estar usado por otra ruta
de Traefik. HTTP siempre se redirige a HTTPS: BigBlueButton no funciona sin él.

`public_address` es la dirección que usan los participantes para llegar al nodo. Se anuncia a
los navegadores, no se vincula en el nodo, así que una dirección pública es correcta incluso
detrás de NAT. Un valor vacío significa la dirección detectada en la instalación. La página
Ajustes puede detectar de nuevo las dos direcciones.

| Parámetro | Instalación nueva | Notas |
| --- | --- | --- |
| `private_address` | detectada | Indíquela cuando los participantes también se conecten desde la LAN. El servidor anuncia entonces las dos direcciones, así los clientes internos se conectan directamente en lugar de depender de la reflexión NAT. Vacía para anunciar solo la pública. |
| `turn_enabled` | `false` | Ejecuta eturnal en TCP y UDP 3478 y abre el puerto en el cortafuegos del nodo. Se rechaza si otro servicio ya ocupa el 3478, o si no se anuncia ninguna dirección IPv4 del nodo. Omítalo para mantener el estado actual. |
| `turn_ext_server` | vacío | Un servidor TURN adicional en otro host, para redes que solo permiten TCP 443. |
| `turn_ext_secret` | vacío | El secreto compartido de ese servidor. Obligatorio con él. Omítalo para mantener el valor guardado. |
| `enable_recording` | `true` | Las grabaciones capturan audio, vídeo, chat, notas compartidas y presentaciones. Si está desactivado, los contenedores de grabación se detienen. |
| `recording_max_age_days` | `0` | Cuánto tiempo permanece una grabación después de la reunión. `0` la conserva para siempre. En los demás casos, de 1 a 180 días. La eliminación pasa por `bbb-record --delete`, así la base de datos y los archivos publicados siguen siendo coherentes. |
| `welcome_message`, `welcome_footer` | vacío | Se muestra en el chat al empezar una reunión. |
| `enable_learning_dashboard` | `true` | Los moderadores pueden abrir un panel con el tiempo de conexión, el tiempo de habla, los mensajes de chat, los emojis y las respuestas a las encuestas de cada participante. El acceso es por enlace compartido, no por rol: quien tenga el enlace lo lee. |
| `enable_external_videos` | `true` | Un moderador puede reproducir una URL de YouTube o de un medio sincronizada para todos. El servidor no retransmite nada, pero cada navegador la descarga del tercero. |
| `enable_breakout_rooms` | `true` | Cada sala de trabajo es una reunión completa, así que dividir multiplica la carga. |
| `show_presentation_on_join` | `true` | Si el panel de la presentación está abierto cuando entra un participante. La presentación siempre se carga, ya que la pizarra necesita una superficie. `false` solo minimiza el panel. |
| `enable_audio_captions` | `false` | Subtítulos en directo. Véase más abajo. |
| `audio_captions_language` | `browserLanguage` | `browserLanguage`, `de-DE`, `en-US`, `es-ES`, `fr-FR`, `hi-IN`, `it-IT`, `ja-JP`, `pt-BR`, `ru-RU` o `zh-CN`. |
| `learning_dashboard_max_age_days` | `0` | Cuánto tiempo un panel sigue siendo legible después de la reunión. `0` lo conserva para siempre. En los demás casos, de 1 a 180 días. El proyecto original lo elimina 2 minutos después de la reunión, desde un temporizador que un reinicio pierde. En su lugar, la tarea de mantenimiento aplica este valor. |

### Subtítulos en directo

El reconocimiento se ejecuta en el navegador de quien habla, así que el nodo no soporta carga
adicional. El audio va al fabricante del navegador: Google para Chrome y Edge, Apple para
Safari. Firefox y los navegadores móviles no producen nada.

Una vez activados, cada participante se transcribe en cuanto activa su micrófono, y nadie puede
excluirse. Es intencionado: la accesibilidad no puede depender de que cada persona que habla
esté de acuerdo. Informe a los participantes. Quienes quieran leer los subtítulos los activan
con el botón CC, una vez por cada entrada en la reunión. Ese botón solo controla su propia pantalla.

`browserLanguage` sigue el navegador de cada participante, lo que conviene a un público
variado. Un idioma fijo es más predecible cuando todos hablan el mismo. El navegador no detecta
el idioma hablado: un navegador configurado en un idioma distinto del hablado transcribe frases
sin sentido.

## Primer inicio de sesión

Greenlight migra su base de datos al arrancar pero nunca la rellena, así que una instancia
nueva no tendría ningún administrador. El módulo crea una cuenta inicial cuando Greenlight está
listo:

| | |
| --- | --- |
| Correo | `admin@nethserver.org` |
| Contraseña | `Nethesis,1234` |

Esa contraseña se distribuye con este módulo, así que cualquiera la conoce. Inicie sesión, cree
su propia cuenta, asígnele el rol Administrador y después cambie o elimine la cuenta inicial.
El módulo comprueba la contraseña en cada `get-configuration`, y la página Ajustes avisa hasta
que se cambie.

La cuenta solo se crea cuando la instancia no tiene ningún administrador. Una vez que tenga el
suyo, eliminarla no hace que vuelva.

El módulo no cambia los ajustes de registro de Greenlight. Greenlight 3.9 empieza con Registro
abierto: cualquiera que llegue al sitio puede crear una cuenta. Para restringirlo, abra
Panel de Administración > Configuración del sitio > Registro, y elija Unirse por invitación o
Aprobar/Rechazar, o defina los dominios de correo permitidos.

### Correo de Greenlight

Greenlight envía sus correos, como las confirmaciones de registro, a través del smarthost del
clúster. El remitente es `no-reply@<host>`. Sin smarthost, un usuario nuevo no puede completar
un registro. Un cambio de smarthost solo reinicia Greenlight, así que no termina ninguna
reunión.

## STUN y TURN

```mermaid
flowchart LR
    A["Browser<br/>UDP open"] -- "UDP, LiveKit range" --> S["livekit"]
    B["Browser<br/>UDP blocked"] -- "TCP or UDP 3478" --> E["eturnal<br/>on the node"]
    E -- "UDP relay range" --> S
    C["Browser<br/>only TCP 443 open"] -- "TURNS 443" --> X["extra TURN server<br/>on another host"]
    X --> S
```

**El audio y el vídeo no necesitan ninguno de los dos.** LiveKit anuncia la dirección pública
del nodo, así que el navegador envía directamente a ella. No hay ningún ajuste de STUN: el
servidor TURN integrado responde a STUN cuando está en marcha.

**TURN es para el UDP bloqueado.** Un cliente cuyo cortafuegos bloquea el UDP saliente no puede
llegar a LiveKit. TURN retransmite su audio y su vídeo a través de un puerto al que sí puede
llegar.

**El servidor integrado.** `turn_enabled` ejecuta [eturnal](https://eturnal.net) en la red del
host, en TCP y UDP 3478. BigBlueButton da a cada cliente una entrada STUN y dos entradas TURN,
una por transporte, para el nombre de host del sitio. El audio, el vídeo y la pantalla
compartida usan todos ese puerto. eturnal retransmite desde una dirección IPv4 que pertenece al
nodo, así que detrás de NAT hay que definir `private_address`, o se rechaza la activación de
TURN. Solo retransmite a las direcciones que anuncia LiveKit, así que el resto de la LAN queda
fuera de su alcance. eturnal filtra por dirección, no por puerto: un participante puede llegar
a cualquier servicio UDP de esas direcciones, igual que con la configuración de coturn que
documenta BigBlueButton. Su secreto compartido se genera en la instalación y nunca sale del
nodo.

El propio relé ocupa los **últimos 1024 puertos UDP** asignados al módulo, después de los 8192
que ocupa LiveKit. Se vinculan en el host y se dejan a propósito fuera del cortafuegos: un
cliente solo habla con el 3478, y el relé llega a LiveKit sin salir del nodo. No los redirija
en un router.

Un cliente que no puede enviar UDP en absoluto no tiene otra vía de entrada. LiveKit está
configurado sin puerto ICE-TCP ni alternativa por TCP, así que TURN, integrado o externo, es el
único camino para esas redes.

El puerto es fijo, fuera del asignador de NS8. Activar el servidor falla si otro servicio lo
ocupa. Si otro lo toma más tarde, la página Estado lo muestra y los demás ajustes se siguen
guardando. Una restauración, clonación o traslado mantiene TURN activado: envíe el 3478 al
nuevo nodo en el router. Solo se desactiva cuando el nodo no tiene ninguna dirección IPv4 desde
la que retransmitir.

**El servidor TURN adicional es el último recurso.** Algunas redes lo bloquean todo salvo
TCP 443. Solo TURNS en el 443 consigue pasar, y aquí Traefik ya ocupa el 443. Por tanto, tiene
que estar en otro host, o venir de un proveedor. El audio y el vídeo van entonces por TCP y
TLS, y la calidad puede bajar. Configure `turn_ext_server`, por ejemplo
`turns:turn.example.org:443?transport=tcp`. Una opción es HAProxy en su cortafuegos, que
termine TLS y reenvíe al TCP 3478 de este nodo con el secreto integrado, guardado como
`TURN_SECRET` en `state/passwords.env`.

**El servidor TURN adicional necesita su secreto.** BigBlueButton admite un solo modo de
autenticación: `TurnServer.generatePasswordFor()` firma una credencial de corta duración con
`HMAC-SHA1(expiry:userId, secret)`, y el servidor TURN la vuelve a calcular a partir de su
propio `static-auth-secret`. Ponga ese valor en `turn_ext_secret`, o se rechazarán todas las
asignaciones. No existe un modo de usuario y contraseña.

**Pruébelo** con la página
[Trickle ICE](https://webrtc.github.io/samples/src/content/peerconnection/trickle-ice/), desde
un navegador que pueda llegar al nodo. El navegador hace el trabajo, así que un nombre solo de
LAN sirve. Genere en el nodo una credencial de una hora:

```sh
runagent -m bigbluebutton1 python3 -c 'import base64,hmac,hashlib,time,agent; s=agent.read_envfile("passwords.env")["TURN_SECRET"]; u=f"{int(time.time())+3600}:test"; print(u, base64.b64encode(hmac.new(s.encode(),u.encode(),hashlib.sha1).digest()).decode())'
```

Quite el servidor predeterminado, añada `turn:<host>:3478?transport=udp` con ese nombre de
usuario y esa contraseña, marque *relay*, y recopile los candidatos. Un candidato `relay`
significa que TURN funciona. Uno `srflx`, con *all* marcado, significa que STUN funciona.
Repita con `?transport=tcp`. Una contraseña incorrecta no debe dar ningún candidato `relay`. En
una reunión, `chrome://webrtc-internals` muestra `candidateType=relay` en el par activo cuando
el cliente pasó por TURN.

Para probar un punto de acceso STUN desde un shell, use `stunclient` del paquete
`stuntman-client`:

```sh
stunclient --mode full --localport 30000 turn.example.org 3478
```

Referencia del proyecto original:
[configuración del servidor TURN](https://docs.bigbluebutton.org/administration/turn-server/),
la configuración de coturn que este módulo sustituye por eturnal.

## Grabaciones

Con `enable_recording`, los contenedores de grabaciones y del grabador se ejecutan. Una
grabación se procesa después de la reunión y luego se publica como reproductor web. No hay
formato MP4.

La página Grabaciones las enumera, o bien:

```sh
api-cli run module/bigbluebutton1/list-recordings
```

Elimine una grabación desde esa página. La página quita primero la fila en Greenlight y después los
archivos mediante `bbb-record`. La lista nunca abre `events.xml`, donde están los nombres de
los participantes: solo muestra el propietario de la sala.

## Presentación predeterminada personalizada

Cada sala recibe `default.pdf` como primera diapositiva. El módulo incluye una. Ponga la suya
en `state/custom/`, con ese nombre exacto, para usarla en su lugar. Como `root` en el nodo:

```sh
cp yours.pdf /home/bigbluebutton1/.config/state/custom/default.pdf
chown -R bigbluebutton1:bigbluebutton1 /home/bigbluebutton1/.config/state/custom/
```

El `chown` es importante. Si el usuario del módulo no puede leer el archivo, la presentación
vuelve a ser la incluida, con un aviso en el diario del sistema, y la copia de seguridad lo
omite: restic también se ejecuta como el usuario del módulo.

Después, reinicie el módulo:

```sh
runagent -m bigbluebutton1 systemctl --user restart bigbluebutton
```

> **Advertencia:** esto termina todas las reuniones en curso. Los participantes se desconectan
> sin previo aviso. Elija un momento tranquilo.

Solo las reuniones creadas después usan el nuevo archivo. Un archivo que no sea un PDF se
rechaza, con un aviso en `journalctl --user -u bigbluebutton`, y se sigue usando el incluido.
Elimine `state/custom/default.pdf` y reinicie de nuevo para volver a él. El archivo se incluye
en la copia de seguridad.

Editar `state/overrides/default.pdf` no funciona: ese directorio se vuelve a generar en cada
arranque. La generación avisa cuando sobrescribe un archivo cambiado a mano.

Una sala cuyo propietario adjuntó una presentación en Greenlight recibe ese archivo *en lugar
de* `default.pdf`. Desvincule la presentación de la sala para recuperar `default.pdf`.

## Leer la configuración

```sh
api-cli run module/bigbluebutton1/get-configuration
```

También devuelve campos de solo lectura:

- `livekit_port_range`: el rango UDP que hay que redirigir desde Internet.
- `certificate_matches_host`: `false` cuando Traefik sirve un certificado para otro nombre.
- `turn_status`: `disabled`, `running`, `stopped` o `port_in_use`, este último cuando otro
  servicio ocupa el 3478.
- `turn_ext_secret_set`: si hay un secreto guardado para el servidor TURN adicional.
- `default_admin_password_in_use`: si la contraseña inicial sigue funcionando.

## Copia de seguridad, restauración, clonación y traslado

La copia de seguridad contiene el volumen de grabaciones, la base de datos de Greenlight, la
base de datos de las notas compartidas, la salida sin procesar del grabador, los archivos
subidos a Greenlight, los secretos y la presentación predeterminada personalizada. Deja fuera
Redis, los volúmenes temporales de cada reunión y las dos bases de datos de GraphQL, que
BigBlueButton vuelve a crear en cada arranque.

**Una restauración pierde todas las reuniones en curso, y las grabaciones que aún están
pendientes de procesar.** Los archivos sin procesar sobreviven, pero el trabajo que los
procesaría no.

Una restauración, clonación o traslado es una copia exacta: el mismo nombre de host, cuentas y
ajustes, solo Let's Encrypt está desactivado. El nombre de host no se rechaza, aunque el origen
todavía lo use. La copia recibe puertos nuevos. Apunte el DNS y el router al nuevo nodo,
redirija el nuevo rango de LiveKit y después active Let's Encrypt en Ajustes.
El secreto de TURN se conserva. Si las direcciones del nodo difieren de las guardadas, el
módulo anuncia las detectadas y avisa: compruébelas en Ajustes.

Clonar o trasladar de un nodo Rocky Linux a un nodo Debian falla en el último paso en NS8 core
3.22.0, para todas las aplicaciones, aunque la aplicación sigue funcionando. Consulte
[NethServer/dev#8232](https://github.com/NethServer/dev/issues/8232).

## Actualización

```sh
api-cli run update-module --data '{"module_url":"ghcr.io/stephdl/bigbluebutton:latest","instances":["bigbluebutton1"],"force":true}'
```

La actualización reinicia todos los servicios, así que termina las reuniones en curso. Añade
los secretos que le faltan a una instancia antigua, pide al nodo el puerto de señalización de
LiveKit, vuelve a calcular el reparto de puertos y elimina los contenedores de los servicios
que BigBlueButton 4.0 retiró.

El rango UDP público crece hasta 8192 puertos, ya que LiveKit toma los puertos que antes
ocupaba FreeSWITCH. El cortafuegos del nodo se adapta, pero hay que actualizar un router que
redirija el rango antiguo: el nuevo es más amplio. Ajustes lo muestra.

Actualice las imágenes de BigBlueButton en bloque. El proyecto original no admite mezclar
versiones, y las etiquetas fijadas en `build-images.sh` proceden de una misma referencia de
`bigbluebutton/docker`.

## Desinstalación

```sh
remove-module --no-preserve bigbluebutton1
```

## Resolución de problemas

Los participantes se unen pero no tienen audio ni vídeo: el rango de LiveKit no es accesible.
Compruebe la redirección en el router, y `public_address`. Desde la LAN, defina
`private_address`.

Sigue sin haber audio ni vídeo, y la dirección anunciada está en un túnel: a LiveKit se le
indica que ignore `wg0`, `docker0`, `podman0` y `cni-podman0`. `wg0` transporta la red mallada
del clúster, a la que ningún participante puede llegar, y ofrecerla solo hacía que cada cliente
remoto esperara a que ese candidato agotara el tiempo. Un nodo cuya dirección multimedia está
en una de esas interfaces no anuncia nada. A propósito, las interfaces VPN no figuran en esa
lista, así que un trabajador remoto que llega al nodo a través de una sigue teniendo audio y vídeo.

Las notas compartidas no se abren: `journalctl --user -u bbb-shared-notes-server-app`. El
contenedor vuelve a crear el rol y la base de datos `blocknote_app` en cada arranque, así que
la causa habitual es un Postgres que aún no está listo, y basta con reiniciar la unidad cuando
la base de datos esté disponible.

Los participantes ven una página de advertencia y no tienen micrófono: el certificado no
coincide con el nombre de host. Ajustes lo muestra.

Mostrar el entorno del módulo, con los rangos de puertos:

```sh
runagent -m bigbluebutton1 env | grep -E 'PORT|IP'
```

Convertirse en el usuario del módulo:

```sh
runagent -m bigbluebutton1
podman ps
```

Los secretos no están en el entorno. Están en `state/passwords.env`, con modo 0600, porque el
entorno del módulo se guarda en Redis en texto plano, donde cualquier módulo del nodo puede
leerlo.

Leer lo que está haciendo LiveKit:

```sh
runagent -m bigbluebutton1 podman logs livekit
```

Comprobar que LiveKit ocupa su puerto de señalización, y sus puertos UDP durante una reunión.
Filtre por el proceso, no por un rango de puertos:

```sh
ss -ltnp | grep livekit
ss -uanp | grep livekit
```

No espere ningún socket UDP cuando no hay ninguna reunión: los puertos se vinculan por flujo y
se liberan cuando este termina.

La tarea de mantenimiento se ejecuta 15 minutos después del arranque y luego cada 30 minutos.
El temporizador tiene `Persistent=true`, así que una ejecución perdida mientras el nodo estaba
apagado se lanza en el siguiente arranque:

```sh
systemctl --user status bigbluebutton-periodic.timer
journalctl --user -u bigbluebutton-periodic.service
```

Hace cuatro cosas, sin `set -e`, así que un fallo no detiene el resto.

Comprueba que aún existe una cuenta de administrador, y vuelve a crear la inicial si no.

Elimina los directorios de presentaciones subidas con más de **5 días**. Ese número está fijado
en el código en `bin/bigbluebutton-periodic`, no es un ajuste, y ninguna página lo muestra. Las
presentaciones subidas a una sala desaparecen al cabo de cinco días, configure lo que
configure.

Elimina los paneles de análisis del aprendizaje que superan `learning_dashboard_max_age_days`.

Elimina las grabaciones que superan `recording_max_age_days`, tanto las publicadas como las sin
procesar. Primero se borra la fila de Greenlight; si eso falla, los archivos se dejan, así que
una grabación nunca desaparece del disco mientras siga apareciendo en la interfaz.
