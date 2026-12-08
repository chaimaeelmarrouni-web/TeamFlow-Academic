// Comportements partagés de la fenêtre modale et du message temporaire.
window.openDialog = function(save) {
  const dialog=document.querySelector('#edit-dialog'), form=document.querySelector('#edit-form');
  // submit récupère les champs en objet et appelle la fonction asynchrone de sauvegarde.
  form.onsubmit=async event=>{
    event.preventDefault();
    const submitButton=form.querySelector('.modal-actions button:last-child');
    const originalLabel=submitButton.textContent;
    // Désactive le formulaire pendant l'envoi pour éviter les doubles créations.
    submitButton.disabled=true;
    submitButton.textContent='Enregistrement…';
    try{
      const values=Object.fromEntries(new FormData(form));
      await save(values);
      dialog.close();
    }catch(error){
      notice(error.message);
    }finally{
      submitButton.disabled=false;
      submitButton.textContent=originalLabel;
    }
  };
  dialog.showModal();
};
document.querySelector('#close-modal').onclick=()=>document.querySelector('#edit-dialog').close();
document.querySelector('#cancel-modal').onclick=()=>document.querySelector('#edit-dialog').close();
window.notice=function(message){const node=document.querySelector('#notice');node.innerHTML=message;node.classList.add('visible');setTimeout(()=>node.classList.remove('visible'),5000);};
