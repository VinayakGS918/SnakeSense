import type { Language } from "@/lib/types";
import { EN_LOCALE } from "./locales/en";
import { HI_LOCALE } from "./locales/hi";
import { KN_LOCALE } from "./locales/kn";
import { TA_LOCALE } from "./locales/ta";

export const SUPPORTED_LANGUAGES: Array<{ code: Language; label: string; nativeName: string }> = [
  { code: "en", label: "EN", nativeName: "English" },
  { code: "kn", label: "ಕನ್ನಡ", nativeName: "Kannada" },
  { code: "hi", label: "हिन्दी", nativeName: "Hindi" },
  { code: "ta", label: "தமிழ்", nativeName: "Tamil" },
];

export const MANUAL_LOCATION_PRESETS: Array<{
  id: string;
  label: string;
  lat: number;
  lon: number;
}> = [
  { id: "bengaluru_central", label: "Bengaluru Urban (Majestic / Central)", lat: 12.9716, lon: 77.5946 },
  { id: "bengaluru_south", label: "Bengaluru South (Koramangala / Jayanagar)", lat: 12.9293, lon: 77.6209 },
  { id: "ramanagara", label: "Ramanagara District HQ", lat: 12.7209, lon: 77.2799 },
  { id: "kanakapura", label: "Kanakapura Town", lat: 12.5462, lon: 77.4199 },
  { id: "mandya", label: "Mandya City", lat: 12.5236, lon: 76.8984 },
  { id: "mysuru", label: "Mysuru City", lat: 12.3133, lon: 76.6494 },
];

export const SYMPTOM_OPTIONS: Array<{
  id: string;
  labels: Record<Language, string>;
}> = [
  {
    id: "swelling",
    labels: {
      en: "Swelling / redness spreading at bite",
      kn: "ಕಚ್ಚಿದ ಜಾಗದಲ್ಲಿ ಊತ / ಕೆಂಪು",
      hi: "काटने की जगह सूजन / लालिमा",
      ta: "கடித்த இடத்தில் வீக்கம் / சிவப்பு பரவுதல்",
    },
  },
  {
    id: "severe_pain",
    labels: {
      en: "Severe pain",
      kn: "ತೀವ್ರ ನೋವು",
      hi: "तेज दर्द",
      ta: "கடுமையான வலி",
    },
  },
  {
    id: "bleeding",
    labels: {
      en: "Bleeding from bite / gums",
      kn: "ಗಾಯ ಅಥವಾ ವಸಡಿನಿಂದ ರಕ್ತಸ್ರಾವ",
      hi: "घाव या मसूड़ों से खून आना",
      ta: "கடி வாய் அல்லது ஈறுகளில் இரத்தப்போக்கு",
    },
  },
  {
    id: "ptosis_drooping_eyelids",
    labels: {
      en: "Drooping eyelids (ptosis) / blurred vision",
      kn: "ಕಣ್ಣುರೆಪ್ಪೆ ಜೋತುಬೀಳುವುದು / ಮಸುಕು ದೃಷ್ಟಿ",
      hi: "पलकों का झुकना / धुंधली दृष्टि",
      ta: "கண் இமை தொங்குதல் / மங்கலான பார்வை",
    },
  },
  {
    id: "breathing_difficulty",
    labels: {
      en: "Difficulty breathing or swallowing",
      kn: "ಉಸಿರಾಡಲು ಅಥವಾ ನುಂಗಲು ಕಷ್ಟ",
      hi: "सांस लेने या निगलने में कठिनाई",
      ta: "மூச்சு விடுவதில் அல்லது விழுங்குவதில் சிரமம்",
    },
  },
  {
    id: "nausea_vomiting",
    labels: {
      en: "Nausea / vomiting / dizziness",
      kn: "ವಾಂತಿ / ತಲೆತಿರುಗುವಿಕೆ",
      hi: "उल्टी / चक्कर आना",
      ta: "குமட்டல் / வாந்தி / தலைச்சுற்றல்",
    },
  },
];

// Modular registry: additional locales (e.g. te, mr) can be added by dropping a file in ./locales/
export const UI_TEXT: Record<Language, Record<string, string>> = {
  en: EN_LOCALE,
  kn: KN_LOCALE,
  hi: HI_LOCALE,
  ta: TA_LOCALE,
};
