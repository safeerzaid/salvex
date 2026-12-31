import React from 'react';
import { Link } from 'react-router-dom';

/** Public page that explains how to delete a Salvex account (linked from the app stores). */
export default function AccountDeletionPage() {
  return (
    <main className="account-deletion-page">
      <div className="account-deletion-inner">
        <h1>Delete your Salvex Auction account</h1>
        <p>You can delete your account yourself, on the website or in the Salvex Auction app.</p>

        <h2>On the website</h2>
        <ol>
          <li><Link to="/login">Sign in</Link> and open your dashboard.</li>
          <li>Open <strong>Profile</strong>.</li>
          <li>Under <strong>Delete account</strong>, choose <strong>Delete my account</strong> and enter your password.</li>
        </ol>

        <h2>In the app</h2>
        <ol>
          <li>Open <strong>Account</strong>, then <strong>Profile</strong>.</li>
          <li>Choose <strong>Delete account</strong> and enter your password.</li>
        </ol>

        <h2>What is deleted</h2>
        <ul>
          <li>Your name, email address, mobile number and organization</li>
          <li>Your KYC documents and Aadhaar details</li>
          <li>Your notifications, and the contact details on your spare-part requests</li>
        </ul>

        <h2>What is kept</h2>
        <p>
          Records of bids, won auctions, orders and payments are kept, without your name or contact details,
          because we need them for our accounts and the law. Messages you sent through the contact form are
          kept until they are no longer needed.
        </p>

        <h2>When it cannot be done yet</h2>
        <p>
          If you have the highest bid in an auction that has not ended, a won auction that is not settled,
          or a vehicle in an open auction, please wait until that is finished.
        </p>

        <p>
          Cannot sign in? <Link to="/contact">Contact us</Link> from the email address on your account and we will
          delete it for you.
        </p>
      </div>
    </main>
  );
}
