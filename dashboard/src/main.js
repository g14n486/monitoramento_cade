import { createApp } from 'vue';
import { UiIcon } from './components/UiIcon.js';
import { EChartBox } from './components/EChartBox.js';
import { useDashboard } from './composables/useDashboard.js';

createApp({
  components: { UiIcon, EChartBox },
  setup() {
    return useDashboard();
  }
}).mount('#app');

document.getElementById('status')?.remove();
