export const EMPTY_FARMER = {
  name: '',
  dob: '',
  gender: '',
  aadhaar: '',
  mobile: '',
  father_name: '',
  address: '',
  state: '',
  sub_district: '',
  village: '',
  survey_no: '',
  area: '',
  farmer_id: '',
};

export const FIELD_LABELS = {
  name: 'Farmer Name',
  dob: 'Date of Birth',
  gender: 'Gender',
  aadhaar: 'Aadhaar Number',
  mobile: 'Mobile Number',
  father_name: 'C/O (Father / Care Of)',
  address: 'Address',
  state: 'State',
  sub_district: 'District',
  village: 'Village',
  survey_no: 'Survey Number(s)',
  area: 'Area',
  farmer_id: 'Farmer Enrollment Number',
};

export const STORAGE_KEY = 'mera-kisan-card-state';

/** Print size per card face (px) */
export const PRINT_CARD_WIDTH_PX = 482;
export const PRINT_CARD_HEIGHT_PX = 309;

/** Smaller on-screen live preview (same aspect ratio) */
export const PREVIEW_CARD_WIDTH_PX = 340;
export const PREVIEW_CARD_HEIGHT_PX = 218;

export const CARD_WIDTH_PX = PRINT_CARD_WIDTH_PX;
export const CARD_HEIGHT_PX = PRINT_CARD_HEIGHT_PX;
