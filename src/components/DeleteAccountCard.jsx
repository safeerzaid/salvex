import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Loader2, Trash2 } from 'lucide-react';
import { useAuth } from '../auth/useAuth';
import { deleteMyAccount } from '../api/users';

/** Profile tab: delete your account (needs the password). Required by the app stores. */
export default function DeleteAccountCard() {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const confirm = async (e) => {
    e.preventDefault();
    if (!password) { setError('Enter your password.'); return; }
    setBusy(true);
    setError(null);
    try {
      await deleteMyAccount(password);
      await logout();                       // the server already ended every session; clear this browser too
      navigate('/', { replace: true });
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  };

  return (
    <section className="delete-account-card" aria-labelledby="delete-account-title">
      <h3 id="delete-account-title"><Trash2 size={17} /> Delete account</h3>
      <p>
        Your name, email, mobile number and KYC documents are removed and you can no longer sign in.
        Records of bids, won auctions and payments are kept for our accounts, without your details.
        This cannot be undone.
      </p>
      {!open ? (
        <button type="button" className="salvex-btn delete-account-btn" onClick={() => setOpen(true)}>Delete my account</button>
      ) : (
        <form onSubmit={confirm} className="delete-account-form">
          <label htmlFor="da-password">Enter your password to confirm</label>
          <input id="da-password" type="password" autoComplete="current-password" value={password}
                 onChange={(e) => setPassword(e.target.value)} />
          {error && <p className="text-red" role="alert">{error}</p>}
          <div className="delete-account-actions">
            <button type="button" className="salvex-btn" onClick={() => { setOpen(false); setPassword(''); setError(null); }} disabled={busy}>Cancel</button>
            <button type="submit" className="salvex-btn delete-account-btn" disabled={busy}>
              {busy && <Loader2 size={15} className="kyc-spin" />} Delete permanently
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
