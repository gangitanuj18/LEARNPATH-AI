# How to test every feature yourself

## 0. Start
```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data            # demo users/courses/quizzes (add --flush to reset)
python manage.py runserver            # open http://127.0.0.1:8000/
python manage.py test                 # optional: 24 automated tests
```
Accounts: admin `admin/admin12345`, teachers `rpatel`, `jkim`, `mgarcia` / `teacher1234`, students `asharma`, `bwilson` ... / `student1234`.
Use two browsers (or one normal + one private window) so you can be a teacher and a student at the same time.

## 1. Home page (logged out)
| Do | Expect |
|---|---|
| Click About / For You / Features | Page scrolls to that section (heading not hidden under the menu) |
| **For You** section | Always visible: 3 cards (Students, Teachers, Administrators), each with a real screenshot, the main objective and what that role can do |
| **Features** section | Always visible: 8 cards with description and 3 steps. Click **See it** to open a popup with the real screen (Close or click outside to dismiss); the other button opens the right login |
| Click **Features** in the top menu | Opens `/features/`: all 8 functions, each with a real screenshot, what you get, how to try it, who uses it. The chips at the top jump to each one |
| Click **Contact** | Opens `/contact/`: ways to reach us, common questions (click to expand) and the message form |
| Click "I'm a Student" / "I'm a Teacher" / Log in / Get started | Matching login or register page |

## 2. Contact
1. Submit empty or with email `bad` and message `short` -> red errors, nothing saved.
2. Fill all fields properly -> "Message sent" page.
3. Log in as `admin` -> **Contact messages** table at the bottom of the dashboard shows it. Also visible at `/admin/core/contactmessage/`.

## 3. Register / login / logout
1. Register as Student, then as Teacher (different usernames, password 8+ chars, not common) -> you land on that role's dashboard.
2. Duplicate username, mismatched passwords, weak password -> error shown.
3. Log in with a wrong password -> "Incorrect username or password".
4. Logout -> home page. Opening `/student/dashboard/` now sends you to login.
5. As a student open `/teacher/dashboard/` -> redirected with "no permission". As a teacher open `/student/dashboard/` -> same.

## 4. Teacher (log in as `rpatel`)
| Feature | Steps | Expect |
|---|---|---|
| Course | Courses -> New course -> save | Appears in the list, owned by you even if you pick another teacher |
| Enroll | Courses -> choose a student -> Enroll | Success message; student now sees the course |
| Quiz | Quizzes -> Create -> fill -> save | Goes to the question page |
| Questions | Add 2+ questions (pick the correct answer) | They are listed; delete works |
| Publish | Publish with 0 questions | Refused with a message. With questions -> "published" |
| Edit/Delete quiz | Edit title, then delete | Changes shown / quiz removed |
| Assignment | Assignments -> create with course + due date | Listed; delete works |
| Results | Results (and per-quiz filter) | Students' attempts and scores |
| Intervention priority | Open page | Students ranked with reasons |
| Ownership | Try `/teacher/quiz/<id of another teacher's quiz>/edit/` | 404 |

## 5. Student (log in as the student you enrolled)
| Feature | Steps | Expect |
|---|---|---|
| Dashboard/Courses/Assignments | Open each | Only your enrolled courses' items |
| Quiz | Quizzes -> Start, answer all, Submit | Instant score and per-question review |
| Retake | Open the same quiz URL again | Redirected to your result (one attempt only) |
| Not enrolled | Quiz of a course you are not in | "not enrolled" message |
| Results | Results list and detail | Your attempts only; another student's result id gives 404 |
| Learning Truth | Set confidence slider (0-100) on a course with a quiz result | Status changes: high confidence + score <50 = "Theory only"; score >=70 + confidence <50 = "Hidden strength" |
| Domino map | Open page | Each course with status and downstream courses affected |

## 6. Exam integrity (student, during a quiz)
Warnings are counted per student and quiz (seed data may already hold one).
1. Right-click, copy or paste inside the quiz -> orange warning "n/3".
2. Switch to another tab or click outside the window -> warning.
3. Press **Esc** -> 15-second countdown; return (click the page/enter fullscreen) before it ends to cancel, otherwise it auto-submits.
4. On the 3rd warning -> message, then the quiz is submitted automatically.
5. Teacher/admin can see violations at `/admin/core/examviolation/`.

## 7. Admin (`admin`)
Dashboard stats, recent users/attempts and contact messages; `/admin/` for full management of users, courses, quizzes, results.
