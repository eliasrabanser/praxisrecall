"""
Catalog of the synthetic test data (US-21).

The lists hold common German first and last names, street names and
entries typical for a general practice. Combined at random they
describe no real person. Telephone numbers come from the Berlin range
030 23125 000 to 999, which the Bundesnetzagentur keeps free for media
productions ("Drama Numbers"); e-mail addresses use the domain
example.org reserved for examples (RFC 2606).
"""

from praxisrecall.domain.appointments import AppointmentKind
from praxisrecall.domain.family_history import FamilyCondition, Relative

FEMALE_NAMES = (
    "Anna",
    "Maria",
    "Sophie",
    "Laura",
    "Julia",
    "Lena",
    "Sarah",
    "Katharina",
    "Christina",
    "Petra",
    "Monika",
    "Ursula",
    "Renate",
    "Helga",
    "Ingrid",
    "Brigitte",
    "Elke",
    "Karin",
    "Gabriele",
    "Claudia",
    "Andrea",
    "Stefanie",
    "Nicole",
    "Melanie",
    "Johanna",
    "Emma",
    "Mia",
    "Hannah",
    "Lea",
    "Charlotte",
    "Clara",
    "Greta",
    "Ida",
    "Erika",
    "Gisela",
    "Marianne",
    "Doris",
    "Ayşe",
    "Elif",
    "Agnieszka",
)
MALE_NAMES = (
    "Thomas",
    "Michael",
    "Andreas",
    "Stefan",
    "Peter",
    "Klaus",
    "Jürgen",
    "Wolfgang",
    "Hans",
    "Werner",
    "Dieter",
    "Uwe",
    "Frank",
    "Markus",
    "Christian",
    "Daniel",
    "Sebastian",
    "Tobias",
    "Florian",
    "Jan",
    "Lukas",
    "Felix",
    "Jonas",
    "Leon",
    "Paul",
    "Ben",
    "Elias",
    "Noah",
    "Max",
    "Matthias",
    "Bernd",
    "Helmut",
    "Horst",
    "Gerhard",
    "Manfred",
    "Rainer",
    "Ralf",
    "Mehmet",
    "Piotr",
    "Luca",
)
DIVERSE_NAMES = ("Alex", "Kim", "Robin", "Sascha", "Charlie", "Toni")
LAST_NAMES = (
    "Müller",
    "Schmidt",
    "Schneider",
    "Fischer",
    "Meyer",
    "Wagner",
    "Becker",
    "Schulz",
    "Hoffmann",
    "Schäfer",
    "Koch",
    "Bauer",
    "Richter",
    "Klein",
    "Wolf",
    "Schröder",
    "Neumann",
    "Schwarz",
    "Zimmermann",
    "Braun",
    "Krüger",
    "Hofmann",
    "Hartmann",
    "Schmitt",
    "Werner",
    "Schmitz",
    "Krause",
    "Meier",
    "Lehmann",
    "Schmid",
    "Schulze",
    "Maier",
    "Köhler",
    "Herrmann",
    "König",
    "Walter",
    "Mayer",
    "Huber",
    "Kaiser",
    "Fuchs",
    "Peters",
    "Scholz",
    "Möller",
    "Weiß",
    "Jung",
    "Hahn",
    "Schubert",
    "Vogel",
    "Friedrich",
    "Günther",
    "Berger",
    "Yılmaz",
    "Kaya",
    "Nowak",
    "Kowalski",
    "Rossi",
    "Petrović",
    "Demir",
    "Öztürk",
    "Ludwig",
)
STREETS = (
    "Lindenstraße",
    "Schillerstraße",
    "Goethestraße",
    "Gartenweg",
    "Am Mühlbach",
    "Birkenweg",
    "Bahnhofstraße",
    "Hauptstraße",
    "Kastanienallee",
    "Rosenweg",
    "Ahornweg",
    "Am Park",
    "Wiesenweg",
    "Bergstraße",
    "Kirchplatz",
    "Mozartstraße",
    "Uhlandstraße",
    "Eichendorffweg",
    "Seestraße",
    "Fontanestraße",
)
POSTAL_CODES = (
    "10115",
    "10437",
    "10585",
    "10967",
    "12043",
    "12163",
    "12437",
    "13086",
    "13353",
    "14055",
)
#: Telephone numbers for media productions (Bundesnetzagentur).
PHONE_PREFIX = "030 23125 "
EMAIL_DOMAIN = "example.org"

#: Chronic diagnoses: code, designation, minimum age, probability below
#: 50, from 50 and from 65 years, and the usual medication (substance,
#: dosage, schedule, external source or None).
CHRONIC_DIAGNOSES = (
    (
        "I10",
        "Essentielle (primäre) Hypertonie",
        30,
        (0.12, 0.35, 0.55),
        ("Ramipril", "5 mg", "1-0-0", None),
    ),
    (
        "E11.9",
        "Diabetes mellitus Typ 2 ohne Komplikationen",
        35,
        (0.05, 0.14, 0.22),
        ("Metformin", "1000 mg", "1-0-1", None),
    ),
    (
        "E78.0",
        "Reine Hypercholesterinämie",
        35,
        (0.08, 0.2, 0.25),
        ("Atorvastatin", "20 mg", "0-0-1", None),
    ),
    (
        "E03.9",
        "Hypothyreose, nicht näher bezeichnet",
        18,
        (0.06, 0.1, 0.1),
        ("Levothyroxin", "75 µg", "1-0-0, nüchtern", None),
    ),
    (
        "J45.9",
        "Asthma bronchiale, nicht näher bezeichnet",
        5,
        (0.08, 0.06, 0.05),
        ("Salbutamol Dosieraerosol", "100 µg", "bei Bedarf", None),
    ),
    (
        "J44.9",
        "Chronische obstruktive Lungenkrankheit",
        50,
        (0.0, 0.06, 0.1),
        (
            "Tiotropium",
            "18 µg",
            "1-0-0",
            "Pneumologische Facharztpraxis",
        ),
    ),
    (
        "I48.9",
        "Vorhofflimmern, nicht näher bezeichnet",
        60,
        (0.0, 0.03, 0.1),
        ("Apixaban", "5 mg", "1-0-1", "Kardiologische Facharztpraxis"),
    ),
    (
        "F32.9",
        "Depressive Episode, nicht näher bezeichnet",
        18,
        (0.06, 0.06, 0.04),
        ("Sertralin", "50 mg", "1-0-0", None),
    ),
    (
        "M17.9",
        "Gonarthrose, nicht näher bezeichnet",
        50,
        (0.0, 0.1, 0.2),
        ("Ibuprofen", "400 mg", "bei Bedarf, höchstens 3x täglich", None),
    ),
    (
        "K21.9",
        "Gastroösophageale Refluxkrankheit ohne Ösophagitis",
        25,
        (0.06, 0.1, 0.1),
        ("Pantoprazol", "20 mg", "1-0-0", None),
    ),
)
#: Acute diagnoses: code, designation, probability and the medication
#: taken for a few days (or None).
ACUTE_DIAGNOSES = (
    (
        "J06.9",
        "Akute Infektion der oberen Atemwege",
        0.3,
        None,
    ),
    (
        "J20.9",
        "Akute Bronchitis, nicht näher bezeichnet",
        0.12,
        ("Ambroxol", "30 mg", "1-1-1", None),
    ),
    (
        "M54.5",
        "Kreuzschmerz",
        0.15,
        ("Ibuprofen", "400 mg", "1-1-1", None),
    ),
    (
        "A09.9",
        "Gastroenteritis, nicht näher bezeichneten Ursprungs",
        0.1,
        None,
    ),
    (
        "N39.0",
        "Harnwegsinfektion, Lokalisation nicht näher bezeichnet",
        0.08,
        ("Fosfomycin", "3 g", "einmalig", None),
    ),
)
#: Allergies: trigger and reaction.
ALLERGIES = (
    ("Penicillin", "Hautausschlag (Urtikaria)"),
    ("Pollen (Birke, Gräser)", "Heuschnupfen, Augenjucken"),
    ("Hausstaubmilben", "Niesreiz, verstopfte Nase"),
    ("Erdnüsse", "Schwellung der Lippen, Atemnot"),
    ("Acetylsalicylsäure", "Asthmaanfall"),
    ("Jodhaltiges Kontrastmittel", "Übelkeit, Hautrötung"),
    ("Nickel", "Kontaktekzem"),
    ("Wespengift", "Starke Schwellung, Kreislaufreaktion"),
)
#: Cigarettes per day of smokers, before and after cutting down, and of
#: former smokers (US-24).
CIGARETTES_SMOKED = (5, 8, 10, 12, 15, 20, 25, 30)
CIGARETTES_BEFORE = (20, 25, 30, 40)
CIGARETTES_AFTER = (5, 8, 10, 12, 15)
CIGARETTES_FORMER = (10, 15, 20, 25, 30, 40)
#: Approximate age of relatives compared to the person, so that the age
#: at onset of a disease has already been reached (US-25).
RELATIVE_AGE_OFFSET = {
    Relative.MOTHER: 30,
    Relative.FATHER: 32,
    Relative.SISTER: 0,
    Relative.BROTHER: 0,
    Relative.MATERNAL_GRANDMOTHER: 58,
    Relative.MATERNAL_GRANDFATHER: 60,
    Relative.PATERNAL_GRANDMOTHER: 60,
    Relative.PATERNAL_GRANDFATHER: 62,
    Relative.MATERNAL_AUNT: 30,
    Relative.PATERNAL_AUNT: 32,
    Relative.PATERNAL_UNCLE: 32,
}
_M, _F = Relative.MOTHER, Relative.FATHER
_GRANDPARENTS = (
    Relative.MATERNAL_GRANDMOTHER,
    Relative.MATERNAL_GRANDFATHER,
    Relative.PATERNAL_GRANDMOTHER,
    Relative.PATERNAL_GRANDFATHER,
)
#: Diseases in the family history (US-25): relatives who may have had
#: them, earliest and latest age at onset, addition and weight.
FAMILY_DISEASES = (
    ((_M, _F), FamilyCondition.HYPERTENSION, 40, 70, None, 6),
    (
        (_F, Relative.PATERNAL_GRANDFATHER, Relative.MATERNAL_GRANDFATHER),
        FamilyCondition.CORONARY_DISEASE,
        48,
        78,
        None,
        4,
    ),
    ((_M,), FamilyCondition.CORONARY_DISEASE, 58, 82, None, 2),
    (_GRANDPARENTS, FamilyCondition.STROKE, 65, 88, None, 3),
    ((_M, _F, *_GRANDPARENTS), FamilyCondition.DIABETES, 45, 75, "Typ 2", 5),
    (
        (_M, _F, Relative.BROTHER),
        FamilyCondition.LIPID_DISORDER,
        30,
        60,
        None,
        2,
    ),
    (
        (
            _M,
            Relative.SISTER,
            Relative.MATERNAL_GRANDMOTHER,
            Relative.MATERNAL_AUNT,
            Relative.PATERNAL_AUNT,
        ),
        FamilyCondition.BREAST_CANCER,
        38,
        75,
        None,
        3,
    ),
    (
        (_M, Relative.MATERNAL_AUNT),
        FamilyCondition.OVARIAN_CANCER,
        45,
        72,
        None,
        1,
    ),
    (
        (_M, _F, Relative.BROTHER, Relative.PATERNAL_UNCLE),
        FamilyCondition.COLORECTAL_CANCER,
        45,
        80,
        None,
        3,
    ),
    (
        (_F, Relative.BROTHER, Relative.PATERNAL_GRANDFATHER),
        FamilyCondition.PROSTATE_CANCER,
        58,
        82,
        None,
        2,
    ),
    ((_M, _F, Relative.SISTER), FamilyCondition.MELANOMA, 35, 70, None, 1),
    (
        (_F, Relative.MATERNAL_GRANDFATHER),
        FamilyCondition.LUNG_DISEASE,
        55,
        80,
        "COPD",
        1,
    ),
    (
        (_M, Relative.MATERNAL_GRANDMOTHER),
        FamilyCondition.KIDNEY_DISEASE,
        50,
        80,
        None,
        1,
    ),
    ((_M, _F, *_GRANDPARENTS), FamilyCondition.OTHER, 50, 80, "Glaukom", 1),
    (
        (_F, *_GRANDPARENTS),
        FamilyCondition.OTHER,
        60,
        82,
        "Morbus Parkinson",
        1,
    ),
    (_GRANDPARENTS, FamilyCondition.OTHER, 68, 88, "Alzheimer-Demenz", 1),
)
#: Vaccines per measure code.
VACCINES = {
    "IMPF_TETANUS": ("Td-Impfstoff", "Tdap-Impfstoff"),
    "IMPF_INFLUENZA": (
        "Influenza-Impfstoff, tetravalent",
        "Influenza-Hochdosis-Impfstoff",
    ),
    "IMPF_PNEUMOKOKKEN": ("Pneumokokken-Konjugatimpfstoff",),
    "IMPF_COVID19": ("COVID-19-mRNA-Impfstoff, angepasst",),
}
#: Places outside the practice that vaccinated, e.g. per vaccination card.
EXTERNAL_VACCINATIONS = (
    "Impfpass",
    "Betriebsärztlicher Dienst",
    "Gesundheitsamt",
)
#: Results of preventive examinations per measure code.
RESULTS = {
    "VORS_CHECKUP": (
        "Unauffälliger Befund. Blutdruck, Labor und körperliche "
        "Untersuchung im Normbereich.",
        "Leicht erhöhte Blutfette, Ernährungsberatung empfohlen.",
        "Blutdruck grenzwertig erhöht, Selbstmessung über vier Wochen "
        "vereinbart.",
        "Nüchternblutzucker leicht erhöht, Kontrolle in drei Monaten.",
    ),
    "KONTR_DIABETES": (
        "HbA1c 6,8 %, Fußinspektion unauffällig.",
        "HbA1c 7,4 %, Ernährung besprochen, Metformin unverändert.",
        "HbA1c 6,5 %, Nierenwerte stabil.",
        "HbA1c 8,1 %, Anpassung der Therapie besprochen.",
    ),
    "VORS_HAUTKREBS": (
        "Kein auffälliger Befund.",
        "Ein Nävus am Rücken zur Verlaufskontrolle dokumentiert.",
    ),
}
#: Documented information and reasons of refused measures (US-31), for
#: vaccinations and for examinations.
REFUSALS = {
    True: (
        "Über Nutzen und Risiken der Impfung aufgeklärt. Die Person möchte "
        "sich derzeit nicht impfen lassen.",
        "Über die Impfempfehlung und mögliche Nebenwirkungen aufgeklärt. "
        "Die Person lehnt ab und möchte beim nächsten Besuch erneut "
        "darüber sprechen.",
    ),
    False: (
        "Über Inhalt und Nutzen der Untersuchung aufgeklärt. Die Person "
        "lehnt sie zum jetzigen Zeitpunkt ab.",
        "Über die Bedeutung der Untersuchung aufgeklärt. Die Person möchte "
        "sie wegen beruflicher Belastung später nachholen.",
    ),
}
#: Kinds of appointments with their share of all appointments.
APPOINTMENT_MIX = (
    (AppointmentKind.ACUTE, 0.3),
    (AppointmentKind.FOLLOW_UP, 0.3),
    (AppointmentKind.CHECKUP, 0.12),
    (AppointmentKind.VACCINATION, 0.13),
    (AppointmentKind.PREVENTION, 0.15),
)
#: Doctors of the test data: title, first and last name, and office hours
#: per weekday (0 = Monday) as local windows (hour, minute, hour, minute).
#: Dr. Sabine Keller is the test account of the role "Ärzt:in". Her
#: practice has two doctors (persona in section 3.2 of the requirements
#: document), so the test data add Dr. Miriam Lang as the second doctor.
DOCTORS = (
    (
        "Dr.",
        "Sabine",
        "Keller",
        {
            0: ((8, 0, 12, 0), (15, 0, 18, 0)),
            1: ((8, 0, 12, 0), (15, 0, 18, 0)),
            2: ((8, 0, 12, 0),),
            3: ((8, 0, 12, 0), (15, 0, 18, 0)),
            4: ((8, 0, 12, 0),),
        },
    ),
    (
        "Dr.",
        "Miriam",
        "Lang",
        {
            0: ((8, 0, 13, 0),),
            1: ((13, 0, 18, 0),),
            2: ((8, 0, 13, 0),),
            3: ((13, 0, 18, 0),),
            4: ((8, 0, 13, 0),),
        },
    ),
)

#: Further medical assistants of the test data: title, first and last
#: name. With
#: Laura Weber, the test account of the role "MFA", the practice has the
#: three medical assistants of the persona (section 3.2 of the
#: requirements document); their surnames are not used for patients.
ASSISTANTS = (
    (None, "Jana", "Roth"),
    (None, "Selin", "Arslan"),
)

#: Public holidays in Berlin, where the addresses of the test data lie.
#: The application itself knows no holidays; the test data only leave
#: them free of appointments. Fixed days as (month, day): New Year,
#: International Women's Day (Berlin only), Labour Day, Day of German
#: Unity and both days of Christmas.
FIXED_HOLIDAYS = ((1, 1), (3, 8), (5, 1), (10, 3), (12, 25), (12, 26))
#: Movable holidays in days after Easter Sunday: Good Friday, Easter
#: Monday, Ascension Day and Whit Monday.
EASTER_HOLIDAYS = (-2, 1, 39, 50)
