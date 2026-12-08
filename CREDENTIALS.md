# Login Credentials & Test Data Reference

All accounts below are seeded in MongoDB (`scripts/seed.py`) and work on both the **Frontend Login Page** (`http://localhost:5173/login`) and **Swagger UI** (`http://127.0.0.1:8000/docs`).

---

## 1. User Login Credentials

### Super Admin (Platform Owner)
*Redirects to `/platform/tenants` after frontend login.*

| Name | Email | Password | Role | Company |
| :--- | :--- | :--- | :--- | :--- |
| Platform Owner | `owner@platform.com` | `Demo@1234` | `super_admin` | Platform-wide (`None`) |

---

### Company Admin (Tenant Administrator)
*Redirects to `/admin/users` after frontend login. Can manage team users, invites, reports, CSV files, connections, and chat.*

| Name | Email | Password | Role | Company |
| :--- | :--- | :--- | :--- | :--- |
| School Admin | `admin@brightpath.in` | `Demo@1234` | `company_admin` | BrightPath Academy |
| School Admin | `companyadmin@example.com` | `CompanyAdmin123!` | `company_admin` | BrightPath Academy |
| Vikram Patel | `vikram@bharat.in` | `Demo@1234` | `company_admin` | Bharat Foods |

---

### Company Employee (Standard User)
*Redirects directly to `/chat` after frontend login. Can ask AI questions, view conversations, and submit feedback.*

| Name | Email | Password | Role | Company |
| :--- | :--- | :--- | :--- | :--- |
| BrightPath Staff | `staff@brightpath.in` | `Demo@1234` | `employee` | BrightPath Academy |
| BrightPath User | `demo@example.com` | `Demo123!` | `employee` | BrightPath Academy |

---

## 2. Seeded Test IDs & Tokens

Use these pre-seeded IDs and tokens when testing invite, password reset, tenant, report, and feedback APIs:

### Tenants (`app_data.tenants`)
| Company Name | Tenant ID (`_id`) | Status |
| :--- | :--- | :--- |
| BrightPath Academy | `11111111-1111-1111-1111-111111111111` | `active` |
| Bharat Foods | `22222222-2222-2222-2222-222222222222` | `active` |
| Global Retail | `33333333-3333-3333-3333-333333333333` | `suspended` |

### BrightPath Academy CSV Datasets (`scripts/school_data/`)
| Dataset Name | Slug | Source CSV | Rows | Hidden Columns |
| :--- | :--- | :--- | :--- | :--- |
| Students | `students` | `brightpath_students.csv` | 60 | `parent_phone` |
| Exam Marks | `exam_marks` | `brightpath_exam_marks.csv` | 180 | none |
| Teachers | `teachers` | `brightpath_teachers.csv` | 10 | `monthly_salary`, `email` |

*Active File Connection:* `Exam Marks` (`student_id`) -> `Students` (`student_id`)

### Auth Flow Tokens (`app_data.invites`, `app_data.password_resets`)
* **Pending Invite (`newhire@brightpath.in`):**
  * **Invite ID:** `6aed88887c9b4d71857865aa`
  * **Plain Token (for `POST /v1/auth/accept-invite`):** `demo_invite_token_123`
* **Password Reset (`staff@brightpath.in`):**
  * **Plain Token (for `POST /v1/auth/reset-password`):** `demo_reset_token_123`

### Scheduled Reports (`app_data.reports` for BrightPath Academy)
| Report Name | Report ID | Status |
| :--- | :--- | :--- |
| Weekly Exam Performance | `6aed694d7c9b4d71857865ab` | `active` |
| Pending Fee Summary | `6aed694d7c9b4d71857865ac` | `active` |
| Top Students Report | `6aed694d7c9b4d71857865ad` | `paused` |

### Conversations & Messages (`app_data.conversations`, `app_data.messages`)
* **Conversation ID (`demo@example.com`):** `6aed79f07c9b4d71857865b1`
* **Message ID (for `POST /v1/feedback`):** `6aed79f07c9b4d71857865b2`

### Internal Service Header
* **Header:** `X-Service-Token: internal-service-secret-token` (default in `app/core/config.py`)

---

## 3. Reset / Re-seed Database Command
To reset all demo credentials and BrightPath Academy school data in MongoDB at any time, run:
```powershell
.\venv\Scripts\python.exe scripts\seed.py
```
