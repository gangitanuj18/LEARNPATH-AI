import datetime
import random

from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import (
    User, Course, Enrollment, Quiz, Question, QuizAttempt, StudentAnswer, Assignment,
)


from core.models import CourseDependency, LearningConfidence  # noqa: E402


class Command(BaseCommand):
    help = 'Seeds LearnPath AI with demo users, courses, quizzes, assignments and results.'

    def add_arguments(self, parser):
        parser.add_argument('--flush', action='store_true', help='Delete existing demo data before seeding.')

    def handle(self, *args, **options):
        if options['flush']:
            self.stdout.write('Flushing existing data...')
            StudentAnswer.objects.all().delete()
            QuizAttempt.objects.all().delete()
            Question.objects.all().delete()
            Quiz.objects.all().delete()
            Assignment.objects.all().delete()
            Enrollment.objects.all().delete()
            Course.objects.all().delete()
            User.objects.filter(is_superuser=False).delete()

        self.stdout.write(self.style.MIGRATE_HEADING('Creating admin...'))
        admin, created = User.objects.get_or_create(
            username='admin',
            defaults=dict(
                email='admin@learnpath.ai', first_name='Ava', last_name='Reyes',
                role=User.Role.ADMIN, is_staff=True, is_superuser=True,
            ),
        )
        if created:
            admin.set_password('admin12345')
            admin.save()

        self.stdout.write(self.style.MIGRATE_HEADING('Creating teachers...'))
        teacher_data = [
            ('rpatel', 'Riya', 'Patel', 'teacher1234', '#2DD4BF'),
            ('jkim', 'Jonah', 'Kim', 'teacher1234', '#F5B841'),
            ('mgarcia', 'Mateo', 'Garcia', 'teacher1234', '#818CF8'),
        ]
        teachers = []
        for username, first, last, pw, color in teacher_data:
            user, created = User.objects.get_or_create(
                username=username,
                defaults=dict(
                    email=f'{username}@learnpath.ai', first_name=first, last_name=last,
                    role=User.Role.TEACHER, avatar_color=color,
                ),
            )
            if created:
                user.set_password(pw)
            user.role = User.Role.TEACHER
            user.save()
            teachers.append(user)

        self.stdout.write(self.style.MIGRATE_HEADING('Creating students...'))
        student_data = [
            ('asharma', 'Ananya', 'Sharma', '#2DD4BF'), ('bwilson', 'Ben', 'Wilson', '#F5B841'),
            ('cnguyen', 'Chloe', 'Nguyen', '#818CF8'), ('dkhan', 'Danish', 'Khan', '#F87171'),
            ('emartin', 'Elena', 'Martin', '#34D399'), ('fokafor', 'Femi', 'Okafor', '#60A5FA'),
            ('gsingh', 'Gauri', 'Singh', '#F472B6'), ('hlopez', 'Hugo', 'Lopez', '#FBBF24'),
        ]
        students = []
        for username, first, last, color in student_data:
            user, created = User.objects.get_or_create(
                username=username,
                defaults=dict(
                    email=f'{username}@learnpath.ai', first_name=first, last_name=last,
                    role=User.Role.STUDENT, avatar_color=color,
                ),
            )
            if created:
                user.set_password('student1234')
            user.role = User.Role.STUDENT
            user.save()
            students.append(user)

        self.stdout.write(self.style.MIGRATE_HEADING('Creating courses...'))
        course_defs = [
            ('Python Programming', 'Foundations of Python: syntax, data structures and problem solving.', teachers[0], '🐍'),
            ('Web Development with Django', 'Build full-stack web apps using Django, ORM and templates.', teachers[0], '🌐'),
            ('Data Structures & Algorithms', 'Core CS fundamentals: arrays, trees, graphs and complexity.', teachers[1], '🧮'),
            ('UI/UX Design Principles', 'Design thinking, wireframing and modern interface aesthetics.', teachers[2], '🎨'),
            ('Database Systems', 'Relational modeling, SQL and query optimization.', teachers[1], '🗄️'),
        ]
        courses = []
        for name, desc, teacher, icon in course_defs:
            course, _ = Course.objects.get_or_create(
                course_name=name, defaults=dict(description=desc, teacher=teacher, icon=icon),
            )
            courses.append(course)

        self.stdout.write(self.style.MIGRATE_HEADING('Enrolling students...'))
        for student in students:
            for course in random.sample(courses, k=random.randint(2, 4)):
                Enrollment.objects.get_or_create(student=student, course=course)

        self.stdout.write(self.style.MIGRATE_HEADING('Creating quizzes & questions...'))
        quiz_bank = {
            'Python Programming': [
                ('Python Basics Test', [
                    ('What is the correct file extension for Python files?', '.py', '.pt', '.python', '.pyt', 'A'),
                    ('Which keyword defines a function in Python?', 'func', 'def', 'define', 'lambda', 'B'),
                    ('What data type is the result of 7 / 2 in Python 3?', 'int', 'float', 'str', 'bool', 'B'),
                    ('Which method adds an item to the end of a list?', 'append()', 'insert()', 'add()', 'push()', 'A'),
                    ('What does "len()" return for a string?', 'Its memory size', 'Its character count', 'Its type', 'Its hash', 'B'),
                ]),
                ('Control Flow & Loops', [
                    ('Which loop is best when iteration count is unknown?', 'for', 'while', 'do-while', 'repeat', 'B'),
                    ('What keyword skips the current loop iteration?', 'skip', 'pass', 'continue', 'break', 'C'),
                    ('What does "break" do inside a loop?', 'Skips one step', 'Exits the loop entirely', 'Restarts the loop', 'Pauses the loop', 'B'),
                ]),
            ],
            'Web Development with Django': [
                ('Django Fundamentals', [
                    ('What does MVT stand for in Django?', 'Model View Template', 'Main View Tool', 'Model Value Type', 'Module View Task', 'A'),
                    ('Which command starts the Django dev server?', 'django start', 'python manage.py runserver', 'django run', 'python start.py', 'B'),
                    ('What file defines URL routes in a Django app?', 'routes.py', 'urls.py', 'views.py', 'paths.py', 'B'),
                    ('Which ORM method retrieves all rows of a model?', 'objects.all()', 'objects.get()', 'objects.fetch()', 'objects.rows()', 'A'),
                ]),
            ],
            'Data Structures & Algorithms': [
                ('Arrays & Complexity Quiz', [
                    ('What is the time complexity of binary search?', 'O(n)', 'O(log n)', 'O(n^2)', 'O(1)', 'B'),
                    ('Which structure uses LIFO ordering?', 'Queue', 'Stack', 'Array', 'Tree', 'B'),
                    ('What is the capital of India?', 'Mumbai', 'Delhi', 'Chennai', 'Hyderabad', 'B'),
                    ('Which data structure uses FIFO ordering?', 'Stack', 'Heap', 'Queue', 'Graph', 'C'),
                ]),
            ],
            'UI/UX Design Principles': [
                ('Design Fundamentals Quiz', [
                    ('What does UX stand for?', 'User Experience', 'User Extension', 'Unified Xperience', 'User Exchange', 'A'),
                    ('What is the purpose of a wireframe?', 'Final visual polish', 'Layout blueprint before design', 'Marketing asset', 'Code documentation', 'B'),
                    ('Which principle groups related items visually?', 'Contrast', 'Proximity', 'Alignment', 'Repetition', 'B'),
                ]),
            ],
            'Database Systems': [
                ('SQL Essentials', [
                    ('Which SQL clause filters rows?', 'SELECT', 'WHERE', 'ORDER BY', 'GROUP BY', 'B'),
                    ('What does a PRIMARY KEY guarantee?', 'Sorted order', 'Uniqueness per row', 'Faster inserts', 'Smaller storage', 'B'),
                    ('Which join returns unmatched rows from both tables?', 'INNER JOIN', 'LEFT JOIN', 'RIGHT JOIN', 'FULL OUTER JOIN', 'D'),
                ]),
            ],
        }

        quizzes_by_course = {}
        for course in courses:
            quizzes_by_course[course.course_name] = []
            for quiz_title, questions in quiz_bank.get(course.course_name, []):
                quiz, _ = Quiz.objects.get_or_create(
                    title=quiz_title, course=course,
                    defaults=dict(
                        description=f'Assessment covering key topics from {course.course_name}.',
                        teacher=course.teacher, is_published=True, time_limit_minutes=15,
                    ),
                )
                if quiz.questions.count() == 0:
                    for order, (text, a, b, c, d, correct) in enumerate(questions, start=1):
                        Question.objects.create(
                            quiz=quiz, question_text=text, option_a=a, option_b=b,
                            option_c=c, option_d=d, correct_answer=correct, order=order,
                        )
                quizzes_by_course[course.course_name].append(quiz)

        self.stdout.write(self.style.MIGRATE_HEADING('Creating assignments...'))
        assignment_defs = [
            ('Build a To-Do CLI App', 'Python Programming', 7, 'Implement add/remove/list using lists and functions.'),
            ('Portfolio Homepage', 'Web Development with Django', 10, 'Create a Django-rendered homepage with a nav bar.'),
            ('Big-O Analysis Worksheet', 'Data Structures & Algorithms', 5, 'Analyze time complexity of five given functions.'),
            ('Wireframe a Mobile App', 'UI/UX Design Principles', 12, 'Submit low-fidelity wireframes for a 3-screen flow.'),
            ('Normalize a Sample Schema', 'Database Systems', 9, 'Take the provided schema to 3NF and justify each step.'),
        ]
        course_lookup = {c.course_name: c for c in courses}
        for title, course_name, days_ahead, instructions in assignment_defs:
            course = course_lookup[course_name]
            Assignment.objects.get_or_create(
                title=title, course=course,
                defaults=dict(
                    description=f'Hands-on practice assignment for {course_name}.',
                    due_date=timezone.now().date() + datetime.timedelta(days=days_ahead),
                    instructions=instructions, created_by=course.teacher,
                ),
            )

        self.stdout.write(self.style.MIGRATE_HEADING('Simulating quiz attempts & results...'))
        for student in students:
            enrolled_courses = Course.objects.filter(enrollments__student=student)
            available_quizzes = Quiz.objects.filter(course__in=enrolled_courses, is_published=True)
            for quiz in available_quizzes:
                if random.random() > 0.65:
                    continue  # leave some quizzes un-attempted so dashboards show "pending"
                if QuizAttempt.objects.filter(student=student, quiz=quiz).exists():
                    continue
                questions = list(quiz.questions.all())
                if not questions:
                    continue
                attempt = QuizAttempt.objects.create(
                    student=student, quiz=quiz, total_questions=len(questions),
                    submitted_at=timezone.now() - datetime.timedelta(days=random.randint(0, 20)),
                )
                score = 0
                for q in questions:
                    correct_chance = random.random() < 0.75
                    chosen = q.correct_answer if correct_chance else random.choice(['A', 'B', 'C', 'D'])
                    is_correct = chosen == q.correct_answer
                    if is_correct:
                        score += 1
                    StudentAnswer.objects.create(
                        attempt=attempt, question=q, selected_answer=chosen, is_correct=is_correct,
                    )
                attempt.score = score
                attempt.save()

        self.stdout.write(self.style.MIGRATE_HEADING('Adding course dependencies & self-confidence ratings...'))
        links = [('Python Programming', 'Web Development with Django'),
                 ('Python Programming', 'Data Structures & Algorithms'),
                 ('Data Structures & Algorithms', 'Database Systems'),
                 ('Web Development with Django', 'Database Systems')]
        for pre, dep in links:
            a, b = Course.objects.filter(course_name=pre).first(), Course.objects.filter(course_name=dep).first()
            if a and b:
                CourseDependency.objects.get_or_create(prerequisite=a, dependent=b)
        for enrollment in Enrollment.objects.all():
            LearningConfidence.objects.get_or_create(
                student=enrollment.student, course=enrollment.course,
                defaults={'confidence': random.choice([35, 45, 55, 65, 75, 85, 92])},
            )

        self.stdout.write(self.style.SUCCESS('\nSeed complete! Demo accounts (password shown):'))
        self.stdout.write(self.style.SUCCESS('  Admin    -> username: admin     / password: admin12345'))
        self.stdout.write(self.style.SUCCESS('  Teacher  -> username: rpatel    / password: teacher1234'))
        self.stdout.write(self.style.SUCCESS('  Student  -> username: asharma   / password: student1234'))
        self.stdout.write('  (all other seeded teachers/students share the same pattern password)')
