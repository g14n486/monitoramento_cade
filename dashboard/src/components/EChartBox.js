import { computed, ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue';
import { UiIcon } from './UiIcon.js';

const PERIOD_ZOOM_START = Object.freeze({
  '1A': 92,
  '3A': 78,
  '5A': 64,
  '10A': 30,
  'Máx': 0
});

function pngWithLegend(chart, legend, backgroundColor) {
  const pixelRatio = 2;
  const options = { type: 'png', pixelRatio, backgroundColor };
  if (!legend) return chart.getDataURL(options);

  const plot = chart.renderToCanvas(options);
  const bounds = legend.getBoundingClientRect();
  const canvas = document.createElement('canvas');
  canvas.width = plot.width;
  canvas.height = plot.height + Math.ceil((bounds.height + 12) * pixelRatio);
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = backgroundColor;
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(plot, 0, 0);
  ctx.scale(pixelRatio, pixelRatio);
  ctx.translate(-bounds.left, plot.height / pixelRatio + 6 - bounds.top);
  for (const button of legend.children) {
    const rect = button.getBoundingClientRect();
    const style = getComputedStyle(button);
    ctx.globalAlpha = Number(style.opacity);
    ctx.fillStyle = style.backgroundColor;
    ctx.beginPath();
    ctx.roundRect(rect.x, rect.y, rect.width, rect.height, rect.height / 2);
    ctx.fill();
    const marker = button.firstElementChild.getBoundingClientRect();
    ctx.fillStyle = button.firstElementChild.style.backgroundColor;
    ctx.beginPath();
    ctx.arc(marker.x + marker.width / 2, marker.y + marker.height / 2, marker.width / 2, 0, 2 * Math.PI);
    ctx.fill();
    ctx.font = style.fontWeight + ' ' + style.fontSize + ' ' + style.fontFamily;
    ctx.fillStyle = style.color;
    ctx.textBaseline = 'middle';
    ctx.fillText(button.textContent.trim(), marker.right + 6, rect.y + rect.height / 2, rect.right - marker.right - 14);
  }
  return canvas.toDataURL();
}

export const EChartBox = {
  components: { UiIcon },
  props: {
    option: { type: Object, required: true },
    height: { type: String, default: '300px' },
    yahooFinance: { type: Boolean, default: false },
    periods: { type: Array, default: () => ['1A', '3A', '5A', '10A', 'Máx'] },
    defaultPeriod: { type: String, default: 'Máx' },
    exportBackground: { type: String, default: '#FFFFFF' },
    label: { type: String, default: 'Gráfico analítico' }
  },
  emits: ['chart-click'],
  setup(props, { emit, expose }) {
    const container = ref(null);
    const activePeriod = ref(props.defaultPeriod);
    const legend = ref(null);
    const selection = ref({});
    const legendItems = computed(() => props.option.legend
      ? props.option.series.map(series => ({ name: series.name, color: series.itemStyle.color }))
      : []);
    let chart = null;
    let resizeObserver = null;

    function applyPeriod(period) {
      activePeriod.value = period;
      if (!chart) return;
      const start = PERIOD_ZOOM_START[period] ?? 0;
      chart.dispatchAction({ type: 'dataZoom', start, end: 100 });
    }

    function resizeVisibleChart() {
      if (container.value?.clientWidth) chart?.resize();
    }

    function updateChart() {
      const option = props.option;
      const legend = option.legend && { ...option.legend, show: false, selected: selection.value };
      chart.setOption({ ...option, legend }, { notMerge: true });
    }

    function toggleSeries(name) {
      chart?.dispatchAction({ type: 'legendToggleSelect', name });
    }

    function initChart() {
      if (!container.value || typeof globalThis.echarts === 'undefined') return;
      chart = globalThis.echarts.init(container.value);
      updateChart();
      chart.on('legendselectchanged', event => { selection.value = event.selected; });
      chart.on('click', params => emit('chart-click', params));
      if (props.yahooFinance && props.defaultPeriod !== 'Máx') {
        applyPeriod(props.defaultPeriod);
      }
      window.addEventListener('beforeprint', resizeVisibleChart);
      window.addEventListener('afterprint', resizeVisibleChart);
      resizeObserver = new ResizeObserver(resizeVisibleChart);
      resizeObserver.observe(container.value);
    }

    watch(() => props.defaultPeriod, nextPeriod => {
      activePeriod.value = nextPeriod;
      if (props.yahooFinance && chart) applyPeriod(nextPeriod);
    });

    watch(() => props.option, newOpt => {
      if (chart && newOpt) {
        updateChart();
      }
    }, { deep: true });

    onMounted(() => nextTick(initChart));

    onBeforeUnmount(() => {
      window.removeEventListener('beforeprint', resizeVisibleChart);
      window.removeEventListener('afterprint', resizeVisibleChart);
      if (resizeObserver) resizeObserver.disconnect();
      if (chart) chart.dispose();
      chart = null;
    });

    expose({
      exportPng(filename) {
        if (!chart) return;
        const url = pngWithLegend(chart, legend.value, props.exportBackground);
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download = `${filename}.png`;
        anchor.click();
      }
    });

    return { container, activePeriod, applyPeriod, legend, legendItems, selection, toggleSeries };
  },
  template: `
    <div class="echart-box">
      <div v-if="yahooFinance" class="echart-yf-bar">
        <div class="echart-yf-periods">
          <button
            v-for="p in periods"
            :key="p"
            type="button"
            @click="applyPeriod(p)"
            :class="['yf-pill', { active: activePeriod === p }]"
          >{{ p }}</button>
        </div>
        <span class="echart-yf-hint">
          <ui-icon name="move-horizontal" class="icon-xs" />
          Arraste para navegar no tempo
        </span>
      </div>
      <div
        ref="container"
        :style="{ height }"
        :class="['echart-canvas', { 'chart-draggable': yahooFinance }]"
        role="img"
        :aria-label="label"
      ></div>
      <div ref="legend" v-if="legendItems.length" class="tag-list chart-legend" role="group" aria-label="Legenda do gráfico">
        <button v-for="item in legendItems" :key="item.name" type="button" class="tag-pill neutral"
                :aria-pressed="selection[item.name] !== false" @click="toggleSeries(item.name)">
          <span class="legend-marker" :style="{ backgroundColor: item.color }"></span>
          <span>{{ item.name }}</span>
        </button>
      </div>
    </div>
  `
};
