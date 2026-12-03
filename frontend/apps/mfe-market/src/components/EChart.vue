<template>
  <div ref="el" class="echart" :style="{ height }" />
</template>

<script setup lang="ts">
import { BarChart, BoxplotChart, HeatmapChart, LineChart, ScatterChart } from 'echarts/charts'
import {
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TitleComponent,
  TooltipComponent,
  VisualMapComponent,
} from 'echarts/components'
import * as echarts from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

echarts.use([
  BarChart, LineChart, ScatterChart, HeatmapChart, BoxplotChart,
  GridComponent, TooltipComponent, LegendComponent, DataZoomComponent, TitleComponent, VisualMapComponent, MarkLineComponent,
  CanvasRenderer,
])

const props = withDefaults(defineProps<{ option: echarts.EChartsCoreOption; height?: string }>(), { height: '320px' })
const emit = defineEmits<{ (e: 'item-click', params: any): void }>()

const el = ref<HTMLDivElement>()
let chart: echarts.ECharts | null = null
let observer: ResizeObserver | null = null

onMounted(() => {
  chart = echarts.init(el.value!, undefined, { renderer: 'canvas' })
  chart.setOption(props.option, true)
  chart.on('click', (params) => emit('item-click', params))
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(el.value!)
})

watch(
  () => props.option,
  (opt) => chart?.setOption(opt, { notMerge: true, lazyUpdate: true }),
)

onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
})
</script>

<style scoped>
.echart {
  width: 100%;
}
</style>
