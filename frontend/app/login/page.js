
'use client';
import { useAuth } from '@/components/AuthContext';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import API_BASE_URL from '@/lib/api';

const WORDS = {
    signin: { button: 'Sign in', busy: 'Signing in…' },
    create: { button: 'Create account', busy: 'Creating…' },
    reset: { button: 'Send reset link', busy: 'Sending…' },
};

export default function LoginPage() {
    const { user, login, loginWithEmail, createAccount, resetPassword, loading } = useAuth();
    const router = useRouter();

    const [mode, setMode] = useState('signin'); // 'signin' | 'create' | 'reset'
    const [name, setName] = useState('');
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [busy, setBusy] = useState(false);
    const [problem, setProblem] = useState('');
    const [note, setNote] = useState('');
    const [approvalRequired, setApprovalRequired] = useState(false);

    useEffect(() => {
        fetch(`${API_BASE_URL}/system/status`)
            .then(res => res.ok ? res.json() : null)
            .then(data => setApprovalRequired(Boolean(data?.approvalRequired)))
            .catch(() => { });
    }, []);

    useEffect(() => {
        if (!loading && user) {
            router.push('/');
        }
    }, [user, loading, router]);

    if (loading) return null;

    const show = (next) => {
        setMode(next);
        setProblem('');
        setNote('');
    };

    const withGoogle = async () => {
        setProblem('');
        setNote('');
        setProblem(await login());
    };

    const submit = async (event) => {
        event.preventDefault();
        if (busy) return;
        setProblem('');
        setNote('');
        setBusy(true);
        try {
            if (mode === 'signin') {
                setProblem(await loginWithEmail(email, password));
            } else if (mode === 'create') {
                setProblem(await createAccount(name, email, password));
            } else {
                const failed = await resetPassword(email);
                setProblem(failed);
                if (!failed) setNote('If that email has an account, a reset link is on its way.');
            }
        } finally {
            setBusy(false);
        }
    };

    return (
        <div className="login-page-bg">

            <div className="particles">
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
                <div className="particle"></div>
            </div>

            <div className="login-card-new">
                <img src="/attendx_logo.png" alt="AttendX Logo" width="80" height="80" className="login-logo-img" />
                <h1 className="login-app-name">AttendX</h1>
                <p className="login-tagline">Smart Attendance with Face Recognition</p>

                <button type="button" onClick={withGoogle} className="login-google-btn">
                    <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true">
                        <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
                        <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                        <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
                        <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
                    </svg>
                    {mode === 'create' ? 'Sign up with Google' : 'Sign in with Google'}
                </button>

                <div className="login-divider">
                    <span>{mode === 'reset' ? 'Reset your password' : 'or with email'}</span>
                </div>

                <form className="login-form" onSubmit={submit} noValidate>
                    {mode === 'create' && (
                        <input
                            className="login-input"
                            type="text"
                            name="name"
                            autoComplete="name"
                            placeholder="Your name"
                            aria-label="Your name"
                            value={name}
                            onChange={e => setName(e.target.value)}
                            maxLength={80}
                            required
                        />
                    )}
                    <input
                        className="login-input"
                        type="email"
                        name="email"
                        autoComplete="email"
                        placeholder="Email"
                        aria-label="Email"
                        value={email}
                        onChange={e => setEmail(e.target.value)}
                        required
                    />
                    {mode !== 'reset' && (
                        <input
                            className="login-input"
                            type="password"
                            name="password"
                            autoComplete={mode === 'create' ? 'new-password' : 'current-password'}
                            placeholder={mode === 'create' ? 'Password (6 or more characters)' : 'Password'}
                            aria-label="Password"
                            value={password}
                            onChange={e => setPassword(e.target.value)}
                            minLength={6}
                            required
                        />
                    )}

                    {problem && <p className="login-problem" role="alert">{problem}</p>}
                    {note && <p className="login-note" role="status">{note}</p>}

                    <button
                        type="submit"
                        className="login-submit-btn"
                        disabled={busy || !email.trim() || (mode !== 'reset' && !password) || (mode === 'create' && !name.trim())}
                    >
                        {busy ? WORDS[mode].busy : WORDS[mode].button}
                    </button>
                </form>

                <div className="login-switch">
                    {mode === 'signin' && (
                        <>
                            <button type="button" onClick={() => show('create')}>Create new account</button>
                            <button type="button" onClick={() => show('reset')}>Forgot password?</button>
                        </>
                    )}
                    {mode === 'create' && (
                        <button type="button" onClick={() => show('signin')}>Already have an account? Sign in</button>
                    )}
                    {mode === 'reset' && (
                        <button type="button" onClick={() => show('signin')}>Back to sign in</button>
                    )}
                </div>

                {mode === 'create' && approvalRequired && (
                    <p className="login-note">An admin approves each new account before it can be used.</p>
                )}

                <div className="login-features">
                    <div className="login-feature">
                        <span>🔒</span>
                        <span>Encrypted</span>
                    </div>
                    <div className="login-feature">
                        <span>⚡</span>
                        <span>Fast</span>
                    </div>
                    <div className="login-feature">
                        <span>🎯</span>
                        <span>Accurate</span>
                    </div>
                </div>

                <p className="login-footer">Teachers only • Powered by AI</p>
            </div>
        </div>
    );
}
