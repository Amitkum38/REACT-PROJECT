import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import DashboardLayout from '../components/DashboardLayout.jsx'
import { UserRoute } from '../components/ProtectedRoute.jsx'
import { useAuth } from '../context/AuthContext.jsx'
import { IconArrow, IconHeart, IconWheat, IconGear, IconDoc } from '../components/Icons.jsx'
import {
  getDailySummary,
  getTodayFarmerCount,
  getTodayDownloads,
  getDownloadById,
} from '../utils/downloadHistory.js'
import { generateCardPdf } from '../mera-kisan/services/api.js'

const SCHEMES = [
  {
    key: 'mera-kisan',
    name: 'Mera Kisan Card',
    sub: 'Auto-fill from Farmer Registry PDF',
    iconClass: 'ration',
    Icon: IconWheat,
    badge: 'Live'
  },
  {
    key: 'ayushman-card',
    name: 'Ayushman Card',
    sub: 'PMJAY health card',
    iconClass: 'ayushman',
    Icon: IconHeart
  },
  {
    key: 'demo',
    name: 'Demo',
    sub: 'Try the workflow',
    iconClass: 'abha',
    Icon: IconGear
  }
]

function formatTime(iso) {
  try {
    return new Date(iso).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ''
  }
}

function UserDashboardContent() {
  const navigate = useNavigate()
  const { session } = useAuth()
  const userId = session?.userId

  const [loading, setLoading] = useState(true)
  const [todayStats, setTodayStats] = useState({ downloads: 0, farmers: 0, records: [] })
  const [week, setWeek] = useState([])
  const [todayList, setTodayList] = useState([])
  const [printingId, setPrintingId] = useState(null)
  const [actionError, setActionError] = useState('')
  const [loadError, setLoadError] = useState('')

  const loadStats = useCallback(async () => {
    if (!userId) return
    setLoading(true)
    setLoadError('')
    try {
      const [stats, days, list] = await Promise.all([
        getTodayFarmerCount(userId),
        getDailySummary(userId, 7),
        getTodayDownloads(userId),
      ])
      setTodayStats(stats || { downloads: 0, farmers: 0, records: [] })
      setWeek(days || [])
      setTodayList(list || [])
    } catch (err) {
      setLoadError(err.message || 'Could not load download stats from backend.')
      setTodayStats({ downloads: 0, farmers: 0, records: [] })
      setWeek([])
      setTodayList([])
    } finally {
      setLoading(false)
    }
  }, [userId])

  useEffect(() => {
    loadStats()
    const onFocus = () => loadStats()
    window.addEventListener('focus', onFocus)
    return () => window.removeEventListener('focus', onFocus)
  }, [loadStats])

  const weekTotal = useMemo(
    () => week.reduce((sum, d) => sum + (d.farmers || 0), 0),
    [week]
  )
  const maxDay = Math.max(1, ...week.map((d) => d.farmers || 0))

  const handlePrint = async (id) => {
    setActionError('')
    setPrintingId(id)
    try {
      const record = await getDownloadById(id)
      if (!record?.farmerData) {
        throw new Error('Saved farmer data not found for this download.')
      }
      const blob = await generateCardPdf(record.farmerData, record.photoBase64)
      const url = URL.createObjectURL(blob)
      const iframe = document.createElement('iframe')
      iframe.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0'
      iframe.src = url
      document.body.appendChild(iframe)
      iframe.onload = () => {
        setTimeout(() => {
          iframe.contentWindow?.focus()
          iframe.contentWindow?.print()
        }, 300)
      }
      setTimeout(() => {
        URL.revokeObjectURL(url)
        iframe.remove()
      }, 120000)
    } catch (err) {
      setActionError(err.message || 'Print failed. Card API is offline.')
    } finally {
      setPrintingId(null)
    }
  }

  const handleReDownload = async (id) => {
    setActionError('')
    setPrintingId(id)
    try {
      const record = await getDownloadById(id)
      if (!record?.farmerData) {
        throw new Error('Saved farmer data not found for this download.')
      }
      const blob = await generateCardPdf(record.farmerData, record.photoBase64)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `kisan_card_${record.farmerId || record.farmerName || 'farmer'}.pdf`.replace(/\s+/g, '_')
      a.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      setActionError(err.message || 'Download failed. Card API is offline.')
    } finally {
      setPrintingId(null)
    }
  }

  return (
    <DashboardLayout
      role="user"
      title="User Dashboard"
      subtitle={session?.name
        ? `Welcome, ${session.name}. Track today’s farmer downloads and generate Kisan cards.`
        : `Welcome, ${session?.userId}. Track today’s farmer downloads and generate Kisan cards.`}
    >
      <div className="ud-stats reveal">
        <div className="ud-stat-card">
          <span className="ud-stat-label">Today — Farmers</span>
          <strong className="ud-stat-value">{loading ? '…' : todayStats.farmers}</strong>
          <span className="ud-stat-sub">
            {loading ? 'Loading…' : `${todayStats.downloads} download / print action(s)`}
          </span>
        </div>
        <div className="ud-stat-card">
          <span className="ud-stat-label">Last 7 days</span>
          <strong className="ud-stat-value">{loading ? '…' : weekTotal}</strong>
          <span className="ud-stat-sub">Unique farmer cards</span>
        </div>
        <div className="ud-stat-card ud-stat-card--chart">
          <span className="ud-stat-label">Per day (farmers)</span>
          <div className="ud-bars" aria-hidden="true">
            {[...week].reverse().map((d) => (
              <div key={d.date} className="ud-bar-col" title={`${d.label}: ${d.farmers}`}>
                <div
                  className="ud-bar"
                  style={{ height: `${Math.max(8, ((d.farmers || 0) / maxDay) * 100)}%` }}
                />
                <span>{d.label === 'Today' ? 'T' : String(d.label || '').slice(0, 2)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {loadError && (
        <div className="ud-action-error reveal" role="alert">
          {loadError}
          <button type="button" onClick={() => setLoadError('')}>×</button>
        </div>
      )}
      {actionError && (
        <div className="ud-action-error reveal" role="alert">
          {actionError}
          <button type="button" onClick={() => setActionError('')}>×</button>
        </div>
      )}

      <div className="dash-card ud-today reveal">
        <div className="ud-today-head">
          <div>
            <h2>Today’s farmer downloads</h2>
            <p className="sub" style={{ marginBottom: 0 }}>
              Saved on backend. Reprint anytime from here.
            </p>
          </div>
          <button type="button" className="btn btn-outline btn-sm" onClick={loadStats} disabled={loading}>
            {loading ? 'Loading…' : 'Refresh'}
          </button>
        </div>

        {!loading && todayList.length === 0 ? (
          <p className="dash-empty">
            No farmer cards yet today. Open <strong>Mera Kisan Card</strong>, generate a card, then it will show here.
          </p>
        ) : (
          <div className="ud-table-wrap">
            <table className="ud-table">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Farmer</th>
                  <th>Farmer ID</th>
                  <th>Village</th>
                  <th>Type</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {todayList.map((r) => (
                  <tr key={r.id}>
                    <td>{formatTime(r.createdAt)}</td>
                    <td>
                      <strong>{r.farmerName || '—'}</strong>
                      {r.mobile ? <span className="ud-meta">{r.mobile}</span> : null}
                    </td>
                    <td>{r.farmerId || '—'}</td>
                    <td>{r.village || '—'}</td>
                    <td>
                      <span className={`ud-format ud-format--${r.format}`}>
                        {r.format}
                      </span>
                    </td>
                    <td>
                      <div className="ud-row-actions">
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          disabled={printingId === r.id}
                          onClick={() => handlePrint(r.id)}
                        >
                          {printingId === r.id ? '…' : 'Print'}
                        </button>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          disabled={printingId === r.id}
                          onClick={() => handleReDownload(r.id)}
                        >
                          <IconDoc width="14" height="14" /> PDF
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <h2 className="ud-schemes-title reveal">Schemes</h2>
      <div className="schemes-grid schemes-grid--dash">
        {SCHEMES.map(({ Icon, ...s }, i) => (
          <button
            key={s.key}
            type="button"
            className="scheme-card reveal"
            style={{ '--i': i }}
            onClick={() => navigate(`/user/scheme/${s.key}`)}
          >
            {s.badge && <span className="pill">{s.badge}</span>}
            <div className={`scheme-icon ${s.iconClass}`}>
              <Icon width="26" height="26" />
            </div>
            <div className="scheme-text">
              <span className="scheme-name">{s.name}</span>
              <span className="scheme-sub">{s.sub}</span>
            </div>
            <span className="scheme-arrow"><IconArrow width="18" height="18" /></span>
          </button>
        ))}
      </div>

      <div className="workflow-hint reveal">
        <span className="kicker">Workflow</span>
        <p>
          Each scheme follows the same flow: <strong>Upload → Process → Download / Print</strong>.
          Download history is stored on the Python backend (SQLite).
        </p>
      </div>
    </DashboardLayout>
  )
}

export default function UserDashboard() {
  return (
    <UserRoute>
      <UserDashboardContent />
    </UserRoute>
  )
}
