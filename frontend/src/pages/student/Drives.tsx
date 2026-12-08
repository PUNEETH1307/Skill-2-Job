import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../../services/api';

interface Drive {
  id: number; company_name: string; job_title: string; title: string; description: string;
  job_description: string; package_lpa: number | null; location: string; eligibility_criteria: string;
  minimum_cgpa: number; allowed_graduation_years: number[]; no_backlogs_required: boolean;
  registration_deadline: string | null; drive_date: string; drive_time: string; drive_end_time: string | null; blocked: boolean;
  eligible: boolean; eligibility_reasons: string[]; deadline_passed: boolean; drive_ended: boolean; registration: { status: string; attended: boolean } | null;
}

export default function Drives() {
  const [drives, setDrives] = useState<Drive[]>([]);
  const [blocks, setBlocks] = useState(0);
  const [codes, setCodes] = useState<Record<number, string>>({});
  const [error, setError] = useState('');

  const load = async () => {
    try { const response = await api.get('/placements/drives'); setDrives(response.data.drives ?? []); setBlocks(response.data.missed_drive_blocks ?? 0); }
    catch (err: any) { setError(err.response?.data?.error?.message ?? 'Unable to load drives.'); }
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
      <p>{drive.description}</p><p><strong>Location:</strong> {drive.location || 'To be announced'} · <strong>Time:</strong> {drive.drive_time || 'To be announced'} · <strong>Attendance closes:</strong> {drive.drive_end_time ? `${drive.drive_end_time} IST` : 'end of drive date (IST)'} · <strong>Package:</strong> {drive.package_lpa ? `₹${drive.package_lpa} LPA` : 'As per company'}</p>
      <p><strong>Eligibility:</strong> CGPA {drive.minimum_cgpa}+{drive.no_backlogs_required ? ', no backlogs' : ''}{drive.allowed_graduation_years.length ? `, graduating ${drive.allowed_graduation_years.join(', ')}` : ''}. {drive.eligibility_criteria}</p>
      {!drive.registration && <button className="btn btn-primary" disabled={drive.blocked || !drive.eligible || drive.deadline_passed || drive.drive_ended} onClick={() => void register(drive.id)}>{!drive.eligible ? 'Not Eligible' : drive.drive_ended ? 'Drive Ended' : drive.deadline_passed ? 'Registration Closed' : drive.blocked ? 'Registration Blocked' : 'Register for Drive'}</button>}
      {!drive.eligible && <div className="alert alert-warning"><strong>Why you are not eligible:</strong><ul>{drive.eligibility_reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul></div>}
      {drive.deadline_passed && !drive.registration && <div className="alert alert-warning">Registration closed because the deadline has passed.</div>}
      {drive.registration?.status === 'missed' && <div className="alert alert-error">Attendance was not verified before this drive ended. The missed-drive restriction applies to your next drive(s).</div>}
      {drive.registration && drive.registration.status !== 'missed' && <div className="alert alert-success">Status: {drive.registration.status}{drive.registration.attended ? ' · Attendance verified' : ''}</div>}
      {drive.registration?.status === 'registered' && !drive.registration.attended && !drive.drive_ended && <div className="form-grid"><input className="input" placeholder="Enter attendance code" value={codes[drive.id] ?? ''} onChange={(event) => setCodes({ ...codes, [drive.id]: event.target.value })} /><button className="btn btn-success" onClick={() => void attend(drive.id)}>Mark Attendance</button></div>}
    </article>)}{!drives.length && <p className="empty-text">No active placement drives.</p>}</div>
  </div>;
}
