// The signed-in user's own profile (backend/app/api/users.py). Only name, mobile and organization can change.
import { apiRequest } from './client';

export const getMe = () => apiRequest('/api/users/me');
export const updateMe = (changes) => apiRequest('/api/users/me', { method: 'PATCH', body: changes });
// Deletes the signed-in account for good. The current password confirms it (backend checks it).
export const deleteMyAccount = (password) => apiRequest('/api/users/me/delete', { method: 'POST', body: { password } });
