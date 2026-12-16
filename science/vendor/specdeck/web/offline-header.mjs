// Export-only header controls shared by reports and collections.
export function initializeExportHeader(){
// Header controls are independent of report decoding and the shared viewer.
const dialog=document.getElementById('reportAboutDialog');
document.getElementById('reportAboutOpen').addEventListener('click',()=>dialog.showModal());
document.getElementById('reportAboutClose').addEventListener('click',()=>dialog.close());
dialog.addEventListener('click',event=>{
  if(event.target!==dialog)return;
  const rect=dialog.getBoundingClientRect();
  if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)dialog.close();
});
}
