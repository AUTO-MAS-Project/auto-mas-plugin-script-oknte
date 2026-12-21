<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { GameBindingBlock } from '@auto-mas/blocks'
import { FieldLabelWithHint, PathPickerField, ScriptHardTimeoutField, ScriptRunLimitField, SectionCard, SwitchTile } from '@auto-mas/ui'
import { usePanel, type PluginPanelContext, type PluginPanelValue } from '@auto-mas/host'
import { requestEditor } from '../../shared/editorRequests'
import { translateEditorLabel } from '../../shared/editorLabels'
import { createOperationFeedback } from '../../shared/operationFeedback'

const props = defineProps<{ panel: PluginPanelContext }>()
const panel = usePanel(props.panel)
const config = panel.values
const t = (key: string, params?: Record<string, string | number>) => translateEditorLabel(panel, key, params)
const feedback = createOperationFeedback(panel.notify)
const { working, error, run } = feedback
const fieldError = (group: string, field: string) => panel.fieldErrors.value[group + '.' + field]
const disabled = computed(() => panel.locked.value || panel.busy.value || working.value)

const runLimits = [
  { field: 'proxy_times_limit', kind: 'daily' },
  { field: 'run_times_limit', kind: 'retry' },
  { field: 'run_time_limit', kind: 'timeout' },
] as const
const switches = ['enabled', 'launch_before_task', 'close_on_finish', 'account_switch'] as const
const gameEnabled = computed(() => config.value.game_options?.enabled === true)
const launchBeforeTask = computed(() => config.value.game_options?.launch_before_task === true)
const launchMode = computed(() => String(config.value.game_options?.launch_mode || 'Autoplay'))
const rootPath = ref('')
watch([() => config.value.info?.root_path, panel.configRevision], ([path]) => {
  rootPath.value = String(path ?? '')
}, { immediate: true })
const launchModeDisabled = computed(
  () => disabled.value || !gameEnabled.value || !launchBeforeTask.value
)
const launchModeHint = computed(() => gameEnabled.value && !launchBeforeTask.value)
const launchBubble = computed(() => t('script.launch.' + launchMode.value))

const nameDraft = ref('')
const argumentsDraft = ref('')
/** AntD InputNumber 的 v-model 值域是 string | number，清空态用 undefined 表示。 */
const waitTimeDraft = ref<number | string | undefined>(undefined)
const limitDrafts = reactive<Record<string, number | undefined>>({})
const hardLimit = ref(1)

function syncDrafts() {
  nameDraft.value = String(config.value.info?.name || '')
  argumentsDraft.value = String(config.value.game_options?.arguments || '')
  const waitTime = config.value.game_options?.wait_time
  waitTimeDraft.value = typeof waitTime === 'number' ? waitTime : undefined
  hardLimit.value = Number(config.value.run?.hard_time_limit ?? 1)
  for (const { field } of runLimits) {
    const value = config.value.run?.[field]
    limitDrafts[field] = typeof value === 'number' ? value : undefined
  }
}

watch([config, () => panel.configRevision.value], syncDrafts, { immediate: true })

function saveField(group: string, field: string, value: PluginPanelValue) {
  if (value === config.value[group]?.[field]) return Promise.resolve()
  return run(async () => {
    const saved = await panel.saveConfig([{ group, field, value }], 'commit')
    if (!saved.ok) throw new Error(saved.message || t('common.saveFailed'))
  })
}

function commitName() {
  const next = nameDraft.value.trim()
  if (!next) {
    nameDraft.value = String(config.value.info?.name || '')
    return Promise.resolve()
  }
  return saveField('info', 'name', next)
}

function commitArguments() {
  return saveField('game_options', 'arguments', argumentsDraft.value)
}

function commitWaitTime() {
  const raw = waitTimeDraft.value
  const next =
    typeof raw === 'number' ? raw : typeof raw === 'string' && raw.trim() ? Number(raw) : NaN
  if (!Number.isFinite(next) || next < 0 || next > 9999) {
    const current = config.value.game_options?.wait_time
    waitTimeDraft.value = typeof current === 'number' ? current : undefined
    return Promise.resolve()
  }
  return saveField('game_options', 'wait_time', next)
}

function saveRun(field: string, value: number | undefined) {
  if (value !== undefined && !disabled.value) void saveField('run', field, value)
}

function chooseRoot() {
  return run(async () => {
    const { path: picked } = await panel.pickPath({ mode: 'folder', defaultPath: rootPath.value || undefined })
    if (!picked) return
    const revision = panel.configRevision.value
    const result = await requestEditor<{ rootPath: string }>(panel, 'PUT', '/root', { rootPath: picked })
    if (revision === panel.configRevision.value) rootPath.value = result.rootPath
    panel.notify('success', t('common.saved'))
  })
}

const replayHint = computed(() =>
  panel.groups.value.find(group => group.name === 'run')?.hints.find(
    hint => hint.field === 'failure_replay_enabled'
  )
)
</script>

<template>
  <a-form layout="vertical" class="oknte-panel">
    <a-alert
      v-if="error"
      type="error"
      show-icon
      closable
      :message="error"
      @close="error = ''"
    />

    <SectionCard variant="plain" :title="t('script.installation')">
      <a-row :gutter="24">
        <a-col :xs="24" :md="12">
          <a-form-item
            :validate-status="fieldError('info', 'name') ? 'error' : undefined"
            :help="fieldError('info', 'name')"
          >
            <template #label>
              <FieldLabelWithHint :text="t('config.info.name')" variant="form" />
            </template>
            <a-input
              v-model:value="nameDraft"
              size="large"
              :disabled="disabled"
              @blur="commitName"
              @press-enter="commitName"
            />
          </a-form-item>
        </a-col>
        <a-col :xs="24" :md="12">
          <a-form-item
            :validate-status="fieldError('info', 'root_path') ? 'error' : undefined"
            :help="fieldError('info', 'root_path')"
          >
            <template #label>
              <FieldLabelWithHint
                :text="t('config.info.root_path')"
                :hint="t('script.rootHint')"
                variant="form"
              />
            </template>
            <PathPickerField
              :model-value="rootPath"
              mode="folder"
              :placeholder="t('script.noRoot')"
              :pick-label="t('script.chooseRoot')"
              :disabled="disabled"
              @pick="chooseRoot"
            />
          </a-form-item>
        </a-col>
      </a-row>

    </SectionCard>

    <GameBindingBlock :panel="panel" />

    <SectionCard variant="plain" :title="t('script.game')">
      <a-form-item
        :validate-status="fieldError('game_options', 'launch_mode') ? 'error' : undefined"
        :help="fieldError('game_options', 'launch_mode')"
      >
        <template #label>
          <FieldLabelWithHint :text="t('config.game_options.launch_mode')" variant="form" />
        </template>
        <a-radio-group
          :value="launchMode"
          button-style="solid"
          :disabled="launchModeDisabled"
          @change="(event: { target: { value: string } }) => saveField('game_options', 'launch_mode', event.target.value)"
        >
          <a-radio-button value="Autoplay">{{ t('config.game_options.launch_mode.options.Autoplay') }}</a-radio-button>
          <a-radio-button value="LauncherUi">{{ t('config.game_options.launch_mode.options.LauncherUi') }}</a-radio-button>
        </a-radio-group>
        <p v-if="launchModeHint" class="oknte-field-hint">
          {{ t('script.launchModeNeedsLaunchBeforeTask') }}
        </p>
      </a-form-item>

      <a-row :gutter="24">
        <a-col :xs="24" :md="12">
          <a-form-item
            :validate-status="fieldError('game_options', 'arguments') ? 'error' : undefined"
            :help="fieldError('game_options', 'arguments')"
          >
            <template #label>
              <FieldLabelWithHint
                :text="t('config.game_options.arguments')"
                :hint="t('script.argumentsHint')"
                variant="form"
              />
            </template>
            <a-input
              v-model:value="argumentsDraft"
              size="large"
              :placeholder="t('script.argumentsPlaceholder')"
              :disabled="disabled || !gameEnabled"
              @blur="commitArguments"
              @press-enter="commitArguments"
            />
          </a-form-item>
        </a-col>
        <a-col :xs="24" :md="12">
          <a-form-item
            :validate-status="fieldError('game_options', 'wait_time') ? 'error' : undefined"
            :help="fieldError('game_options', 'wait_time')"
          >
            <template #label>
              <FieldLabelWithHint
                :text="t('config.game_options.wait_time')"
                :hint="t('script.waitTimeHint')"
                variant="form"
              />
            </template>
            <a-input-number
              v-model:value="waitTimeDraft"
              size="large"
              :min="0"
              :max="9999"
              :precision="0"
              :disabled="disabled || !gameEnabled"
              style="width: 100%"
              @blur="commitWaitTime"
              @press-enter="commitWaitTime"
            />
          </a-form-item>
        </a-col>
      </a-row>

      <a-alert class="oknte-plan-hint" type="info" show-icon :message="launchBubble" />

      <a-row :gutter="[24, 12]">
        <a-col v-for="field in switches" :key="field" :xs="24" :md="12">
          <SwitchTile
            :title="t('config.game_options.' + field)"
            :description="t('script.switchHint.' + field)"
            :checked="config.game_options?.[field] === true"
            :disabled="disabled || (field === 'launch_before_task' && !gameEnabled)
              || (field === 'account_switch' && (!gameEnabled || !launchBeforeTask))"
            @change="checked => saveField('game_options', field, checked)"
          />
        </a-col>
      </a-row>
    </SectionCard>

    <SectionCard variant="plain" :title="t('script.limits')">
      <fieldset :disabled="disabled" class="oknte-run-limits">
        <ScriptHardTimeoutField
          v-model:value="hardLimit"
          full-width
          @save="saveRun('hard_time_limit', hardLimit)"
        />
        <a-row :gutter="24">
          <a-col v-for="{ field, kind } in runLimits" :key="field" :xs="24" :md="8">
            <ScriptRunLimitField
              v-model="limitDrafts[field]"
              :kind="kind"
              :label="t('config.run.' + field)"
              :hint="t('script.limitHint.' + field)"
              enhanced
              @save="saveRun(field, $event)"
            />
          </a-col>
        </a-row>
        <SwitchTile
          v-if="replayHint"
          :checked="config.run?.failure_replay_enabled === true"
          :title="panel.t('script.config.run.failure_replay_enabled.label')"
          :description="panel.t('script.config.run.failure_replay_enabled.tip')"
          :disabled="disabled || !replayHint.editable"
          @change="saveField('run', 'failure_replay_enabled', $event)"
        />
      </fieldset>
    </SectionCard>
  </a-form>
</template>
