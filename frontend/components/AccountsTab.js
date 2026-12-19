import { useCallback, useEffect, useState } from 'react';
import { apiFetch, reasonOf } from '../lib/api';
import { useAuth } from './AuthContext';
import { UsersIcon, SettingsIcon, RefreshIcon } from '../lib/icons';

const SIGNS_IN_WITH = { 'google.com': 'Google', password: 'Email' };

const STATUS_WORDS = {
    pending: { label: 'Waiting', tone: 'bg-amber-50 text-amber-700 border-amber-200' },
    approved: { label: 'Approved', tone: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
    blocked: { label: 'Switched off', tone: 'bg-rose-50 text-rose-600 border-rose-200' },
};

const day = (ms) => ms ? new Date(ms).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : '';

function MyAccount() {
    const { user, account } = useAuth();
    const role = account?.status === 'approved' ? (account.role === 'admin' ? 'Admin' : 'Teacher') : '';
    return (
        <div className="glass-panel p-8 max-w-2xl mx-auto w-full">
            <div className="flex items-center gap-3 mb-6">
                <div className="w-10 h-10 bg-white border border-slate-200 rounded-full flex items-center justify-center text-slate-700 shadow-sm">
                    <SettingsIcon />
                </div>
                <h2 className="m-0">My Account</h2>
            </div>
            <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-full bg-[var(--color-cotton-lavender)] border border-slate-200/50 flex items-center justify-center text-lg font-bold text-slate-700 flex-shrink-0">
                    {(user?.displayName || user?.email || '?')[0].toUpperCase()}
                </div>
                <div className="min-w-0 flex-1">
                    <p className="font-bold text-slate-800 truncate">{user?.displayName || 'No name'}</p>
                    <p className="text-sm text-slate-500 truncate">{user?.email}</p>
                </div>
                {role && (
                    <span className="text-xs font-bold px-3 py-1 rounded-full border bg-white text-slate-700 border-slate-200">{role}</span>
                )}
            </div>
            {account?.legacy && (
                <p className="text-sm text-slate-500 mt-6">
                    Accounts and approvals start working once the backend is updated.
                </p>
            )}
        </div>
    );
}

export default function AccountsTab({ onWaitingChange }) {
    const { user, account, isAdmin } = useAuth();
    const [accounts, setAccounts] = useState([]);
    const [loadingAccounts, setLoadingAccounts] = useState(true);
    const [changing, setChanging] = useState(null);
    const [message, setMessage] = useState('');
    const [approvalRequired, setApprovalRequired] = useState(false);

    const canManage = isAdmin && !account?.legacy;

    const load = useCallback(async () => {
        setLoadingAccounts(true);
        try {
            const answer = await apiFetch('/accounts');
            if (!answer.ok) throw new Error(await reasonOf(answer, 'Could not load the accounts'));
            const data = await answer.json();
            setAccounts(data.accounts || []);
            setApprovalRequired(Boolean(data.approvalRequired));
            setMessage('');
        } catch (e) {
            setMessage(e.message || 'Could not load the accounts');
        } finally {
            setLoadingAccounts(false);
        }
    }, []);

    useEffect(() => {
        if (canManage) load();
    }, [canManage, load]);

    useEffect(() => {
        if (canManage && !loadingAccounts && onWaitingChange) {
            onWaitingChange(accounts.filter(a => a.status === 'pending').length);
        }
    }, [accounts, canManage, loadingAccounts, onWaitingChange]);

    const change = async (target, status, role) => {
        if (status === 'blocked' && !confirm(`Switch off ${target.email || target.name}? They will no longer be able to use AttendX.`)) {
            return;
        }
        if (role === 'admin' && target.role !== 'admin' && !confirm(`Make ${target.email || target.name} an admin? Admins can delete students and manage accounts.`)) {
            return;
        }
        setChanging(target.uid);
        setMessage('');
        try {
            const answer = await apiFetch(`/accounts/${encodeURIComponent(target.uid)}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ status, role }),
            });
            if (!answer.ok) throw new Error(await reasonOf(answer, 'Could not change the account'));
            const data = await answer.json();
            setAccounts(prev => prev.map(a => a.uid === target.uid ? data.account : a));
        } catch (e) {
            setMessage(e.message || 'Could not change the account');
        } finally {
            setChanging(null);
        }
    };

    if (!canManage) {
        return (
            <div className="flex flex-col gap-8 animate-in">
                <MyAccount />
            </div>
        );
    }

    const waiting = accounts.filter(a => a.status === 'pending');
    const others = accounts.filter(a => a.status !== 'pending');

    const row = (person) => {
        const mine = person.uid === user?.uid;
        const words = STATUS_WORDS[person.status] || STATUS_WORDS.pending;
        const busy = changing === person.uid;
        const fixed = mine || person.listedAdmin;
        return (
            <div key={person.uid} className="rounded-2xl bg-white border border-slate-200 shadow-sm p-4 flex flex-col gap-3 sm:flex-row sm:items-center">
                <div className="flex items-center gap-3 flex-1 min-w-0">
                    <div className="w-10 h-10 rounded-full bg-[var(--color-cotton-lavender)] border border-slate-200/50 flex items-center justify-center text-sm font-bold text-slate-700 flex-shrink-0">
                        {(person.name || person.email || '?')[0].toUpperCase()}
                    </div>
                    <div className="min-w-0 flex-1">
                        <p className="font-bold text-slate-800 truncate">
                            {person.name || 'No name'}{mine ? ' (you)' : ''}
                        </p>
                        <p className="text-xs text-slate-500 truncate">{person.email}</p>
                        <p className="text-xs text-slate-400">
                            {(person.signsInWith || []).map(p => SIGNS_IN_WITH[p] || p).join(', ') || 'Unknown'}
                            {!person.emailVerified ? ' • email not confirmed' : ''}
                            {person.createdAt ? ` • joined ${day(person.createdAt)}` : ''}
                        </p>
                    </div>
                </div>

                <div className="flex items-center gap-2 flex-wrap sm:justify-end">
                    {person.status === 'pending' ? (
                        <>
                            <button
                                onClick={() => change(person, 'approved', 'teacher')}
                                disabled={busy}
                                className="btn btn-primary text-sm px-4 py-2 disabled:opacity-50"
                            >
                                {busy ? '...' : 'Approve'}
                            </button>
                            <button
                                onClick={() => change(person, 'blocked', 'teacher')}
                                disabled={busy}
                                className="btn text-sm px-4 py-2 bg-red-50 text-red-600 border border-red-200 hover:bg-red-100 rounded-2xl font-bold disabled:opacity-50"
                            >
                                Refuse
                            </button>
                        </>
                    ) : (
                        <>
                            <span className={`text-xs font-bold px-3 py-1 rounded-full border ${words.tone}`}>{words.label}</span>
                            {person.status === 'approved' && (
                                <select
                                    aria-label={`Role of ${person.email || person.name}`}
                                    value={person.role}
                                    disabled={busy || fixed}
                                    onChange={e => change(person, 'approved', e.target.value)}
                                    className="bg-white border border-slate-200 rounded-xl px-3 py-1.5 text-sm font-bold text-slate-700 disabled:opacity-60"
                                >
                                    <option value="teacher">Teacher</option>
                                    <option value="admin">Admin</option>
                                </select>
                            )}
                            {!fixed && person.status === 'approved' && (
                                <button
                                    onClick={() => change(person, 'blocked', person.role)}
                                    disabled={busy}
                                    className="text-xs font-bold text-rose-500 hover:text-rose-700 px-2 py-1 disabled:opacity-50"
                                >
                                    Switch off
                                </button>
                            )}
                            {!fixed && person.status === 'blocked' && (
                                <button
                                    onClick={() => change(person, 'approved', 'teacher')}
                                    disabled={busy}
                                    className="text-xs font-bold text-emerald-600 hover:text-emerald-800 px-2 py-1 disabled:opacity-50"
                                >
                                    Let back in
                                </button>
                            )}
                        </>
                    )}
                </div>
            </div>
        );
    };

    return (
        <div className="flex flex-col gap-8 animate-in">
            <MyAccount />

            <div className="glass-panel p-8 max-w-2xl mx-auto w-full">
                <div className="flex justify-between items-center mb-2">
                    <div className="flex items-center gap-3">
                        <div className="w-10 h-10 bg-white border border-slate-200 rounded-full flex items-center justify-center text-slate-700 shadow-sm">
                            <UsersIcon size="lg" strokeColor="currentColor" />
                        </div>
                        <h2 className="m-0">Accounts</h2>
                    </div>
                    <button
                        onClick={load}
                        disabled={loadingAccounts}
                        className="btn text-sm px-3 py-2 bg-white border border-slate-200 rounded-2xl flex items-center gap-2 font-bold shadow-sm disabled:opacity-50"
                        title="Check for new accounts"
                    >
                        <RefreshIcon /> Refresh
                    </button>
                </div>
                <p className="text-secondary mb-6">
                    {approvalRequired
                        ? 'New accounts wait here until you approve them.'
                        : 'Anyone who creates an account can use AttendX right away. Switch off any account that should not be here.'}
                </p>

                {message && (
                    <div className="p-4 mb-4 bg-rose-50 rounded-2xl border border-rose-200 text-center" role="alert">
                        <p className="font-medium text-rose-600">{message}</p>
                    </div>
                )}

                {loadingAccounts && accounts.length === 0 ? (
                    <div className="text-secondary text-sm">Loading...</div>
                ) : (
                    <div className="flex flex-col gap-6">
                        {(approvalRequired || waiting.length > 0) && <div>
                            <p className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-3">
                                Waiting for approval ({waiting.length})
                            </p>
                            {waiting.length === 0 ? (
                                <div className="text-center py-6 border border-dashed border-slate-200 rounded-2xl">
                                    <p className="text-secondary">Nobody is waiting.</p>
                                </div>
                            ) : (
                                <div className="flex flex-col gap-3">{waiting.map(row)}</div>
                            )}
                        </div>}

                        <div>
                            <p className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-3">
                                {approvalRequired || waiting.length > 0 ? 'Everyone else' : 'Everyone'} ({others.length})
                            </p>
                            <div className="flex flex-col gap-3">{others.map(row)}</div>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}
