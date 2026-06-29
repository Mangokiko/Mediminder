/**
 * MediMinder API Module
 * Tries real backend, falls back to demo data on network error.
 */

export const API_BASE = 'http://localhost:8000';
export let isDemo = false;

// ── Demo Data ─────────────────────────────────────────────────────────────────

const DEMO_MEDICATIONS = [
  { id:'m1', name:'Lisinopril',   strength:'10mg',     frequency:'once_daily',        current_pill_count:28,  refill_alert_days:7, rxcui:'29046', status:'active' },
  { id:'m2', name:'Metformin',    strength:'500mg',    frequency:'twice_daily',       current_pill_count:45,  refill_alert_days:7, rxcui:'6809',  status:'active' },
  { id:'m3', name:'Warfarin',     strength:'5mg',      frequency:'once_daily',        current_pill_count:6,   refill_alert_days:7, rxcui:'11289', status:'active' },
  { id:'m4', name:'Aspirin',      strength:'81mg',     frequency:'once_daily',        current_pill_count:90,  refill_alert_days:7, rxcui:'1191',  status:'active' },
  { id:'m5', name:'Atorvastatin', strength:'20mg',     frequency:'once_daily',        current_pill_count:30,  refill_alert_days:7, rxcui:'83367', status:'active' },
  { id:'m6', name:'Vitamin D',    strength:'1000 IU',  frequency:'once_daily',        current_pill_count:60,  refill_alert_days:7, rxcui:'11253', status:'active' },
];

const DEMO_DOSES_TODAY = [
  { id:'d1', medication_id:'m1', medication_name:'Lisinopril',   strength:'10mg',  slot:'morning', scheduled_at:'07:00', taken:true,  taken_at:'07:12' },
  { id:'d2', medication_id:'m2', medication_name:'Metformin',    strength:'500mg', slot:'morning', scheduled_at:'08:00', taken:true,  taken_at:'08:05' },
  { id:'d3', medication_id:'m5', medication_name:'Atorvastatin', strength:'20mg',  slot:'morning', scheduled_at:'08:30', taken:false },
  { id:'d4', medication_id:'m2', medication_name:'Metformin',    strength:'500mg', slot:'evening', scheduled_at:'18:00', taken:false },
  { id:'d5', medication_id:'m3', medication_name:'Warfarin',     strength:'5mg',   slot:'evening', scheduled_at:'18:30', taken:false },
  { id:'d6', medication_id:'m4', medication_name:'Aspirin',      strength:'81mg',  slot:'evening', scheduled_at:'19:00', taken:true,  taken_at:'19:08' },
];

const DEMO_INTERACTIONS = [
  {
    id:'i1', drug_a:'Warfarin', drug_b:'Aspirin', severity:'critical',
    description:'Aspirin can displace warfarin from protein binding sites, significantly increasing bleeding risk. Monitor INR closely.',
    source:'FDA Drug Label'
  },
  {
    id:'i2', drug_a:'Atorvastatin', drug_b:'Vitamin D', severity:'info',
    description:'No known significant interaction. Both are generally safe to take together.',
    source:'FDA Drug Label'
  },
];

const DEMO_SYMPTOMS = [
  { id:'s1', symptom_name:'Mild headache', severity:'mild',     notes:'Started after morning Lisinopril dose',                   logged_at:'2026-06-27T09:30:00' },
  { id:'s2', symptom_name:'Dizziness',     severity:'mild',     notes:'Brief episode when standing up',                          logged_at:'2026-06-26T14:15:00' },
  { id:'s3', symptom_name:'Nausea',        severity:'moderate', notes:'After Metformin, took with food next time and resolved',   logged_at:'2026-06-25T08:45:00' },
];

const DEMO_ADHERENCE = {
  overall_percentage: 87,
  period_days: 7,
  by_medication: [
    { name:'Lisinopril',   percentage:100 },
    { name:'Metformin',    percentage:86  },
    { name:'Warfarin',     percentage:71  },
    { name:'Aspirin',      percentage:100 },
    { name:'Atorvastatin', percentage:86  },
    { name:'Vitamin D',    percentage:100 },
  ]
};

// In-memory mutable demo state
let _demoMeds     = JSON.parse(JSON.stringify(DEMO_MEDICATIONS));
let _demoDoses    = JSON.parse(JSON.stringify(DEMO_DOSES_TODAY));
let _demoSymptoms = JSON.parse(JSON.stringify(DEMO_SYMPTOMS));

// ── Helpers ───────────────────────────────────────────────────────────────────

function delay(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

function setDemo() {
  if (!isDemo) {
    isDemo = true;
    console.info('[MediMinder] Backend unreachable — running in demo mode');
  }
}

async function apiFetch(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => 'Unknown error');
    throw new Error(`HTTP ${res.status}: ${text}`);
  }
  return res.json();
}

// ── Medications ───────────────────────────────────────────────────────────────

export async function getMedications() {
  try {
    const data = await apiFetch('/api/medications');
    return Array.isArray(data) ? data : (data.medications || []);
  } catch {
    setDemo();
    await delay(300);
    return JSON.parse(JSON.stringify(_demoMeds));
  }
}

export async function addMedication(data) {
  try {
    return await apiFetch('/api/medications', { method:'POST', body: JSON.stringify(data) });
  } catch {
    setDemo();
    await delay(300);
    const newMed = {
      id: 'm' + Date.now(),
      status: 'active',
      refill_alert_days: 7,
      ...data,
    };
    _demoMeds.push(newMed);
    return newMed;
  }
}

export async function deleteMedication(id) {
  try {
    return await apiFetch(`/api/medications/${id}`, { method:'DELETE' });
  } catch {
    setDemo();
    await delay(300);
    _demoMeds = _demoMeds.filter(m => m.id !== id);
    return { success: true };
  }
}

// ── Schedule ──────────────────────────────────────────────────────────────────

export async function getTodaySchedule() {
  try {
    return await apiFetch('/api/schedule/today');
  } catch {
    setDemo();
    await delay(300);
    return { doses: JSON.parse(JSON.stringify(_demoDoses)) };
  }
}

export async function logDose(doseId, medicationId, takenAt) {
  try {
    return await apiFetch('/api/doses/log', {
      method: 'POST',
      body: JSON.stringify({ dose_id: doseId, medication_id: medicationId, taken_at: takenAt }),
    });
  } catch {
    setDemo();
    await delay(300);
    const dose = _demoDoses.find(d => d.id === doseId);
    if (dose) {
      dose.taken    = true;
      dose.taken_at = takenAt || new Date().toTimeString().slice(0,5);
    }
    return { success: true };
  }
}

// ── Symptoms ──────────────────────────────────────────────────────────────────

export async function getSymptoms(days = 30) {
  try {
    const data = await apiFetch(`/api/symptoms/history?days=${days}`);
    return Array.isArray(data) ? data : (data.symptoms || []);
  } catch {
    setDemo();
    await delay(300);
    return JSON.parse(JSON.stringify(_demoSymptoms));
  }
}

export async function logSymptom(data) {
  try {
    return await apiFetch('/api/symptoms', { method:'POST', body: JSON.stringify(data) });
  } catch {
    setDemo();
    await delay(300);
    const newSymptom = {
      id: 's' + Date.now(),
      logged_at: new Date().toISOString(),
      ...data,
    };
    _demoSymptoms.unshift(newSymptom);
    return newSymptom;
  }
}

// ── Interactions ──────────────────────────────────────────────────────────────

export async function getInteractions() {
  try {
    const data = await apiFetch('/api/interactions');
    return Array.isArray(data) ? data : (data.interactions || []);
  } catch {
    setDemo();
    await delay(300);
    return JSON.parse(JSON.stringify(DEMO_INTERACTIONS));
  }
}

// ── Adherence ─────────────────────────────────────────────────────────────────

export async function getAdherence(days = 7) {
  try {
    return await apiFetch(`/api/adherence?days=${days}`);
  } catch {
    setDemo();
    await delay(300);
    return JSON.parse(JSON.stringify(DEMO_ADHERENCE));
  }
}

// ── Summary ───────────────────────────────────────────────────────────────────

export async function getSummary() {
  try {
    return await apiFetch('/api/summary');
  } catch {
    setDemo();
    await delay(300);
    return {
      medications: JSON.parse(JSON.stringify(_demoMeds)),
      adherence:   JSON.parse(JSON.stringify(DEMO_ADHERENCE)),
      symptoms:    JSON.parse(JSON.stringify(_demoSymptoms)),
      generated_at: new Date().toISOString(),
    };
  }
}

// ── Chat (streaming) ──────────────────────────────────────────────────────────

const DEMO_CHAT_RESPONSES = [
  "I've checked your medications. You have a **critical interaction** between Warfarin and Aspirin — these can increase bleeding risk when taken together. Please consult your pharmacist or doctor.",
  "Based on your schedule, you have **Atorvastatin (20mg)** pending from this morning and **Metformin (500mg)** and **Warfarin (5mg)** due this evening.",
  "Your adherence this week is **87%** — great work! Warfarin has the lowest adherence at 71%. Would you like a reminder set up for that?",
  "I can help you log a symptom. What symptom are you experiencing? I'll record the name, severity, and any notes you provide.",
  "Your Warfarin supply is running low — only **6 pills remaining** (6 days supply). I'd recommend requesting a refill soon.",
];

let _demoChatIdx = 0;

export async function* sendChatMessage(message, sessionId) {
  const sid = sessionId || ('session_' + Date.now());

  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 5000);

    // First try to create/verify session
    try {
      await fetch(`${API_BASE}/apps/mediminder/users/demo_user/sessions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
        signal: controller.signal,
      });
    } catch { /* ignore session creation errors */ }

    clearTimeout(timeout);

    const res = await fetch(`${API_BASE}/run`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        app_name:    'mediminder',
        user_id:     'demo_user',
        session_id:  sid,
        new_message: { role: 'user', parts: [{ text: message }] },
      }),
    });

    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const events = await res.json();
    for (const event of events) {
      const parts = (event.content || {}).parts || [];
      for (const part of parts) {
        if (part.text) {
          yield part.text;
        }
      }
    }
    return;
  } catch {
    // fall through to demo
  }

  setDemo();
  await delay(1500);
  const response = DEMO_CHAT_RESPONSES[_demoChatIdx % DEMO_CHAT_RESPONSES.length];
  _demoChatIdx++;

  // Stream word by word for realistic feel
  const words = response.split(' ');
  for (const word of words) {
    yield word + ' ';
    await delay(40);
  }
}
