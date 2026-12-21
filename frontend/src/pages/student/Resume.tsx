import { useEffect, useState, type ChangeEvent, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { AxiosError } from 'axios';
import api from '../../services/api';
import { useToast } from '../../components/Toast';

interface ResumeUploadEntry {
  id: number; original_filename: string; content_type: string; uploaded_at: string;
  resume_variant?: 'photo' | 'no_photo'; source?: 'uploaded' | 'generated';
}
interface ProfileData {
  institution?: string; degree?: string; branch?: string;
  cgpa?: number; graduation_year?: number; skills_json?: string;
  dream_job?: string; name?: string;
  linkedin_url?: string; github_url?: string; website?: string;
  address?: string; location?: string; objective?: string; summary?: string; about_me?: string;
  work_experience?: { title?: string; company?: string; duration?: string; description?: string }[];
  languages?: string[] | string; hobbies?: string[] | string;
  communication_skills?: string[] | string; non_profit?: string;
  gender?: string; marital_status?: string; nationality?: string;
  date_of_birth?: string; passport_details?: string;
  courses?: { name?: string; provider?: string; year?: string }[] | string;
  publications?: string[] | string; achievements?: string[] | string;
  conferences?: string[] | string; references?: string[] | string;
  family_details?: string; fields_of_interest?: string[] | string;
  strengths?: string[] | string; honors?: string[] | string;
}
interface ExtraSectionDraft {
  objective: string;
  designation: string;
  workExperience: string;
  languages: string;
  hobbies: string;
  linkedin: string;
  github: string;
  website: string;
  address: string;
  communicationSkills: string;
  nonProfit: string;
  gender: string;
  maritalStatus: string;
  nationality: string;
  dateOfBirth: string;
  passportDetails: string;
  courses: string;
  publications: string;
  achievements: string;
  conferences: string;
  references: string;
  familyDetails: string;
  fieldsOfInterest: string;
  strengths: string;
  honors: string;
}

const EMPTY_EXTRA_SECTIONS: ExtraSectionDraft = {
  objective: '',
  designation: '',
  workExperience: '',
  languages: '',
  hobbies: '',
  linkedin: '',
  github: '',
  website: '',
  address: '',
  communicationSkills: '',
  nonProfit: '',
  gender: '',
  maritalStatus: '',
  nationality: '',
  dateOfBirth: '',
  passportDetails: '',
  courses: '',
  publications: '',
  achievements: '',
  conferences: '',
  references: '',
  familyDetails: '',
  fieldsOfInterest: '',
  strengths: '',
  honors: '',
};

type ExtraFieldKey = keyof ExtraSectionDraft;
type ExtraFieldConfig = { label: string; placeholder?: string; multiline?: boolean; type?: string };

const EXTRA_FIELDS_BY_TEMPLATE: Record<string, ExtraFieldKey[]> = {
  classic: ['objective', 'linkedin', 'github', 'website', 'courses', 'publications', 'languages'],
  modern: ['address', 'objective', 'workExperience', 'linkedin', 'github', 'website', 'languages', 'achievements', 'publications', 'conferences', 'references'],
  minimal: ['designation', 'address', 'objective', 'workExperience', 'languages', 'linkedin', 'github', 'website'],
  sidebar: ['designation', 'address', 'objective', 'linkedin', 'github', 'website', 'languages', 'courses'],
  executive: ['familyDetails', 'gender', 'maritalStatus', 'nationality', 'dateOfBirth', 'passportDetails', 'objective', 'communicationSkills', 'languages', 'hobbies', 'fieldsOfInterest', 'achievements', 'strengths', 'publications', 'linkedin', 'github', 'website'],
  photo_card: ['designation', 'address', 'objective', 'workExperience', 'languages', 'hobbies', 'nonProfit', 'honors', 'linkedin', 'github', 'website'],
};

const EXTRA_FIELD_CONFIG: Record<ExtraFieldKey, ExtraFieldConfig> = {
  objective: { label: 'About me / career objective', multiline: true },
  designation: { label: 'Professional title / designation', placeholder: 'e.g. Software Engineer' },
  workExperience: {
    label: 'Work experience (one role per line)',
    placeholder: 'Job title | Company | Dates | Responsibilities',
    multiline: true,
  },
  languages: { label: 'Languages', placeholder: 'English, Hindi' },
  hobbies: { label: 'Interests / hobbies', placeholder: 'Reading, volunteering' },
  linkedin: { label: 'LinkedIn URL' },
  github: { label: 'GitHub URL' },
  website: { label: 'Portfolio URL' },
  address: { label: 'City / location', placeholder: 'City, State' },
  communicationSkills: { label: 'Communication skills', placeholder: 'Teamwork, written communication' },
  nonProfit: { label: 'Non-profit / volunteer experience', multiline: true },
  gender: { label: 'Gender (optional)' },
  maritalStatus: { label: 'Marital status (optional)' },
  nationality: { label: 'Nationality (optional)' },
  dateOfBirth: { label: 'Date of birth (optional)', type: 'date' },
  passportDetails: { label: 'Passport details (optional)' },
  courses: {
    label: 'Courses and training (one per line)',
    placeholder: 'Course name | Provider | Year',
    multiline: true,
  },
  publications: { label: 'Publications (one per line)', multiline: true },
  achievements: { label: 'Achievements and awards (one per line)', multiline: true },
  conferences: { label: 'Conferences (one per line)', multiline: true },
  references: { label: 'References (one per line)', multiline: true },
  familyDetails: { label: 'Family details (optional)' },
  fieldsOfInterest: { label: 'Fields of interest (one per line)', multiline: true },
  strengths: { label: 'Strengths (one per line)', multiline: true },
  honors: { label: 'Honors and awards (one per line)', multiline: true },
};

function hasProfileValue(value: unknown): boolean {
  if (Array.isArray(value)) return value.length > 0;
  if (typeof value === 'string') return value.trim().length > 0;
  return value !== undefined && value !== null;
}

function profileHasExtraField(profile: ProfileData, field: ExtraFieldKey): boolean {
  const values: Partial<Record<ExtraFieldKey, unknown>> = {
    objective: profile.objective ?? profile.summary ?? profile.about_me,
    designation: profile.dream_job,
    workExperience: profile.work_experience,
    languages: profile.languages,
    hobbies: profile.hobbies,
    linkedin: profile.linkedin_url,
    github: profile.github_url,
    website: profile.website,
    address: profile.address ?? profile.location,
    communicationSkills: profile.communication_skills,
    nonProfit: profile.non_profit,
    gender: profile.gender,
    maritalStatus: profile.marital_status,
    nationality: profile.nationality,
    dateOfBirth: profile.date_of_birth,
    passportDetails: profile.passport_details,
    courses: profile.courses,
    publications: profile.publications,
    achievements: profile.achievements,
    conferences: profile.conferences,
    references: profile.references,
    familyDetails: profile.family_details,
    fieldsOfInterest: profile.fields_of_interest,
    strengths: profile.strengths,
    honors: profile.honors,
  };
  return hasProfileValue(values[field]);
}

// ── Template definitions ────────────────────────────────────────────────────
const TEMPLATES = [
  {
    id: 'classic', name: 'Template 1', hasPhoto: false, color: '#111827',
    desc: 'Centered name and contact details with ruled, black section headings',
    preview: ['SAMPLE STUDENT', 'email | phone | LinkedIn', 'PROFILE', '----------------', 'TECHNICAL SKILLS'],
  },
  {
    id: 'modern', name: 'Template 2', hasPhoto: false, color: '#64748b',
    desc: 'Centered name with section labels aligned beside each content block',
    preview: ['ALEX MORGAN', 'CONTACT INFO', 'ABOUT ME', 'EXPERIENCE', 'EDUCATION'],
  },
  {
    id: 'minimal', name: 'Template 3', hasPhoto: false, color: '#5b2a86',
    desc: 'Purple and gold banner with main content and a light skills sidebar',
    preview: ['PURPLE + GOLD BANNER', 'ABOUT ME     SKILLS', 'EXPERIENCE   EDUCATION', 'PROJECTS     CERTIFICATES'],
  },
  {
    id: 'sidebar', name: 'Template 4', hasPhoto: true, color: '#1e293b',
    desc: 'Dark left rail with your profile photo; education, projects, and certificates on the right',
    preview: ['[YOUR PHOTO]', 'CONTACT | PROFILE', 'SKILLS', 'EDUCATION', 'PROJECTS'],
  },
  {
    id: 'executive', name: 'Template 5', hasPhoto: true, color: '#6b7280',
    desc: 'Formal serif header with your photo and gray section bands',
    preview: ['NAME + DETAILS [PHOTO]', 'CAREER OBJECTIVE', 'ACADEMIC DETAILS', 'TECHNICAL PROJECTS'],
  },
  {
    id: 'photo_card', name: 'Template 6', hasPhoto: true, color: '#9ca3af',
    desc: 'Education and experience beside a gray photo, contact, and skills rail',
    preview: ['EDUCATION | [PHOTO]', 'EXPERIENCE | CONTACT', '           | ABOUT ME', '           | SKILLS + MORE'],
  },
];

const REQUIRED = [
  { key: 'institution', label: 'Institution / College Name', type: 'text', placeholder: 'e.g. ATMECE, Mysore' },
  { key: 'degree', label: 'Degree', type: 'text', placeholder: 'e.g. B.E' },
  { key: 'branch', label: 'Branch / Specialization', type: 'text', placeholder: 'e.g. Computer Science' },
  { key: 'cgpa', label: 'CGPA', type: 'number', placeholder: 'e.g. 8.5' },
  { key: 'graduation_year', label: 'Graduation Year', type: 'number', placeholder: 'e.g. 2026' },
  { key: 'skills_json', label: 'Skills (comma separated)', type: 'text', placeholder: 'Python, React, MySQL' },
];

export default function Resume() {
  const { showToast } = useToast();
  const [selectedTemplate, setSelectedTemplate] = useState('classic');
  const [step, setStep] = useState<'pick' | 'check' | 'fill' | 'edit' | 'extras' | 'done'>('pick');
  const [profile, setProfile] = useState<ProfileData>({});
  const [missingFields, setMissingFields] = useState<string[]>([]);
  const [fillData, setFillData] = useState<Record<string, string>>({});
  const [extraSectionDraft, setExtraSectionDraft] = useState<ExtraSectionDraft>(EMPTY_EXTRA_SECTIONS);
  const [pendingOverrides, setPendingOverrides] = useState<Record<string, string>>({});
  const [generating, setGenerating] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploads, setUploads] = useState<ResumeUploadEntry[]>([]);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadVariant, setUploadVariant] = useState<'photo' | 'no_photo'>('no_photo');
  const [error, setError] = useState('');
  const [previewUrl, setPreviewUrl] = useState('');
  const [photoUrl, setPhotoUrl] = useState('');
  const [photoUploading, setPhotoUploading] = useState(false);

  useEffect(() => {
    api.get('/resume/uploads').then(r => setUploads(r.data.uploads ?? [])).catch(() => { });
    api.get('/profile').then(r => setProfile(r.data)).catch(() => { });
    api.get('/profile/photo', { responseType: 'blob' }).then(r => {
      setPhotoUrl(URL.createObjectURL(r.data));
    }).catch(() => { });
  }, []);

  // Check profile completeness when user clicks Generate
  const handleCheckProfile = () => {
    if (TEMPLATES.some((template) => template.id === selectedTemplate && template.hasPhoto) && !photoUrl) {
      setError('Upload your profile photo before generating this template.');
      return;
    }
    const missing: string[] = [];
    if (!profile.institution) missing.push('institution');
    if (!profile.degree) missing.push('degree');
    if (!profile.branch) missing.push('branch');
    const skills = profile.skills_json;
    const hasSkills = skills && (
      (typeof skills === 'string' && safeParseSkills(skills).length > 0) ||
      (Array.isArray(skills) && skills.length > 0)
    );
    if (!hasSkills) missing.push('skills_json');

    if (missing.length > 0) {
      setMissingFields(missing);
      setStep('check');
    } else {
      setPendingOverrides({});
      setStep('extras');
    }
  };

  const doGenerate = async (overrides: Record<string, string>, extraSections: Record<string, unknown>) => {
    setGenerating(true); setError(''); setStep('done');
    // Build profile override — convert skills string to JSON array
    const po: Record<string, unknown> = { ...overrides };
    if (po.skills_json && typeof po.skills_json === 'string') {
      po.skills_json = JSON.stringify(
        (po.skills_json as string).split(',').map((s: string) => s.trim()).filter(Boolean)
      );
    }
    try {
      await api.post('/resume/generate', {
        template: selectedTemplate,
        profile_override: po,
        extra_sections: extraSections,
      });
      const preview = await api.get(`/resume/preview?template=${selectedTemplate}`, { responseType: 'blob' });
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      setPreviewUrl(URL.createObjectURL(preview.data));
      showToast('Resume generated!', 'success');
    } catch (err) {
      const msg = err instanceof AxiosError ? err.response?.data?.error?.message ?? 'Failed' : 'Connection error';
      setError(msg); setStep('pick');
    } finally { setGenerating(false); }
  };

  const safeParseSkills = (raw: string): string[] => {
    try {
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  };

  const getEditableData = (): Record<string, string> => ({
    institution: profile.institution ?? '',
    degree: profile.degree ?? '',
    branch: profile.branch ?? '',
    cgpa: profile.cgpa != null ? String(profile.cgpa) : '',
    graduation_year: profile.graduation_year != null ? String(profile.graduation_year) : '',
    skills_json: Array.isArray(profile.skills_json)
      ? profile.skills_json.join(', ')
      : safeParseSkills(profile.skills_json ?? '').join(', '),
  });

  const handleEditResume = () => {
    setFillData(getEditableData());
    setStep('edit');
  };

  const handlePhotoUpload = async (file: File | undefined) => {
    if (!file) return;
    const maxPhotoSize = 10 * 1024 * 1024;
    if (file.size > maxPhotoSize) {
      setError('Photo must be smaller than 10 MB.');
      return;
    }
    const acceptedExtensions = ['jpg', 'jpeg', 'png', 'webp'];
    const extension = file.name?.split('.').pop()?.toLowerCase() ?? '';
    const hasAcceptedMime = ['image/jpeg', 'image/png', 'image/webp', 'image/jpg', 'image/pjpeg'].includes(file.type);
    const hasAcceptedExtension = acceptedExtensions.includes(extension);
    if (!hasAcceptedMime && !hasAcceptedExtension) {
      setError('Please choose a JPG, PNG, or WEBP photo.');
      return;
    }
    setPhotoUploading(true); setError('');
    try {
      const fd = new FormData(); fd.append('photo', file);
      const token = localStorage.getItem('token');
      const uploadResponse = await fetch(`${api.defaults.baseURL}/profile/photo`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: fd,
      });
      if (!uploadResponse.ok) {
        const body = await uploadResponse.json().catch(() => ({}));
        throw new Error(body?.error?.message ?? 'Photo upload failed.');
      }
      const response = await api.get('/profile/photo', { responseType: 'blob' });
      if (photoUrl) URL.revokeObjectURL(photoUrl);
      setPhotoUrl(URL.createObjectURL(response.data));
      showToast('Profile photo updated!', 'success');
    } catch (err) {
      const message = err instanceof AxiosError ? err.response?.data?.error?.message : err instanceof Error ? err.message : undefined;
      setError(message ?? 'Photo upload failed.');
    } finally { setPhotoUploading(false); }
  };

  const handleFillSubmit = (e: FormEvent) => {
    e.preventDefault();
    setPendingOverrides(fillData);
    setStep('extras');
  };

  const handleExtraSectionsSubmit = (event: FormEvent) => {
    event.preventDefault();
    const splitList = (value: string) => value.split(/[\n,]/).map((item) => item.trim()).filter(Boolean);
    const splitLines = (value: string) => value.split('\n').map((item) => item.trim()).filter(Boolean);
    const profileList = (value?: string[] | string) => (
      Array.isArray(value) ? value : typeof value === 'string' ? splitList(value) : []
    );
    const profileSection = (draft: string, value?: string[] | string) => (
      draft.trim() ? splitLines(draft) : value ?? []
    );
    const profileText = (value?: string) => value?.trim() ?? '';
    const allowed = new Set(EXTRA_FIELDS_BY_TEMPLATE[selectedTemplate] ?? []);
    const extraSections: Record<string, unknown> = {};

    if (allowed.has('objective')) {
      extraSections.objective = extraSectionDraft.objective.trim()
        || profileText(profile.objective ?? profile.summary ?? profile.about_me);
    }
    if (allowed.has('designation')) {
      extraSections.designation = extraSectionDraft.designation.trim() || profileText(profile.dream_job);
    }
    if (allowed.has('address')) {
      extraSections.address = extraSectionDraft.address.trim()
        || profileText(profile.address ?? profile.location);
    }
    if (allowed.has('workExperience')) {
      extraSections.work_experience = extraSectionDraft.workExperience
        .split('\n')
        .map((line) => line.trim())
        .filter(Boolean)
        .map((line) => {
          const [title = '', company = '', duration = '', description = ''] = line.split('|').map((part) => part.trim());
          return { title, company, duration, description };
        });
      if (extraSectionDraft.workExperience.trim().length === 0) {
        extraSections.work_experience = profile.work_experience ?? [];
      }
    }
    if (allowed.has('languages')) {
      extraSections.languages = extraSectionDraft.languages.trim()
        ? splitList(extraSectionDraft.languages)
        : profileList(profile.languages);
    }
    if (allowed.has('hobbies')) {
      extraSections.hobbies = extraSectionDraft.hobbies.trim()
        ? splitList(extraSectionDraft.hobbies)
        : profileList(profile.hobbies);
    }
    if (allowed.has('linkedin')) {
      extraSections.linkedin = extraSectionDraft.linkedin.trim() || profileText(profile.linkedin_url);
    }
    if (allowed.has('github')) {
      extraSections.github = extraSectionDraft.github.trim() || profileText(profile.github_url);
    }
    if (allowed.has('website')) {
      extraSections.website = extraSectionDraft.website.trim() || profileText(profile.website);
    }
    if (allowed.has('communicationSkills')) {
      extraSections.communication_skills = extraSectionDraft.communicationSkills.trim()
        ? splitList(extraSectionDraft.communicationSkills)
        : profileList(profile.communication_skills);
    }
    if (allowed.has('nonProfit')) {
      extraSections.non_profit = extraSectionDraft.nonProfit.trim() || profileText(profile.non_profit);
    }
    if (allowed.has('courses')) {
      extraSections.courses = extraSectionDraft.courses
        .split('\n')
        .map((line) => line.trim())
        .filter(Boolean)
        .map((line) => {
          const [name = '', provider = '', year = ''] = line.split('|').map((part) => part.trim());
          return { name, provider, year };
        });
      if (extraSectionDraft.courses.trim().length === 0) {
        extraSections.courses = profile.courses ?? [];
      }
    }
    if (allowed.has('publications')) {
      extraSections.publications = profileSection(extraSectionDraft.publications, profile.publications);
    }
    if (allowed.has('achievements')) {
      extraSections.achievements = profileSection(extraSectionDraft.achievements, profile.achievements);
    }
    if (allowed.has('conferences')) {
      extraSections.conferences = profileSection(extraSectionDraft.conferences, profile.conferences);
    }
    if (allowed.has('references')) {
      extraSections.references = profileSection(extraSectionDraft.references, profile.references);
    }
    if (allowed.has('familyDetails')) {
      extraSections.family_details = extraSectionDraft.familyDetails.trim() || profileText(profile.family_details);
    }
    if (allowed.has('fieldsOfInterest')) {
      extraSections.fields_of_interest = profileSection(extraSectionDraft.fieldsOfInterest, profile.fields_of_interest);
    }
    if (allowed.has('strengths')) {
      extraSections.strengths = profileSection(extraSectionDraft.strengths, profile.strengths);
    }
    if (allowed.has('honors')) {
      extraSections.honors = profileSection(extraSectionDraft.honors, profile.honors);
    }
    if (allowed.has('gender')) extraSections.gender = extraSectionDraft.gender.trim() || profileText(profile.gender);
    if (allowed.has('maritalStatus')) {
      extraSections.marital_status = extraSectionDraft.maritalStatus.trim() || profileText(profile.marital_status);
    }
    if (allowed.has('nationality')) {
      extraSections.nationality = extraSectionDraft.nationality.trim() || profileText(profile.nationality);
    }
    if (allowed.has('dateOfBirth')) {
      extraSections.date_of_birth = extraSectionDraft.dateOfBirth.trim() || profileText(profile.date_of_birth);
    }
    if (allowed.has('passportDetails')) {
      extraSections.passport_details = extraSectionDraft.passportDetails.trim() || profileText(profile.passport_details);
    }
    void doGenerate(pendingOverrides, extraSections);
  };

  const handleSkipExtraSections = () => {
    void doGenerate(pendingOverrides, {});
  };

  const handleDownload = async () => {
    setDownloading(true); setError('');
    try {
      const res = await api.get(`/resume/download?template=${selectedTemplate}`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
      const a = document.createElement('a'); a.href = url; a.download = 'resume.pdf';
      document.body.appendChild(a); a.click();
      window.URL.revokeObjectURL(url); document.body.removeChild(a);
    } catch { setError('Download failed. Please generate first.'); }
    finally { setDownloading(false); }
  };

  const handleUpload = async () => {
    if (!selectedFile) { setError('Please select a file.'); return; }
    setUploading(true);
    try {
      const fd = new FormData(); fd.append('resume', selectedFile);
      fd.append('variant', uploadVariant);
      await api.post('/resume/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } });
      showToast('Uploaded!', 'success'); setSelectedFile(null);
      api.get('/resume/uploads').then(r => setUploads(r.data.uploads ?? []));
    } catch { setError('Upload failed.'); }
    finally { setUploading(false); }
  };

  const handleUploadedPreview = async (id: number) => {
    try {
      const res = await api.get(`/resume/uploads/${id}/download`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      if (previewUrl) window.URL.revokeObjectURL(previewUrl);
      setPreviewUrl(url);
      setStep('done');
    } catch { setError('Unable to preview the resume.'); }
  };

  const missingExtraFields = (EXTRA_FIELDS_BY_TEMPLATE[selectedTemplate] ?? [])
    .filter((field) => !profileHasExtraField(profile, field));

  return (
    <div className="page-container">
      <div className="page-header">
        <h1 className="page-title">📄 Resume Builder</h1>
        <Link to="/student/dashboard" className="back-link">← Dashboard</Link>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {/* ── STEP 1: Template Picker ─────────────────────────────── */}
      {(step === 'pick' || step === 'done') && (
        <div className="page-section">
          <h2 className="section-title">Choose a Template</h2>
          <p className="muted-text" style={{ marginBottom: '1.25rem' }}>
            Select one of the six sample layouts. Templates with a photo badge require your uploaded profile photo.
          </p>

          {/* Without Photo */}
          <h3 style={{
            fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-secondary)',
            textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '0.75rem'
          }}>
            Without Photo
          </h3>
          <div style={{
            display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))',
            gap: '1rem', marginBottom: '1.5rem'
          }}>
            {TEMPLATES.filter(t => !t.hasPhoto).map(t => (
              <TemplateCard key={t.id} t={t}
                selected={selectedTemplate === t.id}
                onSelect={() => { setSelectedTemplate(t.id); setError(''); }} />
            ))}
          </div>

          {/* With Photo */}
          <h3 style={{
            fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-secondary)',
            textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '0.75rem'
          }}>
            With Photo
          </h3>
          <div style={{
            display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))',
            gap: '1rem', marginBottom: '1.5rem'
          }}>
            {TEMPLATES.filter(t => t.hasPhoto).map(t => (
              <TemplateCard key={t.id} t={t}
                selected={selectedTemplate === t.id}
                onSelect={() => { setSelectedTemplate(t.id); setError(''); }} />
            ))}
          </div>

          {/* Action buttons */}
          <div className="btn-row">
            <button onClick={handleCheckProfile} disabled={generating} className="btn btn-primary" style={{ minWidth: '160px' }}>
              {generating ? 'Generating...' : '⚡ Generate Resume'}
            </button>
            {step === 'done' && (
              <>
                <button onClick={handleEditResume} className="btn btn-secondary">✏️ Edit Content</button>
                <button onClick={handleDownload} disabled={downloading} className="btn btn-success">
                  {downloading ? 'Downloading...' : '⬇ Download PDF'}
                </button>
              </>
            )}
          </div>

          {step === 'done' && previewUrl && (
            <div className="resume-preview-panel">
              <div className="resume-preview-header">
                <div><strong>Resume Preview</strong><span> ATS-readable PDF preview</span></div>
                <button type="button" className="btn btn-sm btn-secondary" onClick={handleEditResume}>Edit and regenerate</button>
              </div>
              <iframe className="resume-preview-frame" src={previewUrl} title="Generated resume preview" />
            </div>
          )}

          {profile.dream_job && (
            <p className="alert alert-success" style={{ marginTop: '1rem' }}>
              ✨ <strong>AI-Enhanced</strong> — tailored for your dream job: <strong>{profile.dream_job}</strong>
            </p>
          )}
        </div>
      )}

      <div className="page-section">
        <h2 className="section-title">Upload Resume for Placement Review</h2>
        <p className="muted-text">
          Keep one current resume with photo and one without photo. Uploading a variant replaces the previous file.
        </p>
        <div className="field">
          <label className="label" htmlFor="resume-variant">Resume version</label>
          <select id="resume-variant" className="input" value={uploadVariant}
            onChange={(e) => setUploadVariant(e.target.value as 'photo' | 'no_photo')}>
            <option value="no_photo">Without photo</option>
            <option value="photo">With photo</option>
          </select>
        </div>
        <input type="file" accept=".pdf,.docx" className="input"
          onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)} />
        <button type="button" className="btn btn-secondary" onClick={handleUpload} disabled={uploading}>
          {uploading ? 'Uploading...' : 'Upload / Replace Resume'}
        </button>
      </div>

      {/* ── STEP 2: Profile Warning Modal ──────────────────────── */}
      {step === 'check' && (
        <div style={{
          position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)',
          display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 9999,
        }}>
          <div style={{
            background: 'var(--surface)', borderRadius: 'var(--radius-xl)',
            padding: '2rem', maxWidth: '480px', width: '90%',
            boxShadow: 'var(--shadow-xl)', animation: 'fadeIn 0.2s ease',
          }}>
            <div style={{ fontSize: '2.5rem', textAlign: 'center', marginBottom: '0.5rem' }}>⚠️</div>
            <h2 style={{ textAlign: 'center', marginBottom: '0.5rem', color: 'var(--text-primary)' }}>
              Profile Incomplete
            </h2>
            <p style={{ textAlign: 'center', color: 'var(--text-secondary)', fontSize: '0.9rem', marginBottom: '1.25rem' }}>
              The following fields are missing from your profile:
            </p>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', justifyContent: 'center', marginBottom: '1.5rem' }}>
              {missingFields.map(f => {
                const req = REQUIRED.find(r => r.key === f);
                return (
                  <span key={f} style={{
                    background: 'var(--danger-light)', color: 'var(--danger)',
                    padding: '3px 12px', borderRadius: 'var(--radius-pill)',
                    fontSize: '0.82rem', fontWeight: 600,
                    border: '1px solid rgba(239,68,68,0.3)',
                  }}>
                    {req?.label || f}
                  </span>
                );
              })}
            </div>
            <div style={{ display: 'flex', gap: '0.75rem' }}>
              <button
                onClick={() => { setStep('fill'); }}
                className="btn btn-primary"
                style={{ flex: 1 }}
              >
                ✏️ Fill Missing Fields
              </button>
              <button
                onClick={() => setStep('pick')}
                className="btn btn-secondary"
                style={{ flex: 1 }}
              >
                Cancel
              </button>
            </div>
            <button
              onClick={() => setStep('pick')}
              style={{
                marginTop: '0.75rem', width: '100%', background: 'none',
                border: 'none', color: 'var(--text-secondary)', cursor: 'pointer',
                fontSize: '0.85rem',
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {/* ── STEP 3: Fill Missing Fields Form Modal ─────────────── */}
      {(step === 'fill' || step === 'edit') && (
        <div style={{
          position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)',
          display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 9999,
          padding: '1rem',
        }}>
          <div style={{
            background: 'var(--surface)', borderRadius: 'var(--radius-xl)',
            padding: '2rem', maxWidth: '500px', width: '100%',
            boxShadow: 'var(--shadow-xl)', maxHeight: '90vh', overflowY: 'auto',
            animation: 'fadeIn 0.2s ease',
          }}>
            <h2 style={{ marginBottom: '0.25rem', color: 'var(--text-primary)' }}>
              {step === 'edit' ? '✏️ Edit Resume Content' : '✏️ Complete Your Profile'}
            </h2>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: '1.5rem' }}>
              {step === 'edit'
                ? 'Edit the content for this resume, then regenerate the selected template.'
                : <>Fill in the missing fields below. These will be used only for this resume. To save permanently, update your <Link to="/student/profile" style={{ color: 'var(--primary)' }}>profile page</Link>.</>}
            </p>
            <form onSubmit={handleFillSubmit}>
              {missingFields.map(fk => {
                const req = REQUIRED.find(r => r.key === fk);
                if (!req) return null;
                return (
                  <div key={fk} className="field">
                    <label className="label">{req.label} <span style={{ color: 'var(--danger)' }}>*</span></label>
                    <input
                      type={req.type}
                      step={req.type === 'number' ? '0.01' : undefined}
                      className="input"
                      placeholder={req.placeholder}
                      value={fillData[fk] ?? ''}
                      onChange={e => setFillData(prev => ({ ...prev, [fk]: e.target.value }))}
                      required
                    />
                    {fk === 'skills_json' && (
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                        Separate skills with commas
                      </span>
                    )}
                  </div>
                );
              })}
              <div className="btn-row" style={{ marginTop: '1.25rem' }}>
                <button type="submit" disabled={generating} className="btn btn-primary" style={{ flex: 1 }}>
                  {generating ? 'Generating...' : '⚡ Generate Now'}
                </button>
                <button type="button" onClick={() => setStep(step === 'edit' ? 'done' : 'check')} className="btn btn-secondary">
                  Cancel
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {step === 'extras' && (
        <div style={{
          position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)',
          display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 9999,
          padding: '1rem',
        }}>
          <div style={{
            background: 'var(--surface)', borderRadius: 'var(--radius-xl)',
            padding: '2rem', maxWidth: '680px', width: '100%',
            boxShadow: 'var(--shadow-xl)', maxHeight: '90vh', overflowY: 'auto',
            animation: 'fadeIn 0.2s ease',
          }}>
            <h2 style={{ marginBottom: '0.25rem', color: 'var(--text-primary)' }}>
              Complete missing details for {TEMPLATES.find((template) => template.id === selectedTemplate)?.name}
            </h2>
            <p className="muted-text" style={{ marginBottom: '1rem' }}>
              Only details used by this template that are missing from your profile are shown. Leave a field blank
              to omit it from the resume.
            </p>
            <form onSubmit={handleExtraSectionsSubmit}>
              {missingExtraFields.length === 0 ? (
                <p className="muted-text">Your profile already contains the details used by this template.</p>
              ) : missingExtraFields.map((field) => {
                const config = EXTRA_FIELD_CONFIG[field];
                const value = extraSectionDraft[field];
                const personalField = ['familyDetails', 'gender', 'maritalStatus', 'nationality', 'dateOfBirth', 'passportDetails'].includes(field);
                return (
                  <div className="field" key={field}>
                    <label className="label">{config.label}</label>
                    {config.multiline ? (
                      <textarea
                        className="input"
                        rows={field === 'workExperience' ? 4 : 3}
                        value={value}
                        placeholder={config.placeholder}
                        onChange={(event) => setExtraSectionDraft((current) => ({ ...current, [field]: event.target.value }))}
                      />
                    ) : (
                      <input
                        className="input"
                        type={config.type ?? 'text'}
                        value={value}
                        placeholder={config.placeholder}
                        onChange={(event) => setExtraSectionDraft((current) => ({ ...current, [field]: event.target.value }))}
                      />
                    )}
                    {field === 'workExperience' && (
                      <span className="muted-text">Separate each role’s title, company, dates, and description with |.</span>
                    )}
                    {personalField && (
                      <span className="muted-text">Optional—leave blank if you do not want this on your resume.</span>
                    )}
                  </div>
                );
              })}
              <div className="btn-row" style={{ marginTop: '1.25rem' }}>
                <button type="submit" disabled={generating} className="btn btn-primary" style={{ flex: 1 }}>
                  {generating ? 'Generating...' : 'Generate and preview'}
                </button>
                <button type="button" onClick={handleSkipExtraSections} disabled={generating} className="btn btn-secondary">
                  Skip optional sections
                </button>
                <button type="button" onClick={() => setStep('pick')} className="btn btn-secondary">
                  Cancel
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <div className="page-section resume-photo-section">
        <div>
          <h2 className="section-title">📷 Profile Photo</h2>
          <p className="muted-text">Upload or replace the photo used by photo templates.</p>
        </div>
        <div className="resume-photo-controls">
          <div className="resume-photo-preview">
            {photoUrl ? <img src={photoUrl} alt="Profile" /> : <span>{profile.name?.charAt(0) ?? '?'}</span>}
          </div>
          <label className="btn btn-secondary">
            {photoUploading ? 'Uploading...' : 'Choose Photo'}
            <input type="file" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp,image/jpg,image/pjpeg" hidden disabled={photoUploading}
              onChange={(e) => { handlePhotoUpload(e.target.files?.[0]); e.currentTarget.value = ''; }} />
          </label>
        </div>
      </div>

      {/* ── Upload Section ─────────────────────────────────────── */}
      <div className="page-section">
        <div className="card">
          <h2 className="card-title">📤 Upload Existing Resume</h2>
          <p className="card-desc">Upload a PDF or DOCX resume to store it alongside the generated one.</p>
          <div className="resume-upload-row">
            <input type="file" accept=".pdf,.docx" onChange={(e: ChangeEvent<HTMLInputElement>) => setSelectedFile(e.target.files?.[0] ?? null)} className="input" />
            <button onClick={handleUpload} disabled={uploading} className="btn btn-secondary">
              {uploading ? 'Uploading...' : 'Upload'}
            </button>
          </div>
          {selectedFile && <p className="muted-text">Selected: {selectedFile.name}</p>}
        </div>
      </div>

      {/* ── Upload History ─────────────────────────────────────── */}
      {uploads.length > 0 && (
        <div className="page-section">
          <h2 className="section-title">Upload History</h2>
          <div className="table-wrapper">
            <table className="table">
              <thead><tr><th>File</th><th>Type</th><th>Uploaded</th><th>Action</th></tr></thead>
              <tbody>
                {uploads.map(u => (
                  <tr key={u.id}>
                    <td>{u.original_filename}</td>
                    <td>{u.content_type}</td>
                    <td>{new Date(u.uploaded_at).toLocaleString()}</td>
                    <td>
                      <button className="btn btn-sm btn-secondary"
                        onClick={() => handleUploadedPreview(u.id)}>
                        Preview
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Template Card Component ─────────────────────────────────────────────────
function TemplateCard({ t, selected, onSelect }: {
  t: typeof TEMPLATES[0]; selected: boolean; onSelect: () => void;
}) {
  return (
    <div
      onClick={onSelect}
      style={{
        border: `2px solid ${selected ? t.color : 'var(--border)'}`,
        borderRadius: 'var(--radius-lg)',
        padding: '0.75rem',
        cursor: 'pointer',
        background: selected ? `${t.color}08` : 'var(--surface)',
        transition: 'all 0.2s ease',
        boxShadow: selected ? `0 0 0 3px ${t.color}30` : 'var(--shadow-xs)',
        position: 'relative',
      }}
    >
      {/* Selected checkmark */}
      {selected && (
        <div style={{
          position: 'absolute', top: '8px', right: '8px',
          width: '20px', height: '20px', borderRadius: '50%',
          background: t.color, display: 'flex', alignItems: 'center',
          justifyContent: 'center', color: 'white', fontSize: '11px', fontWeight: 700,
        }}>✓</div>
      )}

      {/* Mini preview */}
      <div style={{
        background: '#f8fafc', borderRadius: '6px', padding: '0.5rem',
        marginBottom: '0.6rem', fontFamily: 'monospace', fontSize: '7px',
        lineHeight: '1.5', color: '#64748b', minHeight: '70px',
        borderLeft: `3px solid ${t.color}`,
      }}>
        {t.preview.map((line, i) => (
          <div key={i} style={{ color: i === 0 ? t.color : '#64748b', fontWeight: i === 0 ? 700 : 400 }}>
            {line}
          </div>
        ))}
      </div>

      {/* Name + badge */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '2px' }}>
        <span style={{ fontWeight: 700, fontSize: '0.85rem', color: selected ? t.color : 'var(--text-primary)' }}>
          {t.name}
        </span>
        {t.hasPhoto && (
          <span style={{
            fontSize: '0.65rem', background: `${t.color}18`, color: t.color,
            padding: '1px 6px', borderRadius: '10px', fontWeight: 600,
          }}>📷</span>
        )}
      </div>
      <p style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', margin: 0, lineHeight: 1.4 }}>
        {t.desc}
      </p>
    </div>
  );
}
