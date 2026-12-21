import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../../services/api';
import { BRANCH_OPTIONS, normalizeBranchCode } from '../../utils/branches';

interface Company { id: number; name: string; }
interface Role { id: number; title: string; company_id: number; }
interface Drive {
  id: number; title: string; company_name: string; job_title: string; drive_date: string;
  drive_end_time?: string | null; status: string; minimum_cgpa: number; drive_link?: string | null;
  employment_type: string; work_mode: string; vacancies: number; package_lpa?: number | null;
  monthly_stipend?: number | null; eligible_branches: string[]; allowed_graduation_years: number[];
  selection_process: string[]; company_jd_pdf_url?: string | null; company_website?: string | null;
}
interface StudentOption {
  id: number;
  name: string;
  branch?: string | null;
  cgpa?: number | null;
  graduation_year?: number | null;
}
interface NamedShortlist {
  name: string;
  job_role_id?: number;
  job_title?: string | null;
  id?: number;
  kind?: 'general' | 'legacy';
  students: StudentOption[];
}

const normalizeDepartment = normalizeBranchCode;
const EMPLOYMENT_TYPE_OPTIONS = [
  { value: 'full_time', label: 'Full-time' },
  { value: 'internship', label: 'Internship' },
  { value: 'internship_full_time', label: 'Internship + Full-time' },
  { value: 'contract', label: 'Contract' },
] as const;
const SELECTION_ROUNDS = ['Aptitude Test', 'Technical Assessment', 'Technical Interview', 'HR Interview'];
const FUTURE_GRADUATION_YEAR_RANGE = 10;
interface StudentProfileView {
  student: { name: string; email: string; phone?: string | null } | null;
  institution?: string | null; degree?: string | null; branch?: string | null;
  cgpa?: number | null; graduation_year?: number | null; backlogs_count?: number;
  dream_job?: string | null; expected_lpa?: number | null;
  github_url?: string | null; linkedin_url?: string | null;
  projects: Array<{ title: string; description?: string; technologies?: string; project_url?: string }>;
  certifications: Array<{ name: string; issuer?: string; issue_date?: string }>;
  resume_uploads: Array<{ id: number; original_filename: string; resume_variant: string; download_url: string }>;
}

export default function Drives() {
  const [companies, setCompanies] = useState<Company[]>([]); const [roles, setRoles] = useState<Role[]>([]); const [drives, setDrives] = useState<Drive[]>([]); const [selected, setSelected] = useState<number | null>(null); const [shortlist, setShortlist] = useState<any>(null); const [error, setError] = useState('');
  const [studentSearch, setStudentSearch] = useState(''); const [eligibilityFilter, setEligibilityFilter] = useState<'all' | 'eligible' | 'not_eligible'>('all'); const [studentPage, setStudentPage] = useState(1);
  const [profile, setProfile] = useState<StudentProfileView | null>(null); const [profileLoading, setProfileLoading] = useState(false);
  const [resumePreview, setResumePreview] = useState<{ url: string; name: string } | null>(null);
  const [form, setForm] = useState({
    company_id: '', job_role_id: '', title: '', description: '', job_description: '',
    package_lpa: '', monthly_stipend: '', salary_type: '', employment_type: 'full_time',
    work_mode: 'on_campus', vacancies: '1', eligible_branches: [] as string[],
    selection_process: [] as string[], company_website: '', additional_instructions: '',
    location: '', eligibility_criteria: '', minimum_cgpa: '8', years: [] as string[],
    no_backlogs_required: true, registration_deadline: '', drive_date: '', drive_time: '',
    drive_end_time: '', attendance_code: '', drive_link: '',
  });
  const [companyJdPdf, setCompanyJdPdf] = useState<File | null>(null);
  const [jdInputKey, setJdInputKey] = useState(0);
  const [notifyStudents, setNotifyStudents] = useState(true);
  const [sendTo, setSendTo] = useState<'eligible' | 'named_shortlist' | 'individual'>('eligible');
  const [namedShortlists, setNamedShortlists] = useState<NamedShortlist[]>([]);
  const [selectedShortlistName, setSelectedShortlistName] = useState('');
  const [allStudents, setAllStudents] = useState<StudentOption[]>([]);
  const [publishIndividualIds, setPublishIndividualIds] = useState<Set<number>>(new Set());
  const [studentListSearch, setStudentListSearch] = useState('');
  const [departmentFilter, setDepartmentFilter] = useState('all');
  const [yearFilter, setYearFilter] = useState('all');
  const [cgpaFilter, setCgpaFilter] = useState('all');
  const [studentListPage, setStudentListPage] = useState(1);
  const [waiverReasons, setWaiverReasons] = useState<Record<number, string>>({});
  const [previewOpen, setPreviewOpen] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const studentsPerPage = 25;
  const filteredStudents = useMemo(() => {
    const students = shortlist?.eligible_candidates ?? [];
    const searchTerm = studentSearch.trim().toLowerCase();
    return students
      .filter((student: any) => {
        const matchesSearch = !searchTerm || student.student_name?.toLowerCase().includes(searchTerm);
        const matchesEligibility = eligibilityFilter === 'all' || (eligibilityFilter === 'eligible' ? student.eligible : !student.eligible);
        return matchesSearch && matchesEligibility;
      })
      .sort((a: any, b: any) => Number(b.shortlisted) - Number(a.shortlisted) || Number(b.registered) - Number(a.registered) || Number(b.attended) - Number(a.attended) || Number(b.eligible) - Number(a.eligible));
  }, [eligibilityFilter, shortlist, studentSearch]);
  const totalStudentPages = Math.max(1, Math.ceil(filteredStudents.length / studentsPerPage));
  const visibleStudents = filteredStudents.slice((studentPage - 1) * studentsPerPage, studentPage * studentsPerPage);
  const filteredPublishStudents = useMemo(() => {
    const query = studentListSearch.trim().toLowerCase();
    return allStudents.filter((student) => {
      const matchesSearch = !query || student.name.toLowerCase().includes(query);
      const matchesDepartment = departmentFilter === 'all' || normalizeDepartment(student.branch) === departmentFilter;
      const matchesYear = yearFilter === 'all' || String(student.graduation_year) === yearFilter;
      const cgpa = student.cgpa;
      const minimumCgpa = cgpaFilter === 'all' ? null : Number(cgpaFilter);
      const matchesCgpa = minimumCgpa === null || (cgpa != null && cgpa >= minimumCgpa);
      return matchesSearch && matchesDepartment && matchesYear && matchesCgpa;
    });
  }, [allStudents, studentListSearch, departmentFilter, yearFilter, cgpaFilter]);
  const publishStudentPageCount = Math.max(1, Math.ceil(filteredPublishStudents.length / studentsPerPage));
  const visiblePublishStudents = filteredPublishStudents.slice((studentListPage - 1) * studentsPerPage, studentListPage * studentsPerPage);
  const graduationYears = useMemo(() => Array.from(new Set(allStudents.map(student => student.graduation_year).filter((year): year is number => year != null))).sort((a, b) => b - a), [allStudents]);
  const eligibleYearOptions = useMemo(() => {
    const currentYear = new Date().getFullYear();
    return Array.from(new Set([
      ...graduationYears,
      ...Array.from({ length: FUTURE_GRADUATION_YEAR_RANGE + 1 }, (_, index) => currentYear + index),
    ])).sort((a, b) => a - b);
  }, [graduationYears]);
  const allFilteredStudentsSelected = filteredPublishStudents.length > 0
    && filteredPublishStudents.every(student => publishIndividualIds.has(student.id));
  const load = async () => { try { const [c, r, d] = await Promise.all([api.get('/admin/companies'), api.get('/admin/jobs'), api.get('/placements/drive-management')]); setCompanies(c.data); setRoles(r.data); setDrives(d.data); } catch (err: any) { setError(err.response?.data?.error?.message ?? 'Unable to load drives.'); } };
  useEffect(() => { void load(); }, []);
  useEffect(() => {
    let cancelled = false;
    const loadStudentOptions = async () => {
      try {
        const [studentsResponse, studentShortlistsResponse] = await Promise.all([
          api.get('/admin/students'),
          api.get('/admin/student-shortlists'),
        ]);
        if (cancelled) return;
        setAllStudents(Array.isArray(studentsResponse.data.users) ? studentsResponse.data.users : []);
        const generalShortlists = Array.isArray(studentShortlistsResponse.data)
          ? studentShortlistsResponse.data.map((list: NamedShortlist) => ({ ...list, kind: 'general' as const }))
          : [];
        setNamedShortlists(generalShortlists);
      } catch (err: any) {
        if (!cancelled) setError(err.response?.data?.error?.message ?? 'Unable to load students.');
      }
    };
    void loadStudentOptions();
    return () => { cancelled = true; };
  }, []);
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    setError('');
    const missing: string[] = [];
    if (!form.company_id) missing.push('Company');
    if (!form.job_role_id) missing.push('Job role');
    if (!form.drive_date) missing.push('Drive date');
    if (!form.drive_end_time) missing.push('Drive end time');
    if (!form.attendance_code.trim()) missing.push('Attendance code');
    if (!form.minimum_cgpa.trim()) missing.push('Minimum CGPA');
    if (!form.vacancies.trim()) missing.push('Number of vacancies');
    if (['online', 'hybrid'].includes(form.work_mode) && !form.drive_link.trim()) missing.push('Drive / meeting link');
    if (notifyStudents && sendTo === 'named_shortlist' && !selectedShortlistName) missing.push('Saved shortlist');
    if (notifyStudents && sendTo === 'individual' && publishIndividualIds.size === 0) missing.push('At least one notification recipient');
    if (missing.length) {
      const message = `Complete the required details before publishing: ${missing.join(', ')}.`;
      setError(message);
      window.alert(message);
      return;
    }
    if (companyJdPdf && ((!companyJdPdf.name.toLowerCase().endsWith('.pdf')) || companyJdPdf.size > 10 * 1024 * 1024)) {
      const message = 'Upload a PDF smaller than 10 MB.';
      setError(message);
      window.alert(message);
      return;
    }
    setPreviewOpen(true);
  };

  const publishDrive = async () => {
    setError('');
    const isGeneralShortlist = selectedShortlistName.startsWith('general:');
    setPublishing(true);
    try {
      const driveData = {
        ...form,
        company_id: Number(form.company_id),
        job_role_id: Number(form.job_role_id),
        package_lpa: form.package_lpa ? Number(form.package_lpa) : null,
        monthly_stipend: form.monthly_stipend ? Number(form.monthly_stipend) : null,
        minimum_cgpa: Number(form.minimum_cgpa),
        allowed_graduation_years: form.years.map(Number),
        notify_students: notifyStudents,
        send_to: sendTo,
        shortlist_name: sendTo === 'named_shortlist' && !isGeneralShortlist
          ? selectedShortlistName.replace(/^legacy:/, '') : '',
        shortlist_id: sendTo === 'named_shortlist' && isGeneralShortlist
          ? selectedShortlistName.slice('general:'.length) : '',
        target_profile_ids: sendTo === 'individual' ? Array.from(publishIndividualIds) : [],
      };
      const payload = new FormData();
      Object.entries(driveData).forEach(([key, value]) => {
        payload.append(key, Array.isArray(value) ? JSON.stringify(value) : String(value ?? ''));
      });
      if (companyJdPdf) payload.append('company_jd_pdf', companyJdPdf);
      await api.post('/placements/drive-management', payload, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setForm({
        ...form, title: '', description: '', job_description: '', package_lpa: '',
        monthly_stipend: '', salary_type: '', employment_type: 'full_time', work_mode: 'on_campus',
        vacancies: '1', eligible_branches: [], selection_process: [], company_website: '',
        additional_instructions: '', location: '', eligibility_criteria: '', minimum_cgpa: '8',
        years: [], registration_deadline: '', drive_date: '', drive_time: '', drive_end_time: '',
        attendance_code: '', drive_link: '',
      });
      setCompanyJdPdf(null);
      setJdInputKey(key => key + 1);
      setNotifyStudents(true);
      setSendTo('eligible');
      setSelectedShortlistName('');
      setPublishIndividualIds(new Set());
      setPreviewOpen(false);
      await load();
    } catch (err: any) {
      setError(err.response?.data?.error?.message ?? 'Unable to create drive.');
    } finally {
      setPublishing(false);
    }
  };
  const showShortlist = async (id: number) => { setSelected(id); setStudentPage(1); setStudentSearch(''); setEligibilityFilter('all'); const response = await api.get(`/placements/drive-management/${id}/shortlist`); setShortlist(response.data); };
  const toggle = async (driveId: number, profileId: number, active: boolean) => { if (active) await api.delete(`/placements/drive-management/${driveId}/shortlist`, { data: { profile_id: profileId } }); else await api.post(`/placements/drive-management/${driveId}/shortlist`, { profile_id: profileId }); await showShortlist(driveId); };
  const removeRegistration = async (driveId: number, profileId: number) => { await api.delete(`/placements/drive-management/${driveId}/registrations/${profileId}`); await showShortlist(driveId); };
  const approveMissedDriveWaiver = async (driveId: number, profileId: number) => {
    setError('');
    try {
      await api.post(`/placements/drive-management/${driveId}/missed-drive-waivers`, {
        profile_id: profileId,
        reason: waiverReasons[profileId] ?? '',
      });
      setWaiverReasons({ ...waiverReasons, [profileId]: '' });
      await showShortlist(driveId);
    } catch (err: any) {
      setError(err.response?.data?.error?.message ?? 'Unable to approve the missed-drive exception.');
    }
  };
  const viewProfile = async (profileId: number) => { setProfileLoading(true); setError(''); try { const response = await api.get(`/admin/students/${profileId}/profile`); setProfile(response.data); } catch (err: any) { setError(err.response?.data?.error?.message ?? 'Unable to load student profile.'); } finally { setProfileLoading(false); } };
  const selectedShortlistForPreview = namedShortlists.find(list =>
    (list.kind === 'general' ? `general:${list.id}` : `legacy:${list.name}`) === selectedShortlistName
  );
  const selectedCompanyForPreview = companies.find(company => company.id === Number(form.company_id));
  const selectedRoleForPreview = roles.find(role => role.id === Number(form.job_role_id));
  const driveTitleForPreview = form.title.trim()
    || `${selectedCompanyForPreview?.name ?? 'Company'} - ${selectedRoleForPreview?.title ?? 'Job role'}`;
  const notificationSummary = !notifyStudents
    ? 'Off'
    : sendTo === 'eligible'
      ? 'All eligible students'
      : sendTo === 'individual'
        ? `${publishIndividualIds.size} selected student(s)`
        : `${selectedShortlistForPreview?.name ?? 'Saved shortlist'} · ${selectedShortlistForPreview?.students.length ?? 0} student(s)`;
  const eligibilitySummary = `CGPA ${form.minimum_cgpa}+ · ${
    form.years.length ? `Graduation years ${form.years.join(', ')}` : 'All graduation years'
  } · ${form.eligible_branches.length ? form.eligible_branches.join(', ') : 'All branches'}`;
  const previewResume = async (downloadUrl: string, filename: string) => {
    try {
      const response = await api.get(downloadUrl, { responseType: 'blob' });
      if (resumePreview) window.URL.revokeObjectURL(resumePreview.url);
      setResumePreview({
        url: window.URL.createObjectURL(response.data),
        name: filename,
      });
    } catch {
      setError('Unable to preview the resume. Please try again.');
    }
  };
  const downloadDriveJd = async (downloadUrl: string, driveTitle: string) => {
    try {
      const response = await api.get(downloadUrl, { responseType: 'blob' });
      const objectUrl = window.URL.createObjectURL(response.data);
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = `${driveTitle}-JD.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => window.URL.revokeObjectURL(objectUrl), 1000);
    } catch (err: any) {
      setError(err.response?.data?.error?.message ?? 'Unable to download the company JD.');
    }
  };
  const remove = async (id: number) => { await api.delete(`/placements/drive-management/${id}`); await load(); if (selected === id) setSelected(null); };
  return <div className="page-container-wide"><div className="page-header"><h1 className="page-title">Placement Drives</h1><Link to="/admin/dashboard" className="back-link">Back to Dashboard</Link></div>{error && <div className="alert alert-error">{error}</div>}
    <div className="form-card">
      <h2 className="form-title">Create Placement Drive</h2>
      <form onSubmit={submit} noValidate>
        <div className="form-grid">
          <label className="label-col">Company
            <select className="input" value={form.company_id} onChange={e => setForm({ ...form, company_id: e.target.value, job_role_id: '' })} required>
              <option value="">Select company</option>{companies.map(company => <option key={company.id} value={company.id}>{company.name}</option>)}
            </select>
          </label>
          <label className="label-col">Job Role
            <select className="input" value={form.job_role_id} onChange={e => setForm({ ...form, job_role_id: e.target.value })} required>
              <option value="">Select role</option>{roles.filter(role => !form.company_id || role.company_id === Number(form.company_id)).map(role => <option key={role.id} value={role.id}>{role.title}</option>)}
            </select>
          </label>
          <label className="label-col">Drive title (optional)
            <input className="input" value={form.title} onChange={e => setForm({ ...form, title: e.target.value })} placeholder="Defaults to company and job role" />
          </label>
          <label className="label-col">Employment type
            <select className="input" value={form.employment_type} onChange={e => {
              const employmentType = e.target.value;
              const showsCtc = ['full_time', 'internship_full_time', 'contract'].includes(employmentType);
              const showsStipend = ['internship', 'internship_full_time'].includes(employmentType);
              setForm({
                ...form,
                employment_type: employmentType,
                package_lpa: showsCtc ? form.package_lpa : '',
                salary_type: showsCtc ? form.salary_type : '',
                monthly_stipend: showsStipend ? form.monthly_stipend : '',
              });
            }}>
              {EMPLOYMENT_TYPE_OPTIONS.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
            </select>
          </label>
          <label className="label-col">Drive date<input type="date" className="input" value={form.drive_date} onChange={e => setForm({ ...form, drive_date: e.target.value })} required /></label>
          <label className="label-col">Registration deadline<input type="datetime-local" className="input" value={form.registration_deadline} onChange={e => setForm({ ...form, registration_deadline: e.target.value })} /></label>
          <label className="label-col">Drive start time (IST)<input type="time" className="input" value={form.drive_time} onChange={e => setForm({ ...form, drive_time: e.target.value })} /></label>
          <label className="label-col">Drive end time (IST)<input type="time" className="input" value={form.drive_end_time} onChange={e => setForm({ ...form, drive_end_time: e.target.value })} required /></label>
          <label className="label-col">Location<input className="input" value={form.location} onChange={e => setForm({ ...form, location: e.target.value })} placeholder="Campus or city" /></label>
          <label className="label-col">Drive mode
            <select className="input" value={form.work_mode} onChange={e => setForm({ ...form, work_mode: e.target.value, drive_link: e.target.value === 'on_campus' ? '' : form.drive_link })}>
              <option value="on_campus">On-campus</option><option value="online">Online</option><option value="hybrid">Hybrid</option>
            </select>
          </label>
          {['online', 'hybrid'].includes(form.work_mode) && <label className="label-col">Drive / Meeting Link
            <input type="url" className="input" value={form.drive_link} onChange={e => setForm({ ...form, drive_link: e.target.value })} placeholder="https://meet.google.com/..." required />
          </label>}
          <label className="label-col">Minimum CGPA
            <input type="number" min="0" max="10" step="0.1" className="input" value={form.minimum_cgpa} onChange={e => setForm({ ...form, minimum_cgpa: e.target.value })} required />
          </label>
          <fieldset className="drive-eligibility-section">
            <legend>Eligible Graduation Years</legend>
            <label className="drive-eligibility-all"><input type="checkbox" checked={!form.years.length} onChange={() => setForm({ ...form, years: [] })} /> All graduation years</label>
            <div className="drive-eligibility-grid drive-eligibility-grid-years">
              {eligibleYearOptions.map(year => <label className="drive-eligibility-option" key={year}>
                <input type="checkbox" checked={form.years.includes(String(year))} onChange={event => setForm({
                  ...form,
                  years: event.target.checked ? [...form.years, String(year)] : form.years.filter(value => value !== String(year)),
                })} />
                <span>{year}</span>
              </label>)}
            </div>
          </fieldset>
          <fieldset className="drive-eligibility-section">
            <legend>Eligible Branches</legend>
            <label className="drive-eligibility-all"><input type="checkbox" checked={!form.eligible_branches.length} onChange={() => setForm({ ...form, eligible_branches: [] })} /> All branches</label>
            <div className="drive-eligibility-grid drive-eligibility-grid-branches">
              {BRANCH_OPTIONS.map(branch => <label className="drive-eligibility-option" key={branch.code}>
                <input type="checkbox" checked={form.eligible_branches.includes(branch.code)} onChange={event => setForm({
                  ...form,
                  eligible_branches: event.target.checked
                    ? [...form.eligible_branches, branch.code]
                    : form.eligible_branches.filter(value => value !== branch.code),
                })} />
                <span>{branch.code} · {branch.label}</span>
              </label>)}
            </div>
          </fieldset>
          <label className="label-col">Number of Vacancies<input type="number" min="1" step="1" className="input" value={form.vacancies} onChange={e => setForm({ ...form, vacancies: e.target.value })} required /></label>
          {['full_time', 'internship_full_time', 'contract'].includes(form.employment_type) && <>
            <label className="label-col">CTC (LPA)<input type="number" min="0" step="0.1" className="input" value={form.package_lpa} onChange={e => setForm({ ...form, package_lpa: e.target.value })} /></label>
            <label className="label-col">Salary type
              <select className="input" value={form.salary_type} onChange={e => setForm({ ...form, salary_type: e.target.value })}>
                <option value="">Not specified</option><option value="fixed">Fixed</option><option value="variable">Variable</option>
              </select>
            </label>
          </>}
          {['internship', 'internship_full_time'].includes(form.employment_type) && <label className="label-col">Monthly stipend (₹)<input type="number" min="0" step="100" className="input" value={form.monthly_stipend} onChange={e => setForm({ ...form, monthly_stipend: e.target.value })} /></label>}
          <label className="label-col">Attendance code<input className="input" value={form.attendance_code} onChange={e => setForm({ ...form, attendance_code: e.target.value })} required /></label>
          <label className="label-col">Company website<input type="url" className="input" value={form.company_website} onChange={e => setForm({ ...form, company_website: e.target.value })} placeholder="https://company.example" /></label>
          <label className="label-col">Company JD PDF
            <input key={jdInputKey} type="file" accept="application/pdf,.pdf" className="input" onChange={e => setCompanyJdPdf(e.target.files?.[0] ?? null)} />
            <small>PDF only, up to 10 MB.</small>
          </label>
        </div>
        <fieldset className="drive-link-audience">
          <legend>Selection Process</legend>
          <div className="individual-student-grid">
            {SELECTION_ROUNDS.map(round => <label className="individual-student-option" key={round}>
              <input type="checkbox" checked={form.selection_process.includes(round)} onChange={event => setForm({
                ...form,
                selection_process: event.target.checked
                  ? [...form.selection_process, round]
                  : form.selection_process.filter(value => value !== round),
              })} />
              <span>{round}</span>
            </label>)}
          </div>
        </fieldset>
        <label className="label-col mt-1">Eligibility criteria<textarea className="input" value={form.eligibility_criteria} onChange={e => setForm({ ...form, eligibility_criteria: e.target.value })} placeholder="Additional eligibility details" /></label>
        <label className="label-col mt-1">Description / notice<textarea className="input" value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} /></label>
        <label className="label-col mt-1">Job description<textarea className="input" value={form.job_description} onChange={e => setForm({ ...form, job_description: e.target.value })} /></label>
        <label className="label-col mt-1">Additional instructions<textarea className="input" value={form.additional_instructions} onChange={e => setForm({ ...form, additional_instructions: e.target.value })} /></label>
        <label><input type="checkbox" checked={form.no_backlogs_required} onChange={e => setForm({ ...form, no_backlogs_required: e.target.checked })} /> No backlogs required</label>
        <section className="drive-link-audience">
          <h3>Student Notifications</h3>
          <label><input type="checkbox" checked={notifyStudents} onChange={e => setNotifyStudents(e.target.checked)} /> Notify students when publishing this drive</label>
          {notifyStudents && <>
            <label className="label-col">Notify
              <select className="input" value={sendTo} onChange={e => { setSendTo(e.target.value as 'eligible' | 'named_shortlist' | 'individual'); setPublishIndividualIds(new Set()); }}>
                <option value="eligible">All eligible students</option>
                <option value="named_shortlist">Selected students from saved shortlist</option>
                <option value="individual">Selected individual students</option>
              </select>
            </label>
            {sendTo === 'named_shortlist' && <label className="label-col">Saved shortlist
              <select className="input" value={selectedShortlistName} onChange={e => setSelectedShortlistName(e.target.value)}>
                <option value="">Select a shortlist</option>
                {namedShortlists.map(list => (
                  <option
                    key={list.kind === 'general' ? `general-${list.id}` : `legacy-${list.name}-${list.job_role_id}`}
                    value={list.kind === 'general' ? `general:${list.id}` : `legacy:${list.name}`}
                    disabled={list.students.length === 0}
                  >
                    {list.name}{list.kind === 'general' ? '' : ` — ${list.job_title || 'Job role'}`} ({list.students.length})
                  </option>
                ))}
              </select>
            </label>}
            {sendTo === 'individual' && <div className="individual-student-picker">
              <div className="toolbar">
                <input className="input" value={studentListSearch} onChange={e => { setStudentListSearch(e.target.value); setStudentListPage(1); }} placeholder="Search student name" />
                <select className="input" value={departmentFilter} onChange={e => { setDepartmentFilter(e.target.value); setStudentListPage(1); }}><option value="all">All branches</option>{BRANCH_OPTIONS.map(branch => <option key={branch.code} value={branch.code}>{branch.code}</option>)}</select>
                <select className="input" value={yearFilter} onChange={e => { setYearFilter(e.target.value); setStudentListPage(1); }}><option value="all">All graduation years</option>{graduationYears.map(year => <option key={year} value={year}>{year}</option>)}</select>
                <select className="input" value={cgpaFilter} onChange={e => { setCgpaFilter(e.target.value); setStudentListPage(1); }}>
                  <option value="all">All CGPA</option><option value="6">6.0 and above</option><option value="7">7.0 and above</option><option value="7.5">7.5 and above</option><option value="8">8.0 and above</option><option value="8.5">8.5 and above</option><option value="9">9.0 and above</option>
                </select>
              </div>
              <p className="muted-text">Selected: {publishIndividualIds.size} · Showing {visiblePublishStudents.length} of {filteredPublishStudents.length}
                <button type="button" className="btn btn-link" disabled={!filteredPublishStudents.length} onClick={() => setPublishIndividualIds(previous => {
                  const next = new Set(previous);
                  if (allFilteredStudentsSelected) filteredPublishStudents.forEach(student => next.delete(student.id));
                  else filteredPublishStudents.forEach(student => next.add(student.id));
                  return next;
                })}>{allFilteredStudentsSelected ? 'Deselect all filtered' : 'Select all filtered'}</button>
              </p>
              <div className="individual-student-grid">
                {visiblePublishStudents.map(student => <label className="individual-student-option" key={student.id}>
                  <input type="checkbox" checked={publishIndividualIds.has(student.id)} onChange={e => setPublishIndividualIds(previous => {
                    const next = new Set(previous);
                    if (e.target.checked) next.add(student.id); else next.delete(student.id);
                    return next;
                  })} />
                  <span><strong>{student.name}</strong><small>{normalizeDepartment(student.branch) || 'Branch not provided'} · CGPA {student.cgpa ?? '—'} · {student.graduation_year ?? 'Year —'}</small></span>
                </label>)}
              </div>
              <div className="pagination"><button type="button" className="btn btn-primary btn-sm" onClick={() => setStudentListPage(page => Math.max(1, page - 1))} disabled={studentListPage <= 1}>← Previous</button><span className="page-info">Page {studentListPage} of {publishStudentPageCount}</span><button type="button" className="btn btn-primary btn-sm" onClick={() => setStudentListPage(page => Math.min(publishStudentPageCount, page + 1))} disabled={studentListPage >= publishStudentPageCount}>Next →</button></div>
            </div>}
          </>}
        </section>
        {previewOpen && (
          <div className="form-card" role="region" aria-label="Placement drive publish preview" style={{ marginTop: '1rem' }}>
            <h3 className="form-title">Preview before publishing</h3>
            <p><strong>Drive:</strong> {driveTitleForPreview}</p>
            <p><strong>Company / role:</strong> {selectedCompanyForPreview?.name ?? '—'} · {selectedRoleForPreview?.title ?? '—'}</p>
            <p><strong>Date and time:</strong> {form.drive_date} · {form.drive_time || 'Start time not set'}{form.drive_end_time && <> - {form.drive_end_time} IST</>}</p>
            <p><strong>Employment / mode:</strong> {EMPLOYMENT_TYPE_OPTIONS.find(option => option.value === form.employment_type)?.label ?? form.employment_type} · {form.work_mode.replace('_', ' ')}</p>
            <p><strong>Eligibility:</strong> {eligibilitySummary}</p>
            <p><strong>Vacancies:</strong> {form.vacancies}</p>
            <p><strong>Notifications:</strong> {notificationSummary}</p>
            <div className="btn-row">
              <button type="button" className="btn btn-success" onClick={() => void publishDrive()} disabled={publishing}>
                {publishing ? 'Publishing...' : 'Confirm & Publish'}
              </button>
              <button type="button" className="btn btn-secondary" onClick={() => setPreviewOpen(false)} disabled={publishing}>Back to edit</button>
            </div>
          </div>
        )}
        {!previewOpen && <button className="btn btn-primary">Review & Publish</button>}
      </form>
    </div>
    <div className="job-list">
      {drives.map(d => (
        <article className="job-card" key={d.id}>
          <div className="job-card-header">
            <div><h2 className="job-title">{d.title}</h2><p className="job-company">{d.company_name} · {d.job_title} · {d.drive_date}</p></div>
            <span>CGPA {d.minimum_cgpa}+</span>
          </div>
          <p><strong>Employment:</strong> {EMPLOYMENT_TYPE_OPTIONS.find(option => option.value === d.employment_type)?.label ?? d.employment_type} · <strong>Mode:</strong> {d.work_mode.replace('_', ' ')} · <strong>Vacancies:</strong> {d.vacancies}</p>
          {(d.package_lpa != null || d.monthly_stipend != null) && (
            <p><strong>Compensation:</strong>{d.package_lpa != null && <> CTC ₹{d.package_lpa} LPA</>}{d.package_lpa != null && d.monthly_stipend != null && ' · '}{d.monthly_stipend != null && <> Stipend ₹{d.monthly_stipend}/month</>}</p>
          )}
          {d.eligible_branches.length > 0 && <p><strong>Eligible branches:</strong> {d.eligible_branches.join(', ')}</p>}
          {d.selection_process.length > 0 && <p><strong>Rounds:</strong> {d.selection_process.join(' → ')}</p>}
          {d.company_jd_pdf_url && <button type="button" className="btn btn-link" onClick={() => void downloadDriveJd(d.company_jd_pdf_url!, d.title)}>Download company JD PDF</button>}
          <button className="btn btn-primary btn-sm" onClick={() => void showShortlist(d.id)}>View / Edit Shortlist</button>{' '}
          <button className="btn btn-danger btn-sm" onClick={() => void remove(d.id)}>Delete</button>
          {selected === d.id && shortlist && (
            <div className="drive-shortlist-workspace">
              {shortlist.shortlisted?.length > 0 && (
                <section className="form-card" style={{ marginTop: '1rem' }}>
                  <h2 className="form-title">Shortlisted Students ({shortlist.shortlisted.length})</h2>
                  <div className="shortlisted-student-list">
                    {shortlist.shortlisted.map((item: any) => (
                      <button type="button" className="btn btn-link" key={item.profile_id} onClick={() => void viewProfile(item.profile_id)}>{item.student_name}</button>
                    ))}
                  </div>
                </section>
              )}

              <div className="table-wrapper" style={{ marginTop: '1rem' }}>
                <div className="toolbar">
                  <input className="input" value={studentSearch} onChange={e => { setStudentSearch(e.target.value); setStudentPage(1); }} placeholder="Filter students by name" />
                  <select className="input" value={eligibilityFilter} onChange={e => { setEligibilityFilter(e.target.value as 'all' | 'eligible' | 'not_eligible'); setStudentPage(1); }}>
                    <option value="all">All students</option><option value="eligible">Eligible first / eligible only</option><option value="not_eligible">Not eligible only</option>
                  </select>
                </div>
                <p className="muted-text">Showing {visibleStudents.length} of {filteredStudents.length} students. Shortlisted students appear first.</p>
                <table className="table">
                  <thead><tr><th>Student</th><th>CGPA</th><th>Year</th><th>Eligibility</th><th>Registration</th><th>Shortlist</th><th>Actions</th></tr></thead>
                  <tbody>{visibleStudents.map((student: any) => (
                    <tr key={student.profile_id}>
                      <td><button className="btn btn-link" onClick={() => void viewProfile(student.profile_id)}>{student.student_name}</button></td>
                      <td>{student.cgpa ?? 'Not provided'}</td><td>{student.graduation_year ?? 'Not provided'}</td>
                      <td>{student.eligible ? 'Eligible' : student.eligibility_reasons.join(' ')}{student.missed_drive_blocks > 0 && <div>Missed-drive blocks: {student.missed_drive_blocks}</div>}</td>
                      <td>{student.registered ? `${student.registration_status}${student.attended ? ' · Attended' : ''}` : 'Not registered'}</td>
                      <td><button className="btn btn-sm" disabled={!student.eligible && !student.shortlisted} onClick={() => void toggle(d.id, student.profile_id, student.shortlisted)}>{student.shortlisted ? 'Remove' : student.registered ? 'Add to shortlist' : student.eligible ? 'Add' : 'Ineligible'}</button></td>
                      <td>
                        {student.registered && <button className="btn btn-danger btn-sm" onClick={() => void removeRegistration(d.id, student.profile_id)}>Remove registration</button>}
                        {student.missed_drive_blocks > 0 && <div className="form-grid">
                          <input className="input" aria-label={`Reason for missed-drive exception for ${student.student_name}`} placeholder="Reason for exception" value={waiverReasons[student.profile_id] ?? ''} onChange={event => setWaiverReasons({ ...waiverReasons, [student.profile_id]: event.target.value })} />
                          <button type="button" className="btn btn-primary btn-sm" disabled={!waiverReasons[student.profile_id]?.trim()} onClick={() => void approveMissedDriveWaiver(d.id, student.profile_id)}>Approve exception</button>
                        </div>}
                      </td>
                    </tr>
                  ))}</tbody>
                </table>
                <div className="pagination"><button className="btn btn-primary btn-sm" onClick={() => setStudentPage(page => Math.max(1, page - 1))} disabled={studentPage <= 1}>← Previous</button><span className="page-info">Page {studentPage} of {totalStudentPages}</span><button className="btn btn-primary btn-sm" onClick={() => setStudentPage(page => Math.min(totalStudentPages, page + 1))} disabled={studentPage >= totalStudentPages}>Next →</button></div>
              </div>
            </div>
          )}
        </article>
      ))}
    </div>
    {(profileLoading || profile) && <div className="student-profile-modal" role="dialog" aria-modal="true">
      <div className="student-profile-paper">
        <div className="student-profile-modal-header">
          <div><span className="student-profile-kicker">PLACEMENT REVIEW</span><h2>Student Profile</h2></div>
          <button type="button" className="student-profile-close" onClick={() => setProfile(null)}>×</button>
        </div>
        {profileLoading ? <p className="loading-text">Loading profile...</p> : profile && <>
          <div className="student-profile-hero">
            <div className="student-profile-avatar">{(profile.student?.name || 'S').slice(0, 1).toUpperCase()}</div>
            <div><h3>{profile.student?.name || 'Student'}</h3><p>{profile.student?.email}{profile.student?.phone ? ` · ${profile.student.phone}` : ''}</p><p>{profile.degree || 'Degree'} · {normalizeDepartment(profile.branch) || 'Branch'}</p></div>
          </div>
          <div className="student-profile-grid">
            <div><span>Institution</span><strong>{profile.institution || '—'}</strong></div>
            <div><span>CGPA</span><strong>{profile.cgpa ?? '—'}</strong></div>
            <div><span>Graduation</span><strong>{profile.graduation_year ?? '—'}</strong></div>
            <div><span>Backlogs</span><strong>{profile.backlogs_count ?? 0}</strong></div>
          </div>
          <section className="student-profile-section"><h3>Career Goals</h3><p><strong>{profile.dream_job || '—'}</strong> · Expected LPA: {profile.expected_lpa ?? '—'}</p><div className="profile-social-links">{profile.github_url && <a href={profile.github_url} target="_blank" rel="noreferrer">GitHub ↗</a>} {profile.linkedin_url && <a href={profile.linkedin_url} target="_blank" rel="noreferrer">LinkedIn ↗</a>}</div></section>
          <section className="student-profile-section"><h3>Projects</h3>{profile.projects?.length ? profile.projects.map((project, index) => <div key={`${project.title}-${index}`} className="student-profile-entry"><strong>{project.title}</strong><p>{project.description || 'No description provided.'}</p><small>{project.technologies || 'Technologies not provided'}</small>{project.project_url && <a href={project.project_url} target="_blank" rel="noreferrer">Open project link ↗</a>}</div>) : <p className="muted-text">No projects added.</p>}</section>
          <section className="student-profile-section"><h3>Certifications</h3>{profile.certifications?.length ? profile.certifications.map((certification, index) => <div key={`${certification.name}-${index}`} className="student-profile-entry"><strong>{certification.name}</strong><small>{certification.issuer || 'Issuer not provided'}</small></div>) : <p className="muted-text">No certifications uploaded.</p>}</section>
          <section className="student-profile-section"><h3>Resumes</h3>{profile.resume_uploads?.length ? profile.resume_uploads.map(resume => <button type="button" className="student-profile-file" key={resume.id} onClick={() => void previewResume(resume.download_url, resume.original_filename)}>{resume.resume_variant === 'photo' ? 'With photo' : 'Without photo'} · {resume.original_filename}</button>) : <p className="muted-text">No resumes uploaded.</p>}
          {resumePreview && <div className="resume-preview-panel"><div className="resume-preview-header"><strong>{resumePreview.name}</strong><button type="button" className="student-profile-close" onClick={() => { window.URL.revokeObjectURL(resumePreview.url); setResumePreview(null); }}>×</button></div><iframe className="resume-preview-frame" src={resumePreview.url} title="Student resume preview" /></div>}
          </section>
        </>}
      </div>
    </div>}
  </div>;
}
