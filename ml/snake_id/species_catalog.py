"""Catalog of 28 major Indian snake species covered by the optional Phase 2 identification module.

Covers the Big Four, regional cobras/kraits/vipers/coral snakes, mildly venomous rear-fanged
species, and common non-venomous lookalikes encountered across India.

NOTE: Used purely for informational classification and NEVER for prescribing antivenom or dosage.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class SpeciesMetadata:
    species_id: str
    scientific_name: str
    common_name_en: str
    common_name_kn: str
    common_name_hi: str
    venom_status: str  # "venomous" | "non_venomous" | "mildly_venomous"
    is_big_four: bool


INDIAN_SNAKE_CATALOG: list[SpeciesMetadata] = [
    # --- Big Four (Medically Most Important Venomous) ---
    SpeciesMetadata(
        "naja_naja", "Naja naja", "Indian Spectacled Cobra", "ನಾಗರಹಾವು (ಭಾರತೀಯ ನಾಗರ)", "भारतीय नाग (कोबरा)", "venomous", True
    ),
    SpeciesMetadata(
        "daboia_russelii", "Daboia russelii", "Russell's Viper", "ಕೊಳಕುಮಂಡಲ (ರಸೆಲ್ ವೈಪರ್)", "रसेल्स वाइपर (दबोइया)", "venomous", True
    ),
    SpeciesMetadata("bungarus_caeruleus", "Bungarus caeruleus", "Common Krait", "ಕಟ್ಟು ಹಾವು (ಕ್ರೈಟ್)", "कॉमन करैत", "venomous", True),
    SpeciesMetadata(
        "echis_carinatus", "Echis carinatus", "Saw-scaled Viper", "ಗರುಡ ಮಂಡಲ / ಉರಿ ಮಂಡಲ", "सॉ-स्केल्ड वाइपर (फुरसा)", "venomous", True
    ),
    # --- Other Medically Important Venomous Indian Species ---
    SpeciesMetadata("naja_kaouthia", "Naja kaouthia", "Monocled Cobra", "ಒಂಟಿ ಚುಕ್ಕೆ ನಾಗರಹಾವು", "मोनोकल्ड कोबरा", "venomous", False),
    SpeciesMetadata("naja_oxiana", "Naja oxiana", "Caspian (Black) Cobra", "ಕಪ್ಪು ನಾಗರಹಾವು", "काला नाग (ऑक्सियाना)", "venomous", False),
    SpeciesMetadata("ophiophagus_hannah", "Ophiophagus hannah", "King Cobra", "ಕಾಳಿಂಗ ಸರ್ಪ", "किंग कोबरा (नागराज)", "venomous", False),
    SpeciesMetadata(
        "bungarus_fasciatus", "Bungarus fasciatus", "Banded Krait", "ಪಟ್ಟೆ ಕಟ್ಟು ಹಾವು", "बैंडेड करैत (अहिराज)", "venomous", False
    ),
    SpeciesMetadata("bungarus_niger", "Bungarus niger", "Greater Black Krait", "ಕಪ್ಪು ಕಟ್ಟು ಹಾವು", "ग्रेटर ब्लैक करैत", "venomous", False),
    SpeciesMetadata(
        "hypnale_hypnale", "Hypnale hypnale", "Hump-nosed Pit Viper", "ಮುಂಗುಸಿ ಮೂಗಿನ ವೈಪರ್", "हंप-नोज़्ड पिट वाइपर", "venomous", False
    ),
    SpeciesMetadata(
        "trimeresurus_gramineus",
        "Trimeresurus gramineus",
        "Bamboo Pit Viper",
        "ಹಸಿರು ಮಂಡಲ (ಬಿದಿರು ವೈಪರ್)",
        "बांस पिट वाइपर (हरा वाइपर)",
        "venomous",
        False,
    ),
    SpeciesMetadata(
        "trimeresurus_malabaricus",
        "Trimeresurus malabaricus",
        "Malabar Pit Viper",
        "ಮಲಬಾರ್ ಪಿಟ್ ವೈಪರ್",
        "मालाबार पिट वाइपर",
        "venomous",
        False,
    ),
    SpeciesMetadata(
        "trimeresurus_albolabris",
        "Trimeresurus albolabris",
        "White-lipped Pit Viper",
        "ಬಿಳಿ ತುಟಿ ಹಸಿರು ವೈಪರ್",
        "व्हाइट-लिप्ड पिट वाइपर",
        "venomous",
        False,
    ),
    SpeciesMetadata(
        "calliophis_melanurus", "Calliophis melanurus", "Slender Coral Snake", "ಹವಳದ ಹಾವು", "स्लेंडर कोरल स्नेक", "venomous", False
    ),
    SpeciesMetadata(
        "rhabdophis_subminiatus",
        "Rhabdophis subminiatus",
        "Red-necked Keelback",
        "ಕೆಂಪು ಕುತ್ತಿಗೆ ನೀರಾವು",
        "रेड-नेक्ड कीलबैक",
        "venomous",
        False,
    ),
    # --- Mildly Venomous Rear-Fanged Species ---
    SpeciesMetadata(
        "ahaetulla_nasuta",
        "Ahaetulla nasuta",
        "Long-nosed Green Vine Snake",
        "ಹಸಿರು ಬಳ್ಳಿ ಹಾವು",
        "हरा बेल सांप (वाइन स्नेक)",
        "mildly_venomous",
        False,
    ),
    SpeciesMetadata("boiga_trigonata", "Boiga trigonata", "Common Cat Snake", "ಬೆಕ್ಕು ಕಣ್ಣಿನ ಹಾವು", "कैट स्नेक", "mildly_venomous", False),
    SpeciesMetadata(
        "cerberus_rynchops",
        "Cerberus rynchops",
        "Dog-faced Water Snake",
        "ನಾಯಿ ಮುಖದ ನೀರಾವು",
        "डॉग-फेस्ड वॉटर स्नेक",
        "mildly_venomous",
        False,
    ),
    # --- Common Non-Venomous Indian Species ---
    SpeciesMetadata("ptyas_mucosa", "Ptyas mucosa", "Indian Rat Snake", "ಕೇರೆ ಹಾವು", "धामन (रैट स्नेक)", "non_venomous", False),
    SpeciesMetadata(
        "lycodon_aulicus", "Lycodon aulicus", "Common Wolf Snake", "ತೋಳ ಹಾವು (ನಿರುಪದ್ರವಿ)", "कॉमन वुल्फ स्नेक", "non_venomous", False
    ),
    SpeciesMetadata(
        "fowlea_piscator",
        "Fowlea piscator",
        "Checkered Keelback (Water Snake)",
        "ನೀರಾವು (ಕೆರೆ ಹಾವು)",
        "पानी का सांप (चेकर्ड कीलबैक)",
        "non_venomous",
        False,
    ),
    SpeciesMetadata("python_molurus", "Python molurus", "Indian Rock Python", "ಹೆಬ್ಬಾವು", "भारतीय अजगर", "non_venomous", False),
    SpeciesMetadata("eryx_conicus", "Eryx conicus", "Rough-scaled Sand Boa", "ಮಣ್ಣುಮುಕ್ಕ ಹಾವು", "रफ-स्केल्ड सैंड बोआ", "non_venomous", False),
    SpeciesMetadata("eryx_johnii", "Eryx johnii", "Red Sand Boa", "ಕೆಂಪು ಮಣ್ಣುಮುಕ್ಕ ಹಾವು", "रेड सैंड बोआ (दोमुहा)", "non_venomous", False),
    SpeciesMetadata(
        "coelognathus_helena", "Coelognathus helena", "Common Trinket Snake", "ಅಲಂಕಾರಿ ಹಾವು (ಟ್ರಿಂಕೆಟ್)", "ट्रिंकेट सांप", "non_venomous", False
    ),
    SpeciesMetadata(
        "oligodon_arnensis", "Oligodon arnensis", "Banded Kukri Snake", "ಕುಕ್ರಿ ಹಾವು", "बैंडेड कुकरी सांप", "non_venomous", False
    ),
    SpeciesMetadata(
        "dendrelaphis_tristis",
        "Dendrelaphis tristis",
        "Common Bronzeback Tree Snake",
        "ಮರದ ಹಾವು (ಬ್ರಾಂಜ್‌ಬ್ಯಾಕ್)",
        "ब्रॉन्ज़बैक ट्री स्नेक",
        "non_venomous",
        False,
    ),
    SpeciesMetadata(
        "amphiesma_stolatum", "Amphiesma stolatum", "Buff-striped Keelback", "ಪಟ್ಟೆ ನೀರಾವು", "बफ-स्ट्राइप्ड कीलबैक", "non_venomous", False
    ),
]

SPECIES_BY_ID: dict[str, SpeciesMetadata] = {s.species_id: s for s in INDIAN_SNAKE_CATALOG}
SCIENTIFIC_TO_ID: dict[str, str] = {s.scientific_name.lower(): s.species_id for s in INDIAN_SNAKE_CATALOG}
