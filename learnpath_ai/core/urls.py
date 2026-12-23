from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('features/', views.features_page, name='features'),
    path('contact/', views.contact_view, name='contact'),
    path('contact/sent/', views.contact_sent, name='contact_sent'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('login/student/', views.login_view, {'role_hint': 'STUDENT'}, name='student_login'),
    path('login/teacher/', views.login_view, {'role_hint': 'TEACHER'}, name='teacher_login'),
    path('logout/', views.logout_view, name='logout'),
    path('redirect/', views.post_login_redirect, name='post_login_redirect'),

    # Student
    path('student/dashboard/', views.student_dashboard, name='student_dashboard'),
    path('student/courses/', views.student_courses, name='student_courses'),
    path('student/assignments/', views.student_assignments, name='student_assignments'),
    path('student/quizzes/', views.student_quizzes, name='student_quizzes'),
    path('student/quiz/<int:quiz_id>/attempt/', views.quiz_attempt_view, name='quiz_attempt'),
    path('student/quiz/<int:quiz_id>/integrity-violation/', views.record_exam_violation, name='record_exam_violation'),
    path('student/results/', views.student_results, name='student_results'),
    path('student/results/<int:attempt_id>/', views.student_result_detail, name='student_result_detail'),
    path('student/learning-truth/', views.learning_truth_dashboard, name='learning_truth'),
    path('student/domino-map/', views.academic_domino_map, name='academic_domino_map'),

    # Teacher
    path('teacher/dashboard/', views.teacher_dashboard, name='teacher_dashboard'),
    path('teacher/courses/', views.teacher_courses, name='teacher_courses'),
    path('teacher/course/create/', views.teacher_course_create, name='teacher_course_create'),
    path('teacher/course/<int:course_id>/enroll/', views.teacher_course_enroll, name='teacher_course_enroll'),
    path('teacher/quizzes/', views.teacher_quizzes, name='teacher_quizzes'),
    path('teacher/quiz/create/', views.quiz_create, name='quiz_create'),
    path('teacher/quiz/<int:quiz_id>/edit/', views.quiz_edit, name='quiz_edit'),
    path('teacher/quiz/<int:quiz_id>/delete/', views.quiz_delete, name='quiz_delete'),
    path('teacher/quiz/<int:quiz_id>/publish/', views.quiz_publish_toggle, name='quiz_publish_toggle'),
    path('teacher/quiz/<int:quiz_id>/questions/', views.quiz_questions, name='quiz_questions'),
    path('teacher/question/<int:question_id>/delete/', views.question_delete, name='question_delete'),
    path('teacher/results/', views.teacher_results, name='teacher_results'),
    path('teacher/results/<int:quiz_id>/', views.teacher_results, name='teacher_results_for_quiz'),
    path('teacher/assignments/', views.teacher_assignments, name='teacher_assignments'),
    path('teacher/assignments/<int:assignment_id>/delete/', views.assignment_delete, name='assignment_delete'),
    path('teacher/intervention-priority/', views.teacher_intervention_priority, name='teacher_intervention_priority'),

    # Admin
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
]
