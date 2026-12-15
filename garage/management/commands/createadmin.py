from getpass import getpass

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError
from pydantic import ValidationError

from garage.models import Account
from garage.schemas import Credentials


class Command(BaseCommand):
    help = "Создать администратора через локальную консоль"

    def add_arguments(self, parser):
        parser.add_argument("login")

    def handle(self, *args, **options):
        password = getpass("Пароль (12–128 символов): ")
        if password != getpass("Повторите пароль: "):
            raise CommandError("Пароли различаются")
        try:
            credentials = Credentials(login=options["login"], password=password)
        except ValidationError:
            raise CommandError("Проверьте длину пароля и формат логина") from None
        try:
            Account.objects.create(login=credentials.login, password_hash=make_password(password), role="admin")
        except IntegrityError:
            raise CommandError("Логин занят") from None
        self.stdout.write("Администратор создан")
