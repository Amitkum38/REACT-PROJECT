import { useCallback, useEffect, useState } from 'react';
import AppHeader from './components/AppHeader';
import AppFooter from './components/AppFooter';
import PdfUpload from './components/PdfUpload';
import FarmerForm from './components/FarmerForm';
import CardPreview from './components/CardPreview';
import StatusBanner from './components/StatusBanner';
import { EMPTY_FARMER } from './constants';
import { useAutoSave, loadSavedState } from './hooks/useAutoSave';
import {
  checkHealth,
  extractFromPdf,
  getCardPreview,
  generateCardPdf,
  generateCardJpg,
  uploadPhoto,
  validateFarmerData,
} from './services/api';

const saved = loadSavedState();

export default function App() {
  const [farmerData, setFarmerData] = useState(saved?.farmerData || { ...EMPTY_FARMER });
  const [photoBase64, setPhotoBase64] = useState(saved?.photoBase64 || null);
  const [preview, setPreview] = useState({ front: null, back: null });
  const [missingFields, setMissingFields] = useState([]);
  const [warnings, setWarnings] = useState([]);
  const [errors, setErrors] = useState([]);
  const [validationErrors, setValidationErrors] = useState([]);
  const [backendOnline, setBackendOnline] = useState(false);
  const [ocrAvailable, setOcrAvailable] = useState(null);
  const [extracting, setExtracting] = useState(false);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportingJpg, setExportingJpg] = useState(false);
  const [printing, setPrinting] = useState(false);

  useAutoSave({ farmerData, photoBase64 });

  useEffect(() => {
    checkHealth()
      .then((h) => {
        setBackendOnline(true);
        setOcrAvailable(h.ocr_available);
      })
      .catch(() => {
        setBackendOnline(false);
        setErrors(['Backend server is not running. Start the Python API on port 8000.']);
      });
  }, []);

  const refreshPreview = useCallback(async (data, photo) => {
    if (!backendOnline) return;
    const hasData = Object.values(data).some((v) => v?.trim?.());
    if (!hasData) return;

    setPreviewLoading(true);
    try {
      const images = await getCardPreview(data, photo);
      setPreview({ front: images.front, back: images.back });
    } catch (err) {
      setWarnings((w) => [...new Set([...w, err.message])]);
    } finally {
      setPreviewLoading(false);
    }
  }, [backendOnline]);

  useEffect(() => {
    const timer = setTimeout(() => {
      refreshPreview(farmerData, photoBase64);
    }, 600);
    return () => clearTimeout(timer);
  }, [farmerData, photoBase64, refreshPreview]);

  const handlePdfUpload = async (file) => {
    setExtracting(true);
    setErrors([]);
    setWarnings([]);
    try {
      const result = await extractFromPdf(file);
      setFarmerData(result.data);
      setPhotoBase64(result.photo_base64);
      setMissingFields(result.missing_fields || []);
      setWarnings(result.warnings || []);
      if (result.extraction_method) {
        setWarnings((w) => [
          ...w,
          `Extraction method: ${result.extraction_method.replace(/_/g, ' ')}`,
        ]);
      }
    } catch (err) {
      setErrors([err.message || 'Failed to extract PDF']);
    } finally {
      setExtracting(false);
    }
  };

  const handleFieldChange = (key, value) => {
    setFarmerData((prev) => ({ ...prev, [key]: value }));
    setMissingFields((prev) => prev.filter((f) => f !== key));
  };

  const handlePhotoUpload = async (file) => {
    try {
      const result = await uploadPhoto(file);
      setPhotoBase64(result.photo_base64);
    } catch (err) {
      setErrors([err.message]);
    }
  };

  const handleValidateAndExport = async () => {
    setExporting(true);
    setValidationErrors([]);
    try {
      const validation = await validateFarmerData(farmerData);
      if (!validation.valid) {
        setValidationErrors(validation.errors);
        return;
      }
      const blob = await generateCardPdf(farmerData, photoBase64);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `kisan_card_${farmerData.farmer_id || farmerData.name || 'farmer'}.pdf`.replace(
        /\s+/g,
        '_'
      );
      a.click();
      URL.revokeObjectURL(url);
      setWarnings((w) => [...w, 'Kisan card PDF exported successfully.']);
    } catch (err) {
      setErrors([err.message]);
    } finally {
      setExporting(false);
    }
  };

  const handleExportJpg = async () => {
    setExportingJpg(true);
    setValidationErrors([]);
    try {
      const validation = await validateFarmerData(farmerData);
      if (!validation.valid) {
        setValidationErrors(validation.errors);
        return;
      }
      const blob = await generateCardJpg(farmerData, photoBase64);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `kisan_card_${farmerData.farmer_id || farmerData.name || 'farmer'}.jpg`.replace(
        /\s+/g,
        '_'
      );
      a.click();
      URL.revokeObjectURL(url);
      setWarnings((w) => [...w, 'Kisan card JPG exported successfully.']);
    } catch (err) {
      setErrors([err.message]);
    } finally {
      setExportingJpg(false);
    }
  };

  const handlePrint = async () => {
    if (!preview.front) return;
    setPrinting(true);
    setValidationErrors([]);
    try {
      const validation = await validateFarmerData(farmerData);
      if (!validation.valid) {
        setValidationErrors(validation.errors);
        return;
      }
      const blob = await generateCardPdf(farmerData, photoBase64);
      const url = URL.createObjectURL(blob);
      const iframe = document.createElement('iframe');
      iframe.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0';
      iframe.src = url;
      document.body.appendChild(iframe);
      iframe.onload = () => {
        setTimeout(() => {
          iframe.contentWindow?.focus();
          iframe.contentWindow?.print();
        }, 300);
      };
      setTimeout(() => {
        URL.revokeObjectURL(url);
        iframe.remove();
      }, 120000);
    } catch (err) {
      setErrors([err.message]);
    } finally {
      setPrinting(false);
    }
  };

  const handleReset = () => {
    setFarmerData({ ...EMPTY_FARMER });
    setPhotoBase64(null);
    setPreview({ front: null, back: null });
    setMissingFields([]);
    setWarnings([]);
    setErrors([]);
    setValidationErrors([]);
    localStorage.removeItem('mera-kisan-card-state');
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-kisan-50/80 to-gray-50">
      <AppHeader backendOnline={backendOnline} ocrAvailable={ocrAvailable} />

      <main className="mx-auto grid max-w-[1600px] grid-cols-1 gap-6 p-6 lg:grid-cols-2 lg:items-start">
        {/* Left panel */}
        <div className="min-w-0 space-y-5">
          {errors.length > 0 && (
            <StatusBanner type="error" messages={errors} onDismiss={() => setErrors([])} />
          )}
          {warnings.length > 0 && (
            <StatusBanner type="warning" messages={warnings} onDismiss={() => setWarnings([])} />
          )}

          <PdfUpload
            onFileSelect={handlePdfUpload}
            loading={extracting}
            disabled={!backendOnline || extracting}
          />

          <FarmerForm
            data={farmerData}
            onChange={handleFieldChange}
            missingFields={missingFields}
            validationErrors={validationErrors}
            onPhotoUpload={handlePhotoUpload}
            photoPreview={photoBase64}
          />

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              className="btn-primary"
              onClick={handleValidateAndExport}
              disabled={!backendOnline || exporting || exportingJpg}
            >
              {exporting ? 'Exporting…' : 'Export PDF'}
            </button>
            <button
              type="button"
              className="btn-primary"
              onClick={handleExportJpg}
              disabled={!backendOnline || exporting || exportingJpg}
            >
              {exportingJpg ? 'Exporting…' : 'Export JPG'}
            </button>
            <button
              type="button"
              className="btn-secondary"
              onClick={handlePrint}
              disabled={!preview.front || printing || exporting || exportingJpg}
            >
              {printing ? 'Preparing…' : 'Print Card'}
            </button>
            <button type="button" className="btn-secondary" onClick={handleReset}>
              Reset
            </button>
          </div>
        </div>

        {/* Right panel */}
        <div className="min-w-0 overflow-hidden lg:sticky lg:top-6 lg:self-start">
          <CardPreview
            frontImage={preview.front}
            backImage={preview.back}
            loading={previewLoading}
          />
        </div>
      </main>
      <AppFooter />
    </div>
  );
}
