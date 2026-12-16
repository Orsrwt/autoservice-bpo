import hashlib
import os
import secrets
from datetime import timedelta
from decimal import Decimal

import django
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "garage.settings")
django.setup()

from django.contrib.auth.hashers import check_password, make_password
from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from django.utils import timezone

from . import schemas as s
from .domain import repair_total, valid_slot
from .models import Account, Appointment, Car, Part, Service, Session, WorkOrder

app = FastAPI(title="Автосервис", version="0.3.0")
bearer = HTTPBearer(auto_error=False)
dummy_hash = make_password(secrets.token_urlsafe(32))


@app.middleware("http")
async def protect_private_responses(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if "authorization" in request.headers or request.url.path == "/auth/login":
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return JSONResponse(status_code=409, content={"detail": "Конфликт с существующими данными"})


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def session(auth: HTTPAuthorizationCredentials = Depends(bearer)):
    found = auth and Session.objects.select_related("account").filter(
        digest=digest(auth.credentials), expires__gt=timezone.now()).first()
    if not found:
        raise HTTPException(401, "Требуется вход", headers={"WWW-Authenticate": "Bearer"})
    return found


def account(current=Depends(session)):
    return current.account


def role(required):
    def authorize(user=Depends(account)):
        if user.role != required:
            raise HTTPException(403, "Недостаточно прав")
        return user
    return authorize


client = role("client")
admin = role("admin")
mechanic = role("mechanic")


def one(query, **key):
    obj = query.filter(**key).first()
    if obj is None:
        raise HTTPException(404, "Запись не найдена")
    return obj


def data(obj, *fields):
    return {"id": obj.pk, **{k: getattr(obj, k) for k in fields}}


def car_data(obj):
    return data(obj, "owner_id", "model", "vin")


def service_data(obj):
    return data(obj, "name", "price", "active")


def booking_data(obj):
    return data(obj, "car_id", "service_id", "scheduled", "quoted_price", "status")


def order_data(obj):
    return data(obj, "appointment_id", "mechanic_id", "status", "diagnosis", "total")


def part_data(obj):
    return data(obj, "order_id", "name", "quantity", "unit_price")


def cars(user):
    if user.role == "mechanic":
        return Car.objects.filter(appointment__workorder__mechanic=user).distinct()
    if user.role == "client":
        return Car.objects.filter(owner=user)
    if user.role == Account.Role.ADMIN:
        return Car.objects.all()
    return Car.objects.none()


def bookings(user):
    if user.role == "mechanic":
        return Appointment.objects.filter(workorder__mechanic=user)
    if user.role == "client":
        return Appointment.objects.filter(car__owner=user)
    if user.role == Account.Role.ADMIN:
        return Appointment.objects.all()
    return Appointment.objects.none()


def orders(user):
    if user.role == "mechanic":
        return WorkOrder.objects.filter(mechanic=user)
    if user.role == "client":
        return WorkOrder.objects.filter(appointment__car__owner=user)
    if user.role == Account.Role.ADMIN:
        return WorkOrder.objects.all()
    return WorkOrder.objects.none()


def require_status(obj, expected):
    if obj.status != expected:
        raise HTTPException(409, f"Операция доступна только в статусе {expected}")


def open_order(user, order_id):
    order = one(orders(user).select_for_update(), pk=order_id)
    require_status(order, "in_progress")
    return order


def new_account(body, account_role):
    obj = Account.objects.create(login=body.login, role=account_role, password_hash=make_password(body.password))
    return data(obj, "login", "role")


@app.post("/auth/register", status_code=201)
def register(body: s.Credentials):
    return new_account(body, "client")


@app.post("/auth/login")
def login(body: s.Credentials):
    user = Account.objects.filter(login=body.login).first()
    verified = check_password(body.password, user.password_hash if user else dummy_hash)
    if not user or not verified:
        raise HTTPException(401, "Неверные учётные данные")
    token = secrets.token_urlsafe(32)
    expires = timezone.now() + timedelta(hours=8)
    Session.objects.create(account=user, digest=digest(token), expires=expires)
    return {"access_token": token, "token_type": "bearer", "expires": expires}


@app.post("/auth/logout", status_code=204)
def logout(current=Depends(session)):
    current.delete()
    return Response(status_code=204)


@app.get("/me")
def me(user=Depends(account)):
    return data(user, "login", "role")


@app.post("/staff", status_code=201)
def add_staff(body: s.Staff, user=Depends(admin)):
    return new_account(body, body.role)


@app.get("/mechanics")
def mechanics(user=Depends(admin)):
    return list(Account.objects.filter(role="mechanic").order_by("id").values("id", "login"))


@app.post("/cars", status_code=201)
def create_car(body: s.NewCar, user=Depends(client)):
    return car_data(Car.objects.create(owner=user, **body.model_dump()))


@app.get("/cars")
def list_cars(user=Depends(account)):
    return [car_data(obj) for obj in cars(user).order_by("id")]


@app.get("/cars/{car_id}")
def get_car(car_id: int, user=Depends(account)):
    return car_data(one(cars(user), pk=car_id))


@app.get("/cars/{car_id}/history")
def history(car_id: int, user=Depends(account)):
    car = one(cars(user), pk=car_id)
    return [order_data(obj) for obj in orders(user).filter(appointment__car=car).order_by("-id")]


@app.get("/services")
def list_services():
    return [service_data(obj) for obj in Service.objects.filter(active=True).order_by("id")]


@app.get("/services/{service_id}")
def get_service(service_id: int):
    return service_data(one(Service.objects, pk=service_id, active=True))


@app.post("/services", status_code=201)
def create_service(body: s.ServiceInput, user=Depends(admin)):
    return service_data(Service.objects.create(**body.model_dump()))


@app.put("/services/{service_id}")
@transaction.atomic
def update_service(service_id: int, body: s.ServiceInput, user=Depends(admin)):
    obj = one(Service.objects.select_for_update(), pk=service_id)
    obj.name, obj.price, obj.active = body.name, body.price, body.active
    obj.save()
    return service_data(obj)


@app.get("/admin/services")
def all_services(user=Depends(admin)):
    return [service_data(obj) for obj in Service.objects.order_by("id")]


@app.post("/appointments", status_code=201)
@transaction.atomic
def book(body: s.NewAppointment, user=Depends(client)):
    if not valid_slot(body.scheduled, timezone.now()):
        raise HTTPException(422, "Выберите начало часа в ближайшие 90 дней с указанием часового пояса")
    car = one(cars(user), pk=body.car_id)
    service = one(Service.objects.select_for_update(), pk=body.service_id, active=True)
    obj = Appointment.objects.create(car=car, service=service, scheduled=body.scheduled, quoted_price=service.price)
    return booking_data(obj)


@app.get("/appointments")
def list_bookings(user=Depends(account)):
    return [booking_data(obj) for obj in bookings(user).order_by("-scheduled")]


@app.get("/appointments/{booking_id}")
def get_booking(booking_id: int, user=Depends(account)):
    return booking_data(one(bookings(user), pk=booking_id))


@app.post("/appointments/{booking_id}/cancel")
@transaction.atomic
def cancel(booking_id: int, user=Depends(client)):
    obj = one(bookings(user).select_for_update(), pk=booking_id)
    require_status(obj, "requested")
    obj.status = "cancelled"
    obj.save(update_fields=["status"])
    return booking_data(obj)


@app.post("/appointments/{booking_id}/accept", status_code=201)
@transaction.atomic
def accept(booking_id: int, body: s.Assign, user=Depends(admin)):
    obj = one(Appointment.objects.select_for_update(), pk=booking_id)
    require_status(obj, "requested")
    worker = one(Account.objects, pk=body.mechanic_id, role="mechanic")
    order = WorkOrder.objects.create(appointment=obj, mechanic=worker)
    obj.status = "accepted"
    obj.save(update_fields=["status"])
    return order_data(order)


@app.get("/orders")
def list_orders(user=Depends(account)):
    return [order_data(obj) for obj in orders(user).order_by("-id")]


@app.get("/orders/{order_id}")
def get_order(order_id: int, user=Depends(account)):
    return order_data(one(orders(user), pk=order_id))


@app.post("/orders/{order_id}/start")
@transaction.atomic
def start(order_id: int, user=Depends(mechanic)):
    obj = one(orders(user).select_for_update(), pk=order_id)
    require_status(obj, "assigned")
    obj.status = "in_progress"
    obj.save(update_fields=["status"])
    return order_data(obj)


@app.put("/orders/{order_id}/diagnosis")
@transaction.atomic
def diagnose(order_id: int, body: s.Diagnosis, user=Depends(mechanic)):
    obj = open_order(user, order_id)
    obj.diagnosis = body.text
    obj.save(update_fields=["diagnosis"])
    return order_data(obj)


@app.post("/orders/{order_id}/parts", status_code=201)
@transaction.atomic
def add_part(order_id: int, body: s.NewPart, user=Depends(mechanic)):
    obj = open_order(user, order_id)
    return part_data(Part.objects.create(order=obj, **body.model_dump()))


@app.get("/orders/{order_id}/parts")
def list_parts(order_id: int, user=Depends(account)):
    obj = one(orders(user), pk=order_id)
    return [part_data(part) for part in obj.parts.order_by("id")]


@app.delete("/orders/{order_id}/parts/{part_id}", status_code=204)
@transaction.atomic
def delete_part(order_id: int, part_id: int, user=Depends(mechanic)):
    obj = open_order(user, order_id)
    one(obj.parts, pk=part_id).delete()
    return Response(status_code=204)


@app.post("/orders/{order_id}/finish")
@transaction.atomic
def finish(order_id: int, user=Depends(mechanic)):
    obj = open_order(user, order_id)
    if not obj.diagnosis:
        raise HTTPException(409, "Сначала укажите результат диагностики")
    obj.total = repair_total(obj.appointment.quoted_price, obj.parts.values_list("quantity", "unit_price"))
    if obj.total > Decimal("9999999999.99"):
        raise HTTPException(409, "Итог превышает допустимую сумму заказа")
    obj.status = "completed"
    obj.save(update_fields=["total", "status"])
    return order_data(obj)


@app.get("/reports/workload")
def workload(user=Depends(admin)):
    return list(WorkOrder.objects.values("mechanic_id", "status").annotate(count=Count("id")).order_by("mechanic_id", "status"))


@app.get("/reports/completed")
def completed(user=Depends(admin)):
    result = WorkOrder.objects.filter(status="completed").aggregate(count=Count("id"), total=Sum("total"))
    return {"count": result["count"], "total": result["total"] or Decimal("0.00")}
