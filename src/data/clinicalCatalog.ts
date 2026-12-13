export interface DepartmentInfo {
  id: string;
  name: string;
  doctor: string;
  pdf: string;
  focus: string;
}

export interface ModuleInfo {
  id: string;
  name: string;
  coverage: 'full' | 'class_level' | 'partial_gap';
  description: string;
  note?: string;
}

export const FINALIZED_DEPARTMENTS: DepartmentInfo[] = [
  { id: 'general_physician', name: 'General Physician', doctor: 'General Physician', pdf: 'general_physician.pdf', focus: 'Primary care, acute fever, URTI, chronic hypertension & diabetes baseline' },
  { id: 'ent', name: 'ENT', doctor: 'ENT Specialist', pdf: 'ent.pdf', focus: 'Ear infections, sinusitis, hearing loss, vertigo, throat & nasal care' },
  { id: 'ophthalmology', name: 'Ophthalmology', doctor: 'Ophthalmologist', pdf: 'ophthalmology.pdf', focus: 'Vision changes, red eye, glaucoma, cataracts, diabetic eye care' },
  { id: 'dermatology', name: 'Dermatology', doctor: 'Dermatologist', pdf: 'dermatology.pdf', focus: 'Rashes, fungal infections, eczema, psoriasis, hair loss, melanoma red flags' },
  { id: 'cardiology', name: 'Cardiology', doctor: 'Cardiologist', pdf: 'cardiology.pdf', focus: 'Chest pain screening, angina, ACS, heart failure, arrhythmias, hypertension' },
  { id: 'neurology', name: 'Neurology', doctor: 'Neurologist', pdf: 'neurology.pdf', focus: 'Headaches, migraines, stroke FAST triage, seizures, neuropathy, memory' },
  { id: 'orthopedics', name: 'Orthopedics', doctor: 'Orthopedic Specialist', pdf: 'orthopedics.pdf', focus: 'Joint pain, back strain, fractures, sprains, arthritis, orthopedic rehab' },
  { id: 'gastroenterology', name: 'Gastroenterology', doctor: 'Gastroenterologist', pdf: 'gastroenterology.pdf', focus: 'GERD, gastroenteritis, liver health, jaundice, GI bleeding red flags' },
  { id: 'pulmonology', name: 'Pulmonology', doctor: 'Pulmonologist', pdf: 'pulmonology.pdf', focus: 'Asthma, COPD, pneumonia, chronic cough, sleep apnea, hypoxia triage' },
  { id: 'dentistry', name: 'Dentistry', doctor: 'Dentist', pdf: 'dentistry.pdf', focus: 'Toothache, periodontal disease, oral ulcers, dental abscess triage' },
  { id: 'endocrinology', name: 'Endocrinology', doctor: 'Endocrinologist', pdf: 'endocrinology.pdf', focus: 'Diabetes, thyroid disorders, PCOS, adrenal & metabolic conditions' },
  { id: 'gynecology', name: 'Gynecology', doctor: 'Gynecologist', pdf: 'gynecology.pdf', focus: 'Menstrual health, PCOS, pregnancy emergencies, menopause & pelvic care' },
  { id: 'pediatrics', name: 'Pediatrics', doctor: 'Pediatrician', pdf: 'pediatrics.pdf', focus: 'Childhood fever, dehydration, asthma, developmental milestones, pediatric red flags' },
  { id: 'nephrology', name: 'Nephrology', doctor: 'Nephrologist', pdf: 'nephrology.pdf', focus: 'CKD, eGFR interpretation, UTI, kidney stones, proteinuria & electrolytes' },
  { id: 'emergency_medicine', name: 'Emergency Medicine', doctor: 'Emergency Medicine Physician', pdf: 'emergency_medicine.pdf', focus: 'Acute trauma, anaphylaxis, burns, shock, poisoning, resuscitation & first aid' },
];

export const FINALIZED_MODULES: ModuleInfo[] = [
  { id: 'disease_information', name: 'Disease Information', coverage: 'full', description: 'Causes, symptoms, diagnostic workups, and precautions across all 15 specialties.' },
  { id: 'symptom_analysis', name: 'Symptom Analysis', coverage: 'full', description: 'Cross-department intake and contextual symptom clarification without premature diagnosis.' },
  { id: 'general_care_guidance', name: 'General Care Guidance', coverage: 'full', description: 'Safe home care, hydration, rest, and monitoring steps for mild conditions.' },
  { id: 'doctor_recommendation', name: 'Doctor Recommendation', coverage: 'full', description: 'Severity-aware routing from General Physician to organ specialists or Emergency Medicine.' },
  { id: 'medication_information', name: 'Medication Information', coverage: 'class_level', description: 'Evidence-backed drug class uses, side effects, and contraindications.', note: 'Department PDFs cover medication classes; verify individual drug specifics with a pharmacist or DailyMed.' },
  { id: 'medical_test_information', name: 'Medical Test Information', coverage: 'full', description: 'Purpose and preparation for ECG, HbA1c, spirometry, ultrasound, and blood panels.' },
  { id: 'laboratory_report_understanding', name: 'Laboratory Report Understanding', coverage: 'full', description: 'Digital PDF and printed OCR extraction with deterministic reference range checks.' },
  { id: 'nutrition_and_diet', name: 'Nutrition and Diet', coverage: 'full', description: 'DASH, low-glycemic, renal, and GI-friendly dietary precautions.' },
  { id: 'preventive_healthcare', name: 'Preventive Healthcare', coverage: 'full', description: 'Age-based screenings, blood pressure, cholesterol, and diabetes prevention.' },
  { id: 'emergency_assistance', name: 'Emergency Assistance', coverage: 'full', description: 'Immediate 112 escalation for chest pain, stroke signs, respiratory distress, and trauma.' },
  { id: 'first_aid', name: 'First Aid', coverage: 'full', description: 'Pre-hospital steps for burns, choking, heatstroke, bleeding control, and anaphylaxis.' },
  { id: 'mental_health_support', name: 'Mental Health Support', coverage: 'partial_gap', description: 'Panic differentiation, mood screening context, and crisis escalation.', note: 'No dedicated Psychiatry PDF; crises route immediately to Tele-MANAS (14416) / Emergency (112).' },
  { id: 'sleep_healthcare', name: 'Sleep Healthcare', coverage: 'partial_gap', description: 'Obstructive sleep apnea screening, infant safe sleep, and trigger prevention.', note: 'Chronic adult insomnia care beyond OSA/triggers requires a General Physician or Sleep Specialist.' },
  { id: 'maternal_and_child_healthcare', name: 'Maternal and Child Healthcare', coverage: 'partial_gap', description: 'Pediatric acute care, gestational diabetes, thyroid, and early pregnancy red flags.', note: 'Routine antenatal schedules and labor care require an Obstetrician/Gynecologist.' },
  { id: 'vaccination_information', name: 'Vaccination Information', coverage: 'partial_gap', description: 'Adult immunization schedules and preventive vaccine guidance.', note: 'Pediatrics PDF omits a childhood vaccine table; verify childhood schedules via MoHFW UIP / IAP with a Pediatrician.' },
  { id: 'chronic_disease_management', name: 'Chronic Disease Management', coverage: 'full', description: 'Long-term tracking guidance for hypertension, diabetes, asthma, CKD, and heart failure.' },
  { id: 'lifestyle_management', name: 'Lifestyle Management', coverage: 'full', description: 'Physical activity limits, smoking cessation, weight goals, and trigger avoidance.' },
  { id: 'rehabilitation', name: 'Rehabilitation', coverage: 'full', description: 'Cardiac rehab, stroke mobility recovery, and musculoskeletal physical therapy.' },
  { id: 'medical_terminology', name: 'Medical Terminology', coverage: 'full', description: 'Plain-language explanations of clinical terms and abbreviations.' },
  { id: 'healthcare_faqs', name: 'Healthcare FAQs', coverage: 'full', description: 'Common patient questions synthesized cleanly across specialties.' },
];

export function detectClientEmergencyFallback(text: string): boolean {
  const lowered = text.toLowerCase();
  if (/\b(no|not|without)\s+(chest pain|breathing|fainting)\b/.test(lowered)) {
    return false;
  }
  const patterns = [
    /\b(severe|crushing|tight|heavy)\s+chest\s+pain\b/,
    /\bchest\s+pain\b.*\b(sweat|left arm|jaw|breath)\b/,
    /\b(cannot breathe|can't breathe|severe breathing difficulty|blue lips)\b/,
    /\b(facial droop|slurred speech|sudden weakness|worst headache of my life|unconscious|seizure)\b/,
    /\b(vomiting blood|uncontrolled bleeding|sudden vision loss|anaphylaxis|suicide|kill myself)\b/,
  ];
  return patterns.some((re) => re.test(lowered));
}
