from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='examviolation',
            name='violation_type',
            field=models.CharField(
                max_length=30,
                choices=[
                    ('TAB_SWITCH', 'Tab/window switch'),
                    ('FULLSCREEN_EXIT', 'Fullscreen exit'),
                    ('COPY', 'Copy attempt'),
                    ('PASTE', 'Paste attempt'),
                    ('RIGHT_CLICK', 'Right-click attempt'),
                    ('IDLE_TIMEOUT', 'Idle for over 3 minutes'),
                    ('ESC_KEY', 'Escape key / fullscreen exit attempt'),
                ],
            ),
        ),
    ]
