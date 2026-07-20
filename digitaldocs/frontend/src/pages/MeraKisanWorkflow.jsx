import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import DashboardLayout from '../components/DashboardLayout.jsx'
import { UserRoute } from '../components/ProtectedRoute.jsx'
import { IconUpload, IconGear, IconDoc, IconArrow, IconCheck } from '../components/Icons.jsx'
import { EMPTY_FARMER, FIELD_LABELS } from '../mera-kisan/constants.js'
import {
  checkHealth,
  extractFromPdf,
  getCardPreview,
  generateCardPdf,
  generateCardJpg,
  uploadPhoto,
  validateFarmerData,
} from '../mera-kisan/services/api.js'
import { useAuth } from '../context/AuthContext.jsx'
import { recordFarmerDownload } from '../utils/downloadHistory.js'
import './MeraKisanWorkflow.css'

const STEPS = [
  { key: 'upload', label: 'Upload', Icon: IconUpload },
  { key: 'process', label: 'Process', Icon: IconGear },
  { key: 'download', label: 'Download', Icon: IconDoc },
]

const TEXT_FIELDS = [
  'name', 'dob', 'aadhaar', 'mobile', 'father_name',
  'address', 'state', 'sub_district', 'village',
  'survey_no', 'area', 'farmer_id',
]

function MeraKisanContent() {
  const { session } = useAuth()
  const [step, setStep] = useState(0)
  const [file, setFile] = useState(null)
  const [farmerData, setFarmerData] = useState({ ...EMPTY_FARMER })
  const [photoBase64, setPhotoBase64] = useState(null)
  const [preview, setPreview] = useState({ front: null, back: null })
  const [missingFields, setMissingFields] = useState([])
  const [warnings, setWarnings] = useState([])
  const [errors, setErrors] = useState([])
  const [validationErrors, setValidationErrors] = useState([])
  const [backendOnline, setBackendOnline] = useState(null)
  const [extracting, setExtracting] = useState(false)
  const [progress, setProgress] = useState(0)
  const [progressMessage, setProgressMessage] = useState('Processing…')
  const [previewLoading, setPreviewLoading] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [exportingJpg, setExportingJpg] = useState(false)
  const [printing, setPrinting] = useState(false)
  const [extracted, setExtracted] = useState(false)

  useEffect(() => {
    checkHealth()
      .then(() => setBackendOnline(true))
      .catch(() => setBackendOnline(false))
  }, [])

  const refreshPreview = useCallback(async (data, photo) => {
    if (!backendOnline) return
    const hasData = Object.values(data).some((v) => v?.trim?.())
    if (!hasData) return
    setPreviewLoading(true)
    try {
      const images = await getCardPreview(data, photo)
      setPreview({ front: images.front, back: images.back })
    } catch (err) {
      setWarnings((w) => [...new Set([...w, err.message])])
    } finally {
      setPreviewLoading(false)
    }
  }, [backendOnline])

  useEffect(() => {
    if (step < 1 || !extracted) return
    const timer = setTimeout(() => refreshPreview(farmerData, photoBase64), 600)
    return () => clearTimeout(timer)
  }, [farmerData, photoBase64, refreshPreview, step, extracted])

  const handleUpload = async (e) => {
    const picked = e.target.files?.[0]
    if (!picked) return
    if (!picked.name.toLowerCase().endsWith('.pdf')) {
      setErrors(['Please upload a Farmer Registry PDF file.'])
      return
    }
    setFile(picked)
    setErrors([])
    setWarnings([])
    setStep(1)
    setExtracted(false)
    setProgress(5)
    setProgressMessage('Waking card server…')
    setExtracting(true)

    try {
      // Wake Render free instance before heavy extract
      try {
        await checkHealth()
        setBackendOnline(true)
      } catch {
        setProgressMessage('Server waking up, please wait…')
        await new Promise((r) => setTimeout(r, 4000))
        await checkHealth()
        setBackendOnline(true)
      }

      setProgressMessage('Uploading PDF…')
      const result = await extractFromPdf(picked, {
        onProgress: ({ progress: value, message }) => {
          setProgress(value)
          if (message) setProgressMessage(message)
        },
      })
      setProgress(100)
      setProgressMessage('Done')
      setFarmerData({ ...EMPTY_FARMER, ...result.data })
      setPhotoBase64(result.photo_base64)
      setMissingFields(result.missing_fields || [])
      const nextWarnings = [...(result.warnings || [])]
      if (result.extraction_method) {
        nextWarnings.push(`Extraction method: ${result.extraction_method.replace(/_/g, ' ')}`)
      }
      setWarnings(nextWarnings)
      setExtracted(true)
      setBackendOnline(true)
    } catch (err) {
      setProgress(0)
      setProgressMessage('Processing…')
      setErrors([err.message || 'Failed to extract PDF'])
      setStep(0)
    } finally {
      setExtracting(false)
    }
  }

  const handleFieldChange = (key, value) => {
    setFarmerData((prev) => ({ ...prev, [key]: value }))
    setMissingFields((prev) => prev.filter((f) => f !== key))
  }

  const handlePhotoUpload = async (e) => {
    const picked = e.target.files?.[0]
    if (!picked) return
    try {
      const result = await uploadPhoto(picked)
      setPhotoBase64(result.photo_base64)
    } catch (err) {
      setErrors([err.message])
    }
  }

  const goDownload = () => {
    setValidationErrors([])
    setStep(2)
  }

  const handleExportPdf = async () => {
    setExporting(true)
    setValidationErrors([])
    setErrors([])
    try {
      const validation = await validateFarmerData(farmerData)
      if (!validation.valid) {
        setValidationErrors(validation.errors)
        setStep(1)
        return
      }
      const blob = await generateCardPdf(farmerData, photoBase64)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `kisan_card_${farmerData.farmer_id || farmerData.name || 'farmer'}.pdf`.replace(/\s+/g, '_')
      a.click()
      URL.revokeObjectURL(url)
      try {
        await recordFarmerDownload({
          userId: session?.userId,
          farmerData,
          photoBase64,
          format: 'pdf',
        })
      } catch (saveErr) {
        setErrors([`PDF downloaded, but backend save failed: ${saveErr.message}`])
      }
    } catch (err) {
      setErrors([err.message])
    } finally {
      setExporting(false)
    }
  }

  const handleExportJpg = async () => {
    setExportingJpg(true)
    setValidationErrors([])
    setErrors([])
    try {
      const validation = await validateFarmerData(farmerData)
      if (!validation.valid) {
        setValidationErrors(validation.errors)
        setStep(1)
        return
      }
      const blob = await generateCardJpg(farmerData, photoBase64)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `kisan_card_${farmerData.farmer_id || farmerData.name || 'farmer'}.jpg`.replace(/\s+/g, '_')
      a.click()
      URL.revokeObjectURL(url)
      try {
        await recordFarmerDownload({
          userId: session?.userId,
          farmerData,
          photoBase64,
          format: 'jpg',
        })
      } catch (saveErr) {
        setErrors([`JPG downloaded, but backend save failed: ${saveErr.message}`])
      }
    } catch (err) {
      setErrors([err.message])
    } finally {
      setExportingJpg(false)
    }
  }

  const handlePrint = async () => {
    setPrinting(true)
    setValidationErrors([])
    setErrors([])
    try {
      const validation = await validateFarmerData(farmerData)
      if (!validation.valid) {
        setValidationErrors(validation.errors)
        setStep(1)
        return
      }
      const blob = await generateCardPdf(farmerData, photoBase64)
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
      try {
        await recordFarmerDownload({
          userId: session?.userId,
          farmerData,
          photoBase64,
          format: 'print',
        })
      } catch (saveErr) {
        setErrors([`Printed, but backend save failed: ${saveErr.message}`])
      }
    } catch (err) {
      setErrors([err.message])
    } finally {
      setPrinting(false)
    }
  }

  const reset = () => {
    setStep(0)
    setFile(null)
    setFarmerData({ ...EMPTY_FARMER })
    setPhotoBase64(null)
    setPreview({ front: null, back: null })
    setMissingFields([])
    setWarnings([])
    setErrors([])
    setValidationErrors([])
    setProgress(0)
    setExtracting(false)
    setExtracted(false)
  }

  const errorSet = new Set(validationErrors.map((e) => e.toLowerCase()))
  const fieldError = (key) => {
    const label = (FIELD_LABELS[key] || key).toLowerCase()
    return [...errorSet].find((e) => e.includes(label) || e.includes(key.replace('_', ' ')))
  }

  return (
    <DashboardLayout
      role="user"
      title="Mera Kisan Card"
      subtitle="Upload Farmer Registry PDF and generate printable Kisan card PDFs."
    >
      <Link to="/user/dashboard" className="back-link reveal">← Back to dashboard</Link>

      {backendOnline === false && (
        <div className="mk-alert mk-alert--error reveal" role="alert">
          Card API is offline. Please try again in a moment, or contact your admin.
        </div>
      )}
      {errors.length > 0 && (
        <div className="mk-alert mk-alert--error reveal">
          <ul>{errors.map((m, i) => <li key={i}>{m}</li>)}</ul>
          <button type="button" className="mk-alert-dismiss" onClick={() => setErrors([])} aria-label="Dismiss">×</button>
        </div>
      )}
      {warnings.length > 0 && step >= 1 && (
        <div className="mk-alert mk-alert--warn reveal">
          <ul>{warnings.map((m, i) => <li key={i}>{m}</li>)}</ul>
          <button type="button" className="mk-alert-dismiss" onClick={() => setWarnings([])} aria-label="Dismiss">×</button>
        </div>
      )}

      <div className="workflow-steps reveal">
        {STEPS.map((s, i) => (
          <div
            key={s.key}
            className={
              'workflow-step'
              + (i <= step ? ' is-active' : '')
              + (i < step ? ' is-done' : '')
            }
          >
            <div className="workflow-step-icon"><s.Icon width="18" height="18" /></div>
            <span>{s.label}</span>
            {i < STEPS.length - 1 && <div className="workflow-step-line" />}
          </div>
        ))}
      </div>

      {step === 0 && (
        <div className="dash-card workflow-panel reveal">
          <p className="sub">Select a Farmer Registry PDF to begin.</p>
          <label className="upload-zone">
            <IconUpload width="32" height="32" />
            <span>{file ? file.name : 'Click to choose a file'}</span>
            <input
              type="file"
              accept="application/pdf"
              hidden
              disabled={backendOnline === false}
              onChange={handleUpload}
            />
          </label>
        </div>
      )}

      {step === 1 && (
        <div className="dash-card mk-process-panel reveal">
          {extracting && (
            <>
              <h2>Step 2 — Process</h2>
              <p className="sub">Extracting fields from <strong>{file?.name}</strong>…</p>
              <div className="progress-bar">
                <div className="progress-fill" style={{ width: `${progress}%` }} />
              </div>
              <p className="progress-label">{progressMessage} {progress}%</p>
            </>
          )}

          {!extracting && extracted && (
            <>
              <div className="process-done" style={{ marginBottom: 20 }}>
                <IconCheck width="22" height="22" />
                <span>Processing complete. Review details, then continue to download.</span>
              </div>

              <div className="mk-process-grid">
                <div className="mk-form-block">
                  <h3 className="mk-section-title">Review &amp; edit details</h3>

                  <div className="mk-photo-row">
                    <div className="mk-photo-box">
                      {photoBase64 ? (
                        <img src={`data:image/jpeg;base64,${photoBase64}`} alt="Farmer" />
                      ) : (
                        <span>No Photo</span>
                      )}
                    </div>
                    <div>
                      <p className="mk-photo-label">Farmer Photograph</p>
                      <label className="btn btn-outline btn-sm">
                        Upload Photo
                        <input type="file" accept="image/*" hidden onChange={handlePhotoUpload} />
                      </label>
                    </div>
                  </div>

                  <div className="mk-fields">
                    {TEXT_FIELDS.map((key) => (
                      <div key={key} className={key === 'address' ? 'mk-field mk-field--full' : 'mk-field'}>
                        <label htmlFor={key}>
                          {FIELD_LABELS[key]}
                          {missingFields.includes(key) && <span className="mk-req">*</span>}
                        </label>
                        {key === 'address' ? (
                          <textarea
                            id={key}
                            rows={2}
                            className={missingFields.includes(key) || fieldError(key) ? 'is-warn' : ''}
                            value={farmerData[key] || ''}
                            onChange={(e) => handleFieldChange(key, e.target.value)}
                          />
                        ) : (
                          <input
                            id={key}
                            type="text"
                            placeholder={key === 'dob' ? 'DD/MM/YYYY' : undefined}
                            className={missingFields.includes(key) || fieldError(key) ? 'is-warn' : ''}
                            value={farmerData[key] || ''}
                            onChange={(e) => handleFieldChange(key, e.target.value)}
                          />
                        )}
                        {fieldError(key) && <p className="mk-field-err">{fieldError(key)}</p>}
                      </div>
                    ))}

                    <div className="mk-field">
                      <label htmlFor="gender">
                        Gender
                        {missingFields.includes('gender') && <span className="mk-req">*</span>}
                      </label>
                      <select
                        id="gender"
                        className={missingFields.includes('gender') ? 'is-warn' : ''}
                        value={farmerData.gender || ''}
                        onChange={(e) => handleFieldChange('gender', e.target.value)}
                      >
                        <option value="">Select</option>
                        <option value="Male">Male</option>
                        <option value="Female">Female</option>
                        <option value="Other">Other</option>
                      </select>
                    </div>
                  </div>

                  <button type="button" className="btn btn-primary" style={{ marginTop: 16 }} onClick={goDownload}>
                    Continue to download <IconArrow width="18" height="18" />
                  </button>
                </div>

                <div className="mk-preview-block">
                  <h3 className="mk-section-title">Live card preview</h3>
                  <div className="mk-preview-faces" id="print-area">
                    {['Front', 'Back'].map((title, i) => {
                      const src = i === 0 ? preview.front : preview.back
                      return (
                        <div key={title} className="mk-preview-face">
                          <p className="mk-preview-label">{title}</p>
                          <div className="mk-preview-frame">
                            {previewLoading ? (
                              <span className="mk-preview-empty">Generating…</span>
                            ) : src ? (
                              <img src={`data:image/png;base64,${src}`} alt={title} />
                            ) : (
                              <span className="mk-preview-empty">Preview will appear here</span>
                            )}
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {step === 2 && (
        <div className="dash-card workflow-panel reveal">
          <h2>Step 3 — Download Result</h2>
          <p className="sub">Your Mera Kisan Card document has been generated successfully.</p>
          <div className="download-actions">
            <button
              type="button"
              className="btn btn-primary btn-lg"
              disabled={exporting || exportingJpg || printing}
              onClick={handleExportPdf}
            >
              {exporting ? 'Exporting…' : 'Download PDF'} <IconDoc width="18" height="18" />
            </button>
            <button
              type="button"
              className="btn btn-outline"
              disabled={exporting || exportingJpg || printing}
              onClick={handleExportJpg}
            >
              {exportingJpg ? 'Exporting…' : 'Download JPG'}
            </button>
            <button
              type="button"
              className="btn btn-outline"
              disabled={!preview.front || exporting || exportingJpg || printing}
              onClick={handlePrint}
            >
              {printing ? 'Preparing…' : 'Print Card'}
            </button>
            <button type="button" className="btn btn-outline" onClick={reset}>
              Process another file
            </button>
          </div>
        </div>
      )}
    </DashboardLayout>
  )
}

export default function MeraKisanWorkflow() {
  return (
    <UserRoute>
      <MeraKisanContent />
    </UserRoute>
  )
}
