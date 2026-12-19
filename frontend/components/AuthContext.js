
'use client';
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { auth } from '../lib/firebase';
import { apiFetch, backendIsOld } from '../lib/api';
import {
    GoogleAuthProvider,
    createUserWithEmailAndPassword,
    getRedirectResult,
    onAuthStateChanged,
    sendEmailVerification,
    sendPasswordResetEmail,
    signInWithEmailAndPassword,
    signInWithPopup,
    signOut,
    updateProfile,
} from 'firebase/auth';


const AuthContext = createContext({});

const SIGN_IN_PROBLEMS = {
    'auth/invalid-credential': 'Wrong email or password.',
    'auth/wrong-password': 'Wrong email or password.',
    'auth/user-not-found': 'Wrong email or password.',
    'auth/invalid-email': 'That email address does not look right.',
    'auth/missing-password': 'Type your password.',
    'auth/email-already-in-use': 'There is already an account with this email. Sign in instead.',
    'auth/weak-password': 'Use a password of at least 6 characters.',
    'auth/too-many-requests': 'Too many tries. Wait a few minutes and try again.',
    'auth/user-disabled': 'This account has been switched off.',
    'auth/network-request-failed': 'No connection. Check your internet and try again.',
    'auth/operation-not-allowed': 'Email accounts are not switched on for this site yet. Use Google for now.',
    'auth/popup-blocked': 'Your browser blocked the Google window. Allow pop-ups for this site and try again.',
    'auth/account-exists-with-different-credential': 'This email already signs in another way. Use that instead.',
};

const QUIET = new Set(['auth/popup-closed-by-user', 'auth/cancelled-popup-request']);

const problemOf = (error) => {
    if (QUIET.has(error?.code)) return '';
    return SIGN_IN_PROBLEMS[error?.code] || 'Could not sign in. Try again.';
};

export const AuthProvider = ({ children }) => {
    const [user, setUser] = useState(null);
    const [loading, setLoading] = useState(true);
    // null: not known yet. Otherwise { role, status }, as the backend says.
    const [account, setAccount] = useState(null);
    const [, setProfileVersion] = useState(0);
    const askedFor = useRef(null);

    const refreshAccount = useCallback(async () => {
        const current = auth.currentUser;
        if (!current) {
            setAccount(null);
            return null;
        }
        askedFor.current = current.uid;
        let found;
        try {
            const answer = await apiFetch('/auth/me');
            if (answer.ok) {
                found = await answer.json();
            } else if (answer.status === 404) {
                // A backend from before accounts existed: everyone who signs in is let through.
                found = { role: 'admin', status: 'approved', legacy: true };
            } else {
                found = { role: 'teacher', status: 'unknown' };
            }
        } catch {
            found = { role: 'teacher', status: 'unknown' };
        }
        if (askedFor.current !== current.uid || auth.currentUser?.uid !== current.uid) return null;
        backendIsOld(Boolean(found.legacy));
        setAccount(found);
        return found;
    }, []);

    useEffect(() => {
        getRedirectResult(auth)
            .then((result) => {
                if (result && result.user) setUser(result.user);
            })
            .catch((error) => {
                console.error("Redirect result error:", error.code, error.message);
            });

        const unsubscribe = onAuthStateChanged(auth, (currentUser) => {
            setUser(currentUser || null);
            setAccount(null);
            setLoading(false);
            if (currentUser) refreshAccount();
        });
        return () => unsubscribe();
    }, [refreshAccount]);

    // Keep asking while the answer is not final: the backend may be waking up,
    // or an admin may be approving this account right now.
    useEffect(() => {
        if (!user || !account) return;
        const waiting = account.status === 'unknown' || account.status === 'pending';
        if (!waiting) return;
        const timer = setInterval(refreshAccount, account.status === 'unknown' ? 8000 : 15000);
        return () => clearInterval(timer);
    }, [user, account, refreshAccount]);

    const login = async () => {
        const provider = new GoogleAuthProvider();
        provider.setCustomParameters({ prompt: 'select_account' });
        try {
            await signInWithPopup(auth, provider);
            return '';
        } catch (e) {
            if (!QUIET.has(e?.code)) console.error("Login Failed", e?.code);
            return problemOf(e);
        }
    };

    const loginWithEmail = async (email, password) => {
        try {
            await signInWithEmailAndPassword(auth, email.trim(), password);
            return '';
        } catch (e) {
            return problemOf(e);
        }
    };

    const createAccount = async (name, email, password) => {
        try {
            const created = await createUserWithEmailAndPassword(auth, email.trim(), password);
            if (name.trim()) {
                await updateProfile(created.user, { displayName: name.trim() });
                setProfileVersion(v => v + 1);
            }
            sendEmailVerification(created.user).catch(() => { });
            return '';
        } catch (e) {
            return problemOf(e);
        }
    };

    const resetPassword = async (email) => {
        try {
            await sendPasswordResetEmail(auth, email.trim());
            return '';
        } catch (e) {
            // Say the same thing whether or not the address has an account.
            if (e?.code === 'auth/user-not-found') return '';
            return problemOf(e);
        }
    };

    const logout = () => signOut(auth);

    const isAdmin = account?.status === 'approved' && account?.role === 'admin';

    return (
        <AuthContext.Provider value={{ user, account, isAdmin, loading, login, loginWithEmail, createAccount, resetPassword, refreshAccount, logout }}>
            {children}
        </AuthContext.Provider>
    );
};

export const useAuth = () => useContext(AuthContext);
