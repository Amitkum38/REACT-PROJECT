import { useState } from 'react'

const CONTACT_EMAIL = 'amitkum9718.ak@gmail.com'

export default function Contact() {
  const [form, setForm] = useState({ name: '', email: '', message: '' })
  const [status, setStatus] = useState({ type: '', text: '' })
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    setStatus({ type: '', text: '' })

    try {
      const body = new FormData()
      body.append('name', form.name)
      body.append('email', form.email)
      body.append('message', form.message)
      body.append('_subject', 'Digital Docs — Contact message')
      body.append('_template', 'table')
      body.append('_captcha', 'false')

      const res = await fetch(`https://formsubmit.co/ajax/${CONTACT_EMAIL}`, {
        method: 'POST',
        body,
        headers: { Accept: 'application/json' },
      })

      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.message || 'Submit failed')

      setStatus({
        type: 'ok',
        text: `Thanks ${form.name}! Your message was sent to ${CONTACT_EMAIL}.`,
      })
      setForm({ name: '', email: '', message: '' })
    } catch {
      setStatus({
        type: 'err',
        text: `Could not send right now. Email us directly at ${CONTACT_EMAIL}.`,
      })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="page">
      <div className="container">
        <h1>Contact Us</h1>
        <p className="lead">Have a question or feedback? Send us a message and our team will reply within 24 hours.</p>

        <form className="auth-card" style={{ marginTop: 28 }} onSubmit={handleSubmit}>
          {status.text && (
            <p className={status.type === 'ok' ? 'auth-success' : 'auth-error'} style={{ marginBottom: 12 }}>
              {status.text}
            </p>
          )}

          <div className="field">
            <label htmlFor="c-name">Name</label>
            <input
              id="c-name"
              name="name"
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="Your name"
            />
          </div>
          <div className="field">
            <label htmlFor="c-email">Email</label>
            <input
              id="c-email"
              name="email"
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              placeholder="you@example.com"
            />
          </div>
          <div className="field">
            <label htmlFor="c-message">Message</label>
            <textarea
              id="c-message"
              name="message"
              required
              rows={4}
              value={form.message}
              onChange={(e) => setForm({ ...form, message: e.target.value })}
              placeholder="How can we help?"
              style={{ width: '100%', resize: 'vertical' }}
            />
          </div>
          <button type="submit" className="btn btn-primary full-btn" disabled={submitting}>
            {submitting ? 'Sending…' : 'Send Message'}
          </button>
          <p className="auth-foot" style={{ marginTop: 14 }}>
            Messages go to <strong>{CONTACT_EMAIL}</strong>
          </p>
        </form>
      </div>
    </section>
  )
}
