# Οδηγός Βάσης Δεδομένων, Migrations & Django Admin — MNEMIA

Το παρόν έγγραφο παρέχει τις απαραίτητες οδηγίες για την αρχικοποίηση της τοπικής βάσης δεδομένων (SQLite), τη διαχείριση των migrations, την πρόσβαση στο διαχειριστικό περιβάλλον (Django Admin) και την επισκόπηση του σχεσιακού σχήματος της εφαρμογής **MNEMIA**.

---

## 1. Αρχικοποίηση Βάσης Δεδομένων (Για όλα τα μέλη της ομάδας)

Μετά τη λήψη του κώδικα (`git pull origin dev`) και την ενεργοποίηση του εικονικού περιβάλλοντος (`venv`), εκτελέστε από τη ρίζα του έργου τις παρακάτω εντολές για να δημιουργηθεί τοπικά η βάση δεδομένων `db.sqlite3` με όλους τους πίνακες:

```bash
python manage.py check
python manage.py migrate
```

* **`check`**: Επαληθεύει ότι δεν υπάρχουν σφάλματα ρυθμίσεων ή μοντέλων (`System check identified no issues`).
* **`migrate`**: Εφαρμόζει όλα τα αρχεία μετανάστευσης (τόσο τα ενσωματωμένα του Django όσο και το `explore/migrations/0001_initial.py`), δημιουργώντας το πλήρες σχήμα στη SQLite.

---

## 2. Πρόσβαση στο Django Admin (`/admin`)

Για να αποκτήσετε πρόσβαση στο διαχειριστικό περιβάλλον και να ελέγξετε/εισαγάγετε δοκιμαστικά δεδομένα:

1. **Δημιουργία διαχειριστή (Superuser):**
   ```bash
   python manage.py createsuperuser
   ```
   *(Ορίστε username, email και κωδικό πρόσβασης.)*

2. **Εκκίνηση τοπικού εξυπηρετητή:**
   ```bash
   python manage.py runserver
   ```

3. **Σύνδεση:** Ανοίξτε στον browser τη διεύθυνση `http://127.0.0.1:8000/admin/` και συνδεθείτε με τα στοιχεία του superuser.

### Παραμετροποίηση Admin (`explore/admin.py`)
Όλα τα μοντέλα είναι καταχωρημένα με υποστήριξη αναζήτησης (`search_fields`), φίλτρων (`list_filter`) και στηλών εποπτείας (`list_display`). Επιπλέον, έχουν οριστεί `TabularInline` για:
* **`CollectionAdmin`**: Άμεση προσθήκη/επεξεργασία `CollectionItem` εντός κάθε συλλογής.
* **`QuizAdmin`**: Άμεση προσθήκη/επεξεργασία `QuizQuestion` εντός κάθε κουίζ.

---

## 3. Επισκόπηση Σχήματος Δεδομένων (`explore/models.py`)

Το βασικό σχήμα αποτελείται από εννέα (9) σχεσιακά μοντέλα με αυστηρή ακεραιότητα αναφοράς (`on_delete=models.CASCADE`) και ρητά `related_name`:

| Μοντέλο | Περιγραφή | Βασικές Συσχετίσεις (`ForeignKey` / `related_name`) | Περιορισμοί / Δικαιώματα (`Meta`) |
| :--- | :--- | :--- | :--- |
| **`Favorite`** | Αγαπημένα τεκμήρια Europeana ανά χρήστη. | `user` → `User` (`favorites`) | `UniqueConstraint(user, record_id)` |
| **`Collection`** | Προσωπικές συλλογές και δημόσιες εκθέσεις. | `owner` → `User` (`collections`) | Permission: `publish_exhibition` |
| **`CollectionItem`** | Τεκμήρια ενταγμένα σε μία συλλογή. | `collection` → `Collection` (`items`) | `UniqueConstraint(collection, record_id)` |
| **`Quiz`** | Εκπαιδευτικά κουίζ πολιτιστικής κληρονομιάς. | `owner` → `User` (`mnemia_quizzes`) | Permission: `create_educational_quiz` |
| **`QuizQuestion`** | Ερωτήσεις πολλαπλής επιλογής (`a`, `b`, `c`) ενός κουίζ. | `quiz` → `Quiz` (`questions`) | Επιλογές απάντησης `ANSWER_CHOICES` |
| **`QuizAssignment`** | Ανάθεση συγκεκριμένου κουίζ σε χρήστη. | `quiz` → `Quiz` (`assignments`)<br>`user` → `User` (`quiz_assignments`) | `UniqueConstraint(quiz, user)` |
| **`QuizAttempt`** | Καταγραφή υποβολής και βαθμολογίας χρήστη σε κουίζ. | `quiz` → `Quiz` (`attempts`)<br>`user` → `User` (`quiz_attempts`) | Ταξινόμηση `-submitted_at` |
| **`RoleApplication`** | Αιτήσεις αναβάθμισης ρόλου (`Curator`, `Educator`). | `user` → `User` (`role_applications`) | Καταστάσεις: `pending`, `approved`, `rejected` |
| **`PrivacyRequest`** | Αιτήματα GDPR (`access`, `rectification`, `erasure`). | `user` → `User` (`privacy_requests`) | Καταστάσεις: `open`, `completed` |

---

## 4. Κανόνες Συνεργασίας & Διαχείρισης Migrations

Για την αποφυγή συγκρούσεων (migration conflicts) κατά την παράλληλη ανάπτυξη της ομάδας:

1. **Μην ανεβάζετε ποτέ το `db.sqlite3`:** Η τοπική βάση δεδομένων εξαιρείται αυτόματα μέσω του `.gitignore`. Κάθε μέλος διατηρεί τη δική του τοπική βάση.
2. **Ανεβάζετε πάντα τα αρχεία migrations:** Όταν τροποποιείται το `explore/models.py`, εκτελείται `python manage.py makemigrations explore` και το παραγόμενο αρχείο (`.py`) εντάσσεται στο commit.
3. **Κεντρικός συντονισμός αλλαγών σχήματος:** Εάν κάποιο μέλος χρειαστεί νέο πεδίο ή πίνακα, η αλλαγή συμφωνείται με τον υπεύθυνο βάσης και ενσωματώνεται στον κλάδο `dev` μέσω μικρού, στοχευμένου Pull Request, ώστε όλη η ομάδα να συγχρονίζεται άμεσα με `git pull origin dev` και `python manage.py migrate`.