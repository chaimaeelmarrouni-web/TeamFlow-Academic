// Client HTTP central : toutes les réponses sont converties en JSON et les erreurs sont lisibles.
// L'interface indépendante (3010) appelle toujours le backend FastAPI (8010).
const API_BASE_URL = 'http://127.0.0.1:8010';

window.api = {
  async request(path, options = {}) {
    // Le cookie CSRF est lisible par JavaScript; le cookie de session reste HttpOnly.
    const csrf = document.cookie.split('; ').find(row => row.startsWith('tfa_csrf='))?.split('=').slice(1).join('=');
    const method = options.method || 'GET';
    const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) };
    if (!['GET','HEAD','OPTIONS'].includes(method) && csrf) headers['X-CSRF-Token'] = decodeURIComponent(csrf);
    // fetch envoie les cookies de session même si l'interface et l'API ont des chemins différents.
    const response = await fetch(`${API_BASE_URL}${path}`, { ...options, method, headers, credentials: 'include' });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || `Erreur HTTP ${response.status}`);
    return body;
  },
  get(path) { return this.request(path); },
  send(path, method, data) { return this.request(path, { method, body: JSON.stringify(data) }); }
};
