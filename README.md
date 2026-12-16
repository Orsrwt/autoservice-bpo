# Автосервис

[Исходный код и файлы проекта](https://github.com/Orsrwt/autoservice-bpo/tree/coursework-review) · [Pull request для взаимного ревью](https://github.com/Orsrwt/autoservice-bpo/pull/1)

[![API checks](https://github.com/Orsrwt/autoservice-bpo/actions/workflows/checks.yml/badge.svg)](https://github.com/Orsrwt/autoservice-bpo/actions/workflows/checks.yml)

Курсовая работа по дисциплине «Безопасность программного обеспечения». Автор — Мальцев Ф. А., группа 722-1. Руководитель — Харченко С. С., канд. техн. наук, доцент.

Python 3.13 · FastAPI · Django ORM · PostgreSQL / SQLite · 30 операций API · роли клиента, механика и администратора.

## Материалы

- [Бизнес-логика и модель данных](https://github.com/Orsrwt/autoservice-bpo/blob/coursework-review/docs/design.md)
- [Карта проверок и 12 тест-кейсов](https://github.com/Orsrwt/autoservice-bpo/blob/coursework-review/docs/manual-tests.md)
- [Результаты ревью и исправления](https://github.com/Orsrwt/autoservice-bpo/blob/coursework-review/docs/stage-2.md)
- [Аудит зависимостей](https://github.com/Orsrwt/autoservice-bpo/blob/coursework-review/docs/verification/audit.md)
- [Порядок взаимного ревью](https://github.com/Orsrwt/autoservice-bpo/blob/coursework-review/docs/peer-review.md)
- [Спецификация OpenAPI](https://github.com/Orsrwt/autoservice-bpo/blob/coursework-review/docs/openapi.json)

Учебный REST API для курсовой по БПО. Клиент записывает автомобиль на обслуживание. Администратор назначает механика, а тот вносит результат диагностики и использованные детали. После завершения ремонта клиент видит итоговую стоимость в истории автомобиля.

## Запуск в Windows

Нужен Python 3.13. Из каталога с файлом `manage.py` выполните команды в PowerShell.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py createadmin master
.\.venv\Scripts\python -m uvicorn garage.api:app --host 127.0.0.1 --port 8000
```

Откройте [интерактивное описание API](http://127.0.0.1:8000/docs). Для клиентского сценария создайте учётную запись через `POST /auth/register`. Для операций администратора войдите под логином, созданным командой `createadmin`. Обе роли получают токен через `POST /auth/login`. В окне **Authorize** вставьте значение поля `access_token`. При смене роли замените токен.

### Настройка PostgreSQL

Для демонстрации без отдельного сервера используется SQLite. Для PostgreSQL установите зависимости из `requirements-postgres.txt`. Укажите существующую отдельную БД и пользователя с правом создавать таблицы. Переменные окружения задаются **до** миграций, создания администратора и запуска сервера в том же окне PowerShell.

```powershell
.\.venv\Scripts\python -m pip install -r requirements-postgres.txt
$env:POSTGRES_DB = 'autoservice'
$env:POSTGRES_USER = 'autoservice'
$env:POSTGRES_HOST = '127.0.0.1'
$env:POSTGRES_PORT = '5432'
$env:POSTGRES_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Пароль PostgreSQL' -AsSecureString)).Password
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py createadmin master
.\.venv\Scripts\python -m uvicorn garage.api:app
```

### Автотесты

```powershell
.\.venv\Scripts\python -m unittest discover -v
```

Набор включает восемь модульных и три интеграционных теста. Для HTTP-проверок поднимаются временная база и отдельный сервер на локальном порту. Сценарий ремонта включает одновременную отправку двух записей на один час и сверку итоговой стоимости в заказе, истории автомобиля и отчёте.

Для прогона на отдельном временном кластере PostgreSQL установите зависимости из `requirements-postgres.txt`, задайте `GARAGE_TEST_PG_BIN` равной каталогу с `initdb` и `pg_ctl` и повторите команду. Тест создаёт базу в своём временном каталоге и останавливает свой экземпляр PostgreSQL.

Описание бизнес-логики и модели данных находится в `docs/design.md`. Карта и сценарии ручной проверки — в `docs/manual-tests.md`. Схема всех 30 операций доступна также по адресу `/openapi.json`.

Результаты второго этапа, замечания к исходной версии и внесённые изменения собраны в [протоколе проверки](https://github.com/Orsrwt/autoservice-bpo/blob/coursework-review/docs/stage-2.md).

## Материалы проверки версии 0.3.0

В каталоге `docs/verification` находятся результаты анализа кода, проверки HTTP, перечень зависимостей со ссылками на базы уязвимостей, обфусцированная поставка `release.zip` и четыре журнала тестирования. Файлы `environment-*.json` указывают фактически использованные версии. После аудита обновлены требования для новой установки. Проверка нового окружения остаётся отдельной задачей.

Длительное случайное тестирование бизнес-логики сохраняет состояние в `docs/verification/fuzz/status.json`. Значение `active_seconds` учитывает время обработки партий. Критерий окончания — статус `complete`, не менее 36 000 секунд и нулевое число расхождений. Пояснительная записка и техническое задание находятся в каталоге `documents` архива.