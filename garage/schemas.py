from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Login = Annotated[str, StringConstraints(to_lower=True, pattern=r"^[a-zA-Z0-9._-]{3,60}$")]
Money = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Identifier = Annotated[int, Field(gt=0, strict=True)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(Body):
    login: Login
    password: Annotated[str, Field(min_length=12, max_length=128)]


class NewCar(Body):
    model: Name
    vin: Annotated[str, StringConstraints(pattern=r"^[A-HJ-NPR-Z0-9]{17}$")]


class ServiceInput(Body):
    name: Name
    price: Money
    active: bool = True


class NewAppointment(Body):
    car_id: Identifier
    service_id: Identifier
    scheduled: datetime


class Assign(Body):
    mechanic_id: Identifier


class Diagnosis(Body):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class NewPart(Body):
    name: Name
    quantity: Annotated[int, Field(ge=1, le=100, strict=True)]
    unit_price: Money


class Staff(Credentials):
    role: Literal["mechanic", "admin"]
