import { FormEvent, useState } from 'react';
import { cognivizApi } from '../services/cognivizService';
import { useAuthStore } from '../stores/authStore';

export default function UserProfilePage() {
  const { user, workspaces, refreshUser } = useAuthStore();
  const [fullName, setFullName] = useState(user?.full_name ?? '');
  const [jobTitle, setJobTitle] = useState(user?.job_title ?? '');
  const [organization, setOrganization] = useState(user?.organization ?? '');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [msg, setMsg] = useState<string | null>(null);

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await cognivizApi.updateProfile({
        full_name: fullName,
        job_title: jobTitle,
        organization,
      });
      await refreshUser();
      setMsg('Profile updated.');
    } catch (err) {
      setMsg((err as Error).message);
    }
  };

  const handleChangePassword = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await cognivizApi.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword('');
      setNewPassword('');
      setMsg('Password changed successfully.');
    } catch (err) {
      setMsg((err as Error).message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">User Profile</h1>
        <p className="text-sm text-slate-400">
          Manage your analyst identity, role permissions, and account credentials.
        </p>
      </div>

      {msg && (
        <div className="rounded-lg border border-accent/40 bg-accent/10 px-4 py-2 text-xs text-slate-200">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form
          onSubmit={handleSaveProfile}
          className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-4"
        >
          <h2 className="text-sm font-semibold text-white">Profile Details</h2>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Email</label>
            <input
              disabled
              value={user?.email ?? ''}
              className="w-full rounded-lg border border-surface-700 bg-surface-800/50 px-3 py-2 text-sm text-slate-400"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Full Name</label>
            <input
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Job Title</label>
            <input
              value={jobTitle}
              onChange={(e) => setJobTitle(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Organization</label>
            <input
              value={organization}
              onChange={(e) => setOrganization(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            />
          </div>
          <button
            type="submit"
            className="rounded-lg bg-accent px-4 py-2 text-xs font-semibold text-white"
          >
            Save Profile
          </button>
        </form>

        <div className="space-y-6">
          <form
            onSubmit={handleChangePassword}
            className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-4"
          >
            <h2 className="text-sm font-semibold text-white">Security & Password</h2>
            <input
              type="password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="Current password"
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            />
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="New password (min 8 characters)"
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            />
            <button
              type="submit"
              className="rounded-lg border border-surface-700 bg-surface-800 px-4 py-2 text-xs font-semibold text-white hover:border-accent"
            >
              Update Password
            </button>
          </form>

          <div className="rounded-xl border border-surface-700 bg-surface-900 p-5 text-xs space-y-2">
            <h2 className="text-sm font-semibold text-white">Role & Workspaces</h2>
            <div className="text-slate-300">
              Platform Role:{' '}
              <span className="rounded bg-accent/20 px-2 py-0.5 text-accent">
                {user?.role?.name ?? 'analyst'}
              </span>
            </div>
            <div className="text-slate-400">
              Accessible Workspaces: {workspaces.map((w) => w.name).join(', ')}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
