const API_BASE_URL = window.API_BASE_URL || 'http://127.0.0.1:8000';
const fileInput = document.getElementById('fileInput');
const preview = document.getElementById('preview');
const resultDiv = document.getElementById('result');
const loadingDiv = document.getElementById('loading');
let lastPrediction = null;

fileInput?.addEventListener('change', () => {
  const file = fileInput.files?.[0];
  if (!file) return;
  if (preview.dataset.objectUrl) URL.revokeObjectURL(preview.dataset.objectUrl);
  const url = URL.createObjectURL(file); preview.dataset.objectUrl = url;
  preview.src = url; preview.style.display = 'block';
  resultDiv.style.display = 'none'; resultDiv.innerHTML = ''; lastPrediction = null;
});

async function uploadImage() {
  const file = fileInput?.files?.[0];
  if (!file) return alert('Please select a scan image first.');
  if (!file.type.startsWith('image/')) return alert('Please choose a PNG or JPEG image.');
  const form = new FormData(); form.append('file', file);
  const patientId = document.getElementById('patientId')?.value; if (patientId) form.append('patient_id', patientId);
  loadingDiv.style.display = 'block'; resultDiv.style.display = 'none';
  try {
    const response = await fetch(`${API_BASE_URL}/predict-lung-cancer`, {method:'POST', body:form});
    const data = await response.json(); if (!response.ok) throw new Error(data.detail || 'Prediction failed');
    lastPrediction = {file, data};
    const bars = Object.entries(data.probabilities || {}).map(([label, value]) => `
      <div style="margin:8px 0"><div style="display:flex;justify-content:space-between"><span>${label.replaceAll('_',' ')}</span><b>${Number(value).toFixed(1)}%</b></div>
      <div style="height:9px;background:#e2e8f0;border-radius:8px;overflow:hidden"><div style="height:9px;width:${Math.max(0,Math.min(100,Number(value)))}%;background:#2563eb"></div></div></div>`).join('');
    resultDiv.innerHTML = `<h3>Model output: ${data.prediction.replaceAll('_',' ')}</h3>
      <p>Confidence: <b>${Number(data.confidence).toFixed(2)}%</b></p><h4>Class probabilities</h4>${bars}
      ${data.gradcam ? `<h4>Grad-CAM visualization</h4><img alt="Grad-CAM heatmap overlay" src="${data.gradcam}" style="max-width:100%;border-radius:10px">` : ''}
      <p style="font-size:.85rem;color:#64748b">${data.disclaimer}</p>
      <button type="button" id="downloadReportBtn">Download PDF report</button>`;
    document.getElementById('downloadReportBtn').addEventListener('click', downloadReport);
    resultDiv.style.display = 'block';
  } catch (err) {
    resultDiv.textContent = `Error: ${err.message}. Confirm that the API and MySQL are running.`;
    resultDiv.style.display = 'block';
  } finally { loadingDiv.style.display = 'none'; }
}

async function downloadReport() {
  if (!lastPrediction) return;
  const form = new FormData(); form.append('file', lastPrediction.file);
  form.append('patient_name', document.getElementById('patientName')?.value || 'Not provided');
  try {
    const response = await fetch(`${API_BASE_URL}/predict-lung-cancer/pdf`, {method:'POST',body:form});
    if (!response.ok) { const err = await response.json(); throw new Error(err.detail || 'PDF generation failed'); }
    const blob = await response.blob(); const url = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href=url; a.download='medicare-scan-report.pdf'; a.click(); URL.revokeObjectURL(url);
  } catch (err) { alert(err.message); }
}
