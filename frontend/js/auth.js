// Connexion, inscription et déconnexion; aucun mot de passe ou jeton n'est stocké dans le navigateur.
(() => {
  const authView = document.querySelector('#auth-view');
  const appView = document.querySelector('#app-view');
  const form = document.querySelector('#auth-form');
  let mode = 'login';
  // Les onglets changent les champs du formulaire public.
  document.querySelectorAll('[data-auth]').forEach(button => button.addEventListener('click', () => {
    mode = button.dataset.auth;
    document.querySelectorAll('[data-auth]').forEach(item => item.classList.toggle('active', item === button));
    document.querySelector('#name-field').classList.toggle('hidden', mode !== 'register');
    document.querySelector('#auth-submit').textContent = mode === 'register' ? 'Créer mon compte' : 'Se connecter';
  }));
  // Envoi du formulaire: inscription puis connexion automatique, ou connexion directe.
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(form));
    const error = document.querySelector('#auth-error'); error.textContent = '';
    try {
      if (mode === 'register') await api.send('/api/auth/register', 'POST', values);
      const user = await api.send('/api/auth/login', 'POST', { email: values.email, password: values.password });
      showApp(user);
    } catch (problem) { error.textContent = problem.message; }
  });
  document.querySelector('#logout-button').addEventListener('click', async () => {
    try { await api.send('/api/auth/logout', 'POST', {}); } finally { location.reload(); }
  });
  // Vérifie la session au chargement; un 401 laisse l'écran de connexion visible.
  api.get('/api/auth/me').then(showApp).catch(() => {});
  function showApp(user) {
    authView.classList.add('hidden'); appView.classList.remove('hidden');
    document.querySelector('#user-name').textContent = user.full_name;
    document.querySelector('#today').textContent = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'full' }).format(new Date());
    window.renderPage(location.hash.slice(1) || 'dashboard');
    // Recharge immédiatement le vrai compteur après la connexion ou une restauration de session.
    window.refreshNotifications?.();
  }
})();
