<script setup lang="ts">
import { useData } from 'vitepress'
import { onMounted, ref, useId, watch } from 'vue'

// `code` is URI-encoded by the fence rule in config.ts.
const props = defineProps<{ code: string }>()
const { isDark } = useData()
const id = `mermaid-${useId()}`
const source = decodeURIComponent(props.code)
const svg = ref('')

async function draw() {
  // Loaded in the browser only: Mermaid needs a DOM, and pages without a diagram shouldn't download it.
  const { default: mermaid } = await import('mermaid')
  mermaid.initialize({ startOnLoad: false, theme: isDark.value ? 'dark' : 'default' })
  svg.value = (await mermaid.render(id, source)).svg
}

onMounted(draw)
watch(isDark, draw)
</script>

<template>
  <div v-if="svg" class="mermaid" v-html="svg" />
  <!-- Shown until the diagram is drawn, and when drawing it fails. -->
  <pre v-else><code>{{ source }}</code></pre>
</template>

<style scoped>
.mermaid {
  margin: 16px 0;
  overflow-x: auto;
}
</style>
