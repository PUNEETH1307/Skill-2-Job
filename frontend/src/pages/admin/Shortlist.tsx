import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import api from '../../services/api';
import { BRANCH_OPTIONS, normalizeBranchCode } from '../../utils/branches';

interface Candidate {
  profile_id: number;
  name: string;
  cgpa: number | null;
  branch?: string | null;
  graduation_year?: number | null;
  skills: string[];
}

interface NamedShortlist {
  id: number;
  name: string;
  students: Array<{
    profile_id: number;
    name: string;
    branch?: string | null;
    cgpa: number | null;
    graduation_year?: number | null;
    skills?: string[];
    status: string;
  }>;
}

interface StudentProfileView {
  student: { name: string; email: string; phone?: string | null } | null;
  institution?: string | null;
  degree?: string | null;
  branch?: string | null;
  cgpa?: number | null;
  graduation_year?: number | null;
  backlogs_count?: number;
  dream_job?: string | null;
  expected_lpa?: number | null;
  github_url?: string | null;
  linkedin_url?: string | null;
  skills_json?: string | string[] | null;
  projects: Array<{ title: string; description?: string; technologies?: string; project_url?: string }>;
  certifications: Array<{ name: string; issuer?: string; issue_date?: string; certificate_url?: string | null; certificate_original_filename?: string | null }>;
  resume_uploads: Array<{ id: number; original_filename: string; resume_variant: string; source: string; download_url: string }>;
}

export default function Shortlist() {
  const { logout } = useAuth();
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [shortlistName, setShortlistName] = useState('');
  const [nameDialogOpen, setNameDialogOpen] = useState(false);
  const [savedShortlists, setSavedShortlists] = useState<NamedShortlist[]>([]);
  const [selectedSavedShortlist, setSelectedSavedShortlist] = useState<NamedShortlist | null>(null);
  const [savedLoading, setSavedLoading] = useState(false);
  const [memberSearch, setMemberSearch] = useState('');
  const [memberSaving, setMemberSaving] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [saving, setSaving] = useState(false);
  const [profile, setProfile] = useState<StudentProfileView | null>(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [candidateFilter, setCandidateFilter] = useState('');
  const [candidateBranchFilter, setCandidateBranchFilter] = useState('all');
  const [candidateYearFilter, setCandidateYearFilter] = useState('all');
  const [candidateCgpaFilter, setCandidateCgpaFilter] = useState('all');
  const [candidatePage, setCandidatePage] = useState(1);
  const [resumePreview, setResumePreview] = useState<{ url: string; name: string } | null>(null);
  const candidatesPerPage = 50;

  const filteredCandidates = useMemo(() => {
    const query = candidateFilter.trim().toLowerCase();
    return candidates.filter((candidate) =>
      (candidateBranchFilter === 'all' || normalizeBranchCode(candidate.branch) === candidateBranchFilter)
      && (candidateYearFilter === 'all' || String(candidate.graduation_year) === candidateYearFilter)
      && (
        candidateCgpaFilter === 'all'
        || (candidateCgpaFilter === '8plus' && candidate.cgpa != null && candidate.cgpa >= 8)
        || (candidateCgpaFilter === '7to8' && candidate.cgpa != null && candidate.cgpa >= 7 && candidate.cgpa < 8)
        || (candidateCgpaFilter === 'below7' && candidate.cgpa != null && candidate.cgpa < 7)
      )
      && (!query || [
        candidate.name,
        candidate.cgpa?.toFixed(2) ?? '',
        candidate.branch ?? '',
        String(candidate.graduation_year ?? ''),
        ...candidate.skills,
      ]
        .some((value) => value.toLowerCase().includes(query)))
    );
  }, [candidates, candidateFilter, candidateBranchFilter, candidateYearFilter, candidateCgpaFilter]);
  const candidateYears = useMemo(
    () => Array.from(new Set(candidates.map(candidate => candidate.graduation_year).filter((year): year is number => year != null))).sort((a, b) => b - a),
    [candidates]
  );
  const candidatePageCount = Math.max(1, Math.ceil(filteredCandidates.length / candidatesPerPage));
  const visibleCandidates = filteredCandidates.slice(
    (candidatePage - 1) * candidatesPerPage,
    candidatePage * candidatesPerPage
  );
  const memberCandidates = useMemo(() => {
    const query = memberSearch.trim().toLowerCase();
    const existingIds = new Set(selectedSavedShortlist?.students.map(student => student.profile_id) ?? []);
    return candidates.filter(candidate =>
      !existingIds.has(candidate.profile_id)
      && (!query || `${candidate.name} ${candidate.branch ?? ''} ${candidate.skills.join(' ')}`.toLowerCase().includes(query))
    ).slice(0, 20);
  }, [candidates, memberSearch, selectedSavedShortlist]);

  useEffect(() => {
    setCandidatePage(1);
  }, [candidateFilter, candidateBranchFilter, candidateYearFilter, candidateCgpaFilter, candidates.length]);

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

  useEffect(() => {
    if (!profile) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setProfile(null);
    };
    document.addEventListener('keydown', closeOnEscape);
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', closeOnEscape);
      document.body.style.overflow = '';
    };
  }, [profile]);

  const fetchSavedShortlists = async () => {
    setSavedLoading(true);
    try {
      const response = await api.get('/admin/student-shortlists');
      setSavedShortlists(Array.isArray(response.data) ? response.data : []);
    } catch {
      setError('Failed to load saved shortlists. Please refresh and try again.');
    } finally {
      setSavedLoading(false);
    }
  };

  useEffect(() => {
    const loadCandidates = async () => {
      setLoading(true);
      try {
        const response = await api.get('/admin/students');
        const users = Array.isArray(response.data.users) ? response.data.users : [];
        setCandidates(users.map((student: {
          id: number;
          name: string;
          cgpa: number | null;
          branch?: string | null;
          graduation_year?: number | null;
          skills?: string[];
        }) => ({
          profile_id: student.id,
          name: student.name,
          cgpa: student.cgpa,
          branch: student.branch,
          graduation_year: student.graduation_year,
          skills: Array.isArray(student.skills) ? student.skills : [],
        })));
      } catch {
        setError('Failed to load students. Please refresh and try again.');
      } finally {
        setLoading(false);
      }
    };
    void loadCandidates();
    void fetchSavedShortlists();
  }, []);

  const toggleCandidate = (profileId: number) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(profileId)) {
        next.delete(profileId);
      } else {
        next.add(profileId);
      }
      return next;
    });
  };

  const toggleAll = () => {
    const visibleIds = visibleCandidates.map((candidate) => candidate.profile_id);
    if (visibleIds.length > 0 && visibleIds.every((id) => selected.has(id))) {
      setSelected((previous) => {
        const next = new Set(previous);
        visibleIds.forEach((id) => next.delete(id));
        return next;
      });
    } else {
      setSelected((previous) => {
        const next = new Set(previous);
        visibleIds.forEach((id) => next.add(id));
        return next;
      });
    }
  };

  const markShortlisted = () => {
    if (selected.size === 0) {
      setError('Select at least one candidate.');
      return;
    }
    setError('');
    setShortlistName('');
    setNameDialogOpen(true);
  };

  const saveShortlist = async () => {
    const name = shortlistName.trim();
    if (!name) {
      setError('Enter a name for this shortlist.');
      return;
    }
    setSaving(true);
    setError('');
    setMessage('');
    try {
      const response = await api.post('/admin/student-shortlists', {
        name,
        profile_ids: Array.from(selected),
      });
      setMessage(`${response.data.students.length} student(s) saved in "${response.data.name}".`);
      setSelected(new Set());
      setShortlistName('');
      setNameDialogOpen(false);
      await fetchSavedShortlists();
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { error?: { message?: string } } } })
          ?.response?.data?.error?.message || 'Failed to save this shortlist.';
      setError(msg);
    } finally {
      setSaving(false);
    }
  };

  const updateSavedShortlist = async (shortlist: NamedShortlist, profileIds: number[]) => {
    setMemberSaving(true);
    setError('');
    try {
      const response = await api.put(`/admin/student-shortlists/${shortlist.id}`, { profile_ids: profileIds });
      setSavedShortlists(previous => previous.map(item => item.id === shortlist.id ? response.data : item));
      setSelectedSavedShortlist(response.data);
      setMessage(`"${shortlist.name}" updated.`);
    } catch (err: unknown) {
      setError((err as { response?: { data?: { error?: { message?: string } } } })
        ?.response?.data?.error?.message || 'Failed to update this shortlist.');
    } finally {
      setMemberSaving(false);
    }
  };

  const deleteSavedShortlist = async (shortlist: NamedShortlist) => {
    if (!window.confirm(`Delete the shortlist "${shortlist.name}"?`)) return;
    setError('');
    try {
      await api.delete(`/admin/student-shortlists/${shortlist.id}`);
      setSavedShortlists(previous => previous.filter(item => item.id !== shortlist.id));
      setSelectedSavedShortlist(null);
      setMessage(`"${shortlist.name}" deleted.`);
    } catch (err: unknown) {
      setError((err as { response?: { data?: { error?: { message?: string } } } })
        ?.response?.data?.error?.message || 'Failed to delete this shortlist.');
    }
  };

  const viewProfile = async (profileId: number) => {
    setProfileLoading(true);
    setError('');
    try {
      const res = await api.get(`/admin/students/${profileId}/profile`);
      setProfile(res.data);
    } catch {
      setError('Failed to load student profile.');
    } finally {
      setProfileLoading(false);
    }
  };

  return (
    <div className="page-container-wide">
      <div className="page-header">
        <h1 className="page-title">Candidate Shortlisting</h1>
        <div className="page-header-actions">
          <Link to="/admin/dashboard" className="back-link">
            ← Dashboard
          </Link>
          <button onClick={logout} className="dash-logout-btn">
            Logout
          </button>
        </div>
      </div>

      <div className="form-card">
        <h2 className="form-title">Select students to build a reusable shortlist</h2>
        <p className="muted-text">All active students with profiles are shown. Select students, then save them under a name for use in placement drives.</p>
      </div>

      {error && <p className="error-text">{error}</p>}
      {message && <p className="success-text">{message}</p>}

      {/* Candidate List */}
      {loading ? <p className="loading-text"><span className="spinner" /> Loading students...</p> : candidates.length > 0 ? (
        <>
          <div className="shortlist-bar">
            <p className="shortlist-count">
              {filteredCandidates.length} of {candidates.length} student(s) · {selected.size} selected
            </p>
            <button
              onClick={markShortlisted}
              className="btn btn-success"
              disabled={saving || selected.size === 0}
            >
              Save Shortlist ({selected.size})
            </button>
          </div>
          <div className="shortlist-filters">
            <label className="label" htmlFor="candidate-filter">
              Search candidates
              <input
                id="candidate-filter"
                className="input"
                value={candidateFilter}
                onChange={(event) => setCandidateFilter(event.target.value)}
                placeholder="Search name or skill..."
              />
            </label>
            <label className="label">Branch
              <select className="input" value={candidateBranchFilter} onChange={(event) => setCandidateBranchFilter(event.target.value)}>
                <option value="all">All branches</option>
                {BRANCH_OPTIONS.map((branch) => <option key={branch.code} value={branch.code}>{branch.code}</option>)}
              </select>
            </label>
            <label className="label">Graduation year
              <select className="input" value={candidateYearFilter} onChange={(event) => setCandidateYearFilter(event.target.value)}>
                <option value="all">All years</option>
                {candidateYears.map((year) => <option key={year} value={year}>{year}</option>)}
              </select>
            </label>
            <label className="label">CGPA
              <select className="input" value={candidateCgpaFilter} onChange={(event) => setCandidateCgpaFilter(event.target.value)}>
                <option value="all">Any CGPA</option>
                <option value="8plus">8.0 and above</option>
                <option value="7to8">7.0 to below 8.0</option>
                <option value="below7">Below 7.0</option>
              </select>
            </label>
          </div>
          <div className="table-wrapper">
            <table className="table">
              <thead>
                <tr>
                  <th>
                    <input
                      type="checkbox"
                      checked={visibleCandidates.length > 0 && visibleCandidates.every((candidate) => selected.has(candidate.profile_id))}
                      onChange={toggleAll}
                    />
                  </th>
                  <th>Name</th>
                  <th>Branch</th>
                  <th>CGPA</th>
                  <th>Skills</th>
                  <th>Graduation Year</th>
                  <th>Profile</th>
                </tr>
              </thead>
              <tbody>
                {visibleCandidates.map((c) => (
                  <tr key={c.profile_id}>
                    <td>
                      <input
                        type="checkbox"
                        checked={selected.has(c.profile_id)}
                        onChange={() => toggleCandidate(c.profile_id)}
                      />
                    </td>
                    <td>{c.name}</td>
                    <td>{normalizeBranchCode(c.branch) || '—'}</td>
                    <td>{c.cgpa?.toFixed(2) ?? '—'}</td>
                    <td>{c.skills.join(', ') || '—'}</td>
                    <td>{c.graduation_year ?? '—'}</td>
                    <td>
                      <button type="button" className="btn btn-sm btn-secondary"
                        onClick={() => viewProfile(c.profile_id)}>
                        View Profile
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {candidatePageCount > 1 && (
            <div className="shortlist-pagination">
              <button
                type="button"
                className="btn btn-sm btn-secondary"
                disabled={candidatePage === 1}
                onClick={() => setCandidatePage((page) => page - 1)}
              >
                ← Previous
              </button>
              <span>Page {candidatePage} of {candidatePageCount}</span>
              <button
                type="button"
                className="btn btn-sm btn-secondary"
                disabled={candidatePage === candidatePageCount}
                onClick={() => setCandidatePage((page) => page + 1)}
              >
                Next →
              </button>
            </div>
          )}
        </>
      ) : <p className="empty-text">No active student profiles found.</p>}

      {nameDialogOpen && (
        <div className="student-profile-modal" role="dialog" aria-modal="true" aria-labelledby="shortlist-name-title">
          <div className="student-profile-paper">
            <div className="student-profile-modal-header">
              <div>
                <span className="student-profile-kicker">SAVE STUDENT LIST</span>
                <h2 id="shortlist-name-title">Name this shortlist</h2>
              </div>
              <button type="button" className="student-profile-close" aria-label="Close" onClick={() => { setNameDialogOpen(false); setError(''); }}>×</button>
            </div>
            {error && <p className="error-text">{error}</p>}
            <label className="label-col">
              Shortlist name
              <input
                autoFocus
                className="input"
                value={shortlistName}
                onChange={(event) => setShortlistName(event.target.value)}
                placeholder="Example: 2027 Software Candidates"
                maxLength={150}
              />
            </label>
            <p className="muted-text">{selected.size} student(s) will be added to this reusable shortlist.</p>
            <div className="btn-row">
              <button type="button" className="btn btn-success" onClick={() => void saveShortlist()} disabled={saving}>
                {saving ? 'Saving...' : 'Save Shortlist'}
              </button>
              <button type="button" className="btn btn-secondary" onClick={() => { setNameDialogOpen(false); setError(''); }} disabled={saving}>Cancel</button>
            </div>
          </div>
        </div>
      )}

      <div className="form-card" style={{ marginTop: '1.5rem' }}>
        <div className="flex gap-2 items-center" style={{ justifyContent: 'space-between', flexWrap: 'wrap' }}>
          <h2 className="form-title" style={{ marginBottom: 0 }}>Saved Shortlists</h2>
          <button type="button" className="btn btn-secondary" onClick={fetchSavedShortlists} disabled={savedLoading}>
            {savedLoading ? 'Loading...' : 'Refresh Lists'}
          </button>
        </div>
        {savedShortlists.length === 0 ? (
          <p className="muted-text">No saved student shortlists yet.</p>
        ) : (
          <div className="table-wrapper">
            <table className="table">
              <thead><tr><th>Shortlist Name</th><th>Students</th><th>Student Names</th><th>Actions</th></tr></thead>
              <tbody>
                {savedShortlists.map((list) => (
                  <tr key={list.id}>
                    <td>{list.name}</td>
                    <td>{list.students.length}</td>
                    <td>{list.students.map((student) => student.name).join(', ') || '—'}</td>
                    <td className="flex gap-2">
                      <button type="button" className="btn btn-sm btn-secondary"
                        onClick={() => { setSelectedSavedShortlist(list); setMemberSearch(''); }}>
                        View / Edit
                      </button>
                      <button type="button" className="btn btn-sm btn-danger" onClick={() => void deleteSavedShortlist(list)}>
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {selectedSavedShortlist && (
          <div className="dash-widget" style={{ marginTop: '1rem' }}>
            <div className="flex gap-2 items-center" style={{ justifyContent: 'space-between', flexWrap: 'wrap' }}>
              <h3 className="dash-widget-title">{selectedSavedShortlist.name}</h3>
              <button type="button" className="btn btn-sm btn-secondary" onClick={() => setSelectedSavedShortlist(null)}>Close</button>
            </div>
            <p className="muted-text">Students in this shortlist · {selectedSavedShortlist.students.length} student(s)</p>
            <div className="shortlist-filters">
              <label className="label">
                Add a student
                <input className="input" value={memberSearch} onChange={event => setMemberSearch(event.target.value)} placeholder="Search name, branch, or skill" />
              </label>
            </div>
            {memberSearch.trim() && memberCandidates.length > 0 && (
              <div className="shortlisted-student-list">
                {memberCandidates.map(candidate => (
                  <button type="button" className="btn btn-sm btn-secondary" key={candidate.profile_id}
                    disabled={memberSaving}
                    onClick={() => void updateSavedShortlist(selectedSavedShortlist, [
                      ...selectedSavedShortlist.students.map(student => student.profile_id),
                      candidate.profile_id,
                    ])}>
                    + {candidate.name}
                  </button>
                ))}
              </div>
            )}
            {memberSearch.trim() && memberCandidates.length === 0 && <p className="muted-text">No matching students available to add.</p>}
            <div className="table-wrapper">
              <table className="table">
                <thead><tr><th>Student Name</th><th>Branch</th><th>CGPA</th><th>Year</th><th>Skills</th><th>Action</th></tr></thead>
                <tbody>
                  {selectedSavedShortlist.students.map((student) => (
                    <tr key={student.profile_id}>
                      <td>{student.name}</td>
                      <td>{normalizeBranchCode(student.branch) || '—'}</td>
                      <td>{student.cgpa?.toFixed(2) ?? '—'}</td>
                      <td>{student.graduation_year ?? '—'}</td>
                      <td>{student.skills?.join(', ') || '—'}</td>
                      <td><button type="button" className="btn btn-sm btn-danger" disabled={memberSaving}
                        onClick={() => void updateSavedShortlist(selectedSavedShortlist,
                          selectedSavedShortlist.students.filter(item => item.profile_id !== student.profile_id).map(item => item.profile_id))}>
                        Remove
                      </button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {selectedSavedShortlist.students.length === 0 && <p className="muted-text">This shortlist is empty. Add a student above to use it for drive notifications.</p>}
          </div>
        )}
      </div>

      {(profileLoading || profile) && (
        <div className="student-profile-modal" role="dialog" aria-modal="true" aria-labelledby="student-profile-title"
          onMouseDown={(event) => { if (event.target === event.currentTarget) setProfile(null); }}>
          <div className="student-profile-paper">
            <div className="student-profile-modal-header">
              <div>
                <span className="student-profile-kicker">PLACEMENT REVIEW</span>
                <h2 id="student-profile-title">Student Profile</h2>
              </div>
              <button type="button" className="student-profile-close" aria-label="Close profile" onClick={() => setProfile(null)}>×</button>
            </div>
          {profileLoading ? <p className="loading-text">Loading profile...</p> : profile && (
            <>
              <div className="student-profile-hero">
                <div className="student-profile-avatar">{(profile.student?.name || 'S').slice(0, 1).toUpperCase()}</div>
                <div>
                  <h3>{profile.student?.name || 'Student'}</h3>
                  <p>{profile.student?.email}{profile.student?.phone ? ` · ${profile.student.phone}` : ''}</p>
                  <p>{profile.degree || 'Degree'} · {normalizeBranchCode(profile.branch) || 'Branch'}</p>
                </div>
              </div>
              <div className="student-profile-grid">
                <div><span>Institution</span><strong>{profile.institution || '—'}</strong></div>
                <div><span>CGPA</span><strong>{profile.cgpa ?? '—'}</strong></div>
                <div><span>Graduation</span><strong>{profile.graduation_year ?? '—'}</strong></div>
                <div><span>Backlogs</span><strong>{profile.backlogs_count ?? 0}</strong></div>
              </div>
              <section className="student-profile-section">
                <h3>Career Goals</h3>
                <p><strong>{profile.dream_job || '—'}</strong> · Expected LPA: {profile.expected_lpa ?? '—'}</p>
                <div className="profile-social-links">
                  {profile.github_url && <a href={profile.github_url} target="_blank" rel="noreferrer">GitHub ↗</a>}
                  {profile.linkedin_url && <a href={profile.linkedin_url} target="_blank" rel="noreferrer">LinkedIn ↗</a>}
                </div>
              </section>
              <section className="student-profile-section">
                <h3>Projects</h3>
                {profile.projects.length ? profile.projects.map((project, index) => (
                  <div key={`${project.title}-${index}`} className="student-profile-entry">
                    <strong>{project.title}</strong>
                    <p>{project.description || 'No description provided.'}</p>
                    <small>{project.technologies || 'Technologies not provided'}</small>
                    {project.project_url && <a href={project.project_url} target="_blank" rel="noreferrer">Open project link ↗</a>}
                  </div>
                )) : <p className="muted-text">No projects added.</p>}
              </section>
              <section className="student-profile-section">
                <h3>Certifications</h3>
                {profile.certifications.length ? profile.certifications.map((certification, index) => (
                  <div key={`${certification.name}-${index}`} className="student-profile-entry">
                    <strong>{certification.name}</strong><small>{certification.issuer || 'Issuer not provided'}</small>
                    {certification.certificate_url && (
                      <a href={`${api.defaults.baseURL}${certification.certificate_url}`} target="_blank" rel="noreferrer">
                        Preview certificate ↗
                      </a>
                    )}
                  </div>
                )) : <p className="muted-text">No certifications uploaded.</p>}
              </section>
              <section className="student-profile-section">
                <h3>Resumes</h3>
                {profile.resume_uploads.length ? profile.resume_uploads.map((resume) => (
                  <button type="button" className="student-profile-file" key={resume.id} onClick={() => void previewResume(resume.download_url, resume.original_filename)}>
                    {resume.resume_variant === 'photo' ? 'With photo' : 'Without photo'} · {resume.original_filename}
                  </button>
                )) : <p className="muted-text">No resumes uploaded.</p>}
                {resumePreview && (
                  <div className="resume-preview-panel">
                    <div className="resume-preview-header">
                      <strong>{resumePreview.name}</strong>
                      <button type="button" className="student-profile-close" onClick={() => {
                        window.URL.revokeObjectURL(resumePreview.url);
                        setResumePreview(null);
                      }}>×</button>
                    </div>
                    <iframe className="resume-preview-frame" src={resumePreview.url} title="Student resume preview" />
                  </div>
                )}
              </section>
            </>
          )}
          </div>
        </div>
      )}
    </div>
  );
}
