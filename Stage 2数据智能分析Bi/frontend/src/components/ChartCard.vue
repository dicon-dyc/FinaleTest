<script setup lang="ts">
import VChart from 'vue-echarts'
import '@/echarts-setup'

defineProps<{ option: any; height?: string }>()
</script>

<template>
  <div class="chart" :style="height ? { height } : null">
    <VChart v-if="option" :option="option" autoresize />
  </div>
</template>
