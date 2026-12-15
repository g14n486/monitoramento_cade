import { defineConfig } from 'vite';
import { serveApi } from './server/api.js';
import { dashboardSettings } from './server/settings.js';

// Dev and preview answer /api/* from the consolidated base (server/api.js), as server/start.js does in production.
// Base and ports come from ../monitoramento_cade/config.toml (server/settings.js). A taken port stops the server instead of moving it to
// the next one: a forgotten server on the usual port would otherwise leave tabs on two different addresses.
const settings = dashboardSettings();

function mountApi(server) {
  const api = serveApi(settings.basePath);
  server.middlewares.use(api);
  server.httpServer?.once('close', api.close);
}

export default defineConfig({
  base: './',
  server: { port: settings.devPort, strictPort: true },
  preview: { port: settings.port, strictPort: true },
  resolve: { alias: { vue: 'vue/dist/vue.esm-bundler.js' } },
  define: {
    __VUE_OPTIONS_API__: true, __VUE_PROD_DEVTOOLS__: false,
    __VUE_PROD_HYDRATION_MISMATCH_DETAILS__: false
  },
  plugins: [{
    name: 'consolidated-base-api',
    configureServer: mountApi,
    configurePreviewServer: mountApi
  }]
});
