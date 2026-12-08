import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../../services/api';
import { BRANCH_OPTIONS, normalizeBranchCode } from '../../utils/branches';

interface Company { id: number; name: string; }
interface Role { id: number; title: string; company_id: number; }
interface Drive { id: number; title: string; company_name: string; job_title: string; drive_date: string; drive_end_time?: string | null; status: string; minimum_cgpa: number; drive_link?: string | null; }
interface StudentOption {
  id: number;
  name: string;
  branch?: string | null;
  cgpa?: number | null;
  graduation_year?: number | null;
}
interface NamedShortlist {
  name: string;
  job_role_id: number;
  job_title: string | null;
  students: StudentOption[];
}

const normalizeDepartment = normalizeBranchCode;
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
  const [form, setForm] = useState({ company_id: '', job_role_id: '', title: '', description: '', job_description: '', package_lpa: '', location: '', eligibility_criteria: '', minimum_cgpa: '8', years: '2027', no_backlogs_required: true, registration_deadline: '', drive_date: '', drive_time: '', drive_end_time: '', attendance_code: '', drive_link: '' });
  const [sendTo, setSendTo] = useState<'all_students' | 'named_shortlist' | 'individual'>('all_students');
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
      const matchesCgpa = cgpaFilter === 'all'
        || (cgpa != null && cgpaFilter === '8plus' && cgpa >= 8)
        || (cgpa != null && cgpaFilter === '7to8' && cgpa >= 7 && cgpa < 8)
        || (cgpa != null && cgpaFilter === 'below7' && cgpa < 7);
      return matchesSearch && matchesDepartment && matchesYear && matchesCgpa;
    });
  }, [allStudents, studentListSearch, departmentFilter, yearFilter, cgpaFilter]);
  const publishStudentPageCount = Math.max(1, Math.ceil(filteredPublishStudents.length / studentsPerPage));
  const visiblePublishStudents = filteredPublishStudents.slice((studentListPage - 1) * studentsPerPage, studentListPage * studentsPerPage);
  const graduationYears = useMemo(() => Array.from(new Set(allStudents.map(student => student.graduation_year).filter((year): year is number => year != null))).sort((a, b) => b - a), [allStudents]);
  const load = async () => { try { const [c, r, d] = await Promise.all([api.get('/admin/companies'), api.get('/admin/jobs'), api.get('/placements/drive-management')]); setCompanies(c.data); setRoles(r.data); setDrives(d.data); } catch (err: any) { setError(err.response?.data?.error?.message ?? 'Unable to load drives.'); } };
  useEffect(() => { void load(); }, []);
  useEffect(() => {
    let cancelled = false;
    const loadStudentOptions = async () => {
      try {
        const [studentsResponse, shortlistsResponse] = await Promise.all([
          api.get('/admin/students'),
          api.get('/admin/shortlists'),
        ]);
        if (cancelled) return;
        setAllStudents(Array.isArray(studentsResponse.data.users) ? studentsResponse.data.users : []);
        setNamedShortlists(Array.isArray(shortlistsResponse.data) ? shortlistsResponse.data : []);
      } catch (err: any) {
        if (!cancelled) setError(err.response?.data?.error?.message ?? 'Unable to load students.');
      }
    };
    void loadStudentOptions();
    return () => { cancelled = true; };
  }, []);
  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (form.drive_link && sendTo === 'named_shortlist' && !selectedShortlistName) { setError('Select a saved shortlist.'); return; }
    if (form.drive_link && sendTo === 'individual' && publishIndividualIds.size === 0) { setError('Select at least one individual student.'); return; }
    try {
      await api.post('/placements/drive-management', {
        ...form,
        company_id: Number(form.company_id),
        job_role_id: Number(form.job_role_id),
        package_lpa: form.package_lpa ? Number(form.package_lpa) : null,
        minimum_cgpa: Number(form.minimum_cgpa),
        allowed_graduation_years: form.years.split(',').map(Number).filter(Boolean),
        send_to: form.drive_link ? sendTo : null,
        shortlist_name: sendTo === 'named_shortlist' ? selectedShortlistName : null,
        target_profile_ids: sendTo === 'individual' ? Array.from(publishIndividualIds) : [],
      });
      setForm({ ...form, title: '', description: '', job_description: '', package_lpa: '', location: '', eligibility_criteria: '', registration_deadline: '', drive_date: '', drive_time: '', drive_end_time: '', attendance_code: '', drive_link: '' });
      setSendTo('all_students');
      setSelectedShortlistName('');
      setPublishIndividualIds(new Set());
      await load();
    } catch (err: any) {
      setError(err.response?.data?.error?.message ?? 'Unable to create drive.');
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
  const remove = async (id: number) => { await api.delete(`/placements/drive-management/${id}`); await load(); if (selected === id) setSelected(null); };
  return <div className="page-container-wide"><div className="page-header"><h1 className="page-title">Placement Drives</h1><Link to="/admin/dashboard" className="back-link">Back to Dashboard</Link></div>{error && <div className="alert alert-error">{error}</div>}
    <div className="form-card"><h2 className="form-title">Create Placement Drive</h2><form onSubmit={submit}><div className="form-grid">
      <label className="label-col">Company<select className="input" value={form.company_id} onChange={e => setForm({ ...form, company_id: e.target.value, job_role_id: '' })} required><option value="">Select company</option>{companies.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      <label className="label-col">Job Role<select className="input" value={form.job_role_id} onChange={e => setForm({ ...form, job_role_id: e.target.value })} required><option value="">Select role</option>{roles.filter(r => !form.company_id || r.company_id === Number(form.company_id)).map(r => <option key={r.id} value={r.id}>{r.title}</option>)}</select></label>
      <label className="label-col">Drive title<input className="input" value={form.title} onChange={e => setForm({ ...form, title: e.target.value })} placeholder="Aven Hospitality - Registered Students List" required /></label>
      <label className="label-col">Drive date<input type="date" className="input" value={form.drive_date} onChange={e => setForm({ ...form, drive_date: e.target.value })} required /></label><label className="label-col">Registration deadline<input type="datetime-local" className="input" value={form.registration_deadline} onChange={e => setForm({ ...form, registration_deadline: e.target.value })} /></label>
      <label className="label-col">Drive start time (IST)<input className="input" value={form.drive_time} onChange={e => setForm({ ...form, drive_time: e.target.value })} /></label><label className="label-col">Drive end time (IST)<input type="time" className="input" value={form.drive_end_time} onChange={e => setForm({ ...form, drive_end_time: e.target.value })} required /></label><label className="label-col">Location<input className="input" value={form.location} onChange={e => setForm({ ...form, location: e.target.value })} /></label>
      <label className="label-col">Minimum CGPA<input type="number" step="0.1" className="input" value={form.minimum_cgpa} onChange={e => setForm({ ...form, minimum_cgpa: e.target.value })} /></label><label className="label-col">Passed-out years<input className="input" value={form.years} onChange={e => setForm({ ...form, years: e.target.value })} placeholder="2027, 2028" /></label>
      <label className="label-col">Package (LPA)<input type="number" step="0.1" className="input" value={form.package_lpa} onChange={e => setForm({ ...form, package_lpa: e.target.value })} /></label><label className="label-col">Attendance code<input className="input" value={form.attendance_code} onChange={e => setForm({ ...form, attendance_code: e.target.value })} required /></label><label className="label-col">Drive / Meeting Link<input type="url" className="input" value={form.drive_link} onChange={e => setForm({ ...form, drive_link: e.target.value })} placeholder="https://meet.google.com/..." /></label>
    </div>
    <section className="drive-link-audience">
        <h3>Send Drive Link To</h3>
        <label className="label-col">
          Send to
          <select className="input" value={sendTo} onChange={e => { setSendTo(e.target.value as 'all_students' | 'named_shortlist' | 'individual'); setPublishIndividualIds(new Set()); }}>
            <option value="all_students">All students</option>
            <option value="named_shortlist">Select from saved shortlist</option>
            <option value="individual">Select individual students</option>
          </select>
        </label>
        {sendTo === 'named_shortlist' && (
          <label className="label-col">
            Saved shortlist
            <select className="input" value={selectedShortlistName} onChange={e => setSelectedShortlistName(e.target.value)}>
              <option value="">Select a shortlist</option>
              {namedShortlists.map(list => <option key={`${list.name}-${list.job_role_id}`} value={list.name}>{list.name} — {list.job_title || 'Job role'} ({list.students.length})</option>)}
            </select>
          </label>
        )}
        {sendTo === 'individual' && (
          <div className="individual-student-picker">
            <div className="toolbar">
              <input className="input" value={studentListSearch} onChange={e => { setStudentListSearch(e.target.value); setStudentListPage(1); }} placeholder="Search student name" />
              <select className="input" value={departmentFilter} onChange={e => { setDepartmentFilter(e.target.value); setStudentListPage(1); }}><option value="all">All branches</option>{BRANCH_OPTIONS.map(branch => <option key={branch.code} value={branch.code}>{branch.code}</option>)}</select>
              <select className="input" value={yearFilter} onChange={e => { setYearFilter(e.target.value); setStudentListPage(1); }}><option value="all">All graduation years</option>{graduationYears.map(year => <option key={year} value={year}>{year}</option>)}</select>
              <select className="input" value={cgpaFilter} onChange={e => { setCgpaFilter(e.target.value); setStudentListPage(1); }}><option value="all">All CGPA ranges</option><option value="8plus">8.0 and above</option><option value="7to8">7.0 to below 8.0</option><option value="below7">Below 7.0</option></select>
            </div>
            <p className="muted-text">Selected: {publishIndividualIds.size} · Showing {visiblePublishStudents.length} of {filteredPublishStudents.length}</p>
            <div className="individual-student-grid">
              {visiblePublishStudents.map(student => (
                <label className="individual-student-option" key={student.id}>
                  <input type="checkbox" checked={publishIndividualIds.has(student.id)} onChange={e => setPublishIndividualIds(previous => { const next = new Set(previous); if (e.target.checked) next.add(student.id); else next.delete(student.id); return next; })} />
                  <span><strong>{student.name}</strong><small>{normalizeDepartment(student.branch) || 'Branch not provided'} · CGPA {student.cgpa ?? '—'} · {student.graduation_year ?? 'Year —'}</small></span>
                </label>
              ))}
            </div>
            <div className="pagination"><button type="button" className="btn btn-primary btn-sm" onClick={() => setStudentListPage(page => Math.max(1, page - 1))} disabled={studentListPage <= 1}>← Previous</button><span className="page-info">Page {studentListPage} of {publishStudentPageCount}</span><button type="button" className="btn btn-primary btn-sm" onClick={() => setStudentListPage(page => Math.min(publishStudentPageCount, page + 1))} disabled={studentListPage >= publishStudentPageCount}>Next →</button></div>
          </div>
        )}
    </section>
    <label className="label-col mt-1">Eligibility criteria<textarea className="input" value={form.eligibility_criteria} onChange={e => setForm({ ...form, eligibility_criteria: e.target.value })} placeholder="Minimum 8.0 CGPA with no backlogs" /></label><label className="label-col mt-1">Description / notice<textarea className="input" value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} /></label><label className="label-col mt-1">Job description<textarea className="input" value={form.job_description} onChange={e => setForm({ ...form, job_description: e.target.value })} /></label><label><input type="checkbox" checked={form.no_backlogs_required} onChange={e => setForm({ ...form, no_backlogs_required: e.target.checked })} /> No backlogs required</label><br /><button className="btn btn-primary">Publish Drive</button></form></div>
    <div className="job-list">
      {drives.map(d => (
        <article className="job-card" key={d.id}>
          <div className="job-card-header">
            <div><h2 className="job-title">{d.title}</h2><p className="job-company">{d.company_name} · {d.job_title} · {d.drive_date}</p></div>
            <span>CGPA {d.minimum_cgpa}+</span>
          </div>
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
