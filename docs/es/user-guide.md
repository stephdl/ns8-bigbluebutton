# Guía del usuario

[English](../user-guide.md) · [Français](../fr/user-guide.md) · **Español** · [Italiano](../it/user-guide.md) · [Deutsch](../de/user-guide.md)

Esta guía es para las personas que organizan reuniones y las que se unen a ellas. Su
administrador le da la dirección, como `https://bbb.example.org/`.

Las pantallas provienen de [Greenlight](https://github.com/bigbluebutton/greenlight) 3.9 y
BigBlueButton 4.0. Los nombres de botones y menús que aparecen a continuación son los de la
traducción al español de esa versión.

## Qué necesita

Un navegador reciente: Chrome, Edge, Firefox o Safari, en un ordenador o en un teléfono. No hay
que instalar nada.

El navegador pide permiso para usar el micrófono y la cámara cuando usted se une. Permítalos.
Si antes la página muestra una advertencia de seguridad, avise a su administrador: el
certificado del sitio es incorrecto, y el navegador no dará acceso al micrófono ni a la cámara.

Unos auriculares con micrófono dan el mejor sonido. Sin ellos, los demás pueden oír su propio
eco.

## Organizar una reunión

```mermaid
flowchart LR
    S["Sign in<br/>to Greenlight"] --> R["Create Room"]
    R --> L["Copy Join Link"]
    L -- "mail, chat" --> G["Guests"]
    R --> M["Start Meeting"]
    G -- "Join Meeting" --> M
```

1. Abra la dirección e inicie sesión. Si no tiene cuenta, regístrese, o pídasela a su
   administrador: puede que el registro de cuentas nuevas esté cerrado.
2. Haga clic en **Crear sala**, y póngale un nombre. Una sala es permanente: reutilícela para
   todas las reuniones del mismo grupo.
3. Haga clic en **Copiar enlace de reunión**, y envíeselo a sus invitados. No necesitan cuenta.
4. Haga clic en **Iniciar reunión**. Los invitados que lleguen antes que usted esperan, y se
   unen en cuanto usted la inicia.

En la configuración de la sala, puede pedir un **Código de acceso**, exigir la aprobación del
moderador antes de unirse, o dejar que todos se unan como moderadores. Su administrador decide
cuáles de estas opciones puede usted cambiar.

El moderador, de forma predeterminada el propietario de la sala, puede silenciar a los
participantes, compartir una presentación, crear salas de trabajo, iniciar una encuesta y
grabar cuando la reunión lo permite.

## Unirse a una reunión

1. Abra el enlace que ha recibido.
2. Escriba su nombre, y el código de acceso si la sala tiene uno.
3. Haga clic en **Unirse a la reunión**.
4. Elija **Micrófono** y haga la prueba de eco, o **Oyente** si no va a hablar.
5. Encienda la cámara con el botón de la cámara, si lo desea.

Si no oye nada y los demás no le oyen, puede que su red bloquee el audio y el vídeo. Pruebe con
otra red. Su administrador puede activar un servidor de retransmisión para este caso.

## En la reunión

El chat, las notas compartidas, la pizarra, las encuestas y la pantalla compartida están en la
ventana de la reunión. Su navegador emite un tono corto cuando su micrófono se corta o se
vuelve a abrir. Puede desactivar ese tono en sus propios ajustes, en los tres puntos de la
parte superior derecha. No hay ningún anuncio hablado ni ningún idioma que elegir: el servidor
ya no habla.

Lo que escribe en las notas compartidas permanece en la sala. Sobrevive a la reunión y se
conserva en la copia de seguridad del servidor, así que lo vuelve a encontrar en la siguiente
sesión.

Cuando su administrador los ha activado, los subtítulos en directo muestran lo que se dice.
Haga clic en el botón **CC** para verlos. Los genera el navegador de quien habla, así que una
persona que habla desde Firefox o desde un teléfono no tiene subtítulos. El audio de quienes
hablan se envía entonces a Google o Apple, el fabricante de su navegador.

La calidad de la cámara baja por sí sola cuando se une mucha gente. Así la reunión sigue siendo
fluida.

## Grabaciones

Cuando la sala graba, Greenlight puede pedir a cada participante que lo acepte antes de unirse.
La grabación se procesa después de que termine la reunión. Entonces aparece en la lista
**Grabaciones** de la sala, como reproductor web, no como archivo de vídeo.

Su administrador puede eliminar las grabaciones al cabo de un número de días determinado.

## Panel de análisis del aprendizaje

Cuando su administrador lo ha activado, el moderador puede abrir un panel de análisis del
aprendizaje. Muestra, de cada participante, el tiempo conectado, el tiempo de habla, los
mensajes de chat, los emojis y las respuestas a las encuestas. Cualquiera que tenga su enlace
puede leerlo, así que compártalo con cuidado.
