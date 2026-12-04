# Ρύθμιση Ρόλων & Δικαιωμάτων (RBAC) — MNEMIA

Η εφαρμογή **MNEMIA** υλοποιεί σύστημα ελέγχου πρόσβασης βάσει ρόλων (Role-Based Access Control) μέσω των ενσωματωμένων `Group` και `Permission` του Django (`explore/roles.py`).

## 1. Πίνακας Ρόλων & Δικαιωμάτων

| Ρόλος | Τύπος | Προσαρμοσμένα Δικαιώματα (`codename`) | Περιγραφή |
| :--- | :--- | :--- | :--- |
| **Guest** | Μη συνδεδεμένος | — | Περιήγηση αρχικής σελίδας, αναζήτηση Europeana και προβολή χάρτη. |
| **Member** | `Group` | — | Αποθήκευση αγαπημένων, δημιουργία ιδιωτικών συλλογών, συμμετοχή σε κουίζ. |
| **Curator** | `Group` | `explore.publish_exhibition` | Δημοσίευση και διαχείριση δημόσιων εκθέσεων (`Collection`). |
| **Educator** | `Group` | `explore.create_educational_quiz` | Δημιουργία, επεξεργασία και ανάθεση εκπαιδευτικών κουίζ (`Quiz`). |
| **Admin** | `Group` / `Superuser` | `explore.publish_exhibition`, `explore.create_educational_quiz` | Πλήρης διαχειριστικός έλεγχος και έγκριση αιτήσεων αναβάθμισης ρόλου. |

## 2. Αρχικοποίηση Ρόλων

Εκτελέστε διαδοχικά (αφού έχουν εφαρμοστεί τα migrations της βάσης):

```bash
python manage.py migrate
python manage.py setup_roles
```
