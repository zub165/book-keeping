from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0010_schema_sync'),
    ]

    operations = [
        migrations.CreateModel(
            name='WebUnlockCode',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('app_key', models.CharField(db_index=True, max_length=64)),
                ('email', models.EmailField(db_index=True, max_length=254)),
                ('code', models.CharField(max_length=32, unique=True)),
                ('paypal_txn_id', models.CharField(blank=True, max_length=128, null=True, unique=True)),
                ('paypal_payer_id', models.CharField(blank=True, default='', max_length=64)),
                ('amount', models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True)),
                ('currency', models.CharField(blank=True, default='USD', max_length=8)),
                ('status', models.CharField(default='active', max_length=20)),
                ('metadata', models.JSONField(blank=True, default=dict)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('used_at', models.DateTimeField(blank=True, null=True)),
            ],
            options={
                'ordering': ['-created_at'],
            },
        ),
    ]
