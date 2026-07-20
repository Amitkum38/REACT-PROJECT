import {
  PREVIEW_CARD_WIDTH_PX,
  PREVIEW_CARD_HEIGHT_PX,
  PRINT_CARD_WIDTH_PX,
  PRINT_CARD_HEIGHT_PX,
} from '../constants';

function CardFace({ title, imageSrc, loading }) {
  return (
    <div className="print-card flex min-w-0 flex-col items-center">
      <p className="print-card-label mb-2 text-xs font-bold uppercase tracking-wider text-kisan-700">
        {title}
      </p>
      <div className="preview-card-frame print-card-frame relative overflow-hidden rounded-xl border-2 border-kisan-500/20 bg-white shadow-lg">
        <div className="h-full w-full">
          {loading ? (
            <div className="flex h-full items-center justify-center bg-kisan-50 text-xs text-gray-500">
              Generating preview…
            </div>
          ) : imageSrc ? (
            <img
              src={`data:image/png;base64,${imageSrc}`}
              alt={title}
              className="print-card-image h-full w-full object-contain"
            />
          ) : (
            <div className="flex h-full flex-col items-center justify-center bg-gradient-to-br from-kisan-50 to-white p-2 text-center text-xs text-gray-400">
              <span className="text-2xl">🪪</span>
              <p className="mt-1 px-1">Upload a PDF to see live card preview</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function CardPreview({ frontImage, backImage, loading }) {
  return (
    <div className="min-w-0 space-y-4">
      <h2 className="print-hide text-sm font-bold uppercase tracking-wide text-kisan-700">
        Live Card Preview
      </h2>
      <div
        id="print-area"
        className="grid w-full max-w-full grid-cols-2 gap-3 sm:gap-4"
      >
        <CardFace title="Front" imageSrc={frontImage} loading={loading} />
        <CardFace title="Back" imageSrc={backImage} loading={loading} />
      </div>
      <p className="print-hide text-xs text-gray-500">
        Preview: {PREVIEW_CARD_WIDTH_PX} × {PREVIEW_CARD_HEIGHT_PX} px · Print:{' '}
        {PRINT_CARD_WIDTH_PX} × {PRINT_CARD_HEIGHT_PX} px
      </p>
    </div>
  );
}
