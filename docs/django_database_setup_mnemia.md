# Ρύθμιση & Σχήμα Βάσης Δεδομένων — MNEMIA (`dev`)

> **Τεχνολογική στοίβα:** Python 3.10+, Django `>=5.2,<7`, `dj-database-url>=2.1.0`, `psycopg[binary]>=3.1.0`, Aiven PostgreSQL (με αυτόματη μετάπτωση σε SQLite `db.sqlite3`).

---

## 1. Αρχιτεκτονική Σύνδεσης Βάσης Δεδομένων (`config/settings.py`)

Η εφαρμογή υποστηρίζει διπλό περιβάλλον βάσης δεδομένων μέσω του πακέτου `dj-database-url` και μεταβλητών περιβάλλοντος στο αρχείο `.env` (βλ. `.env.example`):

1. **Παραγωγή / Κοινόχρηστη Ανάπτυξη (PostgreSQL — Aiven):**
   * Ενεργοποιείται όταν έχει οριστεί η μεταβλητή `DATABASE_URL` και το `FORCE_SQLITE` δεν είναι `true`.
   * Χρησιμοποιεί τον οδηγό `psycopg[binary]>=3.1.0`.
2. **Τοπική Ανάπτυξη / Fallback (SQLite):**
   * Ενεργοποιείται αυτόματα όταν απουσιάζει το `DATABASE_URL` ή ρητά όταν `FORCE_SQLITE=true`.
   * Αποθηκεύει τα δεδομένα στο αρχείο `db.sqlite3` στη ρίζα του αποθετηρίου (δεν ανεβαίνει ποτέ στο Git ή στο Google Drive).

### Βασικές Ρυθμίσεις Εφαρμογής (`config/settings.py`)

| Μεταβλητή / Ρύθμιση | Τιμή / Συμπεριφορά |
| :--- | :--- |
| `LANGUAGE_CODE` | `'el'` |
| `TIME_ZONE` | `'Europe/Athens'` |
| `PRIVATE_DOCUMENT_ROOT` | `BASE_DIR / 'private_role_documents'` |
| `MNEMIA_API_TOKEN_TTL_SECONDS` | `3600` (1 ώρα) |
| `MNEMIA_API_DEFAULT_LIMIT` | `20` |
| `MNEMIA_API_MAX_LIMIT` | `100` |

### Ενδεικτικό `.env`

```env
SECRET_KEY=replace-with-a-secure-random-key
DEBUG=true
ALLOWED_HOSTS=127.0.0.1,localhost

# Για τοπική ανάπτυξη με SQLite:
FORCE_SQLITE=true

# Ή για σύνδεση σε PostgreSQL (Aiven):
# FORCE_SQLITE=false
# DATABASE_URL=postgres://<user>:<password>@<host>:<port>/<dbname>?sslmode=require

EUROPEANA_API_KEY=replace-with-your-europeana-key
MNEMIA_API_TOKEN_TTL_SECONDS=3600
```

> **Κανόνας Ασφαλείας:** Μην κάνετε ποτέ commit το αρχείο `.env`, πραγματικά διαπιστευτήρια, `db.sqlite3` ή έγγραφα από τον φάκελο `private_role_documents/`.

---

## 2. Ενεργά Μοντέλα Βάσης Δεδομένων (`explore/models.py`)

Στον τρέχοντα κλάδο `dev` υφίστανται **εννέα (9) ενεργά μοντέλα** στην εφαρμογή `explore` (πέραν των ενσωματωμένων `auth.User` και `auth.Group` του Django):

| # | Μοντέλο | Ρόλος / Περιγραφή | Σημειώσεις |
| :---: | :--- | :--- | :--- |
| 1 | `Favorite` | Αποθηκευμένα αγαπημένα πολιτιστικά τεκμήρια ανά χρήστη. | Συσχέτιση με `User` και Europeana `record_id`. |
| 2 | `Collection` | Θεματικές συλλογές χρηστών (`is_public` για δημόσια/ιδιωτική προβολή). | Ιδιοκτησιακός έλεγχος (`owner` ή `admin`). |
| 3 | `CollectionItem` | Τεκμήρια που ανήκουν σε μία `Collection`. | Υποπόρος `/api/v1/collections/<id>/items/`. |
| 4 | `Quiz` | Κουίζ πολιτιστικής κληρονομιάς. | Διαχείριση από `Educator` / `Curator` / `Admin`. |
| 5 | `QuizQuestion` | Ερωτήσεις που συνθέτουν ένα `Quiz`. | Υποπόρος `/api/v1/quizzes/<id>/questions/`. |
| 6 | `QuizAssignment` | Αναθέσεις `Quiz` σε χρήστες / ομάδες. | Υποπόρος `/api/v1/quizzes/<id>/assignments/`. |
| 7 | `QuizAttempt` | Προσπάθειες επίλυσης και βαθμολογίες χρηστών. | Υποπόρος `/api/v1/quizzes/<id>/attempts/`. |
| 8 | `RoleApplication` | Αιτήματα αναβάθμισης ρόλου (π.χ. `Educator`, `Curator`) με αποδεικτικό έγγραφο. | Τα ιδιωτικά έγγραφα αποθηκεύονται εκτός Git στο `PRIVATE_DOCUMENT_ROOT`. |
| 9 | `AuthToken` | Κρυπτογραφημένα tokens αυθεντικοποίησης για το stateless REST API (`/api/v1/`). | Αποθηκεύει SHA-256 `token_hash` (64 χαρακτήρων) και `expires_at` (`TTL = 3600s`). |

### Μελλοντικά / Μη Συγχωνευμένα Μοντέλα

* **`PrivacyRequest`** (Αιτήματα GDPR / ιδιωτικότητας, μαζί με το `explore/services/privacy.py` και το `0004_privacyrequest.py`)

---

## 3. Κατάσταση Μεταναστεύσεων (`explore/migrations/`)

Υπάρχουν  migration. Πριν δημιουργήσετε νέο migration σε δικό σας branch, εκτελείτε πάντα:

```bash
python manage.py showmigrations explore
```

---

## 4. Εντολές Εγκατάστασης & Επαλήθευσης

### 4.1 Τοπική εγκατάσταση με SQLite

```bash
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
python manage.py check
python manage.py migrate
python manage.py test
```

### 4.2 Δημιουργία διαχειριστή (προαιρετικά για τοπικές δοκιμές)

```bash
python manage.py createsuperuser
```

### 4.3 Εκκίνηση τοπικού διακομιστή

```bash
python manage.py runserver
```

---

## 5. Κανόνες Πρόσβασης & Ασφάλειας Δεδομένων

* Όλα τα ερωτήματα προς τη βάση δεδομένων υλοποιούνται αποκλειστικά μέσω **Django ORM** (παραμετροποιημένα ερωτήματα, αποτροπή SQL Injection).
* Κάθε είσοδος χρήστη επικυρώνεται στον διακομιστή μέσω `explore/api/validators.py` πριν από οποιαδήποτε εγγραφή στη βάση.
* Τα Bearer tokens του `/api/v1/` δεν αποθηκεύονται ποτέ σε απλό κείμενο — αποθηκεύεται μόνο το SHA-256 hash τους στον πίνακα `AuthToken`.
* Η επιβολή δικαιωμάτων (RBAC: `Guest`, `Member`, `Educator`, `Curator`, `Admin`) γίνεται αυστηρά στον διακομιστή, ποτέ μόνο στο frontend.
