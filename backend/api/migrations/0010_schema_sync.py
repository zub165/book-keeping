# Generated manually — sync models.py with database schema

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0009_passwordresetcode'),
    ]

    operations = [
        migrations.AddField(
            model_name='familymember',
            name='family_chain_id',
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='familymember',
            name='is_active',
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name='familymember',
            name='is_admin',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='familymember',
            name='synced',
            field=models.BooleanField(default=True),
        ),
        migrations.AlterField(
            model_name='familymember',
            name='created_at',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AlterField(
            model_name='familymember',
            name='updated_at',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AlterField(
            model_name='familymember',
            name='relation',
            field=models.CharField(
                choices=[
                    ('Self', 'Self'), ('Spouse', 'Spouse'), ('Child', 'Child'),
                    ('Parent', 'Parent'), ('Sibling', 'Sibling'), ('Family', 'Family'),
                    ('Friend', 'Friend'), ('Other', 'Other'),
                ],
                default='Other',
                max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name='familymember',
            name='role',
            field=models.CharField(
                choices=[('admin', 'Admin'), ('member', 'Member'), ('viewer', 'Viewer')],
                default='member',
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name='expense',
            name='category',
            field=models.CharField(default='Other', max_length=50),
        ),
        migrations.AddField(
            model_name='expense',
            name='category_id',
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='expense',
            name='date',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AddField(
            model_name='expense',
            name='family_chain_id',
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='expense',
            name='notes',
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='expense',
            name='synced',
            field=models.BooleanField(default=True),
        ),
        migrations.AlterField(
            model_name='expense',
            name='created_at',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AlterField(
            model_name='expense',
            name='updated_at',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AddField(
            model_name='mile',
            name='category_id',
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='mile',
            name='date',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AddField(
            model_name='mile',
            name='family_chain_id',
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='mile',
            name='notes',
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='mile',
            name='purpose',
            field=models.CharField(default='Other', max_length=50),
        ),
        migrations.AddField(
            model_name='mile',
            name='synced',
            field=models.BooleanField(default=True),
        ),
        migrations.AlterField(
            model_name='mile',
            name='created_at',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AlterField(
            model_name='mile',
            name='updated_at',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AddField(
            model_name='hour',
            name='activity',
            field=models.CharField(default='Other', max_length=50),
        ),
        migrations.AddField(
            model_name='hour',
            name='date',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AddField(
            model_name='hour',
            name='family_chain_id',
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='hour',
            name='notes',
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='hour',
            name='synced',
            field=models.BooleanField(default=True),
        ),
        migrations.AlterField(
            model_name='hour',
            name='created_at',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AlterField(
            model_name='hour',
            name='updated_at',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.CreateModel(
            name='Income',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('description', models.CharField(max_length=200)),
                ('amount', models.DecimalField(decimal_places=2, max_digits=10)),
                ('source', models.CharField(
                    choices=[
                        ('Salary', 'Salary'), ('Business', 'Business'),
                        ('Investment', 'Investment'), ('Rental', 'Rental'), ('Other', 'Other'),
                    ],
                    default='Other',
                    max_length=20,
                )),
                ('family_chain_id', models.IntegerField(blank=True, null=True)),
                ('date', models.DateTimeField(default=django.utils.timezone.now)),
                ('notes', models.TextField(blank=True, null=True)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('updated_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('synced', models.BooleanField(default=True)),
                ('family_member', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='incomes',
                    to='api.familymember',
                )),
            ],
            options={'ordering': ['-date']},
        ),
        migrations.CreateModel(
            name='Deduction',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('description', models.CharField(max_length=200)),
                ('amount', models.DecimalField(decimal_places=2, max_digits=10)),
                ('category', models.CharField(
                    choices=[
                        ('Medical', 'Medical'), ('Charitable', 'Charitable'),
                        ('Education', 'Education'), ('Business', 'Business'),
                        ('Home Office', 'Home Office'), ('Other', 'Other'),
                    ],
                    default='Other',
                    max_length=20,
                )),
                ('date', models.DateTimeField(default=django.utils.timezone.now)),
                ('notes', models.TextField(blank=True, null=True)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('updated_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('synced', models.BooleanField(default=True)),
                ('family_member', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='deductions',
                    to='api.familymember',
                )),
            ],
            options={'ordering': ['-date']},
        ),
        migrations.CreateModel(
            name='Depreciation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('asset_name', models.CharField(max_length=200)),
                ('original_cost', models.DecimalField(decimal_places=2, max_digits=12)),
                ('purchase_date', models.DateTimeField(default=django.utils.timezone.now)),
                ('method', models.CharField(
                    choices=[
                        ('MACRS', 'MACRS'), ('Straight-Line', 'Straight-Line'),
                        ('Section 179', 'Section 179'), ('Bonus Depreciation', 'Bonus Depreciation'),
                        ('Other', 'Other'),
                    ],
                    default='Straight-Line',
                    max_length=30,
                )),
                ('useful_life_years', models.IntegerField(default=5)),
                ('current_year_depreciation', models.DecimalField(decimal_places=2, default=0, max_digits=10)),
                ('accumulated_depreciation', models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ('book_value', models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ('notes', models.TextField(blank=True, null=True)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('updated_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('synced', models.BooleanField(default=True)),
                ('family_member', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='depreciations',
                    to='api.familymember',
                )),
            ],
            options={'ordering': ['-purchase_date']},
        ),
    ]
