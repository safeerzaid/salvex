import React, { useState } from 'react';
import { Mail, MailCheck, RefreshCcw, Search, Send, ShieldOff, UserCheck, UserX } from 'lucide-react';
import {
  changeUserRole, getUser, listEmailFailures, listUsers, markEmailVerified, reactivateUser, resendUserCode,
  sendTestEmail, suspendUser, unblockBidding,
} from '../api/admin';
import { ActionDialog, AdmTable, Badge, Empty, ErrorBox, Modal, Notice, Pager, Spinner, dateTime, useLoad } from './ui';
import Select from '../components/ui/Select';
import { useSiteConfig } from '../api/site';

export default function AdminUsers() {
  const [filters, setFilters] = useState({ q: '', role: '', status: '', kyc_status: '', is_mobile_verified: '' });
  const [applied, setApplied] = useState(filters);
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState(null);
  const [notice, setNotice] = useState(null);
  const list = useLoad(() => listUsers({ ...applied, page, page_size: 25 }), [applied, page]);
  const set = (k, v) => setFilters((f) => ({ ...f, [k]: v }));

  return (
    <div className="adm-section">
      <div className="adm-section-head">
        <div>
          <h2>Users</h2>
          <p className="adm-muted">Search by name, email or phone. Suspending signs the user out everywhere at once.</p>
        </div>
      </div>

      <form className="adm-filters" onSubmit={(e) => { e.preventDefault(); setApplied(filters); setPage(1); }}>
        <div className="adm-search grow"><Search size={15} />
          <input value={filters.q} onChange={(e) => set('q', e.target.value)} placeholder="Name, email, phone or Buyer ID (SLX-000123)" /></div>
        <Select value={filters.role} onChange={(e) => set('role', e.target.value)}>
          <option value="">All roles</option><option value="bidder">Bidders</option><option value="seller">Sellers</option><option value="admin">Admins</option>
        </Select>
        <Select value={filters.status} onChange={(e) => set('status', e.target.value)}>
          <option value="">Any status</option><option value="active">Active</option><option value="suspended">Suspended</option>
        </Select>
        <Select value={filters.kyc_status} onChange={(e) => set('kyc_status', e.target.value)}>
          <option value="">Any KYC</option><option value="pending">KYC pending</option><option value="verified">KYC verified</option><option value="rejected">KYC rejected</option>
        </Select>
        <Select value={filters.is_mobile_verified} onChange={(e) => set('is_mobile_verified', e.target.value)}>
          <option value="">Any mobile</option><option value="true">Mobile verified</option><option value="false">Mobile not verified</option>
        </Select>
        <button type="submit" className="adm-btn primary">Search</button>
      </form>

      <Notice onClose={() => setNotice(null)}>{notice}</Notice>
      <ErrorBox message={list.error} onRetry={list.reload} />
      {!list.data && list.loading && <Spinner />}
      {list.data && (list.data.items.length === 0 ? <Empty>No users match.</Empty> : (
        <AdmTable>
            <thead><tr><th>Buyer ID</th><th>User</th><th>Phone</th><th>Role</th><th>KYC</th><th>Account</th><th>Joined</th><th /></tr></thead>
            <tbody>
              {list.data.items.map((u) => (
                <tr key={u.id} className="clickable" onClick={() => setOpenId(u.id)}>
                  <td className="mono"><strong>{u.buyer_id}</strong></td>
                  <td><strong>{u.name}</strong><div className="adm-muted small">{u.email}{!u.is_email_verified && ' · email not verified'}</div></td>
                  <td>{u.mobile || '—'}{u.mobile && <div className="adm-muted small">{u.is_mobile_verified ? 'verified' : 'not verified'}</div>}</td>
                  <td><Badge value={u.role} /></td>
                  <td><Badge value={u.kyc_status} /></td>
                  <td><Badge value={u.is_active ? 'active' : 'suspended'} /></td>
                  <td>{dateTime(u.created_at)}</td>
                  <td className="right"><button type="button" className="adm-btn small">Open</button></td>
                </tr>
              ))}
            </tbody>
          </AdmTable>
      ))}
      <Pager page={list.data} onPage={setPage} />

      {openId && <UserDetail id={openId} onClose={() => setOpenId(null)} onChanged={(msg) => { setNotice(msg); list.reload(); }} />}

      <EmailDelivery />
    </div>
  );
}

/** SMTP check and the list of emails that could not be delivered (sign-up codes, resets, ...). */
function EmailDelivery() {
  const [to, setTo] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [page, setPage] = useState(1);
  const failures = useLoad(() => listEmailFailures({ page, page_size: 10 }), [page]);

  const test = async (e) => {
    e.preventDefault();
    if (busy || !to.trim()) return;
    setBusy(true); setError(null); setResult(null);
    try {
      setResult(await sendTestEmail(to.trim()));
      failures.reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <div className="adm-section-head">
        <div>
          <h2>Email delivery</h2>
          <p className="adm-muted">Send a test email with the server's SMTP settings, and see emails that could not be delivered.</p>
        </div>
      </div>
      <form className="adm-filters" onSubmit={test}>
        <div className="adm-search grow"><Mail size={15} />
          <input type="email" value={to} onChange={(e) => setTo(e.target.value)} placeholder="Send a test email to…" /></div>
        <button type="submit" className="adm-btn primary" disabled={busy}><Send size={15} /> {busy ? 'Sending…' : 'Send test email'}</button>
      </form>
      <ErrorBox message={error} />
      {result && (
        <Notice kind={result.ok ? 'success' : 'error'} onClose={() => setResult(null)}>
          {result.ok ? 'The SMTP server accepted the test email. Check the inbox and the spam folder.'
            : `Not sent: ${result.error_class}: ${result.error_message}`}
          <div className="adm-muted small">SMTP {result.smtp_host || '(no host)'}:{result.smtp_port} · user {result.smtp_user || '—'} · from {result.smtp_from_email || '—'}</div>
          {result.warnings.map((w) => <div key={w} className="adm-muted small">⚠ {w}</div>)}
        </Notice>
      )}

      <h3>Recent email failures</h3>
      <ErrorBox message={failures.error} onRetry={failures.reload} />
      {!failures.data && failures.loading && <Spinner />}
      {failures.data && (failures.data.items.length === 0 ? <Empty>No failed emails.</Empty> : (
        <AdmTable>
          <thead><tr><th>When</th><th>Purpose</th><th>Recipient</th><th>Error</th></tr></thead>
          <tbody>
            {failures.data.items.map((f) => (
              <tr key={f.id}>
                <td>{dateTime(f.created_at)}</td>
                <td>{f.purpose}</td>
                <td>{f.recipient_email}</td>
                <td><strong>{f.error_class}</strong><div className="adm-muted small">{f.error_message}</div></td>
              </tr>
            ))}
          </tbody>
        </AdmTable>
      ))}
      <Pager page={failures.data} onPage={setPage} />
    </>
  );
}

function UserDetail({ id, onClose, onChanged }) {
  const { data, error, loading, reload } = useLoad(() => getUser(id), [id]);
  const site = useSiteConfig();
  const [dialog, setDialog] = useState(null);

  if (!data) return <Modal title="User" onClose={onClose}>{loading ? <Spinner /> : <ErrorBox message={error} onRetry={reload} />}</Modal>;

  const done = (msg) => { reload(); onChanged(msg); };
  const otherRole = data.role === 'bidder' ? 'seller' : 'bidder';

  return (
    <Modal title={data.name} onClose={onClose}>
      <div className="adm-detail">
        <dl className="adm-dl">
          <dt>Email</dt><dd>{data.email}</dd>
          <dt>Email verified</dt><dd>{data.is_email_verified ? 'Yes' : 'No'}</dd>
          <dt>Phone</dt><dd>{data.mobile || '—'}</dd>
          <dt>Organization</dt><dd>{data.organization || '—'}</dd>
          <dt>Role</dt><dd><Badge value={data.role} /></dd>
          <dt>KYC</dt><dd><Badge value={data.kyc_status} /></dd>
          <dt>Account</dt><dd><Badge value={data.is_active ? 'active' : 'suspended'} /></dd>
          <dt>Signed in on</dt><dd>{data.active_session_count} device(s)</dd>
          <dt>Joined</dt><dd>{dateTime(data.created_at)}</dd>
          {!data.is_active && <><dt>Suspended</dt><dd>{dateTime(data.suspended_at)} · “{data.suspension_reason}”</dd></>}
          <dt>Unpaid wins</dt><dd>{data.payment_defaults}</dd>
          {data.bidding_blocked_until && <><dt>Bidding blocked</dt><dd>{new Date(data.bidding_blocked_until).getFullYear() > 9000 ? 'Permanently' : `Until ${dateTime(data.bidding_blocked_until)}`}</dd></>}
        </dl>

        {data.role !== 'admin' && !data.is_email_verified && (
          <div className="adm-actions-row left">
            <button type="button" className="adm-btn primary" onClick={() => setDialog({
              title: `Mark ${data.email} as verified`, confirmLabel: 'Mark verified', reasonRequired: false, reasonLabel: null,
              description: 'Use this when the sign-up code never arrived and you have confirmed the address with the user.',
              onConfirm: async () => { await markEmailVerified(id); done(`${data.email} is now verified.`); },
            })}><MailCheck size={15} /> Mark email verified</button>
            {data.is_active && <button type="button" className="adm-btn" onClick={() => setDialog({
              title: `Resend code to ${data.email}`, confirmLabel: 'Send new code', reasonRequired: false, reasonLabel: null,
              description: 'A fresh 6-digit sign-up code is emailed now. Any older code stops working.',
              onConfirm: async () => { await resendUserCode(id); done(`A new code was sent to ${data.email}.`); },
            })}><Send size={15} /> Resend code</button>}
          </div>
        )}

        {data.role !== 'admin' && (
          <div className="adm-actions-row left">
            {data.is_active ? (
              <button type="button" className="adm-btn danger" onClick={() => setDialog({
                title: `Suspend ${data.name}`, confirmLabel: 'Suspend', danger: true,
                description: 'They are signed out everywhere and cannot sign in or bid until reactivated.',
                onConfirm: async ({ reason }) => { await suspendUser(id, reason); done(`${data.name} suspended.`); },
              })}><UserX size={15} /> Suspend</button>
            ) : (
              <button type="button" className="adm-btn primary" onClick={() => setDialog({
                title: `Reactivate ${data.name}`, confirmLabel: 'Reactivate', reasonRequired: false,
                onConfirm: async ({ reason }) => { await reactivateUser(id, reason); done(`${data.name} reactivated.`); },
              })}><UserCheck size={15} /> Reactivate</button>
            )}
            {data.bidding_blocked_until && (
              <button type="button" className="adm-btn" onClick={() => setDialog({
                title: 'Lift bidding block', confirmLabel: 'Lift block',
                description: 'The user can bid again. The unpaid-win count stays on record.',
                onConfirm: async ({ reason }) => { await unblockBidding(id, reason); done(`Bidding block lifted for ${data.name}.`); },
              })}><ShieldOff size={15} /> Lift bidding block</button>
            )}
            {(site?.seller_accounts || data.role === 'seller') && <button type="button" className="adm-btn" onClick={() => setDialog({
              title: `Change role to ${otherRole}`, confirmLabel: `Make ${otherRole}`,
              description: `They are signed out so the new role applies at their next sign-in. Administrators can only be created on the server.`,
              onConfirm: async ({ reason }) => { await changeUserRole(id, otherRole, reason); done(`${data.name} is now a ${otherRole}.`); },
            })}><RefreshCcw size={15} /> Make {otherRole}</button>}
          </div>
        )}
      </div>
      {dialog && <ActionDialog {...dialog} onClose={() => setDialog(null)} />}
    </Modal>
  );
}
