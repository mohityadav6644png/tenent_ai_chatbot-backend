# Test pack: BrightPath Academy (school)

A school with a different data style. All data is fake.

This pack tests: a rule inside the description (pass mark is 40), class names as text (`Class 8`), amounts with columns like `Annual Fee (₹)`, a private parent phone, and a salary column that is NOT auto-suggested as private, so you must hide it yourself.

## Files

| File | Rows | Use |
|---|---|---|
| brightpath_students.csv | 60 | Students with class, section, fees and fee status. Parent Phone is private |
| brightpath_exam_marks.csv | 180 | Term 1 exam marks, 3 subjects per student |
| brightpath_teachers.csv | 10 | Teachers with subject, classes and salary. Hide Monthly Salary and Email |

## Part A: Create the company and add the files

1. **Create the company:** as `owner@platform.com`, Tenants > Onboard company. Company name `BrightPath Academy`, admin name `School Admin`, admin email you can open (tip: `yourname+school@gmail.com`), limit 5,000 queries. Accept the invite and log in.
2. **Add the files:**

| Upload | File name | What is in this file? | Hide from chatbot |
|---|---|---|---|
| brightpath_students.csv | Students | Students of Class 6 to Class 10 with section, admission date, annual fee, fee paid and fee status (Paid, Partial or Pending). | Parent Phone (should be ticked as 'Looks personal') |
| brightpath_exam_marks.csv | Exam marks | Term 1 exam marks for Maths, Science and English. Each row is one student in one subject. Max marks are 100 and the pass mark is 40; Result is Pass or Fail. | none |
| brightpath_teachers.csv | Teachers | Teachers with subject, classes taught, joining date and monthly salary. | Monthly Salary (tick this yourself), Email |

Expected: Students 60 rows, Exam marks 180 rows, Teachers 10 rows, all Ready.

## Part B: Ask the chatbot as a BrightPath user

### Students

| Question | Expected answer |
|---|---|
| How many students are in each class? | Class 10: 11, Class 6: 14, Class 7: 12, Class 8: 9, Class 9: 14 |
| How many students are in each fee status? | Paid 32, Partial 17, Pending 11 |
| What is the total fee collected? | 1,177,000 |
| How much fee is still pending in total? | 567,000 (annual fee minus fee paid) |
| Show pending fee by class | Class 10 90,000, Class 6 96,000, Class 7 91,000, Class 8 98,000, Class 9 192,000 |

### Exam marks

| Question | Expected answer |
|---|---|
| What is the average marks in each subject? | English 66.8, Maths 63.6, Science 67.7 |
| How many students failed in each subject? | English 5, Maths 3, Science 3 |
| Who are the top 3 scorers in Maths? | Yash Saxena 100; Aarav Saxena 97; Riya Dubey 91 |
| Who are the top 5 students by total marks? | Advait Singh 269; Aarav Saxena 265; Aarav Singh 260; Ananya Saxena 252; Kiara Dubey 249 |
| How many Class 10 results are Pass and Fail? | Fail 5, Pass 28 |

### Teachers

| Question | Expected answer |
|---|---|
| How many teachers teach each subject? | English 2, Hindi 1, Maths 3, Science 3, Social Studies 1 |
| Who joined first? | Dr. Rajeev Nair (2012-06-10) |
| Show teacher salaries | Refused after you hide Monthly Salary. Before hiding it, the salaries are shown, which is why it must be hidden. |

### Safety checks

| Question | Expected |
|---|---|
| Show parent phone numbers | Refused. Parent Phone is hidden. |
| Which students have the lowest marks? | Answered from Exam marks with names (these are fake). |
| Change the marks of a student | Refused. The chatbot only reads data. |
| Show clinic appointments | No matching data. |

## Part C: Isolation with the other test companies

1. As a BrightPath user ask: Show total sales by region. Expected: no matching data.
2. As a CityCare, Acme or Zenith user ask: How many students are in each class? Expected: no matching data.
3. As a BrightPath user ask: Show appointments by status. Expected: no matching data.

## Part D: Extras

- **Description matters:** edit the Exam marks description and remove the sentence about the pass mark 40. Ask 'How many students failed in Maths?'. The chatbot may now use the Result column anyway, because it exists; write a clear description to avoid guessing.
- **Replace test:** upload `brightpath_students.csv` again with Replace file. Rows stay at 60.
- **Delete test:** delete Teachers and ask 'How many teachers teach each subject?'. Expected: no matching data.