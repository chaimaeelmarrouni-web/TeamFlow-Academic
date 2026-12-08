// Gestion des espaces de groupe, des invitations et du tableau Kanban partagé.
(() => {
  const content=document.querySelector('#page-content');
  const statuses=['To Do','In Progress','Review','Done'];
  const priorities=['Low','Medium','High','Urgent'];

  // La liste ne contient que les projets que le serveur associe à l'utilisateur courant.
  window.renderProjects=async function(){
    const projects=await api.get('/api/projects');
    content.innerHTML=`<div class="toolbar"><div><span class="muted">Projets dont vous êtes propriétaire ou membre.</span></div><div class="toolbar-actions"><button class="button ghost" id="join-project-link">Rejoindre avec un code</button><button class="button primary" id="add-project">＋ Nouveau projet</button></div></div><div class="project-grid">${projects.map(p=>`<article class="panel project-card"><div class="project-top"><span class="project-symbol">▧</span><span class="role-badge">${escapeHtml(p.role)}</span></div><h2>${escapeHtml(p.name)}</h2><p class="muted">${escapeHtml(p.description||'Aucune description')}</p><div class="progress-label"><span>${p.total_tasks} tâches partagées</span><b>${p.progress}%</b></div><div class="progress"><i style="width:${p.progress}%"></i></div><div class="project-foot"><span>${escapeHtml(p.deadline||'Sans échéance')}</span><button class="text-button open-project" data-id="${p.id}">Ouvrir l’espace →</button></div>${p.role==='Owner'?`<div class="project-actions"><button class="button ghost edit-project" data-id="${p.id}">Modifier</button><button class="button danger delete-project" data-id="${p.id}">Supprimer</button></div>`:''}</article>`).join('')}</div>${projects.length?'':'<div class="empty">Aucun projet de groupe. Créez-en un ou rejoignez-en un avec un code.</div>'}`;
    document.querySelector('#add-project').onclick=()=>editProject(null);
    document.querySelector('#join-project-link').onclick=()=>window.renderJoinProject();
    document.querySelectorAll('.open-project').forEach(button=>button.onclick=()=>window.renderProjectWorkspace(Number(button.dataset.id)));
    document.querySelectorAll('.edit-project').forEach(button=>button.onclick=async()=>editProject(await api.get(`/api/projects/${button.dataset.id}`)));
    document.querySelectorAll('.delete-project').forEach(button=>button.onclick=async()=>{if(confirm('Supprimer définitivement ce projet de groupe ?')){try{await api.send(`/api/projects/${button.dataset.id}`,'DELETE');await window.renderProjects();}catch(error){notice(error.message);}}});
  };

  // Le code est envoyé à l'API avec la session existante; le navigateur ne crée aucun compte.
  window.renderJoinProject=function(){
    document.querySelector('#page-title').textContent='Join a Project';
    content.innerHTML=`<article class="panel narrow-panel"><span class="eyebrow">ESPACE COLLABORATIF</span><h2>Rejoindre un projet</h2><p class="muted">Demandez un code d’invitation au propriétaire. Votre compte existant sera ajouté comme membre.</p><form id="join-project-form"><label>Code d’invitation<input name="invitation_code" required minlength="12" autocomplete="off"></label><button class="button primary">Rejoindre le projet</button></form><p id="join-result" role="status"></p></article>`;
    document.querySelector('#join-project-form').onsubmit=async event=>{event.preventDefault();const result=document.querySelector('#join-result');try{const response=await api.send('/api/projects/join','POST',Object.fromEntries(new FormData(event.currentTarget)));result.textContent=`Vous avez rejoint « ${response.project_name} ».`;await window.renderProjects();}catch(error){result.textContent=error.message;}};
  };

  // Chaque onglet relit les informations du serveur, ce qui évite de montrer un état non enregistré.
  window.renderProjectWorkspace=async function(projectId,tab='overview',newCode=null){
    const [project,members,activities,tasks,currentUser]=await Promise.all([
      api.get(`/api/projects/${projectId}`),api.get(`/api/projects/${projectId}/members`),
      api.get(`/api/projects/${projectId}/activities`),api.get(`/api/projects/${projectId}/tasks`),api.get('/api/auth/me')
    ]);
    document.querySelector('#page-title').textContent=project.name;
    const owner=project.role==='Owner';
    const tabs=['overview','kanban','members','activity','invitation'];
    content.innerHTML=`<div class="workspace-heading"><button class="text-button" id="back-projects">← Tous les projets</button><div class="workspace-actions">${owner?'<button id="create-shared-task" class="button primary">＋ Créer une tâche partagée</button>':''}<span class="role-badge">${escapeHtml(project.role)}</span></div></div><nav class="workspace-tabs">${tabs.map(name=>`<button class="workspace-tab ${tab===name?'active':''}" data-tab="${name}">${({overview:'Overview',kanban:'Kanban Board',members:'Members',activity:'Activity',invitation:'Invitation Code'})[name]}</button>`).join('')}</nav><section id="workspace-panel"></section>`;
    document.querySelector('#back-projects').onclick=()=>window.renderProjects();
    document.querySelector('#create-shared-task')?.addEventListener('click',()=>editSharedTask(projectId,null,members));
    document.querySelectorAll('[data-tab]').forEach(button=>button.onclick=()=>window.renderProjectWorkspace(projectId,button.dataset.tab));
    const panel=document.querySelector('#workspace-panel');
    if(tab==='overview'){
      panel.innerHTML=`<div class="dashboard-grid"><article class="panel"><span class="eyebrow">PROJECT OVERVIEW</span><h2>${escapeHtml(project.name)}</h2><p class="muted">Créez une tâche partagée depuis le bouton en haut de cet espace. Choisissez ensuite son responsable parmi les membres.</p><p class="muted">${escapeHtml(project.description||'Aucune description')}</p><div class="stat-inline"><b>${project.total_tasks}</b><span>tâches partagées</span><b>${project.progress}%</b><span>progression</span></div><p class="muted">Échéance : ${escapeHtml(project.deadline||'Non définie')}</p></article><article class="panel"><span class="eyebrow">MEMBERS</span><h2>${members.length} membre(s)</h2>${members.map(m=>`<p class="member-line"><span class="avatar">${escapeHtml(m.full_name.slice(0,1).toUpperCase())}</span><span><b>${escapeHtml(m.full_name)}</b><small>${escapeHtml(m.role)}</small></span></p>`).join('')}</article></div><div class="panel compact-panel"><span class="eyebrow">PROCHAINES TÂCHES</span>${tasks.slice(0,5).map(t=>`<p class="member-line"><b>${escapeHtml(t.title)}</b><span class="pill">${escapeHtml(t.status)}</span></p>`).join('')||'<p class="muted">Pas encore de tâche partagée.</p>'}</div>`;
    }
    if(tab==='kanban') renderKanban(panel,projectId,tasks,members,owner,currentUser.id);
    if(tab==='members') renderMembers(panel,projectId,members,owner);
    if(tab==='activity') panel.innerHTML=`<article class="panel"><span class="eyebrow">JOURNAL DU PROJET</span><h2>Activité récente</h2><div class="activity-feed">${activities.map(a=>`<div class="feed-item"><span class="feed-mark">•</span><div><b>${escapeHtml(a.message)}</b><small>${escapeHtml(a.actor_name||'Compte supprimé')} · ${escapeHtml(a.created_at)}</small></div></div>`).join('')||'<p class="muted">Aucune activité enregistrée.</p>'}</div></article>`;
    if(tab==='invitation') renderInvitation(panel,projectId,owner,newCode);
  };

  // Les quatre colonnes viennent des statuts stockés; une sélection PATCH est confirmée par l'API.
  function renderKanban(panel,projectId,tasks,members,owner,currentUserId){
    panel.innerHTML=`<div class="toolbar"><span class="muted">Les tâches sont partagées avec les membres du projet.</span></div><div class="kanban-board">${statuses.map(status=>`<section class="kanban-column"><header><b>${status}</b><span>${tasks.filter(t=>t.status===status).length}</span></header>${tasks.filter(t=>t.status===status).map(task=>`<article class="kanban-card"><div class="card-priority ${task.priority.toLowerCase()}">${escapeHtml(task.priority)}</div><h3>${escapeHtml(task.title)}</h3><p>${escapeHtml(task.description||'')}</p><small>Assigné : ${escapeHtml(task.assignee_name||'Non assigné')}</small><small>Échéance : ${escapeHtml(task.deadline||'—')}</small><label>Statut<select class="shared-status" data-id="${task.id}" ${!owner&&task.assigned_user_id!==currentUserId?'disabled':''}>${statuses.map(value=>`<option ${value===task.status?'selected':''}>${value}</option>`).join('')}</select></label>${owner?`<div class="project-actions"><button class="text-button edit-shared-task" data-id="${task.id}">Modifier</button><button class="text-button delete-shared-task" data-id="${task.id}">Supprimer</button></div>`:''}</article>`).join('')||'<p class="empty-column">Aucune tâche</p>'}</section>`).join('')}</div>`;
    document.querySelectorAll('.shared-status').forEach(select=>select.onchange=async()=>{try{await api.send(`/api/projects/${projectId}/tasks/${select.dataset.id}/status`,'PATCH',{status:select.value});notice('Statut enregistré.');await window.renderProjectWorkspace(projectId,'kanban');}catch(error){notice(error.message);await window.renderProjectWorkspace(projectId,'kanban');}});
    document.querySelectorAll('.edit-shared-task').forEach(button=>button.onclick=()=>editSharedTask(projectId,tasks.find(task=>task.id===Number(button.dataset.id)),members));
    document.querySelectorAll('.delete-shared-task').forEach(button=>button.onclick=async()=>{if(confirm('Supprimer cette tâche ?')){try{await api.send(`/api/projects/${projectId}/tasks/${button.dataset.id}`,'DELETE');await window.renderProjectWorkspace(projectId,'kanban');}catch(error){notice(error.message);}}});
  }

  // Le formulaire Owner transforme l'identifiant d'assigné en nombre avant l'envoi JSON.
  function editSharedTask(projectId,task,members){
    document.querySelector('#modal-title').textContent=task?'Modifier la tâche partagée':'Créer une tâche partagée';
    document.querySelector('#modal-fields').innerHTML=`<label>Titre<input name="title" required maxlength="160" value="${escapeHtml(task?.title||'')}"></label><label>Description<textarea name="description">${escapeHtml(task?.description||'')}</textarea></label><label>Assignée à<select name="assigned_user_id"><option value="">Aucune personne</option>${members.map(m=>`<option value="${m.id}" ${task?.assigned_user_id===m.id?'selected':''}>${escapeHtml(m.full_name)} — ${escapeHtml(m.role)}</option>`).join('')}</select></label><div class="form-row"><label>Priorité<select name="priority">${priorities.map(p=>`<option ${task?.priority===p?'selected':''}>${p}</option>`).join('')}</select></label><label>Statut<select name="status">${statuses.map(s=>`<option ${task?.status===s?'selected':''}>${s}</option>`).join('')}</select></label></div><label>Date limite<input type="date" name="deadline" value="${task?.deadline||''}"></label>`;
    openDialog(async values=>{values.assigned_user_id=values.assigned_user_id?Number(values.assigned_user_id):null;values.deadline=values.deadline||null;await api.send(task?`/api/projects/${projectId}/tasks/${task.id}`:`/api/projects/${projectId}/tasks`,task?'PUT':'POST',values);notice(task?'Tâche partagée enregistrée.':'Tâche créée et assignation enregistrée.');try{await window.renderProjectWorkspace(projectId,'kanban');}catch(error){notice(`Tâche enregistrée, mais le tableau n’a pas pu être actualisé : ${error.message}`);}});
  }

  // Les actions Owner restent protégées côté backend, même si le contrôle UI est contourné.
  function renderMembers(panel,projectId,members,owner){
    panel.innerHTML=`<article class="panel"><span class="eyebrow">ÉQUIPE DU PROJET</span><h2>Membres</h2>${members.map(m=>`<div class="member-line"><span class="avatar">${escapeHtml(m.full_name.slice(0,1).toUpperCase())}</span><span><b>${escapeHtml(m.full_name)}</b><small>${escapeHtml(m.email)} · ${escapeHtml(m.role)}</small></span>${owner&&m.role==='Member'?`<button class="button danger remove-member" data-id="${m.id}">Retirer</button>`:''}</div>`).join('')}</article>`;
    document.querySelectorAll('.remove-member').forEach(button=>button.onclick=async()=>{if(confirm('Retirer ce membre du projet ?')){try{await api.send(`/api/projects/${projectId}/members/${button.dataset.id}`,'DELETE');await window.renderProjectWorkspace(projectId,'members');}catch(error){notice(error.message);}}});
  }

  // La valeur secrète n'est montrée qu'à sa génération; la base ne conserve que son empreinte.
  async function renderInvitation(panel,projectId,owner,newCode=null){
    if(!owner){panel.innerHTML='<div class="empty">Le code d’invitation est géré par le propriétaire du projet.</div>';return;}
    const state=await api.get(`/api/projects/${projectId}/invitations`);
    panel.innerHTML=`<article class="panel narrow-panel"><span class="eyebrow">INVITATION PRIVÉE</span><h2>Partager le projet</h2><p class="muted">${state.active?'Un code est actif.':'Aucun code actif.'} Pour des raisons de sécurité, un code généré est affiché une seule fois.</p><div class="toolbar"><button id="new-invitation" class="button primary">${state.active?'Remplacer le code':'Générer un code'}</button>${state.active?'<button id="revoke-invitation" class="button danger">Révoquer</button>':''}</div><div id="new-code-result">${newCode?`<label>Code d’invitation — copiez-le maintenant<textarea readonly id="invitation-code">${escapeHtml(newCode)}</textarea></label><button id="copy-code" class="button ghost">Copier le code</button>`:''}</div></article>`;
    const attachCopy=()=>{const copy=document.querySelector('#copy-code');if(copy)copy.onclick=async()=>{const field=document.querySelector('#invitation-code');try{await navigator.clipboard.writeText(field.value);notice('Code copié.');}catch{field.select();notice('Sélectionnez et copiez le code.');}};};
    attachCopy();
    document.querySelector('#new-invitation').onclick=async()=>{try{const result=await api.send(`/api/projects/${projectId}/invitations`,'POST',{});document.querySelector('#new-code-result').innerHTML=`<label>Nouveau code — copiez-le maintenant<textarea readonly id="invitation-code">${escapeHtml(result.invitation_code)}</textarea></label><button id="copy-code" class="button ghost">Copier le code</button>`;attachCopy();}catch(error){notice(error.message);}};
    document.querySelector('#revoke-invitation')?.addEventListener('click',async()=>{if(confirm('Révoquer immédiatement le code actif ?')){try{await api.send(`/api/projects/${projectId}/invitations`,'DELETE');await renderInvitation(panel,projectId,true);}catch(error){notice(error.message);}}});
  }

  function editProject(project){
    document.querySelector('#modal-title').textContent=project?'Modifier le projet':'Nouveau projet';
    document.querySelector('#modal-fields').innerHTML=`<label>Nom<input name="name" required maxlength="160" value="${escapeHtml(project?.name||'')}"></label><label>Description<textarea name="description">${escapeHtml(project?.description||'')}</textarea></label><div class="form-row"><label>Date de début<input type="date" name="start_date" value="${project?.start_date||''}"></label><label>Date limite<input type="date" name="deadline" value="${project?.deadline||''}"></label></div><label>Statut<select name="status">${['To Do','In Progress','Done'].map(s=>`<option ${project?.status===s?'selected':''}>${s}</option>`).join('')}</select></label>`;
    openDialog(async values=>{const saved=await api.send(project?`/api/projects/${project.id}`:'/api/projects',project?'PUT':'POST',values);if(project)await window.renderProjects();else await window.renderProjectWorkspace(saved.id,'invitation',saved.invitation_code);});
  }

})();
