export default function ConfirmModal({
  open,
  title = 'Are you sure?',
  message = '',
  yesLabel = 'Yes',
  noLabel = 'No',
  onYes,
  onNo,
  busy = false,
}) {
  if (!open) return null

  return (
    <div className="confirm-overlay" role="presentation" onClick={busy ? undefined : onNo}>
      <div
        className="confirm-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="confirm-modal-title"
        onClick={(e) => e.stopPropagation()}
      >
        <h3 id="confirm-modal-title">{title}</h3>
        {message && <p>{message}</p>}
        <div className="confirm-actions">
          <button type="button" className="btn btn-primary" onClick={onYes} disabled={busy}>
            {yesLabel}
          </button>
          <button type="button" className="btn btn-outline" onClick={onNo} disabled={busy}>
            {noLabel}
          </button>
        </div>
      </div>
    </div>
  )
}
