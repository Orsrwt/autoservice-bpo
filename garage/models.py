from django.db import models
from django.db.models import Q


class Account(models.Model):
    class Role(models.TextChoices):
        CLIENT = "client"
        MECHANIC = "mechanic"
        ADMIN = "admin"

    login = models.CharField(max_length=60, unique=True)
    password_hash = models.CharField(max_length=160)
    role = models.CharField(max_length=12, choices=Role)


class Session(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    digest = models.CharField(max_length=64, unique=True)
    expires = models.DateTimeField()


class Car(models.Model):
    owner = models.ForeignKey(Account, on_delete=models.PROTECT)
    model = models.CharField(max_length=100)
    vin = models.CharField(max_length=17, unique=True)


class Service(models.Model):
    name = models.CharField(max_length=100, unique=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    active = models.BooleanField(default=True)


class Appointment(models.Model):
    car = models.ForeignKey(Car, on_delete=models.PROTECT)
    service = models.ForeignKey(Service, on_delete=models.PROTECT)
    scheduled = models.DateTimeField()
    quoted_price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=12, default="requested")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["scheduled"], condition=Q(status__in=["requested", "accepted"]),
                                    name="one_live_appointment_per_slot"),
        ]


class WorkOrder(models.Model):
    appointment = models.OneToOneField(Appointment, on_delete=models.PROTECT)
    mechanic = models.ForeignKey(Account, on_delete=models.PROTECT)
    status = models.CharField(max_length=12, default="assigned")
    diagnosis = models.TextField(blank=True)
    total = models.DecimalField(max_digits=12, decimal_places=2, null=True)


class Part(models.Model):
    order = models.ForeignKey(WorkOrder, related_name="parts", on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
