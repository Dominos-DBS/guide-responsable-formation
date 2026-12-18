const localUpdateFileName='guide-responsable-formation-update.bin';
function supportsLocalUpdate(){
 return typeof window.showOpenFilePicker==='function'&&!!crypto.subtle;
}
function updateTarget(manifest){
 const item=manifest?.installedUpdate;
 return item&&item.file===localUpdateFileName&&item.version===manifest.version&&
  typeof item.version==='string'&&/^\d{1,6}\.\d{1,6}\.\d{1,6}$/.test(item.version)&&
  typeof item.sha256==='string'&&/^[a-f0-9]{64}$/.test(item.sha256)&&
  Number.isSafeInteger(item.size)&&item.size>0&&item.size<=12000000?item:null;
}
async function localUpdateDigest(bytes){
 return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
  value=>value.toString(16).padStart(2,'0')).join('');
}
function readInstalledVersion(bytes){
 const source=new TextDecoder().decode(bytes);
 if(!source.includes("const KEY='atelier-formation-data-v1';")||
  !source.includes('<title>Guide Responsable formation</title>'))return null;
 return source.match(/\bconst\s+APP_VERSION\s*=\s*["'](\d{1,6}\.\d{1,6}\.\d{1,6})["']\s*;/)?.[1]??null;
}
function isBetterLocalVersion(next,current){
 const a=next.split('.').map(Number), b=current.split('.').map(Number);
 return (a[0]-b[0]||a[1]-b[1]||a[2]-b[2])>0;
}
async function prepareLocalUpdate(release,item,expected){
 const [handle]=await window.showOpenFilePicker({id:'guide-responsable-formation',multiple:false,
  types:[{description:'Guide Responsable formation (HTML)',accept:{'text/html':['.html','.htm']}}]});
 if(expected?.name&&handle.name!==expected.name)throw Error('Sélectionnez le fichier HTML actuellement ouvert.');
 const file=await handle.getFile();
 if(file.size>12000000)throw Error('Le fichier choisi ne correspond pas au Guide Responsable formation.');
 const original=await file.arrayBuffer(), installed=readInstalledVersion(original);
 if(!installed||(expected?.version&&installed!==expected.version))throw Error('Sélectionnez le fichier HTML de la version installée.');
 if(!isBetterLocalVersion(item.version,installed))throw Error('Ce fichier utilise déjà la version '+installed+' ou une version plus récente.');
 const url=new URL(item.file,release);
 url.searchParams.set('v',item.version);url.searchParams.set('sha',item.sha256.slice(0,12));
 const response=await fetch(url,{cache:'no-store',signal:AbortSignal.timeout(25000)});
 if(!response.ok)throw Error('Le fichier de mise à jour est indisponible.');
 const content=await response.arrayBuffer();
 if(content.byteLength!==item.size||await localUpdateDigest(content)!==item.sha256||readInstalledVersion(content)!==item.version)
  throw Error('La mise à jour officielle n’a pas pu être vérifiée. Réessayez dans quelques instants.');
 return {handle,content,originalHash:await localUpdateDigest(original),installed,version:item.version};
}
async function writeLocalUpdate(prepared){
 const {handle,content,originalHash}=prepared;
 if(await handle.requestPermission({mode:'readwrite'})!=='granted')throw Error('Autorisez Chrome à modifier le fichier choisi pour appliquer la mise à jour.');
 const current=await handle.getFile();
 if(current.size>12000000||await localUpdateDigest(await current.arrayBuffer())!==originalHash)
  throw Error('Le fichier a changé depuis sa sélection. Choisissez-le à nouveau.');
 let writer;
 try{
  writer=await handle.createWritable({mode:'exclusive'});
  await writer.write(content);
  await writer.close();
 }catch(error){
  if(writer)await writer.abort().catch(()=>{});
  throw error;
 }
}
function bindLocalUpdateControls({release,item,expected,pick,apply,status,onComplete}){
 let prepared=null;
 pick.onclick=async()=>{
  if(!item)return;
  prepared=null;pick.disabled=true;apply.hidden=true;
  status.textContent='Sélectionnez le fichier du Guide déjà installé.';
  try{
   prepared=await prepareLocalUpdate(release,item,expected);
   status.textContent='Fichier sélectionné : '+prepared.handle.name+' · v'+prepared.installed+' → v'+prepared.version+'. Vérifiez le fichier avant de confirmer.';
   apply.hidden=false;
  }catch(error){
   status.textContent=error.name==='AbortError'?'Sélection annulée.':error.message;
  }finally{pick.disabled=false}
 };
 apply.onclick=async()=>{
  if(!prepared)return;
  pick.disabled=true;apply.disabled=true;
  status.textContent='Application de la mise à jour…';
  try{
   await writeLocalUpdate(prepared);
   apply.hidden=true;
   onComplete(prepared);
   prepared=null;
  }catch(error){
   status.textContent=error.name==='AbortError'?'Écriture annulée.':error.message||'Impossible de modifier le fichier.';
  }finally{pick.disabled=false;apply.disabled=false}
 };
}
