import { FIELD_LABELS } from '../constants';

const TEXT_FIELDS = [
  'name', 'dob', 'aadhaar', 'mobile', 'father_name',
  'address', 'state', 'sub_district', 'village',
  'survey_no', 'area', 'farmer_id',
];

export default function FarmerForm({
  data,
  onChange,
  missingFields = [],
  validationErrors = [],
  onPhotoUpload,
  photoPreview,
}) {
  const errorSet = new Set(validationErrors.map((e) => e.toLowerCase()));

  const fieldError = (key) => {
    const label = FIELD_LABELS[key].toLowerCase();
    return [...errorSet].find((e) => e.includes(label) || e.includes(key.replace('_', ' ')));
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-bold uppercase tracking-wide text-kisan-700">
          Step 2 — Review & Edit Details
        </h2>
        {missingFields.length > 0 && (
          <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
            {missingFields.length} field(s) need attention
          </span>
        )}
      </div>

      <div className="rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
        <div className="mb-4 flex items-center gap-4">
          <div className="h-24 w-24 overflow-hidden rounded-sm border border-kisan-500/40 bg-white">
            {photoPreview ? (
              <img
                src={`data:image/jpeg;base64,${photoPreview}`}
                alt="Farmer"
                className="h-full w-full object-cover"
              />
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-gray-400">
                No Photo
              </div>
            )}
          </div>
          <div>
            <p className="text-sm font-medium text-gray-700">Farmer Photograph</p>
            <label className="btn-secondary mt-2 cursor-pointer text-xs">
              Upload Photo
              <input
                type="file"
                accept="image/*"
                className="hidden"
                onChange={(e) => e.target.files?.[0] && onPhotoUpload(e.target.files[0])}
              />
            </label>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {TEXT_FIELDS.map((key) => (
            <div key={key} className={key === 'address' ? 'sm:col-span-2' : ''}>
              <label className="label-field" htmlFor={key}>
                {FIELD_LABELS[key]}
                {missingFields.includes(key) && (
                  <span className="ml-1 text-amber-600">*</span>
                )}
              </label>
              {key === 'address' ? (
                <textarea
                  id={key}
                  rows={2}
                  className={`input-field ${fieldError(key) ? 'border-red-400' : ''} ${
                    missingFields.includes(key) ? 'border-amber-300 bg-amber-50/30' : ''
                  }`}
                  value={data[key]}
                  onChange={(e) => onChange(key, e.target.value)}
                />
              ) : key === 'dob' ? (
                <input
                  id={key}
                  type="text"
                  placeholder="DD/MM/YYYY"
                  className={`input-field ${fieldError(key) ? 'border-red-400' : ''} ${
                    missingFields.includes(key) ? 'border-amber-300 bg-amber-50/30' : ''
                  }`}
                  value={data[key]}
                  onChange={(e) => onChange(key, e.target.value)}
                />
              ) : (
                <input
                  id={key}
                  type="text"
                  className={`input-field ${fieldError(key) ? 'border-red-400' : ''} ${
                    missingFields.includes(key) ? 'border-amber-300 bg-amber-50/30' : ''
                  }`}
                  value={data[key]}
                  onChange={(e) => onChange(key, e.target.value)}
                />
              )}
              {fieldError(key) && (
                <p className="mt-1 text-xs text-red-600">{fieldError(key)}</p>
              )}
            </div>
          ))}

          <div>
            <label className="label-field" htmlFor="gender">
              Gender
              {missingFields.includes('gender') && (
                <span className="ml-1 text-amber-600">*</span>
              )}
            </label>
            <select
              id="gender"
              className={`input-field ${missingFields.includes('gender') ? 'border-amber-300 bg-amber-50/30' : ''}`}
              value={data.gender}
              onChange={(e) => onChange('gender', e.target.value)}
            >
              <option value="">Select</option>
              <option value="Male">Male</option>
              <option value="Female">Female</option>
              <option value="Other">Other</option>
            </select>
          </div>
        </div>
      </div>
    </div>
  );
}
