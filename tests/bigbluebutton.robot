*** Settings ***
Library    SSHLibrary
Library    Collections
Library    String

*** Variables ***
${CLUSTER_USER}     admin
${CLUSTER_PASSWORD}    Nethesis,1234
# configure-module requires a public address: LiveKit has to announce
# something, and the module refuses to configure without it. Any address works
# for these tests, since nothing here establishes a real WebRTC session.
${TEST_PUBLIC_ADDRESS}    192.0.2.10
${TEST_HOST}              bbb.test.local
${SCENARIO}               install
# Restarted by update-module.d/20restart, so each one must come back. The
# recording units are left out: the suite configures with recording disabled.
@{UNITS}    bigbluebutton.service    postgres-app.service    redis-app.service
...    livekit.service    bbb-web-app.service    bbb-shared-notes-server-app.service
...    apps-akka-app.service
...    bbb-graphql-actions-app.service    bbb-graphql-server-app.service
...    bbb-graphql-middleware-app.service    bbb-export-annotations-app.service
...    nginx-app.service    greenlight-app.service    webrtc-sfu.service

*** Test Cases ***
Check if bigbluebutton is installed correctly
    # The update scenario starts from the stable release users run, and reaches
    # the image under test through update-module below.
    IF    '${SCENARIO}' == 'update'
        Enable the stephdl forge
        ${image} =    Set Variable    bigbluebutton
    ELSE
        ${image} =    Set Variable    ${IMAGE_URL}
    END
    ${output}  ${rc} =    Execute Command    add-module ${image} 1
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    &{output} =    Evaluate    ${output}
    Set Suite Variable    ${module_id}    ${output.module_id}

Check if the port ranges were allocated
    # The platform allocates from the labels in build-images.sh, and
    # bin/apply-port-layout splits the UDP range. If any of these are missing
    # the units will start with empty port variables.
    #
    # Only the two the stable release and this one share: the update scenario is
    # still running the stable image here, and reaches 4.0 further down.
    ${output} =    Execute Command    runagent -m ${module_id} env
    Should Contain    ${output}    NGINX_PORT=
    Should Contain    ${output}    REDIS_PORT=

Check if the LiveKit ports were allocated
    Skip If    '${SCENARIO}' == 'update'    the stable release has no LiveKit yet, the update test covers it
    ${output} =    Execute Command    runagent -m ${module_id} env
    Should Contain    ${output}    LIVEKIT_PORT=
    Should Contain    ${output}    LIVEKIT_MIN_PORT=
    Should Contain    ${output}    LIVEKIT_MAX_PORT=

Check if the LiveKit range is the expected size
    Skip If    '${SCENARIO}' == 'update'    the stable release has no LiveKit yet, the update test covers it
    LiveKit range should be    8192

Check if the secrets file is not world readable
    # These must never reach the environment: agent.set_env writes to Redis in
    # plain text, readable by every module on the node.
    ${mode} =    Execute Command
    ...    stat -c %a /home/${module_id}/.config/state/passwords.env
    Should Be Equal As Strings    ${mode}    600
    ${output} =    Execute Command    runagent -m ${module_id} env
    Should Not Contain    ${output}    SHARED_SECRET=
    Should Not Contain    ${output}    LIVEKIT_SECRET=

Check if bigbluebutton can be configured
    Configure module    false    browserLanguage

Check if configure-module refuses a missing public address
    # Without it LiveKit announces nothing and participants get no media, so
    # the schema must reject it rather than let the module start half-broken.
    ${rc} =    Execute Command
    ...    api-cli run module/${module_id}/configure-module --data '{"host":"${TEST_HOST}"}'
    ...    return_rc=True  return_stdout=False
    Should Not Be Equal As Integers    ${rc}  0

Check if get-configuration mirrors what was set
    ${output} =    Execute Command    api-cli run module/${module_id}/get-configuration
    # json.loads rather than Evaluate: the payload carries false, which Python
    # reads as an undefined name.
    &{config} =    Evaluate    json.loads('''${output}''')    modules=json
    Should Be Equal As Strings    ${config.host}    ${TEST_HOST}
    Should Be Equal As Strings    ${config.public_address}    ${TEST_PUBLIC_ADDRESS}
    # Renamed from mediasoup_port_range in 4.0, so only the image under test has it.
    IF    '${SCENARIO}' != 'update'
        Dictionary Should Contain Key    ${config}    livekit_port_range
    END

Record the state before the update
    Skip If    '${SCENARIO}' != 'update'    scenario is ${SCENARIO}, nothing to update
    # Greenlight runs its migrations at boot, so wait for it before writing.
    Wait Until Keyword Succeeds    300s    5s    Greenlight should answer
    Greenlight query    CREATE TABLE upgrade_probe (note text); INSERT INTO upgrade_probe VALUES ('pre-update');
    Execute Command    runagent -m ${module_id} podman exec greenlight-app touch /usr/src/app/storage/upgrade-probe
    Execute Command    runagent -m ${module_id} bash -c 'mkdir -p custom && touch custom/upgrade-probe'
    ${state} =    Module state
    Set Suite Variable    ${before}    ${state}

Check if bigbluebutton survives the update
    Skip If    '${SCENARIO}' != 'update'    scenario is ${SCENARIO}, nothing to update
    ${rc} =    Execute Command
    ...    api-cli run update-module --data '{"force":true,"module_url":"${IMAGE_URL}","instances":["${module_id}"]}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${image} =    Execute Command    runagent -m ${module_id} printenv IMAGE_URL
    Should Be Equal As Strings    ${image}    ${IMAGE_URL}
    Wait Until Keyword Succeeds    300s    10s    Every unit is active
    Wait Until Keyword Succeeds    300s    5s    Greenlight should answer
    # A changed secret breaks the signed API calls and the Greenlight database login.
    ${after} =    Module state
    Should Be Equal    ${after}    ${before}
    ${mode} =    Execute Command
    ...    stat -c %a /home/${module_id}/.config/state/passwords.env
    Should Be Equal As Strings    ${mode}    600
    # A postgres major bump leaves a data directory the new server cannot read.
    ${note} =    Greenlight query    SELECT note FROM upgrade_probe;
    Should Be Equal As Strings    ${note}    pre-update
    ${rc} =    Execute Command
    ...    runagent -m ${module_id} podman exec greenlight-app test -e /usr/src/app/storage/upgrade-probe
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0    the greenlight volume lost its content
    ${rc} =    Execute Command    runagent -m ${module_id} test -e custom/upgrade-probe
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0    state/custom lost its content
    # The hooks had to allocate a third TCP port and re-split the UDP range: the
    # stable release this started from has neither.
    ${output} =    Execute Command    runagent -m ${module_id} env
    Should Contain    ${output}    LIVEKIT_PORT=
    Should Contain    ${output}    LIVEKIT_MIN_PORT=
    Should Contain    ${output}    LIVEKIT_MAX_PORT=
    Should Not Contain    ${output}    MEDIASOUP_MIN_PORT=
    Should Not Contain    ${output}    FS_RTP_MIN_PORT=
    Should Not Contain    ${output}    SOUNDS_LANGUAGE=
    ${config} =    Execute Command    api-cli run module/${module_id}/get-configuration
    &{config} =    Evaluate    json.loads('''${config}''')    modules=json
    Dictionary Should Contain Key    ${config}    livekit_port_range
    # The update keeps the TURN relay range, and leaves TURN itself off.
    LiveKit range should be    8192
    ${relay} =    Execute Command    runagent -m ${module_id} printenv TURN_RELAY_MIN_PORT
    Should Not Be Empty    ${relay}
    ${turn} =    Execute Command    runagent -m ${module_id} printenv TURN_ENABLED
    Should Not Be Equal As Strings    ${turn}    true
    ${output} =    Execute Command    firewall-cmd --info-service=${module_id}
    Should Not Contain    ${output}    3478

Check if the pod and its containers are running
    ${output} =    Execute Command    runagent -m ${module_id} podman ps --format '{{.Names}}'
    Should Contain    ${output}    postgres-app
    Should Contain    ${output}    redis-app
    Should Contain    ${output}    bbb-web-app
    Should Contain    ${output}    nginx-app
    Should Contain    ${output}    bbb-shared-notes-server-app
    Should Contain    ${output}    bbb-graphql-server-app

Check if the host network containers are running
    # These are deliberately outside the pod: WebRTC media has to bind the
    # node's real addresses.
    ${output} =    Execute Command    runagent -m ${module_id} podman ps --format '{{.Names}}'
    Should Contain    ${output}    livekit
    Should Contain    ${output}    webrtc-sfu

Check if LiveKit listens on its allocated port
    # It binds the host namespace itself, so nothing in the pod publishes it and
    # a missing listener is the first sign the rendered config was refused.
    ${port} =    Execute Command    runagent -m ${module_id} printenv LIVEKIT_PORT
    ${output} =    Execute Command    ss -Hlnt "sport = :${port}"
    Should Not Be Empty    ${output}    nothing listens on LiveKit port ${port}

Check if automatic subtitles reach the client settings
    # A locale missing from audioCaptions.language.available never starts
    # recognition, and nothing in the client says why, so assert both keys.
    # forceLocale is what removes the per-speaker language selector.
    Configure audio captions    true    fr-FR
    Wait Until Keyword Succeeds    120s    5s    Client setting is
    ...    .public.app.audioCaptions.enabled    true
    # A key the module never writes: it proves the patched path is the one the
    # image ships, and not a branch yq created out of a typo.
    Client setting is    .public.app.audioCaptions.provider    webspeech
    Client setting is    .public.app.audioCaptions.language.forceLocale    true
    Client setting is    .public.app.audioCaptions.language.locale    fr-FR
    Client setting is    .public.app.audioCaptions.language.available | join(",")    fr-FR

Check if disabling automatic subtitles reverts the client settings
    Configure audio captions    false    browserLanguage
    Wait Until Keyword Succeeds    120s    5s    Client setting is
    ...    .public.app.audioCaptions.enabled    false

Check if the built-in TURN server can be enabled
    # TURN relays from an address the node owns: the test public address is not one.
    ${lan} =    Execute Command    ip -4 route get 1.1.1.1 | grep -o 'src [0-9.]*' | cut -d' ' -f2
    Configure module    false    browserLanguage    true    ${lan}
    Wait Until Keyword Succeeds    120s    5s    Unit should be    eturnal.service    active
    ${output} =    Execute Command    ss -Hlntu 'sport = :3478'
    Should Contain    ${output}    tcp
    Should Contain    ${output}    udp
    ${output} =    Execute Command    firewall-cmd --info-service=${module_id}
    Should Contain    ${output}    3478/tcp
    Should Contain    ${output}    3478/udp
    ${output} =    Execute Command    api-cli run module/${module_id}/get-configuration
    &{config} =    Evaluate    json.loads('''${output}''')    modules=json
    Should Be True    ${config.turn_enabled}

Check if bbb-web hands out the built-in TURN server
    # The beans are rendered inside bbb-web by dockerize, from TURN_ENABLED.
    Wait Until Keyword Succeeds    120s    5s    TURN beans are rendered

Check if the TURN secret stays out of the environment
    ${output} =    Execute Command    runagent -m ${module_id} env
    Should Not Contain    ${output}    TURN_SECRET=
    Should Not Contain    ${output}    ETURNAL_COOKIE=
    ${mode} =    Execute Command
    ...    stat -c %a /home/${module_id}/.config/state/eturnal.env
    Should Be Equal As Strings    ${mode}    600

Check if the built-in TURN server can be disabled
    Configure module    false    browserLanguage    false
    Unit should be    eturnal.service    inactive
    ${output} =    Execute Command    firewall-cmd --info-service=${module_id}
    Should Not Contain    ${output}    3478

Check if nginx answers behind Traefik
    ${port} =    Execute Command    runagent -m ${module_id} printenv NGINX_PORT
    ${rc} =    Execute Command    curl -f http://127.0.0.1:${port}/bigbluebutton/api
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Check if the API answers a signed call
    # Exercises bbb-web, apps-akka and postgres together
    ${xml} =    Call the API    getMeetings
    Should Contain    ${xml}    <returncode>SUCCESS</returncode>

Check if a meeting can be created and ended
    ${xml} =    Call the API    create    name=CI%20meeting&meetingID=ci-meeting&attendeePW=ap&moderatorPW=mp
    Should Contain    ${xml}    <returncode>SUCCESS</returncode>
    Should Contain    ${xml}    <meetingID>ci-meeting</meetingID>
    ${xml} =    Call the API    getMeetings
    Should Contain    ${xml}    <meetingID>ci-meeting</meetingID>
    ${xml} =    Call the API    end    meetingID=ci-meeting&password=mp
    Should Contain    ${xml}    <returncode>SUCCESS</returncode>
    # The meeting takes a moment to leave the list
    Wait Until Keyword Succeeds    30s    3s    The meeting list should not carry    ci-meeting

Check if Greenlight serves its sign in page
    # When Greenlight fails to start it drags nginx down through BindsTo, which
    # reads as a networking fault. Rails boots after its migrations, hence the wait.
    Wait Until Keyword Succeeds    120s    5s    Greenlight should answer

Check if the Greenlight container is running
    ${output} =    Execute Command
    ...    runagent -m ${module_id} systemctl --user is-active greenlight-app.service
    Should Be Equal As Strings    ${output}    active

Check if a participant can be admitted to a meeting
    # The path a participant takes, up to where media would start
    ${xml} =    Call the API    create    name=CI%20join&meetingID=ci-join&attendeePW=ap&moderatorPW=mp
    Should Contain    ${xml}    <returncode>SUCCESS</returncode>
    ${location} =    Join the meeting    ci-join    mp
    Should Contain    ${location}    /html5client/?sessionToken=
    ${client} =    Fetch the client page    ${location}
    # The node the single page application mounts on
    Should Contain    ${client}    id="app"
    ${xml} =    Call the API    end    meetingID=ci-join&password=mp
    Should Contain    ${xml}    <returncode>SUCCESS</returncode>

Check if the maintenance timer is active
    ${output} =    Execute Command
    ...    runagent -m ${module_id} systemctl --user is-active bigbluebutton-periodic.timer
    Should Be Equal As Strings    ${output}    active

Take screenshots of the module pages
    [Documentation]    Capture what cluster-admin shows, for the software center
    ...                entry. Tagged ui: the shared runner skips it unless
    ...                RUN_UI_TESTS is true, since it needs a browser.
    [Tags]    ui
    Import Library    Browser
    New Browser    chromium    headless=True
    New Context    ignoreHTTPSErrors=True    viewport={'width': 1280, 'height': 900}
    Login to cluster-admin
    Go To    https://${NODE_ADDR}/cluster-admin/#/apps/${module_id}
    Wait For Elements State    iframe >>> h2 >> text="Status"    visible    timeout=10s
    # The page fills itself from several tasks: let them land
    Sleep    5s
    Take Screenshot    filename=${OUTPUT DIR}/browser/screenshot/1._Status.png
    Go To    https://${NODE_ADDR}/cluster-admin/#/apps/${module_id}?page=settings
    Wait For Elements State    iframe >>> h2 >> text="Settings"    visible    timeout=10s
    Sleep    5s
    Take Screenshot    filename=${OUTPUT DIR}/browser/screenshot/2._Settings.png
    Go To    https://${NODE_ADDR}/cluster-admin/#/apps/${module_id}?page=learning-analytics
    Wait For Elements State    iframe >>> h2 >> text="Analytics"    visible    timeout=10s
    Sleep    5s
    Take Screenshot    filename=${OUTPUT DIR}/browser/screenshot/3._Analytics.png
    Go To    https://${NODE_ADDR}/cluster-admin/#/apps/${module_id}?page=recordings
    Wait For Elements State    iframe >>> h2 >> text="Recordings"    visible    timeout=10s
    Sleep    5s
    Take Screenshot    filename=${OUTPUT DIR}/browser/screenshot/4._Recordings.png
    Go To    https://${NODE_ADDR}/cluster-admin/#/apps/${module_id}?page=about
    Wait For Elements State    iframe >>> h2 >> text="About"    visible    timeout=10s
    Sleep    5s
    Take Screenshot    filename=${OUTPUT DIR}/browser/screenshot/5._About.png
    Close Browser

Check if bigbluebutton is removed correctly
    ${rc} =    Execute Command    remove-module --no-preserve ${module_id}
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

*** Keywords ***
Enable the stephdl forge
    # The module is published there, not in the default NS8 repositories.
    ${rc} =    Execute Command
    ...    api-cli run add-repository --data '{"name":"stephdl","url":"https://forge.de-labrusse.fr/ns8/updates/","status":true}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Greenlight query
    [Arguments]    ${sql}
    ${output}  ${rc} =    Execute Command
    ...    runagent -m ${module_id} podman exec postgres-app psql -U postgres -d greenlight -tAc "${sql}"
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    RETURN    ${output}

Module state
    [Documentation]    What an update must leave untouched: the secrets (by
    ...                checksum), the configuration, the allocated ports and
    ...                the digest of the seeded Greenlight admin. What 4.0
    ...                changes on purpose is left out: the secrets it adds or
    ...                drops, the LiveKit port split and the sound settings
    ...                that left with FreeSWITCH.
    ${secrets} =    Execute Command
    ...    grep -E '^(SHARED_SECRET|POSTGRES_PASSWORD|HASURA_GRAPHQL_ADMIN_SECRET|RAILS_SECRET)=' /home/${module_id}/.config/state/passwords.env | sha256sum
    ${config} =    Execute Command
    ...    api-cli run module/${module_id}/get-configuration | python3 -c 'import json,sys; c=json.load(sys.stdin); [c.pop(k, None) for k in ("turn_enabled", "turn_status", "stun_server", "mediasoup_port_range", "livekit_port_range", "disable_sound_alone", "disable_sound_muted", "sounds_language")]; print(json.dumps(c, sort_keys=True))'
    ${ports} =    Execute Command
    ...    runagent -m ${module_id} env | grep -E '^(NGINX|REDIS)_PORT=' | sort
    ${admin} =    Greenlight query    SELECT password_digest FROM users WHERE email = 'admin@nethserver.org';
    RETURN    ${secrets}    ${config}    ${ports}    ${admin}

LiveKit range should be
    [Arguments]    ${expected}
    ${min} =    Execute Command    runagent -m ${module_id} printenv LIVEKIT_MIN_PORT
    ${max} =    Execute Command    runagent -m ${module_id} printenv LIVEKIT_MAX_PORT
    ${size} =    Evaluate    ${max} - ${min} + 1
    Should Be Equal As Integers    ${size}    ${expected}

Unit should be
    [Arguments]    ${unit}    ${expected}
    ${state} =    Execute Command    runagent -m ${module_id} systemctl --user is-active ${unit}
    Should Be Equal As Strings    ${state}    ${expected}    ${unit} is ${state}

TURN beans are rendered
    ${output} =    Execute Command
    ...    runagent -m ${module_id} podman exec bbb-web-app cat /etc/bigbluebutton/turn-stun-servers.xml
    Should Contain    ${output}    turn:${TEST_HOST}:3478?transport=udp
    Should Contain    ${output}    turn:${TEST_HOST}:3478?transport=tcp
    Should Contain    ${output}    stun:${TEST_HOST}:3478

Every unit is active
    FOR    ${unit}    IN    @{UNITS}
        ${state} =    Execute Command    runagent -m ${module_id} systemctl --user is-active ${unit}
        Should Be Equal As Strings    ${state}    active    ${unit} is ${state}
    END

Greenlight should answer
    ${output}  ${rc} =    Execute Command
    ...    curl -sSLk -w " HTTP \%{http_code}" --resolve ${TEST_HOST}:443:127.0.0.1 https://${TEST_HOST}/
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0    curl exited ${rc}
    Should Contain    ${output}    Greenlight    Greenlight did not serve its page, curl said: ${output}

Join the meeting
    [Documentation]    Return the Location the join endpoint redirects to.
    [Arguments]    ${meeting_id}    ${password}
    ${port} =    Execute Command    runagent -m ${module_id} printenv NGINX_PORT
    ${output}  ${rc} =    Execute Command
    ...    runagent -m ${module_id} bash -c 'source passwords.env && q="fullName=CI%20Tester&meetingID=${meeting_id}&password=${password}&redirect=true" && sum=$(printf "%s" "join$q$SHARED_SECRET" | sha1sum | cut -d" " -f1) && curl -s -o /dev/null -w "\%{redirect_url}" "http://127.0.0.1:${port}/bigbluebutton/api/join?$q""&checksum=$sum"'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    RETURN    ${output}

Fetch the client page
    [Documentation]    Follow the redirect by hand: its name resolves nowhere
    ...                on the node, so the Host header carries it instead.
    [Arguments]    ${location}
    ${query} =    Fetch From Right    ${location}    /html5client/
    ${port} =    Execute Command    runagent -m ${module_id} printenv NGINX_PORT
    ${output}  ${rc} =    Execute Command
    ...    runagent -m ${module_id} bash -c 'curl -fsS -H "Host: ${TEST_HOST}" "http://127.0.0.1:${port}/html5client/${query}"'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    RETURN    ${output}

Call the API
    [Documentation]    Sign an API call and return its XML. The checksum is
    ...                computed inside the module, so the secret stays there.
    [Arguments]    ${action}    ${query}=${EMPTY}
    ${port} =    Execute Command    runagent -m ${module_id} printenv NGINX_PORT
    ${output}  ${rc} =    Execute Command
    ...    runagent -m ${module_id} bash -c 'source passwords.env && q="${query}" && sum=$(printf "%s" "${action}$q$SHARED_SECRET" | sha1sum | cut -d" " -f1) && if [ -n "$q" ]; then q="$q&"; fi && curl -fsS "http://127.0.0.1:${port}/bigbluebutton/api/${action}?$q""checksum=$sum"'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0    API call ${action} failed
    RETURN    ${output}

The meeting list should not carry
    [Arguments]    ${meeting_id}
    ${xml} =    Call the API    getMeetings
    Should Not Contain    ${xml}    <meetingID>${meeting_id}</meetingID>

Login to cluster-admin
    New Page    https://${NODE_ADDR}/cluster-admin/
    Fill Text    text="Username"    ${CLUSTER_USER}
    Click    button >> text="Continue"
    Fill Text    text="Password"    ${CLUSTER_PASSWORD}
    Click    button >> text="Log in"
    Wait For Elements State    css=#main-content    visible    timeout=10s

Configure audio captions
    [Arguments]    ${captions}    ${language}
    Configure module    ${captions}    ${language}

Configure module
    [Arguments]    ${captions}    ${captions_language}    ${turn}=false    ${private}=${EMPTY}
    # The schema requires every field, so a partial payload would be rejected here
    # even though one setting at a time is under test. stun_server and the three
    # sound fields are for the stable release of the update scenario, which still
    # requires them; the 4.0 schema accepts them and ignores them.
    ${rc} =    Execute Command
    ...    api-cli run module/${module_id}/configure-module --data '{"host":"${TEST_HOST}","public_address":"${TEST_PUBLIC_ADDRESS}","private_address":"${private}","stun_server":"","turn_enabled":${turn},"turn_ext_server":"","lets_encrypt":false,"enable_recording":false,"recording_max_age_days":0,"enable_learning_dashboard":true,"enable_external_videos":true,"enable_breakout_rooms":true,"show_presentation_on_join":true,"enable_audio_captions":${captions},"audio_captions_language":"${captions_language}","learning_dashboard_max_age_days":7,"sounds_language":"en-us-callie","disable_sound_muted":false,"disable_sound_alone":false,"welcome_message":"","welcome_footer":""}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Client setting is
    [Arguments]    ${expression}    ${expected}
    # apps-akka owns the client settings: it loads settings.yml into the database
    # the client reads, and its entrypoint patches the file on every start.
    ${output} =    Execute Command
    ...    runagent -m ${module_id} podman exec apps-akka-app yq e '${expression}' /usr/share/bigbluebutton/html5-client/private/config/settings.yml
    Should Be Equal As Strings    ${output}    ${expected}


