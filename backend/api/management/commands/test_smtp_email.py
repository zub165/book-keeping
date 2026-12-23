"""Send a test email through configured SMTP (GoDaddy dedrelay)."""
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings

from api.email_service import EmailService


class Command(BaseCommand):
    help = 'Send a test password-reset email via SMTP relay (verify GoDaddy mail).'

    def add_arguments(self, parser):
        parser.add_argument(
            'recipient',
            help='Email address to receive the test message',
        )

    def handle(self, *args, **options):
        recipient = options['recipient'].strip()
        if not recipient:
            raise CommandError('Recipient email is required')

        # dedrelay.secureserver.net:25 from VPS IP needs no auth (see shared-smtp.env).
        relay_no_auth = (
            settings.EMAIL_HOST == 'dedrelay.secureserver.net'
            and settings.EMAIL_PORT == 25
        )
        if not relay_no_auth and (
            not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD
        ):
            raise CommandError(
                'EMAIL_HOST_USER and EMAIL_HOST_PASSWORD must be set when not using '
                f'dedrelay on port 25. Host={settings.EMAIL_HOST}:{settings.EMAIL_PORT}'
            )

        self.stdout.write(
            f'SMTP: {settings.EMAIL_HOST}:{settings.EMAIL_PORT} '
            f'user={settings.EMAIL_HOST_USER} from={settings.DEFAULT_FROM_EMAIL}'
        )

        ok, message = EmailService.send_password_reset_email(
            recipient,
            'Test User',
            '123456',
        )
        if not ok:
            raise CommandError(message)
        self.stdout.write(self.style.SUCCESS(f'Test email sent to {recipient}'))
