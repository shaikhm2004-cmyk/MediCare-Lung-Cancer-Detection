const API_BASE_URL = window.API_BASE_URL || 'http://127.0.0.1:8000';
const patientId = new URLSearchParams(location.search).get('id');
async function loadHistory(){
  const target=document.getElementById('historyList');
  if(!patientId){target.textContent='Missing patient ID in URL.';return;}
  try{
    const [pRes,hRes]=await Promise.all([fetch(`${API_BASE_URL}/patients/${patientId}`),fetch(`${API_BASE_URL}/patients/${patientId}/history`)]);
    if(!pRes.ok||!hRes.ok) throw new Error('Unable to load patient history. Check API/database.');
    const patient=await pRes.json(), entries=await hRes.json();
    document.getElementById('patientHeading').textContent=`${patient.first_name} ${patient.last_name} · ${patient.email}`;
    target.innerHTML='';
    if(!entries.length){target.textContent='No medical history entries yet.';return;}
    entries.forEach(entry=>{const card=document.createElement('article');card.style.cssText='padding:14px;border-bottom:1px solid #e2e8f0';const h=document.createElement('h3');h.textContent=entry.category;const d=document.createElement('p');d.textContent=entry.description;const n=document.createElement('small');n.textContent=`${new Date(entry.record_date).toLocaleString()}${entry.notes?' · '+entry.notes:''}`;card.append(h,d,n);target.append(card);});
  }catch(e){target.textContent=e.message;}
}
document.getElementById('historyForm').addEventListener('submit',async e=>{e.preventDefault();try{const res=await fetch(`${API_BASE_URL}/patients/${patientId}/history`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({category:document.getElementById('category').value,description:document.getElementById('description').value,notes:document.getElementById('notes').value||null})});const data=await res.json();if(!res.ok)throw new Error(data.detail||'Could not save history');e.target.reset();await loadHistory();}catch(err){alert(err.message);}});
loadHistory();
