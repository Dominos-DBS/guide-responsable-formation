'use strict';
const form=document.querySelector('form'), status=document.querySelector('#status');
status.textContent='Cette ancienne adresse de recueil n’est plus reliée au service en ligne. Aucune réponse ne sera envoyée ni enregistrée à distance. Vous pouvez imprimer une fiche locale et la remettre directement à votre responsable de formation. Demandez un nouveau lien individuel si nécessaire.';
function field(labelText,name,tag,attrs){const label=document.createElement('label'), control=document.createElement(tag);label.textContent=labelText;control.name=name;Object.assign(control,attrs);label.append(control);form.append(label);return control}
field('Département','team','input',{maxLength:120});
field('Thème de formation','theme','input',{maxLength:150});
const priority=field('Priorité','priority','select',{});for(const value of ['Haute','Normale','Basse'])priority.add(new Option(value,value,value==='Normale',value==='Normale'));
field('Nombre de personnes concernées','people','input',{type:'number',min:1,max:99999,value:1});
field('Objectifs, situation observée et preuves du besoin','objective','textarea',{rows:5,maxLength:1200});
field('Pourquoi une formation est-elle envisagée ?','reason','textarea',{rows:4,maxLength:1200});
field('Actions non liées à la formation déjà envisagées','alternatives','textarea',{rows:4,maxLength:1200});
const save=document.createElement('button');save.type='button';save.textContent='Imprimer / Enregistrer en PDF';save.onclick=()=>window.print();
const send=document.createElement('button');send.type='button';send.disabled=true;send.textContent='Envoyer · En ligne uniquement / Online only / عبر الإنترنت فقط';form.append(send,save);form.hidden=false;form.onsubmit=e=>e.preventDefault();