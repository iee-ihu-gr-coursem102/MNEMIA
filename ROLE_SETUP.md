# Σύστημα Ρόλων & Δικαιωμάτων (RBAC) — MNEMIA

## 1. Ρόλοι και Δικαιώματα

Η αντιστοίχιση υλοποιείται στο `explore/roles.py` μέσω της συνάρτησης `configure_roles()` και της `role_for(user)`:

| Ρόλος | Δικαιώματα |
| :--- | :--- |
| **Guest** | Μη αυθεντικοποιημένος χρήστης (προεπιλεγμένη πρόσβαση ανάγνωσης). |
| **Member** | CRUD δικαιώματα για `Favorite`, `Collection` και `CollectionItem` (χωρίς `change_collectionitem`). |
| **Educator** | Δικαιώματα `Member` + `collection.create_educational`, CRUD για `Quiz` & `QuizQuestion`, και `quiz.create_educational_quiz`. |
| **Curator** | Δικαιώματα `Member` + `collection.publish_exhibition`. |
| **Admin** | Όλα τα δικαιώματα της εφαρμογής `explore` (ή `is_superuser`). |

**Ιεραρχία προτεραιότητας (`role_for`):** `Admin` > `Curator` > `Educator` > `Member` > `Guest`.

## 2. Αρχικοποίηση Ρόλων

Εκτελέστε διαδοχικά (αφού έχουν εφαρμοστεί τα migrations της βάσης):

```bash
python manage.py migrate
python manage.py setup_roles
```