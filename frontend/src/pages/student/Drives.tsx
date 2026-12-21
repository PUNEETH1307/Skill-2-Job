import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../../services/api';

interface Drive {
  id: number; company_name: string; job_title: string; title: string; description: string;
  job_description: string; package_lpa: number | null; location: string; eligibility_criteria: string;
  minimum_cgpa: number; allowed_graduation_years: number[]; no_backlogs_required: boolean;
  registration_deadline: string | null; drive_date: string; drive_time: string; drive_end_time: string | null; blocked: boolean;
  eligible_branches: string[]; employment_type: string; monthly_stipend: number | null;
  salary_type: string | null; work_mode: string; vacancies: number; selection_process: string[];
  company_jd_pdf_url: string | null; company_website: string | null; additional_instructions: string | null;
  drive_link: string | null;
  eligible: boolean; eligibility_reasons: string[]; deadline_passed: boolean; drive_ended: boolean; registration: { status: string; attended: boolean } | null;
}

const EMPLOYMENT_TYPE_LABELS: Record<string, string> = {
  full_time: 'Full-time',
  internship: 'Internship',
  internship_full_time: 'Internship + Full-time',
  contract: 'Contract',
};

export default function Drives() {
  const [drives, setDrives] = useState<Drive[]>([]);
  const [blocks, setBlocks] = useState(0);
  const [codes, setCodes] = useState<Record<number, string>>({});
  const [error, setError] = useState('');

  const load = async () => {
    try { const response = await api.get('/placements/drives'); setDrives(response.data.drives ?? []); setBlocks(response.data.missed_drive_blocks ?? 0); }
    catch (err: any) { setError(err.response?.data?.error?.message ?? 'Unable to load drives.'); }
  };
  const downloadDriveJd = async (drive: Drive) => {
    if (!drive.company_jd_pdf_url) return;
    try {
      const response = await api.get(drive.company_jd_pdf_url, { responseType: 'blob' });
      const objectUrl = window.URL.createObjectURL(response.data);
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = `${drive.title}-JD.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => window.URL.revokeObjectURL(objectUrl), 1000);
    } catch (err: any) {
      setError(err.response?.data?.error?.message ?? 'Unable to download the company JD.');
    }
  };
  useEffect(() => {
    void load();
    const refreshInterval = window.setInterval(() => { void load(); }, 60_000);
    return () => window.clearInterval(refreshInterval);
  }, []);

  const register = async (id: number) => {
    try { await api.post(`/placements/drives/${id}/register`); await load(); }
    catch (err: any) { setError(err.response?.data?.error?.message ?? 'Registration failed.'); }
  };
  const attend = async (id: number) => {
    try { await api.post(`/placements/drives/${id}/attend`, { attendance_code: codes[id] ?? '' }); await load(); }
    catch (err: any) { setError(err.response?.data?.error?.message ?? 'Attendance could not be marked.'); }
  };

  return <div className="page-container-wide">
    <div className="page-header"><div><h1 className="page-title">Placement Drives</h1><p className="text-muted">Register before the deadline and enter the code on the drive day.</p></div><Link to="/student/dashboard" className="back-link">Back to Dashboard</Link></div>
    {blocks > 0 && <div className="alert alert-error"><strong>Placement policy restriction:</strong> you registered for an eligible drive but did not verify attendance. You are not allowed to register for the next {blocks} placement drive(s). This restriction does not apply after you are placed.</div>}
    {error && <div className="alert alert-error">{error}</div>}
    <div className="job-list">{drives.map((drive) => <article className="job-card" key={drive.id}>
      <div className="job-card-header"><div><h2 className="job-title">{drive.title}</h2><p className="job-company">{drive.company_name} · {drive.job_title}</p></div><span className="score-badge">{drive.drive_date}</span></div>
      {drive.description && <p>{drive.description}</p>}
      <p><strong>Employment:</strong> {EMPLOYMENT_TYPE_LABELS[drive.employment_type] ?? drive.employment_type} · <strong>Mode:</strong> {drive.work_mode.replace('_', ' ')} · <strong>Vacancies:</strong> {drive.vacancies}</p>
      <p><strong>Location:</strong> {drive.location || 'To be announced'} · <strong>Time:</strong> {drive.drive_time || 'To be announced'} · <strong>Attendance closes:</strong> {drive.drive_end_time ? `${drive.drive_end_time} IST` : 'end of drive date (IST)'}</p>
      <p><strong>Compensation:</strong> {drive.package_lpa != null ? `CTC ₹${drive.package_lpa} LPA${drive.salary_type ? ` (${drive.salary_type})` : ''}` : ''}{drive.package_lpa != null && drive.monthly_stipend != null ? ' · ' : ''}{drive.monthly_stipend != null ? `Stipend ₹${drive.monthly_stipend}/month` : ''}{drive.package_lpa == null && drive.monthly_stipend == null ? 'As per company' : ''}</p>
      <p><strong>Eligibility:</strong> CGPA {drive.minimum_cgpa}+{drive.no_backlogs_required ? ', no backlogs' : ''}{drive.allowed_graduation_years.length ? `, graduating ${drive.allowed_graduation_years.join(', ')}` : ''}{drive.eligible_branches.length ? `, branches ${drive.eligible_branches.join(', ')}` : ', all branches'}. {drive.eligibility_criteria}</p>
      {drive.selection_process.length > 0 && <p><strong>Selection process:</strong> {drive.selection_process.join(' → ')}</p>}
      {drive.job_description && <p><strong>Job description:</strong> {drive.job_description}</p>}
      {drive.additional_instructions && <p><strong>Additional instructions:</strong> {drive.additional_instructions}</p>}
      {drive.company_website && <p><a href={drive.company_website} target="_blank" rel="noreferrer">Company website ↗</a></p>}
      {drive.company_jd_pdf_url && <button type="button" className="btn btn-link" onClick={() => void downloadDriveJd(drive)}>Download company JD PDF</button>}
      {drive.drive_link && <p><strong>Drive link:</strong> <a href={drive.drive_link} target="_blank" rel="noreferrer">Open meeting link ↗</a></p>}
      {!drive.registration && <button className="btn btn-primary" disabled={drive.blocked || !drive.eligible || drive.deadline_passed || drive.drive_ended} onClick={() => void register(drive.id)}>{!drive.eligible ? 'Not Eligible' : drive.drive_ended ? 'Drive Ended' : drive.deadline_passed ? 'Registration Closed' : drive.blocked ? 'Registration Blocked' : 'Register for Drive'}</button>}
      {!drive.eligible && <div className="alert alert-warning"><strong>Why you are not eligible:</strong><ul>{drive.eligibility_reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul></div>}
      {drive.deadline_passed && !drive.registration && <div className="alert alert-warning">Registration closed because the deadline has passed.</div>}
      {drive.registration?.status === 'missed' && <div className="alert alert-error">Attendance was not verified before this drive ended. The missed-drive restriction applies to your next drive(s).</div>}
      {drive.registration && drive.registration.status !== 'missed' && <div className="alert alert-success">Status: {drive.registration.status}{drive.registration.attended ? ' · Attendance verified' : ''}</div>}
      {drive.registration?.status === 'registered' && !drive.registration.attended && !drive.drive_ended && <div className="form-grid"><input className="input" placeholder="Enter attendance code" value={codes[drive.id] ?? ''} onChange={(event) => setCodes({ ...codes, [drive.id]: event.target.value })} /><button className="btn btn-success" onClick={() => void attend(drive.id)}>Mark Attendance</button></div>}
    </article>)}{!drives.length && <p className="empty-text">No active placement drives.</p>}</div>
  </div>;
}
