import { ICON_PATHS } from '../icons.js';

export const UiIcon = {
  props: {
    name: { type: String, required: true }
  },
  computed: {
    svgContent() {
      return ICON_PATHS[this.name] || ICON_PATHS['alert-circle'];
    }
  },
  template: `<svg class="ui-icon" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24" aria-hidden="true" v-html="svgContent"></svg>`
};
