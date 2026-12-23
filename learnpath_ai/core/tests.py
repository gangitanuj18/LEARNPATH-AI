"""End-to-end tests for every role and feature (Django test client, no network)."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    Assignment, ContactMessage, Course, CourseDependency, Enrollment, ExamViolation, LearningConfidence,
    LearningTruth, Question, Quiz, QuizAttempt, User,
)


def mk(username, role, **kw):
    return User.objects.create_user(username=username, password='pass12345', role=role,
                                    first_name=username.title(), email=f'{username}@example.com', **kw)


class Base(TestCase):
    def setUp(self):
        self.teacher = mk('tina', User.Role.TEACHER)
        self.other_teacher = mk('tom', User.Role.TEACHER)
        self.student = mk('sam', User.Role.STUDENT)
        self.student2 = mk('sue', User.Role.STUDENT)
        self.admin = mk('ada', User.Role.ADMIN)
        self.course = Course.objects.create(course_name='Python', teacher=self.teacher)
        self.quiz = Quiz.objects.create(title='Basics', course=self.course, teacher=self.teacher,
                                        is_published=True, time_limit_minutes=10)
        self.q1 = Question.objects.create(quiz=self.quiz, question_text='1+1?', option_a='1', option_b='2',
                                          option_c='3', option_d='4', correct_answer='B', order=1)
        self.q2 = Question.objects.create(quiz=self.quiz, question_text='2+2?', option_a='1', option_b='2',
                                          option_c='3', option_d='4', correct_answer='D', order=2)
        Enrollment.objects.create(student=self.student, course=self.course)

    def login(self, name):
        self.assertTrue(self.client.login(username=name, password='pass12345'))


class PublicTests(Base):
    def test_public_pages(self):
        for name in ('home', 'login', 'student_login', 'teacher_login', 'register', 'contact', 'contact_sent'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_contact_link_goes_to_working_page(self):
        self.assertContains(self.client.get(reverse('home')), f'href="{reverse("contact")}"')

    def test_contact_saves_message(self):
        r = self.client.post(reverse('contact'), {'name': 'A', 'email': 'a@b.com', 'subject': 'Help',
                                                  'message': 'I need some help please'})
        self.assertRedirects(r, reverse('contact_sent'))
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_contact_validation_and_honeypot(self):
        r = self.client.post(reverse('contact'), {'name': 'A', 'email': 'bad', 'subject': '', 'message': 'x'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.client.post(reverse('contact'), {'name': 'Bot', 'email': 'a@b.com', 'subject': 'S',
                                              'message': 'spam spam spam spam', 'website': 'http://spam'})
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_admin_sees_contact_messages(self):
        ContactMessage.objects.create(name='Zed', email='z@z.com', subject='Hello', message='Reach me please')
        self.login('ada')
        self.assertContains(self.client.get(reverse('admin_dashboard')), 'Reach me please')


class AuthTests(Base):
    def test_register_student_and_teacher(self):
        for role in ('STUDENT', 'TEACHER'):
            self.client.logout()
            r = self.client.post(reverse('register'), {
                'first_name': 'New', 'last_name': 'User', 'username': f'new{role}', 'email': 'n@x.com',
                'role': role, 'password1': 'Str0ngPass!9', 'password2': 'Str0ngPass!9'})
            self.assertEqual(r.status_code, 302, r.content[:300])
            self.assertEqual(User.objects.get(username=f'new{role}').role, role)

    def test_cannot_register_as_admin(self):
        r = self.client.post(reverse('register'), {
            'first_name': 'X', 'last_name': 'Y', 'username': 'evil', 'email': 'e@x.com', 'role': 'ADMIN',
            'password1': 'Str0ngPass!9', 'password2': 'Str0ngPass!9'})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username='evil').exists())

    def test_login_logout_and_bad_password(self):
        r = self.client.post(reverse('login'), {'username': 'sam', 'password': 'nope'})
        self.assertContains(r, 'Incorrect username or password')
        r = self.client.post(reverse('login'), {'username': 'sam', 'password': 'pass12345'})
        self.assertRedirects(r, reverse('post_login_redirect'), fetch_redirect_response=False)
        self.assertRedirects(self.client.get(reverse('post_login_redirect')), reverse('student_dashboard'))
        self.client.get(reverse('logout'))
        self.assertEqual(self.client.get(reverse('student_dashboard')).status_code, 302)

    def test_role_redirects(self):
        for name, target in (('tina', 'teacher_dashboard'), ('ada', 'admin_dashboard')):
            self.client.logout(); self.login(name)
            self.assertRedirects(self.client.get(reverse('post_login_redirect')), reverse(target))

    def test_role_separation(self):
        self.login('sam')
        self.assertEqual(self.client.get(reverse('teacher_dashboard')).status_code, 302)
        self.assertEqual(self.client.get(reverse('admin_dashboard')).status_code, 302)
        self.client.logout(); self.login('tina')
        self.assertEqual(self.client.get(reverse('student_dashboard')).status_code, 302)
        self.assertEqual(self.client.get(reverse('admin_dashboard')).status_code, 302)


class StudentTests(Base):
    def setUp(self):
        super().setUp(); self.login('sam')

    def test_pages_load(self):
        for name in ('student_dashboard', 'student_courses', 'student_assignments', 'student_quizzes',
                     'student_results', 'learning_truth', 'academic_domino_map'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_attempt_quiz_scores_and_blocks_retake(self):
        url = reverse('quiz_attempt', args=[self.quiz.id])
        self.assertEqual(self.client.get(url).status_code, 200)
        r = self.client.post(url, {f'question_{self.q1.id}': 'B', f'question_{self.q2.id}': 'A'})
        attempt = QuizAttempt.objects.get(student=self.student)
        self.assertRedirects(r, reverse('student_result_detail', args=[attempt.id]))
        self.assertEqual((attempt.score, attempt.total_questions), (1, 2))
        self.assertRedirects(self.client.get(url), reverse('student_result_detail', args=[attempt.id]))
        self.client.post(url, {f'question_{self.q1.id}': 'B'})
        self.assertEqual(QuizAttempt.objects.filter(student=self.student).count(), 1)

    def test_not_enrolled_or_unpublished_quiz(self):
        self.client.logout(); self.login('sue')
        r = self.client.get(reverse('quiz_attempt', args=[self.quiz.id]))
        self.assertRedirects(r, reverse('student_quizzes'))
        self.client.logout(); self.login('sam')
        self.quiz.is_published = False; self.quiz.save()
        self.assertEqual(self.client.get(reverse('quiz_attempt', args=[self.quiz.id])).status_code, 404)

    def test_cannot_see_other_students_result(self):
        a = QuizAttempt.objects.create(student=self.student2, quiz=self.quiz, total_questions=2, score=2)
        self.assertEqual(self.client.get(reverse('student_result_detail', args=[a.id])).status_code, 404)

    def test_violations_count_and_auto_submit(self):
        url = reverse('record_exam_violation', args=[self.quiz.id])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url, {'violation_type': 'BOGUS'}).status_code, 400)
        data = [self.client.post(url, {'violation_type': 'TAB_SWITCH'}).json() for _ in range(3)]
        self.assertEqual([d['auto_submit'] for d in data], [False, False, True])
        self.assertEqual(ExamViolation.objects.filter(student=self.student).count(), 3)

    def test_learning_truth_classification_and_confidence_update(self):
        QuizAttempt.objects.create(student=self.student, quiz=self.quiz, total_questions=10, score=3)
        self.client.post(reverse('learning_truth'), {'course_id': self.course.id, 'confidence': '90'})
        self.assertEqual(LearningConfidence.objects.get(student=self.student).confidence, 90)
        self.client.get(reverse('learning_truth'))
        self.assertEqual(LearningTruth.objects.get(student=self.student).status, LearningTruth.Status.THEORY_ONLY)
        self.client.post(reverse('learning_truth'), {'course_id': self.course.id, 'confidence': 'abc'})
        self.client.post(reverse('learning_truth'), {'course_id': self.course.id, 'confidence': '999'})
        self.assertEqual(LearningConfidence.objects.get(student=self.student).confidence, 100)

    def test_domino_map_lists_downstream(self):
        nxt = Course.objects.create(course_name='Data Science', teacher=self.teacher)
        CourseDependency.objects.create(prerequisite=self.course, dependent=nxt)
        QuizAttempt.objects.create(student=self.student, quiz=self.quiz, total_questions=10, score=2)
        self.assertContains(self.client.get(reverse('academic_domino_map')), 'Data Science')


class TeacherTests(Base):
    def setUp(self):
        super().setUp(); self.login('tina')

    def test_pages_load(self):
        for name in ('teacher_dashboard', 'teacher_courses', 'teacher_course_create', 'teacher_quizzes',
                     'quiz_create', 'teacher_results', 'teacher_assignments', 'teacher_intervention_priority'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_create_course_is_owned_by_creator(self):
        self.client.post(reverse('teacher_course_create'), {
            'course_name': 'Maths', 'description': 'd', 'teacher': self.other_teacher.id, 'icon': '📘'})
        self.assertEqual(Course.objects.get(course_name='Maths').teacher, self.teacher)

    def test_enroll_student(self):
        self.client.post(reverse('teacher_course_enroll', args=[self.course.id]), {'student_id': self.student2.id})
        self.assertTrue(Enrollment.objects.filter(student=self.student2, course=self.course).exists())
        r = self.client.post(reverse('teacher_course_enroll', args=[self.course.id]), {'student_id': self.teacher.id})
        self.assertEqual(r.status_code, 404)           # only students can be enrolled

    def test_quiz_full_lifecycle(self):
        r = self.client.post(reverse('quiz_create'), {'title': 'New', 'description': '', 'course': self.course.id,
                                                      'time_limit_minutes': 5})
        quiz = Quiz.objects.get(title='New')
        self.assertRedirects(r, reverse('quiz_questions', args=[quiz.id]))
        self.client.post(reverse('quiz_publish_toggle', args=[quiz.id]))
        quiz.refresh_from_db(); self.assertFalse(quiz.is_published)           # no questions yet
        self.client.post(reverse('quiz_questions', args=[quiz.id]), {
            'question_text': 'Q?', 'option_a': 'a', 'option_b': 'b', 'option_c': 'c', 'option_d': 'd',
            'correct_answer': 'A'})
        self.assertEqual(quiz.questions.count(), 1)
        self.client.post(reverse('quiz_publish_toggle', args=[quiz.id]))
        quiz.refresh_from_db(); self.assertTrue(quiz.is_published)
        self.client.post(reverse('quiz_edit', args=[quiz.id]), {'title': 'Renamed', 'description': '',
                         'course': self.course.id, 'time_limit_minutes': 7, 'is_published': 'on'})
        quiz.refresh_from_db(); self.assertEqual(quiz.title, 'Renamed')
        self.client.post(reverse('question_delete', args=[quiz.questions.first().id]))
        self.assertEqual(quiz.questions.count(), 0)
        self.client.post(reverse('quiz_delete', args=[quiz.id]))
        self.assertFalse(Quiz.objects.filter(pk=quiz.pk).exists())

    def test_cannot_touch_other_teachers_quiz(self):
        self.client.logout(); self.login('tom')
        for name in ('quiz_edit', 'quiz_questions'):
            self.assertEqual(self.client.get(reverse(name, args=[self.quiz.id])).status_code, 404, name)
        self.client.post(reverse('quiz_delete', args=[self.quiz.id]))
        self.assertTrue(Quiz.objects.filter(pk=self.quiz.pk).exists())

    def test_assignment_create_delete_and_student_sees_it(self):
        due = (timezone.localdate() + timedelta(days=3)).isoformat()
        self.client.post(reverse('teacher_assignments'), {'title': 'HW1', 'description': 'd', 'course': self.course.id,
                                                          'due_date': due, 'instructions': 'do it'})
        a = Assignment.objects.get(title='HW1')
        self.client.logout(); self.login('sam')
        self.assertContains(self.client.get(reverse('student_assignments')), 'HW1')
        self.client.logout(); self.login('tina')
        self.client.post(reverse('assignment_delete', args=[a.id]))
        self.assertFalse(Assignment.objects.filter(pk=a.pk).exists())

    def test_results_and_intervention_priority(self):
        QuizAttempt.objects.create(student=self.student, quiz=self.quiz, total_questions=2, score=0)
        self.assertContains(self.client.get(reverse('teacher_results')), 'Sam')
        self.assertContains(self.client.get(reverse('teacher_results_for_quiz', args=[self.quiz.id])), 'Sam')
        self.assertContains(self.client.get(reverse('teacher_intervention_priority')), 'Sam')


class HomePageContentTests(Base):
    def test_features_and_roles_sections_have_detail_panels_and_images(self):
        html = self.client.get(reverse('home')).content.decode()
        self.assertEqual(html.count('<article class="glass-card feature-card"'), 8)
        self.assertEqual(html.count('<article class="glass-card role-tile"'), 3)
        for name in ('learning-truth', 'exam-integrity', 'admin-dashboard', 'intervention'):
            self.assertIn(f'core/img/{name}.jpg', html)

    def test_screenshots_exist(self):
        import re
        from django.contrib.staticfiles import finders
        for name in set(re.findall(r'core/img/([\w-]+)\.jpg', self.client.get(reverse('home')).content.decode())):
            self.assertTrue(finders.find(f'core/img/{name}.jpg'), name)

    def test_learning_truth_says_no_quiz_when_none(self):
        self.login('sam')
        self.assertContains(self.client.get(reverse('learning_truth')), 'no quiz taken yet')


class TopMenuPagesTests(Base):
    def test_top_menu_links_point_to_real_pages(self):
        for page in ('home', 'features', 'contact'):
            html = self.client.get(reverse(page)).content.decode()
            self.assertIn(f'href="{reverse("features")}"', html, page)
            self.assertIn(f'href="{reverse("contact")}"', html, page)

    def test_features_page_lists_all_functions(self):
        html = self.client.get(reverse('features')).content.decode()
        self.assertEqual(html.count('class="glass-card feature-detail'), 8)
        for name in ('Learning Truth', 'Exam integrity', 'Intervention priority', 'Academic Domino Map'):
            self.assertIn(name, html)

    def test_contact_page_has_faq_and_form(self):
        html = self.client.get(reverse('contact')).content.decode()
        self.assertIn('Common questions', html)
        self.assertIn('Send message', html)
