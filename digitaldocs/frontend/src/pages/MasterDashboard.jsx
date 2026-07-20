import { useCallback, useEffect, useRef, useState } from 'react'
import DashboardLayout from '../components/DashboardLayout.jsx'
import { MasterRoute } from '../components/ProtectedRoute.jsx'
import ConfirmModal from '../components/ConfirmModal.jsx'
import { IconUser, IconLock, IconArrow, IconPlus, IconEdit, IconTrash } from '../components/Icons.jsx'
import { useAuth } from '../context/AuthContext.jsx'

const emptyForm = { userId: '', password: '', name: '' }

function MasterDashboardContent() {
  const { createUser, updateUser, deleteUser, fetchUsers } = useAuth()
  const formRef = useRef(null)
  const [mode, setMode] = useState('add')
  const [form, setForm] = useState(emptyForm)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [users, setUsers] = useState([])
  const [loadingUsers, setLoadingUsers] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [deleting, setDeleting] = useState(false)

  const loadUsers = useCallback(async () => {
    setLoadingUsers(true)
    try {
      setUsers(await fetchUsers())
    } catch (err) {
      setError(err.message)
    } finally {
      setLoadingUsers(false)
    }
  }, [fetchUsers])

  useEffect(() => {
    loadUsers()
  }, [loadUsers])

  const focusForm = () => {
    formRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const startAdd = () => {
    setMode('add')
    setForm(emptyForm)
    setError('')
    setSuccess('')
    focusForm()
  }

  const startEdit = (user) => {
    setMode('edit')
    setForm({ userId: user.userId, name: user.name || '', password: '' })
    setError('')
    setSuccess('')
    focusForm()
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')

    if (mode === 'add' && form.password.length < 4) {
      setError('Password must be at least 4 characters.')
      return
    }
    if (mode === 'edit' && form.password && form.password.length < 4) {
      setError('Password must be at least 4 characters.')
      return
    }

    setSubmitting(true)
    const result = mode === 'edit'
      ? await updateUser(form)
      : await createUser(form)
    setSubmitting(false)

    if (!result.ok) {
      setError(result.error)
      return
    }

    setSuccess(
      mode === 'edit'
        ? `User "${form.userId.trim()}" updated.`
        : `User "${form.userId.trim()}" created.`,
    )
    setMode('add')
    setForm(emptyForm)
    await loadUsers()
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    setError('')
    setSuccess('')
    const result = await deleteUser(deleteTarget.userId)
    setDeleting(false)

    if (!result.ok) {
      setError(result.error)
      setDeleteTarget(null)
      return
    }

    setSuccess(`User "${deleteTarget.userId}" deleted.`)
    if (mode === 'edit' && form.userId === deleteTarget.userId) {
      setMode('add')
      setForm(emptyForm)
    }
    setDeleteTarget(null)
    await loadUsers()
  }

  return (
    <DashboardLayout
      role="master"
      title="Master Dashboard"
      subtitle="Create user accounts with a unique User ID and password. New users can sign in from the user login page."
    >
      <div className="dash-grid">
        <form ref={formRef} className="dash-card reveal" onSubmit={handleSubmit}>
          <div className="dash-card-head">
            <h2>{mode === 'edit' ? 'Edit User' : 'Create User'}</h2>
            <p>
              {mode === 'edit'
                ? 'Update name or password for this User ID.'
                : 'Generate a User ID + password for Digital Document Generator access.'}
            </p>
          </div>

          {error && <p className="auth-error">{error}</p>}
          {success && <p className="auth-success">{success}</p>}

          <div className="field">
            <label htmlFor="new-user-id">User ID</label>
            <div className="input-wrap">
              <IconUser width="18" height="18" />
              <input
                id="new-user-id"
                type="text"
                placeholder="e.g. user001"
                required
                readOnly={mode === 'edit'}
                value={form.userId}
                onChange={(e) => setForm({ ...form, userId: e.target.value })}
              />
            </div>
          </div>

          <div className="field">
            <label htmlFor="new-user-name">Name (optional)</label>
            <div className="input-wrap">
              <IconUser width="18" height="18" />
              <input
                id="new-user-name"
                type="text"
                placeholder="Beneficiary operator name"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
            </div>
          </div>

          <div className="field">
            <label htmlFor="new-user-password">
              {mode === 'edit' ? 'New password (optional)' : 'Password'}
            </label>
            <div className="input-wrap">
              <IconLock width="18" height="18" />
              <input
                id="new-user-password"
                type="password"
                placeholder={mode === 'edit' ? 'Leave blank to keep current' : 'Set a password'}
                required={mode === 'add'}
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
              />
            </div>
          </div>

          <div className="dash-form-actions">
            <button type="submit" className="btn btn-primary full-btn" disabled={submitting}>
              {submitting
                ? (mode === 'edit' ? 'Saving…' : 'Creating…')
                : (mode === 'edit' ? 'Save Changes' : 'Create User ID + Password')}
              <IconArrow width="18" height="18" />
            </button>
            {mode === 'edit' && (
              <button type="button" className="btn btn-outline full-btn" onClick={startAdd}>
                Cancel edit
              </button>
            )}
          </div>
        </form>

        <div className="dash-card reveal">
          <div className="dash-card-head dash-card-head--row">
            <div>
              <h2>Registered Users</h2>
              <p>{users.length} user{users.length !== 1 ? 's' : ''} in the system.</p>
            </div>
            <button type="button" className="btn btn-primary btn-sm" onClick={startAdd}>
              <IconPlus width="16" height="16" /> Add
            </button>
          </div>

          {loadingUsers ? (
            <p className="dash-empty">Loading users…</p>
          ) : users.length === 0 ? (
            <p className="dash-empty">No users yet. Click Add to create the first account.</p>
          ) : (
            <ul className="user-list">
              {users.map((u) => (
                <li key={u.userId} className="user-list-item">
                  <div className="user-list-info">
                    <strong>{u.userId}</strong>
                    {u.name && <span className="user-list-name">{u.name}</span>}
                  </div>
                  <div className="user-list-actions">
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      onClick={() => startEdit(u)}
                      title={`Edit ${u.userId}`}
                    >
                      <IconEdit width="14" height="14" /> Edit
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger-outline btn-sm"
                      onClick={() => setDeleteTarget(u)}
                      title={`Delete ${u.userId}`}
                    >
                      <IconTrash width="14" height="14" /> Delete
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete user?"
        message={
          deleteTarget
            ? `Are you sure you want to delete "${deleteTarget.userId}"? This cannot be undone.`
            : ''
        }
        yesLabel={deleting ? 'Deleting…' : 'Yes'}
        noLabel="No"
        busy={deleting}
        onYes={confirmDelete}
        onNo={() => setDeleteTarget(null)}
      />
    </DashboardLayout>
  )
}

export default function MasterDashboard() {
  return (
    <MasterRoute>
      <MasterDashboardContent />
    </MasterRoute>
  )
}
