from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User, Quiz, Question, Assignment, Course


class StyledFormMixin:
    """Adds the glass-input styling class to every visible field automatically."""

    def _style(self):
        for name, field in self.fields.items():
            existing = field.widget.attrs.get('class', '')
            field.widget.attrs['class'] = (existing + ' glass-input').strip()
            if 'placeholder' not in field.widget.attrs and field.label:
                field.widget.attrs['placeholder'] = field.label


class RegistrationForm(StyledFormMixin, UserCreationForm):
    ROLE_CHOICES = (
        (User.Role.STUDENT, 'Student'),
        (User.Role.TEACHER, 'Teacher'),
    )
    first_name = forms.CharField(max_length=150, required=True, label='First name')
    last_name = forms.CharField(max_length=150, required=True, label='Last name')
    email = forms.EmailField(required=True, label='Email address')
    role = forms.ChoiceField(choices=ROLE_CHOICES, widget=forms.RadioSelect, label='I am joining as a')

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'username', 'email', 'role', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        user.email = self.cleaned_data['email']
        user.role = self.cleaned_data['role']
        if commit:
            user.save()
        return user


class LoginForm(StyledFormMixin, forms.Form):
    username = forms.CharField(label='Username')
    password = forms.CharField(label='Password', widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class QuizForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Quiz
        fields = ('title', 'description', 'course', 'time_limit_minutes', 'is_published')

    def __init__(self, *args, teacher=None, **kwargs):
        super().__init__(*args, **kwargs)
        if teacher is not None:
            self.fields['course'].queryset = Course.objects.filter(teacher=teacher)
        self._style()
        self.fields['is_published'].widget.attrs['class'] = 'glass-checkbox'


class QuestionForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Question
        fields = ('question_text', 'option_a', 'option_b', 'option_c', 'option_d', 'correct_answer')
        widgets = {
            'question_text': forms.Textarea(attrs={'rows': 2}),
            'correct_answer': forms.RadioSelect,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class AssignmentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ('title', 'description', 'course', 'due_date', 'instructions')
        widgets = {
            'due_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
            'instructions': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, teacher=None, **kwargs):
        super().__init__(*args, **kwargs)
        if teacher is not None:
            self.fields['course'].queryset = Course.objects.filter(teacher=teacher)
        self._style()


class CourseForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Course
        fields = ('course_name', 'description', 'teacher', 'icon')

    def __init__(self, *args, teacher=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['teacher'].queryset = User.objects.filter(role=User.Role.TEACHER)
        if teacher is not None:
            self.fields['teacher'].initial = teacher
            self.fields['teacher'].help_text = 'This course will be owned by you.'
        self._style()


class ContactForm(StyledFormMixin, forms.Form):
    name = forms.CharField(max_length=120, label='Your name')
    email = forms.EmailField(label='Email address')
    subject = forms.CharField(max_length=160, label='Subject')
    message = forms.CharField(max_length=3000, label='Message', widget=forms.Textarea(attrs={'rows': 6}))
    # Honeypot: real people never see or fill this; bots do.
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={'tabindex': '-1', 'autocomplete': 'off'}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()
        self.fields['website'].widget.attrs['class'] = 'hp-field'
        self.fields['website'].widget.attrs.pop('placeholder', None)

    def clean_message(self):
        text = self.cleaned_data['message'].strip()
        if len(text) < 10:
            raise forms.ValidationError('Please write at least 10 characters so we can help.')
        return text
