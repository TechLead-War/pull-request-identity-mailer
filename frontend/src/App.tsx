import { useEffect, useMemo, useState } from 'react';
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import './App.css';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

type Profile = {
  login: string;
  avatar_url: string;
  bio: string | null;
  followers: number;
  following: number;
  public_repos: number;
  html_url: string;
};

type Repo = {
  id: number;
  name: string;
  full_name: string;
  description: string | null;
  private: boolean;
};

function useProfile() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const run = async () => {
      try {
        const res = await fetch(`${API_URL}/api/me`, { credentials: 'include' });
        if (!res.ok) throw new Error('not auth');
        const data = (await res.json()) as Profile;
        setProfile(data);
      } catch (err) {
        setProfile(null);
        setError('Session expired. Please connect GitHub again.');
      } finally {
        setLoading(false);
      }
    };
    run();
  }, []);

  return { profile, loading, error, setProfile };
}

function Landing() {
  return (
    <div className="hero">
      <div className="badge">GitHub + Mailer</div>
      <h1>Pull requests in your inbox without leaving your flow.</h1>
      <p>Connect your GitHub account, pick repositories, and get instant email alerts for every new pull request.</p>
      <div className="actions">
        <a className="primary" href={`${API_URL}/auth/login`}>
          Connect GitHub
        </a>
        <a className="ghost" href="https://github.com" target="_blank" rel="noreferrer">
          How it works
        </a>
      </div>
      <div className="gradient-orb" />
    </div>
  );
}

function ProfilePage({ profile }: { profile: Profile }) {
  return (
    <div className="card profile-card">
      <div className="profile-header">
        <img src={profile.avatar_url} alt={profile.login} className="avatar" />
        <div>
          <h2>{profile.login}</h2>
          <p className="muted">{profile.bio || 'No bio provided'}</p>
          <a className="link" href={profile.html_url} target="_blank" rel="noreferrer">
            View on GitHub ↗
          </a>
        </div>
      </div>
      <div className="stats">
        <div><span className="label">Followers</span><span className="value">{profile.followers}</span></div>
        <div><span className="label">Following</span><span className="value">{profile.following}</span></div>
        <div><span className="label">Public Repos</span><span className="value">{profile.public_repos}</span></div>
      </div>
    </div>
  );
}

function ReposPage() {
  const [repos, setRepos] = useState<Repo[]>([]);
  const [subs, setSubs] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState<string | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [reposRes, subsRes] = await Promise.all([
          fetch(`${API_URL}/api/repos`, { credentials: 'include' }),
          fetch(`${API_URL}/api/subscriptions`, { credentials: 'include' })
        ]);
        if (reposRes.ok) setRepos(await reposRes.json());
        if (subsRes.ok) setSubs(await subsRes.json());
        if (!reposRes.ok) setError('Failed to load repositories.');
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  const subscribe = async (repoFullName: string) => {
    setSubmitting(repoFullName);
    try {
      const res = await fetch(`${API_URL}/api/subscribe`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ repoFullName })
      });
      if (res.ok) setSubs((prev) => Array.from(new Set([...prev, repoFullName])));
      else setError('Subscription failed. Check repo access and webhook scope.');
    } finally {
      setSubmitting(null);
    }
  };

  if (loading) return <div className="card">Loading repositories…</div>;
  if (error) return <div className="card">{error}</div>;

  return (
    <div className="grid">
      {repos.map((repo) => {
        const isSubscribed = subs.includes(repo.full_name);
        return (
          <div key={repo.id} className="card repo-card">
            <div className="repo-heading">
              <div>
                <p className="muted">{repo.private ? 'Private' : 'Public'}</p>
                <h3>{repo.full_name}</h3>
              </div>
              <button
                className={isSubscribed ? 'ghost small' : 'primary small'}
                disabled={isSubscribed || submitting === repo.full_name}
                onClick={() => subscribe(repo.full_name)}
              >
                {isSubscribed ? 'Subscribed' : submitting === repo.full_name ? 'Subscribing…' : 'Subscribe'}
              </button>
            </div>
            <p className="muted">{repo.description || 'No description'}</p>
          </div>
        );
      })}
    </div>
  );
}

function Shell({ profile }: { profile: Profile }) {
  const location = useLocation();
  const nav = useNavigate();
  const tab = useMemo(() => (location.pathname.includes('repos') ? 'repos' : 'profile'), [location.pathname]);

  const logout = async () => {
    try {
      await fetch(`${API_URL}/auth/logout`, { method: 'POST', credentials: 'include' });
    } finally {
      nav('/', { replace: true });
    }
  };

  return (
    <div className="layout">
      <header className="topbar">
        <div className="brand">MergeMail</div>
        <div className="user-chip" onClick={logout} title="Sign out">
          <img src={profile.avatar_url} className="avatar tiny" />
          <span>{profile.login}</span>
        </div>
      </header>
      <nav className="tabs">
        <Link className={tab === 'profile' ? 'active' : ''} to="/app/profile">Profile</Link>
        <Link className={tab === 'repos' ? 'active' : ''} to="/app/repos">Repositories</Link>
      </nav>
      <main>
        <Routes>
          <Route path="profile" element={<ProfilePage profile={profile} />} />
          <Route path="repos" element={<ReposPage />} />
          <Route path="*" element={<Navigate to="profile" replace />} />
        </Routes>
      </main>
    </div>
  );
}

export default function App() {
  const { profile, loading, error } = useProfile();

  if (loading) return <div className="app-shell"><div className="card">Checking session…</div></div>;
  if (error) return <div className="app-shell"><div className="card">{error}</div></div>;

  return (
    <div className="app-shell">
      <Routes>
        <Route path="/" element={profile ? <Navigate to="/app/profile" /> : <Landing />} />
        <Route
          path="/app/*"
          element={profile ? <Shell profile={profile} /> : <Navigate to="/" replace />}
        />
      </Routes>
    </div>
  );
}
