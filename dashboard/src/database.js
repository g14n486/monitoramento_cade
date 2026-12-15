// The dashboard asks its server (server/api.js), which reads the consolidated base: the browser receives only what it shows.
export const BASE_DOWNLOAD_URL = 'api/base';

export async function request(route, parameters = {}) {
  const response = await fetch(`api/${route}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(parameters),
    cache: 'no-store'
  });
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(answer.erro || `A consulta ${route} falhou (HTTP ${response.status}).`);
  return answer;
}
