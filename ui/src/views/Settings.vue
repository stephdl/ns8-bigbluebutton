<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("settings.title") }}</h2>
        <div class="title-description">
          {{ $t("settings.description") }}
        </div>
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getConfiguration">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-configuration')"
          :description="error.getConfiguration"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getStatus">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-status')"
          :description="error.getStatus"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="defaultAdminPasswordInUse">
      <cv-column>
        <NsInlineNotification
          kind="warning"
          :title="$t('settings.default_admin_title')"
          :description="$t('settings.default_admin_description')"
          :showCloseButton="false"
          :actionLabel="configuredHost ? $t('settings.open_bigbluebutton') : ''"
          @action="goToBigBlueButton"
        />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <!-- novalidate: the browser check would stop Save before the bar shows the refused fields -->
        <cv-form
          novalidate
          @submit.prevent="configureModule"
          @mousedown.capture="markPointerPress"
          @focusin="keepFocusClear"
          :class="[
            'settings-form',
            { 'save-failed': error.configureModule || isSaveRefused },
          ]"
        >
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.web_access") }}</h3>
              <p>{{ $t("settings.web_access_description") }}</p>
            </div>
            <div class="section-body">
              <NsTextInput
                :label="$t('settings.bigbluebutton_fqdn')"
                placeholder="bbb.example.org"
                v-model.trim="host"
                :helper-text="$t('settings.bigbluebutton_fqdn_tooltip')"
                :invalid-message="$t(error.host)"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="host"
              />
              <NsToggle
                value="letsEncrypt"
                :label="core.$t('apps_lets_encrypt.request_https_certificate')"
                v-model="isLetsEncryptEnabled"
                :disabled="stillLoading"
                class="mg-bottom"
                ref="lets_encrypt"
              >
                <template #tooltip>
                  <div class="mg-bottom-sm">
                    {{ core.$t("apps_lets_encrypt.lets_encrypt_tips") }}
                  </div>
                  <div class="mg-bottom-sm">
                    <cv-link @click="goToCertificates">
                      {{ core.$t("apps_lets_encrypt.go_to_tls_certificates") }}
                    </cv-link>
                  </div>
                </template>
                <template slot="text-left">{{
                  $t("settings.disabled")
                }}</template>
                <template slot="text-right">{{
                  $t("settings.enabled")
                }}</template>
              </NsToggle>
              <NsInlineNotification
                v-if="isLetsEncryptCurrentlyEnabled && !isLetsEncryptEnabled"
                kind="warning"
                :title="
                  core.$t('apps_lets_encrypt.lets_encrypt_disabled_warning')
                "
                :description="
                  core.$t(
                    'apps_lets_encrypt.lets_encrypt_disabled_warning_description',
                    {
                      node: status.node_ui_name
                        ? status.node_ui_name
                        : status.node,
                    }
                  )
                "
                :showCloseButton="false"
                class="maxwidth"
              />
              <NsInlineNotification
                v-if="validationErrorDetails.length"
                kind="error"
                :title="core.$t('apps_lets_encrypt.cannot_obtain_certificate')"
                :showCloseButton="false"
                class="maxwidth"
                ref="certificateError"
              >
                <template #description>
                  <div class="flex flex-col gap-2">
                    <div
                      v-for="(detail, index) in validationErrorDetails"
                      :key="index"
                    >
                      {{ detail }}
                    </div>
                  </div>
                </template>
              </NsInlineNotification>
              <NsInlineNotification
                v-if="!certificateMatchesHost"
                kind="warning"
                :title="$t('settings.certificate_mismatch_title')"
                :description="$t('settings.certificate_mismatch_description')"
                :showCloseButton="false"
                class="maxwidth"
              />
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.network") }}</h3>
              <p>{{ $t("settings.network_description") }}</p>
            </div>
            <div class="section-body">
              <NsTextInput
                :label="$t('settings.public_address')"
                placeholder="203.0.113.10"
                v-model.trim="publicAddress"
                :helper-text="$t('settings.public_address_tooltip')"
                :invalid-message="$t(error.public_address)"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="public_address"
              />
              <NsTextInput
                :label="$t('settings.private_address')"
                placeholder="192.168.1.10"
                v-model.trim="privateAddress"
                :helper-text="$t('settings.private_address_tooltip')"
                :invalid-message="$t(error.private_address)"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="private_address"
              />
              <NsButton
                type="button"
                kind="tertiary"
                :icon="Reset20"
                :loading="loading.detectAddresses"
                :disabled="stillLoading"
                @click="detectAddresses"
                class="mg-bottom"
                >{{ $t("settings.detect_addresses") }}</NsButton
              >
              <NsInlineNotification
                v-if="error.detectAddresses"
                kind="error"
                :title="$t('action.detect-addresses')"
                :description="error.detectAddresses"
                :showCloseButton="false"
                class="maxwidth"
              />
              <!-- The module opens this node's firewall, but not a router in front. -->
              <NsInlineNotification
                v-if="livekitPortRange"
                kind="info"
                :title="$t('settings.edge_ports_title')"
                :showCloseButton="false"
                class="maxwidth"
              >
                <template slot="description">
                  <p>{{ $t("settings.edge_ports_description") }}</p>
                  <ul class="port-list">
                    <li>
                      {{ $t("settings.edge_ports_web") }}
                    </li>
                    <li>
                      {{
                        $t("settings.edge_ports_media", {
                          range: livekitPortRange,
                        })
                      }}
                    </li>
                    <li v-if="isTurnEnabled">
                      {{ $t("settings.edge_ports_turn") }}
                    </li>
                  </ul>
                </template>
              </NsInlineNotification>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.nat_traversal") }}</h3>
              <p>{{ $t("settings.nat_traversal_description") }}</p>
            </div>
            <div class="section-body">
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="turnEnabled"
                  :label="$t('settings.turn_enabled')"
                  v-model="isTurnEnabled"
                  :disabled="stillLoading"
                  :formItem="false"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.turn_enabled_tooltip") }}
                </div>
              </div>
              <NsInlineNotification
                v-if="error.turn_enabled"
                kind="error"
                :title="$t('settings.turn_enabled')"
                :description="$t(error.turn_enabled)"
                :showCloseButton="false"
                class="maxwidth"
                ref="turn_enabled"
              />
              <NsTextInput
                :label="$t('settings.turn_ext_server')"
                placeholder="turns:turn.example.org:443?transport=tcp"
                v-model.trim="turnExtServer"
                :helper-text="$t('settings.turn_ext_server_tooltip')"
                :invalid-message="$t(error.turn_ext_server)"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="turn_ext_server"
              />
              <NsTextInput
                type="password"
                :label="$t('settings.turn_ext_secret')"
                v-model.trim="turnExtSecret"
                :helper-text="
                  turnExtSecretSet
                    ? $t('settings.turn_ext_secret_stored')
                    : $t('settings.turn_ext_secret_absent')
                "
                :invalid-message="$t(error.turn_ext_secret)"
                :disabled="stillLoading"
                tooltipAlignment="start"
                tooltipDirection="right"
                class="mg-bottom maxwidth"
                ref="turn_ext_secret"
              >
                <template #tooltip>
                  {{ $t("settings.turn_ext_secret_tooltip") }}
                </template>
              </NsTextInput>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.recording") }}</h3>
              <p>{{ $t("settings.recording_description") }}</p>
            </div>
            <div class="section-body">
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="enableRecording"
                  :label="$t('settings.enable_recording')"
                  v-model="isRecordingEnabled"
                  :disabled="stillLoading"
                  :formItem="false"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.enable_recording_tooltip") }}
                </div>
              </div>
              <!-- NsSlider reads invalidMessage only when it renders: the key re-renders it on a new error -->
              <NsSlider
                v-if="isRecordingEnabled"
                :label="$t('settings.recording_max_age_days')"
                min="1"
                max="180"
                step="1"
                minLabel=""
                maxLabel=""
                v-model="recordingMaxAgeDays"
                :unitLabel="$t('settings.days')"
                :showUnlimited="true"
                :isUnlimited="isRecordingUnlimited"
                :limitedLabel="$t('settings.retention_limited')"
                :unlimitedLabel="$t('settings.retention_unlimited')"
                @unlimited="isRecordingUnlimited = $event"
                :invalidMessage="$t(error.recording_max_age_days)"
                :key="'recording_max_age_days-' + error.recording_max_age_days"
                :disabled="stillLoading"
                class="mg-bottom"
                ref="recording_max_age_days"
              />
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.features") }}</h3>
              <p>{{ $t("settings.features_description") }}</p>
            </div>
            <div class="section-body">
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="enableLearningDashboard"
                  :label="$t('settings.enable_learning_dashboard')"
                  v-model="isLearningDashboardEnabled"
                  :disabled="stillLoading"
                  :formItem="false"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.enable_learning_dashboard_tooltip") }}
                </div>
              </div>
              <!-- NsSlider reads invalidMessage only when it renders: the key re-renders it on a new error -->
              <NsSlider
                v-if="isLearningDashboardEnabled"
                :label="$t('settings.learning_dashboard_max_age_days')"
                min="1"
                max="180"
                step="1"
                minLabel=""
                maxLabel=""
                v-model="learningDashboardMaxAgeDays"
                :unitLabel="$t('settings.days')"
                :showUnlimited="true"
                :isUnlimited="isLearningDashboardUnlimited"
                :limitedLabel="$t('settings.retention_limited')"
                :unlimitedLabel="$t('settings.retention_unlimited')"
                @unlimited="isLearningDashboardUnlimited = $event"
                :invalidMessage="$t(error.learning_dashboard_max_age_days)"
                :key="
                  'learning_dashboard_max_age_days-' +
                  error.learning_dashboard_max_age_days
                "
                :disabled="stillLoading"
                class="mg-bottom"
                ref="learning_dashboard_max_age_days"
              />
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="enableExternalVideos"
                  :label="$t('settings.enable_external_videos')"
                  v-model="areExternalVideosEnabled"
                  :disabled="stillLoading"
                  :formItem="false"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.enable_external_videos_tooltip") }}
                </div>
              </div>
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="enableBreakoutRooms"
                  :label="$t('settings.enable_breakout_rooms')"
                  v-model="areBreakoutRoomsEnabled"
                  :disabled="stillLoading"
                  :formItem="false"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.enable_breakout_rooms_tooltip") }}
                </div>
              </div>
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="showPresentationOnJoin"
                  :label="$t('settings.show_presentation_on_join')"
                  v-model="isPresentationShownOnJoin"
                  :disabled="stillLoading"
                  :formItem="false"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.show_presentation_on_join_tooltip") }}
                </div>
              </div>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.subtitles") }}</h3>
              <p>{{ $t("settings.subtitles_description") }}</p>
            </div>
            <div class="section-body">
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="enableAudioCaptions"
                  :label="$t('settings.enable_audio_captions')"
                  v-model="areAudioCaptionsEnabled"
                  :disabled="stillLoading"
                  :formItem="false"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.enable_audio_captions_tooltip") }}
                </div>
              </div>
              <template v-if="areAudioCaptionsEnabled">
                <NsInlineNotification
                  kind="warning"
                  :title="$t('settings.audio_captions_warning')"
                  :description="
                    $t('settings.audio_captions_warning_description')
                  "
                  :showCloseButton="false"
                  class="maxwidth"
                />
                <NsComboBox
                  v-model="audioCaptionsLanguage"
                  :options="audioCaptionsLanguageOptions"
                  :label="$t('settings.audio_captions_language')"
                  :title="$t('settings.audio_captions_language')"
                  :helper-text="$t('settings.audio_captions_language_helper')"
                  :invalid-message="$t(error.audio_captions_language)"
                  :disabled="stillLoading"
                  :acceptUserInput="false"
                  tooltipAlignment="start"
                  tooltipDirection="right"
                  class="mg-bottom maxwidth"
                  ref="audio_captions_language"
                >
                  <template #tooltip>
                    {{ $t("settings.audio_captions_language_tooltip") }}
                  </template>
                </NsComboBox>
              </template>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.welcome") }}</h3>
              <p>{{ $t("settings.welcome_description") }}</p>
            </div>
            <div class="section-body">
              <NsTextInput
                :label="$t('settings.welcome_message')"
                v-model.trim="welcomeMessage"
                :helper-text="$t('settings.welcome_message_tooltip')"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="welcome_message"
              />
              <NsTextInput
                :label="$t('settings.welcome_footer')"
                v-model.trim="welcomeFooter"
                :helper-text="$t('settings.welcome_footer_tooltip')"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="welcome_footer"
              />
            </div>
          </cv-tile>
          <!-- Sticky stops at its parent: keep the bar a child of the form -->
          <div ref="saveBar" class="save-bar">
            <NsInlineNotification
              v-if="isSaveRefused"
              kind="error"
              :title="$t('error.validation_error')"
              :description="refusedFields.join(', ')"
              :showCloseButton="false"
              class="save-error"
            />
            <NsInlineNotification
              v-if="error.configureModule"
              kind="error"
              :title="$t('action.configure-module')"
              :description="error.configureModule"
              :showCloseButton="false"
              class="save-error"
            />
            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="loading.configureModule"
              :disabled="stillLoading || !isConfigLoaded"
              >{{ $t("settings.save") }}</NsButton
            >
          </div>
        </cv-form>
      </cv-column>
    </cv-row>
  </cv-grid>
</template>

<script>
import to from "await-to-js";
import { mapState } from "vuex";
import {
  QueryParamService,
  UtilService,
  TaskService,
  IconService,
  PageTitleService,
} from "@nethserver/ns8-ui-lib";

const IPV4 =
  /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/;

// Keep in sync with the audio_captions_language enum in
// configure-module/validate-input.json. browserLanguage comes first: it is the
// default, and it is the only entry that is not a locale.
const AUDIO_CAPTIONS_LANGUAGES = [
  "browserLanguage",
  "de-DE",
  "en-US",
  "es-ES",
  "fr-FR",
  "hi-IN",
  "it-IT",
  "ja-JP",
  "pt-BR",
  "ru-RU",
  "zh-CN",
];

const MAX_RETENTION_DAYS = 180;

// The fields that can be refused, in the order of the page, with their label
const FIELD_LABELS = {
  host: "settings.bigbluebutton_fqdn",
  lets_encrypt: "apps_lets_encrypt.request_https_certificate",
  public_address: "settings.public_address",
  private_address: "settings.private_address",
  turn_enabled: "settings.turn_enabled",
  turn_ext_server: "settings.turn_ext_server",
  turn_ext_secret: "settings.turn_ext_secret",
  recording_max_age_days: "settings.recording_max_age_days",
  learning_dashboard_max_age_days: "settings.learning_dashboard_max_age_days",
  audio_captions_language: "settings.audio_captions_language",
};

export default {
  name: "Settings",
  mixins: [
    TaskService,
    IconService,
    UtilService,
    QueryParamService,
    PageTitleService,
  ],
  pageTitle() {
    return this.$t("settings.title") + " - " + this.appName;
  },
  data() {
    return {
      q: {
        page: "settings",
      },
      status: {},
      validationErrorDetails: [],
      urlCheckInterval: null,
      isConfigLoaded: false,
      isSaveRefused: false,
      refusedFields: [],
      pointerPress: false,
      host: "",
      configuredHost: "",
      isLetsEncryptEnabled: false,
      isLetsEncryptCurrentlyEnabled: false,
      publicAddress: "",
      privateAddress: "",
      livekitPortRange: "",
      certificateMatchesHost: true,
      defaultAdminPasswordInUse: false,
      turnExtServer: "",
      turnExtSecret: "",
      turnExtSecretSet: false,
      isRecordingEnabled: true,
      isTurnEnabled: false,
      isLearningDashboardEnabled: true,
      areExternalVideosEnabled: true,
      areBreakoutRoomsEnabled: true,
      isPresentationShownOnJoin: true,
      areAudioCaptionsEnabled: false,
      audioCaptionsLanguage: "",
      // The field is blanked on purpose to make NsComboBox render a label, so
      // the configured value has to survive somewhere else.
      audioCaptionsLanguageStored: "browserLanguage",
      // the sliders hold strings, and keep a value while "forever" is selected
      learningDashboardMaxAgeDays: "7",
      isLearningDashboardUnlimited: true,
      recordingMaxAgeDays: "7",
      isRecordingUnlimited: true,
      welcomeMessage: "",
      welcomeFooter: "",
      loading: {
        getConfiguration: false,
        configureModule: false,
        getStatus: false,
        detectAddresses: false,
      },
      error: {
        getConfiguration: "",
        configureModule: "",
        getStatus: "",
        detectAddresses: "",
        host: "",
        lets_encrypt: "",
        public_address: "",
        private_address: "",
        turn_enabled: "",
        turn_ext_server: "",
        turn_ext_secret: "",
        recording_max_age_days: "",
        learning_dashboard_max_age_days: "",
        audio_captions_language: "",
      },
    };
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
    stillLoading() {
      // Not getStatus: a disabled NsSlider drops the value set by the configuration
      return (
        this.loading.getConfiguration ||
        this.loading.configureModule ||
        this.loading.detectAddresses
      );
    },
    audioCaptionsLanguageOptions() {
      return AUDIO_CAPTIONS_LANGUAGES.map((code) => ({
        name: code,
        label:
          code === "browserLanguage"
            ? this.$t("settings.audio_captions_language_browser")
            : code,
        value: code,
      }));
    },
  },
  watch: {
    // The combo box is behind v-if, so it mounts only once captions are enabled.
    areAudioCaptionsEnabled(enabled) {
      if (enabled) {
        this.showCaptionsLanguageLabel();
      }
    },
    audioCaptionsLanguage(language) {
      // Empty means the blank above, not a choice: only a real selection counts.
      if (language) {
        this.audioCaptionsLanguageStored = language;
      }
    },
  },
  created() {
    this.getConfiguration();
    this.getStatus();
  },
  beforeRouteEnter(to, from, next) {
    next((vm) => {
      vm.watchQueryData(vm);
      vm.urlCheckInterval = vm.initUrlBindingForApp(vm, vm.q.page);
    });
  },
  beforeRouteLeave(to, from, next) {
    clearInterval(this.urlCheckInterval);
    next();
  },
  methods: {
    goToCertificates() {
      this.core.$router.push("/settings/tls-certificates");
    },
    goToBigBlueButton() {
      window.open(`https://${this.configuredHost}`, "_blank");
    },
    async getStatus() {
      this.loading.getStatus = true;
      this.error.getStatus = "";
      const taskAction = "get-status";
      const eventId = this.getUuid();
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getStatusAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getStatusCompleted
      );
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getStatus = this.getErrorMessage(err);
        this.loading.getStatus = false;
        return;
      }
    },
    getStatusAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getStatus = this.$t("error.generic_error");
      this.loading.getStatus = false;
    },
    getStatusCompleted(taskContext, taskResult) {
      this.status = taskResult.output;
      this.loading.getStatus = false;
    },
    async detectAddresses() {
      this.loading.detectAddresses = true;
      this.error.detectAddresses = "";
      const taskAction = "detect-addresses";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.detectAddressesAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.detectAddressesCompleted
      );

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.detectAddresses = this.getErrorMessage(err);
        this.loading.detectAddresses = false;
        return;
      }
    },
    detectAddressesAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.detectAddresses = this.$t("error.generic_error");
      this.loading.detectAddresses = false;
    },
    detectAddressesCompleted(taskContext, taskResult) {
      const detected = taskResult.output;
      // Empty means the probe could not tell, so keep what is in the field.
      if (detected.public_address) {
        this.publicAddress = detected.public_address;
      }
      if (detected.private_address) {
        this.privateAddress = detected.private_address;
      }
      if (!detected.public_address && !detected.private_address) {
        this.error.detectAddresses = this.$t(
          "settings.detect_addresses_failed"
        );
      }
      this.loading.detectAddresses = false;
    },
    async getConfiguration() {
      this.loading.getConfiguration = true;
      this.isConfigLoaded = false;
      this.error.getConfiguration = "";
      const taskAction = "get-configuration";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getConfigurationAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getConfigurationCompleted
      );

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];

      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getConfiguration = this.getErrorMessage(err);
        this.loading.getConfiguration = false;
        return;
      }
    },
    getConfigurationAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getConfiguration = this.$t("error.generic_error");
      this.loading.getConfiguration = false;
    },
    getConfigurationCompleted(taskContext, taskResult) {
      const config = taskResult.output;
      this.host = config.host;
      this.configuredHost = config.host;
      this.isLetsEncryptEnabled = config.lets_encrypt;
      this.isLetsEncryptCurrentlyEnabled = config.lets_encrypt;
      this.publicAddress = config.public_address;
      this.privateAddress = config.private_address;
      this.livekitPortRange = config.livekit_port_range;
      this.certificateMatchesHost = config.certificate_matches_host;
      this.defaultAdminPasswordInUse = config.default_admin_password_in_use;
      this.isTurnEnabled = config.turn_enabled;
      this.turnExtServer = config.turn_ext_server;
      this.turnExtSecretSet = config.turn_ext_secret_set;
      // Never returned by get-configuration, so an empty field means unchanged.
      this.turnExtSecret = "";
      this.isRecordingEnabled = config.enable_recording;
      this.isLearningDashboardEnabled = config.enable_learning_dashboard;
      this.areExternalVideosEnabled = config.enable_external_videos;
      this.areBreakoutRoomsEnabled = config.enable_breakout_rooms;
      this.isPresentationShownOnJoin = config.show_presentation_on_join;
      this.areAudioCaptionsEnabled = config.enable_audio_captions;
      this.audioCaptionsLanguageStored = config.audio_captions_language;
      this.showCaptionsLanguageLabel();
      this.isLearningDashboardUnlimited =
        config.learning_dashboard_max_age_days === 0;
      this.learningDashboardMaxAgeDays = String(
        config.learning_dashboard_max_age_days || 7
      );
      this.isRecordingUnlimited = config.recording_max_age_days === 0;
      this.recordingMaxAgeDays = String(config.recording_max_age_days || 7);
      this.welcomeMessage = config.welcome_message;
      this.welcomeFooter = config.welcome_footer;

      this.isConfigLoaded = true;
      this.loading.getConfiguration = false;
      // A reload after a save must not jump back to the top of the page
      if (!config.host) {
        this.focusElement("host");
      }
    },
    // Brackets make the URL parser an IPv6 parser; a zone index is rejected, which
    // is what LiveKit wants.
    isIpAddress(value) {
      if (IPV4.test(value)) {
        return true;
      }
      try {
        new URL(`http://[${value}]/`);
        return true;
      } catch (error) {
        return false;
      }
    },
    showCaptionsLanguageLabel() {
      // NsComboBox writes the raw value into its field on mount and only renders
      // the option label from its value watcher, so the label appears solely
      // after the value changes. Blank the field, then restore it once the
      // component exists: the toggle mounts the combo box long after the value
      // is read. Restoring from the stored copy rather than from the field keeps
      // this idempotent -- two calls in the same tick would otherwise bring the
      // blank back and leave the field empty.
      this.audioCaptionsLanguage = "";
      this.$nextTick(() => {
        this.audioCaptionsLanguage = this.audioCaptionsLanguageStored;
      });
    },
    validateConfigureModule() {
      this.clearErrors(this);
      this.validationErrorDetails = [];
      this.isSaveRefused = false;
      this.refusedFields = [];
      const refused = [];

      const fail = (field, message) => {
        this.error[field] = message;
        refused.push(field);
      };

      if (!this.host) {
        fail("host", "common.required");
      }
      // Without it LiveKit announces nothing and no client finds a candidate.
      if (!this.publicAddress) {
        fail("public_address", "common.required");
      } else if (!this.isIpAddress(this.publicAddress)) {
        fail("public_address", "settings.address_invalid");
      }

      if (this.privateAddress && !this.isIpAddress(this.privateAddress)) {
        fail("private_address", "settings.address_invalid");
      }
      // BigBlueButton signs every TURN credential with the secret, so a server
      // without one refuses them all.
      if (this.turnExtServer && !this.turnExtSecret && !this.turnExtSecretSet) {
        fail("turn_ext_secret", "common.required");
      }
      if (
        this.isRecordingEnabled &&
        !this.isRecordingUnlimited &&
        !this.isRetention(this.recordingMaxAgeDays)
      ) {
        fail("recording_max_age_days", "settings.retention_invalid");
      }
      if (
        this.isLearningDashboardEnabled &&
        !this.isLearningDashboardUnlimited &&
        !this.isRetention(this.learningDashboardMaxAgeDays)
      ) {
        fail("learning_dashboard_max_age_days", "settings.retention_invalid");
      }
      if (!refused.length) {
        return true;
      }
      this.showRefusedFields(refused);
      return false;
    },
    isRetention(days) {
      return /^[1-9][0-9]*$/.test(days) && Number(days) <= MAX_RETENTION_DAYS;
    },
    retentionDays(isUnlimited, days) {
      // An invalid number gets here only when its slider is hidden: keep everything
      return isUnlimited || !this.isRetention(days) ? 0 : Number(days);
    },
    configureModuleValidationFailed(validationErrors) {
      this.loading.configureModule = false;
      const refused = [];
      const others = [];
      for (const validationError of validationErrors) {
        if (validationError.details) {
          // Only the certificate request has details, shown under its switch
          this.validationErrorDetails = validationError.details
            .split("\n")
            .filter((detail) => detail.trim() !== "");
          refused.push("lets_encrypt");
          continue;
        }
        const param = validationError.parameter;
        let message = "settings." + validationError.error;
        if (!this.$te(message, "en")) {
          message = "error.validation_error";
        }
        if (this.hasErrorPlace(param)) {
          this.error[param] = message;
          refused.push(param);
        } else if (FIELD_LABELS[param]) {
          others.push(`${this.fieldLabel(param)}: ${this.$t(message)}`);
        } else {
          others.push(this.$t(message));
        }
      }
      this.showRefusedFields(refused, others);
    },
    // Whether the page can show a message next to this field right now
    hasErrorPlace(name) {
      if (name === "lets_encrypt") {
        return false;
      }
      if (name === "recording_max_age_days") {
        return this.isRecordingEnabled;
      }
      if (name === "learning_dashboard_max_age_days") {
        return this.isLearningDashboardEnabled;
      }
      if (name === "audio_captions_language") {
        return this.areAudioCaptionsEnabled;
      }
      return name in FIELD_LABELS;
    },
    fieldLabel(name) {
      const key = FIELD_LABELS[name];
      return name === "lets_encrypt" ? this.core.$t(key) : this.$t(key);
    },
    // Name the refused fields in the bar: they can be out of the screen
    showRefusedFields(names, others = []) {
      const refused = Object.keys(FIELD_LABELS).filter((name) =>
        names.includes(name)
      );
      this.isSaveRefused = true;
      this.refusedFields = refused.map(this.fieldLabel).concat(others);
      if (refused.length) {
        this.goToField(refused[0]);
      }
    },
    goToField(name) {
      // Not nextTick: some components render their message one update later
      setTimeout(() => {
        if (name === "lets_encrypt") {
          this.$refs.certificateError.$el.scrollIntoView({ block: "center" });
        } else if (name === "turn_enabled") {
          this.$refs.turn_enabled.$el.scrollIntoView({ block: "center" });
        } else {
          const component = this.$refs[name];
          component.focus();
          if (component.$el.contains(document.activeElement)) {
            // An already focused field gets no focus event
            this.showAboveSaveBar(document.activeElement);
          } else {
            // A locked field cannot take the focus
            component.$el.scrollIntoView({ block: "center" });
          }
        }
      });
    },
    // The focus of a press comes in the same task as its mouse down
    markPointerPress(event) {
      // A tap on Save must not stop the scroll to the refused field
      if (this.$refs.saveBar.contains(event.target)) {
        return;
      }
      this.pointerPress = true;
      setTimeout(() => {
        this.pointerPress = false;
      }, 0);
    },
    // The browser takes a field under the bar as visible and does not scroll to it.
    // A press must not scroll: the page would move before the release and the click would be lost
    keepFocusClear(event) {
      const bar = this.$refs.saveBar;
      if (this.pointerPress || !bar || bar.contains(event.target)) {
        return;
      }
      this.showAboveSaveBar(event.target);
    },
    showAboveSaveBar(field) {
      // The error text under the field needs about 4rem
      const bottom = field.getBoundingClientRect().bottom + 64;
      if (bottom <= this.$refs.saveBar.getBoundingClientRect().top) {
        return;
      }
      // Unlike the focus itself, this honours scroll-margin-bottom
      field.scrollIntoView({ block: "nearest" });
      // A field taller than the free space keeps its top in view
      if (field.getBoundingClientRect().top < 0) {
        field.scrollIntoView({ block: "start" });
      }
    },
    async configureModule() {
      // Without the configuration a save would write the default values
      if (!this.isConfigLoaded || !this.validateConfigureModule()) {
        return;
      }

      this.loading.configureModule = true;
      const taskAction = "configure-module";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.configureModuleAborted
      );
      this.core.$root.$once(
        `${taskAction}-validation-failed-${eventId}`,
        this.configureModuleValidationFailed
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.configureModuleCompleted
      );
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: {
            host: this.host,
            lets_encrypt: this.isLetsEncryptEnabled,
            public_address: this.publicAddress,
            private_address: this.privateAddress,
            turn_enabled: this.isTurnEnabled,
            turn_ext_server: this.turnExtServer,
            ...(this.turnExtSecret
              ? { turn_ext_secret: this.turnExtSecret }
              : {}),
            enable_recording: this.isRecordingEnabled,
            enable_learning_dashboard: this.isLearningDashboardEnabled,
            enable_external_videos: this.areExternalVideosEnabled,
            enable_breakout_rooms: this.areBreakoutRoomsEnabled,
            show_presentation_on_join: this.isPresentationShownOnJoin,
            enable_audio_captions: this.areAudioCaptionsEnabled,
            audio_captions_language: this.audioCaptionsLanguageStored,
            learning_dashboard_max_age_days: this.retentionDays(
              this.isLearningDashboardUnlimited,
              this.learningDashboardMaxAgeDays
            ),
            recording_max_age_days: this.retentionDays(
              this.isRecordingUnlimited,
              this.recordingMaxAgeDays
            ),
            welcome_message: this.welcomeMessage,
            welcome_footer: this.welcomeFooter,
          },
          extra: {
            title: this.$t("settings.instance_configuration", {
              instance: this.instanceName,
            }),
            description: this.$t("settings.configuring"),
            eventId,
          },
        })
      );
      const err = res[0];

      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.configureModule = this.getErrorMessage(err);
        this.loading.configureModule = false;
        return;
      }
    },
    configureModuleAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.configureModule = this.$t("error.generic_error");
      this.loading.configureModule = false;
    },
    configureModuleCompleted() {
      this.loading.configureModule = false;
      this.getConfiguration();
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";
.mg-bottom {
  margin-bottom: $spacing-06;
}

.maxwidth {
  max-width: 38rem;
}

.port-list {
  list-style: disc;
  margin-left: $spacing-05;
}

.settings-form {
  margin-bottom: 0;
}

.settings-section {
  display: flex;
  gap: $spacing-09;
  margin-bottom: $spacing-07;
  padding: $spacing-07;
}

.section-intro {
  // Same width in every tile: a long title wraps instead of widening the column
  flex: 0 0 15rem;
  min-width: 0;
  overflow-wrap: break-word;
  hyphens: auto;

  h3 {
    margin-bottom: $spacing-03;
  }

  p {
    color: $text-02;
  }
}

.section-body {
  flex: 1 1 0;
  min-width: 0;
}

// Sticky stops at its parent, so the bar is a direct child of the form
.save-bar {
  position: sticky;
  bottom: 0;
  // over the slider thumbs (3), under the tooltips (6000) and list menus (9100)
  z-index: 10;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: $spacing-05;
  padding: $spacing-05 $spacing-07;
  background-color: $ui-02;
  border-top: 1px solid $ui-03;
}

.save-bar .save-error {
  flex: 1 1 20rem;
  max-width: none;
  // The notification style has a bottom margin of its own
  margin: 0;
}

// Carbon gives a notification 18rem at least: too wide for a phone
.settings-form ::v-deep .bx--inline-notification {
  min-width: 0;
}

// Without it the browser sees a field under the bar as visible and does not scroll
.settings-form ::v-deep * {
  scroll-margin-bottom: 10rem;
}

// The bar is higher on a phone while the error shows
.settings-form.save-failed ::v-deep * {
  scroll-margin-bottom: 17rem;
}

.settings-form .save-bar ::v-deep * {
  scroll-margin-bottom: 0;
}

@media (max-width: 55.98rem) {
  .settings-section {
    gap: $spacing-07;
    padding: $spacing-06;
  }

  .section-intro {
    flex-basis: 10rem;
  }
}

@media (max-width: 41.98rem) {
  .settings-section {
    flex-direction: column;
    gap: $spacing-05;
    padding: $spacing-05;
  }

  .section-intro,
  .section-body {
    flex: none;
  }

  .save-bar {
    padding: $spacing-05;
  }
}
</style>
