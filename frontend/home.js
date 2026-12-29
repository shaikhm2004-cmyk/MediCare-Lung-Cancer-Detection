const API_BASE_URL = window.API_BASE_URL || "http://127.0.0.1:8000";
async function loadDashboard() {
    try {
        const response = await fetch(`${API_BASE_URL}/get-appointments`);
        const appointments = await response.json();

        // FIX: Use local time instead of ISO (UTC) to avoid timezone skips
        const now = new Date();
        const year = now.getFullYear();
        const month = String(now.getMonth() + 1).padStart(2, '0');
        const day = String(now.getDate()).padStart(2, '0');
        const todayStr = `${year}-${month}-${day}`;

        // Filter data
        const todayAppts = appointments.filter(a => a.appointment_time.startsWith(todayStr));
        const upcomingAppts = appointments.filter(a => new Date(a.appointment_time) > now);

        // CRITICAL: Save this so toggleAppointments() can see it
        window.todaysApptsData = todayAppts;

        // Update Stat Cards
        document.getElementById('todayAppointments').innerText = todayAppts.length;
        document.getElementById('totalAppointments').innerText = appointments.length;
        document.getElementById('futureAppointments').innerText = upcomingAppts.length;

        console.log("System Date (Local):", todayStr);
        console.log("Appointments Found for Today:", todayAppts.length);

    } catch (error) {
        console.error("❌ Dashboard Load Error:", error);
    }
}
function toggleAppointments() {
    const panel = document.getElementById('expanded-appointments');
    // Ensure display property is handled correctly for the first click
    if (panel.style.display === 'none' || panel.style.display === '') {
        panel.style.display = 'block';
        displayTodayTable(); 
    } else {
        panel.style.display = 'none';
    }
}
function displayTodayTable() {
    const listBody = document.getElementById('appointment-list');
    if (!listBody || !window.todaysApptsData) return;

    listBody.innerHTML = ''; 

    window.todaysApptsData.forEach(app => {
        // 1. Time extraction from "YYYY-MM-DD HH:MM:SS"
        const timeVal = app.appointment_time ? app.appointment_time.substring(11, 16) : "Unavailable";
        
        // 2. Combine first_name and last_name from your API
        const firstName = app.first_name || "";
        const lastName = app.last_name || "";
        const fullName = (firstName || lastName) ? `${firstName} ${lastName}`.trim() : "Unavailable";
        
        // 3. Email is not in your current get-appointments query
        const contactVal = app.email || "No Email Provided";
        const reasonVal = app.reason || "Unavailable";

        const row = document.createElement('tr');
        [timeVal, fullName, contactVal, reasonVal].forEach(value => { const cell=document.createElement('td'); cell.textContent=value; row.appendChild(cell); });
        const actions=document.createElement('td');
        const move=document.createElement('button'); move.className='btn small-btn'; move.textContent='Reschedule'; move.addEventListener('click',()=>reschedule(app.appointment_id));
        const stop=document.createElement('button'); stop.className='btn small-btn danger-btn'; stop.textContent='Cancel'; stop.addEventListener('click',()=>cancel(app.appointment_id));
        actions.append(move,stop); row.appendChild(actions); listBody.appendChild(row);
    });
}

// Display the doctor's name
const doctorName = localStorage.getItem('doctorName');
if (doctorName && document.querySelector('.logo')) {
    document.querySelector('.logo').innerText = `MediCare | Dr. ${doctorName}`;
}
async function cancel(id) {
  if (!confirm('Cancel this appointment?')) return;
  const form = new FormData(); form.append('status','Cancelled');
  const res = await fetch(`${API_BASE_URL}/appointments/${id}/status`, {method:'PATCH',body:form});
  const data = await res.json(); if (!res.ok) return alert(data.detail || 'Unable to cancel appointment');
  await loadDashboard(); alert('Appointment cancelled.');
}
async function reschedule(id) {
  const value = prompt('Enter new date and time (YYYY-MM-DDTHH:MM):');
  if (!value) return;
  const res = await fetch(`${API_BASE_URL}/appointments/${id}/reschedule`, {method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({appointment_time:value})});
  const data = await res.json(); if (!res.ok) return alert(data.detail || 'Unable to reschedule appointment');
  await loadDashboard(); alert('Appointment rescheduled.');
}
