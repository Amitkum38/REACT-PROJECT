import ConfirmModal from './ConfirmModal.jsx'

export default function LogoutConfirmModal({ open, onYes, onNo }) {
  return (
    <ConfirmModal
      open={open}
      title="Are you sure?"
      message="Do you want to logout?"
      yesLabel="Yes"
      noLabel="No"
      onYes={onYes}
      onNo={onNo}
    />
  )
}
