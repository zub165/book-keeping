from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0011_webunlockcode'),
    ]

    operations = [
        migrations.AddField(
            model_name='webunlockcode',
            name='valid_until',
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
