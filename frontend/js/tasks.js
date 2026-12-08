// Affichage, recherche, filtres et opérations CRUD des tâches.
(() => {
  const content = document.querySelector('#page-content');
  const categories=['Course','Homework','Exam','Internship','Personal','Project'];
  const priorities=['Low','Medium','High'], statuses=['To Do','In Progress','Done'];
  window.renderTasks = async function() {
    // Sélection des filtres DOM et construction de la query string envoyée à l'API.
    const params = new URLSearchParams();
    const currentFilters = {};
    ['q','category','priority','status'].forEach(key => { const value=document.querySelector(`#filter-${key}`)?.value || ''; currentFilters[key]=value; if(value) params.set(key,value); });
    // Deux GET asynchrones fournissent tâches filtrées et projets utilisables dans le formulaire.
    const [tasks,projects] = await Promise.all([api.get('/api/tasks?'+params), api.get('/api/projects')]);
    content.innerHTML = `<div class="toolbar"><div class="filters"><input id="filter-q" placeholder="⌕  Rechercher une tâche…" value="${escapeHtml(document.querySelector('#filter-q')?.value||'')}"><select id="filter-category"><option value="">Toutes catégories</option>${categories.map(x=>`<option>${x}</option>`).join('')}</select><select id="filter-priority"><option value="">Toutes priorités</option>${priorities.map(x=>`<option>${x}</option>`).join('')}</select><select id="filter-status"><option value="">Tous statuts</option>${statuses.map(x=>`<option>${x}</option>`).join('')}</select></div><button class="button primary" id="add-task">＋ Nouvelle tâche</button></div><div class="panel table-wrap"><table><thead><tr><th>TÂCHE</th><th>CATÉGORIE</th><th>PRIORITÉ</th><th>STATUT</th><th>ÉCHÉANCE</th><th></th></tr></thead><tbody>${tasks.map(t=>`<tr><td><b>${escapeHtml(t.title)}</b><small>${escapeHtml(t.project_name||t.description||'Sans projet')}</small></td><td>${escapeHtml(t.category)}</td><td><span class="priority ${t.priority.toLowerCase()}">${escapeHtml(t.priority)}</span></td><td><select class="status-select" data-status="${t.id}">${statuses.map(s=>`<option ${s===t.status?'selected':''}>${s}</option>`).join('')}</select></td><td>${escapeHtml(t.deadline||'—')}</td><td class="actions"><button class="icon-button edit-task" data-id="${t.id}" title="Modifier">✎</button><button class="icon-button delete-task" data-id="${t.id}" title="Supprimer">×</button></td></tr>`).join('')}</tbody></table>${tasks.length?'':'<div class="empty">Aucune tâche correspondante. Ajoutez votre première tâche.</div>'}</div>`;
    // Les événements de recherche et de sélection relancent le chargement des données.
    ['q','category','priority','status'].forEach(key=>{ document.querySelector(`#filter-${key}`).value=currentFilters[key]; document.querySelector(`#filter-${key}`).addEventListener(key==='q'?'input':'change',()=>window.renderTasks()); });
    document.querySelector('#add-task').onclick=()=>editTask(null,projects);
    document.querySelectorAll('.edit-task').forEach(b=>b.onclick=async()=>editTask(await api.get(`/api/tasks/${b.dataset.id}`),projects));
    // Confirmation avant le DELETE; après la réponse réussie, on actualise le DOM.
    document.querySelectorAll('.delete-task').forEach(b=>b.onclick=async()=>{if(confirm('Supprimer cette tâche ?')){await api.send(`/api/tasks/${b.dataset.id}`,'DELETE');window.renderTasks();}});
    document.querySelectorAll('.status-select').forEach(s=>s.onchange=async()=>{const t=await api.get(`/api/tasks/${s.dataset.status}`);t.status=s.value;await api.send(`/api/tasks/${t.id}`,'PUT',t);window.renderTasks();});
  };
  function editTask(task,projects) {
    const fields=document.querySelector('#modal-fields'); document.querySelector('#modal-title').textContent=task?'Modifier la tâche':'Nouvelle tâche';
    // Construction HTML des champs de la modale, avec les valeurs déjà enregistrées si édition.
    fields.innerHTML=`<label>Titre<input name="title" required maxlength="160" value="${escapeHtml(task?.title||'')}"></label><label>Description<textarea name="description">${escapeHtml(task?.description||'')}</textarea></label><div class="form-row"><label>Catégorie<select name="category">${categories.map(x=>`<option ${task?.category===x?'selected':''}>${x}</option>`).join('')}</select></label><label>Priorité<select name="priority">${priorities.map(x=>`<option ${task?.priority===x?'selected':''}>${x}</option>`).join('')}</select></label></div><div class="form-row"><label>Statut<select name="status">${statuses.map(x=>`<option ${task?.status===x?'selected':''}>${x}</option>`).join('')}</select></label><label>Date limite<input name="deadline" type="date" value="${task?.deadline||''}"></label></div><label>Projet associé<select name="project_id"><option value="">Aucun projet</option>${projects.map(p=>`<option value="${p.id}" ${task?.project_id===p.id?'selected':''}>${escapeHtml(p.name)}</option>`).join('')}</select></label>`;
    // Les valeurs du formulaire deviennent un objet; api.send les sérialise en JSON.
    openDialog(async values=>{values.project_id=values.project_id?Number(values.project_id):null;await api.send(task?`/api/tasks/${task.id}`:'/api/tasks',task?'PUT':'POST',values);await window.renderTasks();});
  }
  window.editTask = editTask;
})();
